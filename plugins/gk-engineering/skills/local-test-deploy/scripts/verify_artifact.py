#!/usr/bin/env python3
"""Read-only verification of a Video2 7x2 local release; never connects to production."""

import argparse
import datetime as dt
import gzip
import hashlib
import io
import json
import posixpath
import re
import subprocess
import tarfile
from pathlib import Path, PurePosixPath

STEPS = ["npm-version", "install", "ffmpeg", "ffprobe", "tests", "verify", "audit",
         "source-archive", "source-extract", "package", "package-list"]
AUDIT_ARGS = ["audit", "--package-lock-only", "--omit=dev", "--audit-level=critical",
              "--registry=https://registry.npmjs.org", "--json"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_path(name):
    path = PurePosixPath(name)
    require(bool(name) and not path.is_absolute() and ".." not in path.parts, f"unsafe path: {name}")
    return posixpath.normpath(name)


def local_file(base, name):
    path = base / safe_path(name)
    require(path.resolve().is_relative_to(base.resolve()) and path.is_file(), f"missing/escaping file: {name}")
    return path


def timestamp(value):
    result = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(result.tzinfo is not None, "timestamp must include timezone")
    return result


def verify_shards(base, checkout, sha, plan):
    raw = local_file(base, plan["manifest"]).read_bytes()
    require(digest(raw) == plan["manifestSha256"], "shard manifest digest mismatch")
    manifest = json.loads(raw)
    budget, workers = plan["workerBudget"], plan["shardWorkers"]
    require(manifest["schemaVersion"] == 1 and manifest["status"] == "verified" and manifest["commit"] == sha and
            manifest["workerBudget"] == budget and manifest["shardWorkers"] == workers and manifest["concurrency"] == budget // workers, "shard identity/budget mismatch")
    inventory = manifest["inventory"]
    require(inventory["executable"] == "npm" and inventory["args"] == ["exec", "--", "vitest", "list", "--config=config/vitest.config.ts", "--filesOnly", f"--json={base / 'test-inventory.json'}"], "filtered inventory")
    require(inventory["exitCode"] == 0 and inventory["report"] == "test-inventory.json", "failed inventory")
    def relative_test(name):
        path = Path(name)
        require(path.is_absolute() and ".." not in path.parts and path.resolve().is_relative_to(checkout), "escaping test result")
        value = path.relative_to(checkout).as_posix()
        require(bool(re.fullmatch(r"src/tests/.+\.test\.(?:ts|tsx)", value)), "invalid test file")
        return value
    inventory_raw = local_file(base, inventory["report"]).read_bytes()
    require(digest(inventory_raw) == inventory["reportSha256"] and digest(local_file(base, inventory["log"]).read_bytes()) == inventory["logSha256"], "inventory digest mismatch")
    files = sorted(relative_test(item["file"]) for item in json.loads(inventory_raw))
    tracked_tests = sorted(path for path in subprocess.check_output(["git", "ls-files", "-z"], cwd=checkout).decode().split("\0") if re.fullmatch(r"src/tests/.+\.test\.(?:ts|tsx)", path))
    require(files and files == tracked_tests and len(set(files)) == len(files) and inventory["files"] == files, "invalid complete inventory")
    expected = [(f"shard-{i}", ["--minWorkers=2", "--pool=forks", f"--shard={i}/7"]) for i in range(1, 8)]
    require([lane["name"] for lane in manifest["shards"]] == [name for name, _ in expected], "missing/repeated shards: expected seven")
    reports, actual, events, intervals = [], [], [], {}
    for lane, (name, filters) in zip(manifest["shards"], expected):
        report_name = f"{name}.json"
        require(lane["executable"] == "npm" and lane["args"] == ["test", "--", "--allowOnly=false", f"--maxWorkers={workers}", *filters, "--reporter=default", "--reporter=json", f"--outputFile={base / report_name}"], "filtered shard command")
        require(lane["exitCode"] == 0 and lane["workers"] == workers and type(lane["pid"]) is int and lane["pid"] > 0 and lane["report"] == report_name, "failed shard")
        raw_report = local_file(base, report_name).read_bytes()
        require(digest(raw_report) == lane["reportSha256"] and digest(local_file(base, lane["log"]).read_bytes()) == lane["logSha256"], "shard digest mismatch")
        report = json.loads(raw_report)
        lane_receipt = json.loads(local_file(base, f"{name}.receipt.json").read_bytes())
        require(lane_receipt == {**lane, "commit": sha}, "shard receipt identity/content mismatch")
        require(all(type(report.get(key, 0)) is int and report.get(key, 0) >= 0 for key in ["numTotalTests", "numPassedTests", "numPendingTests", "numFailedTests", "numFailedTestSuites", "numTodoTests"]), "invalid shard count")
        require(all(result["status"] in {"passed", "pending", "skipped"} for result in report["testResults"]), "failed shard file")
        require(report["success"] is True and report["numFailedTests"] == 0 and report["numFailedTestSuites"] == 0 and report.get("numTodoTests", 0) == 0 and report["testResults"], "failed/incomplete shard report")
        assertions = [item for result in report["testResults"] for item in result["assertionResults"]]
        require(all(item["status"] in {"passed", "skipped", "pending", "disabled"} for item in assertions), "failed/TODO assertion")
        passed = sum(item["status"] == "passed" for item in assertions)
        require(report["numTotalTests"] == len(assertions) and report["numPassedTests"] == passed and report["numPendingTests"] == len(assertions) - passed, "shard assertion/count mismatch")
        names = [relative_test(result["name"]) for result in report["testResults"]]
        actual.extend(names); reports.append(report)
        started, finished = timestamp(lane["startedAt"]), timestamp(lane["finishedAt"])
        require(started < finished, "invalid shard timing")
        require(lane["pid"] not in intervals, "reused shard PID")
        intervals[lane["pid"]] = (started, finished)
        events.extend([(started, workers), (finished, -workers)])
    require(sorted(actual) == files and len(set(actual)) == len(actual), "missing/duplicate/extra test coverage")
    require(max(start for start, _ in intervals.values()) < min(end for _, end in intervals.values()), "seven shards never overlapped")
    samples = manifest.get("processSamples")
    require(isinstance(samples, list) and samples, "missing actual worker process samples")
    observed = 0
    for sample in samples:
        at = timestamp(sample["at"])
        parents, children = set(), set()
        for process in sample["shards"]:
            pid, worker_pids = process["pid"], process["workerPids"]
            require(type(pid) is int and pid in intervals and pid not in parents, "unknown/repeated sampled shard")
            require(intervals[pid][0] <= at < intervals[pid][1], "worker sample outside shard lifetime")
            require(isinstance(worker_pids, list) and len(worker_pids) <= 2 and
                    all(type(w) is int and w > 0 and w not in intervals for w in worker_pids) and
                    len(set(worker_pids)) == len(worker_pids) and not children.intersection(worker_pids), "invalid/reused actual worker PID")
            parents.add(pid); children.update(worker_pids)
        observed = max(observed, len(children))
    require(observed == 14, "actual 7x2 workers never observed")
    running = 0
    for _, delta in sorted(events, key=lambda item: (item[0], item[1])):
        running += delta
        require(0 <= running <= budget, "worker budget exceeded")
    merged = json.loads(local_file(base, "tests.json").read_bytes())
    keys = ["numTotalTests", "numPassedTests", "numPendingTests", "numFailedTests", "numTodoTests", "numTotalTestSuites", "numPassedTestSuites", "numPendingTestSuites", "numFailedTestSuites"]
    require(all(merged.get(key, 0) == sum(report.get(key, 0) for report in reports) for key in keys), "merged count mismatch")
    require(merged["testResults"] == sorted([result for report in reports for result in report["testResults"]], key=lambda result: result["name"]), "merged report mismatch")
    return {"shards": 7, "shardWorkers": 2, "concurrency": 7, "workerBudget": 14, "observedWorkers": observed}



def verify(checkout, receipt_path, sha):
    require(bool(re.fullmatch(r"[0-9a-f]{40}", sha)), "expected full lowercase SHA")
    checkout, receipt_path = Path(checkout).resolve(), Path(receipt_path).resolve()
    git = lambda *args: subprocess.check_output(["git", *args], cwd=checkout)
    require(git("rev-parse", "HEAD").decode().strip() == sha, "checkout differs from target SHA")
    require(not git("status", "--porcelain", "--untracked-files=all"), "verification checkout must be clean")
    require(receipt_path.name == "receipt.json", "expected final receipt.json")
    base = receipt_path.parent
    r = json.loads(receipt_path.read_text())
    require(r.get("status") == "verified" and r.get("commit") == sha, "receipt target/status mismatch")
    require([s["name"] for s in r["steps"]] == STEPS, "incomplete release stages")
    for step in r["steps"]:
        require(step["exitCode"] == 0, f"failed stage: {step['name']}")
        require(digest(local_file(base, step["log"]).read_bytes()) == step["logSha256"], "stage log digest mismatch")
    workers = r["testWorkers"]
    require(type(workers) is int and workers == 14, "7x2 requires total worker budget 14")
    args = r["steps"][4]["args"]
    plan = r.get("testPlan")
    require(isinstance(plan, dict) and plan == {"mode": "vitest-shards-v1", "workerBudget": 14,
            "shardWorkers": 2, "shards": 7, "manifest": "test-shards.json",
            "manifestSha256": plan.get("manifestSha256")}, "7x2 requires seven shards with two workers each")
    require(Path(r["steps"][4]["executable"]).name == "node" and args == [str(checkout / "scripts/run-local-test-shards.mjs"), sha, str(base), "--workers=14", "--shard-workers=2", "--shards=7"], "wrong/filtered sharded test entry")
    parallelism = verify_shards(base, checkout, sha, plan)
    require(r["steps"][5]["executable"] == "npm" and r["steps"][5]["args"] == ["run", "verify"], "wrong verify entry")
    audit_args = r["steps"][6]["args"]
    require(r["steps"][6]["executable"] == "npm" and audit_args == AUDIT_ARGS, "incomplete/filtered audit")
    audit = json.loads(local_file(base, r["steps"][6]["log"]).read_bytes())
    require(not audit.get("error") and audit.get("metadata") == r["audit"], "audit report/summary mismatch")
    report_bytes = local_file(base, "tests.json").read_bytes()
    require(digest(report_bytes) == r["tests"]["reportSha256"], "test report digest mismatch")
    t = json.loads(report_bytes)
    counts = {"total": t["numTotalTests"], "passed": t["numPassedTests"], "pending": t["numPendingTests"], "failed": t["numFailedTests"]}
    require(t["success"] is True and t["numFailedTestSuites"] == 0 and t.get("numTodoTests", 0) == 0 and
            all(type(v) is int and v >= 0 for v in counts.values()) and counts["passed"] > 0 and
            counts["failed"] == 0 and counts["total"] == counts["passed"] + counts["pending"], "invalid/failed tests")
    require(all(r["tests"][k] == v for k, v in counts.items()) and t["testResults"], "test summary mismatch")
    require(r["audit"]["vulnerabilities"]["critical"] == 0 and r["audit"]["dependencies"]["total"] > 0, "critical/missing audit")
    require(digest(local_file(base, "source.tar").read_bytes()) == r["sourceArchiveSha256"], "source archive digest mismatch")
    archive = local_file(base, r["archive"]["file"])
    packed = archive.read_bytes()
    require(len(packed) == r["archive"]["bytes"] and digest(packed) == r["archive"]["sha256"], "release archive digest/size mismatch")
    tracked = {}
    for entry in filter(None, git("ls-tree", "-rz", sha).split(b"\0")):
        header, name = entry.split(b"\t", 1)
        mode, kind, oid = header.decode().split()
        require(kind == "blob" and mode in {"100644", "100755", "120000"}, "unsupported Git member")
        tracked[name.decode()] = (mode, oid)
    front = r["frontend"]["files"]
    require(digest(json.dumps(front, ensure_ascii=False, separators=(",", ":")).encode()) == r["frontend"]["sha256"], "frontend manifest digest mismatch")
    frontend = {"dist/app/" + safe_path(f["path"]): f for f in front}
    require(len(frontend) == len(front) and "dist/app/index.html" in frontend, "invalid frontend manifest")
    allowed = set(tracked) | set(frontend) | {".video2-build-commit", ".video2-local-verification.json"}
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(packed)), mode="r:") as tar:
        members, links = {}, {}
        for member in tar.getmembers():
            name = safe_path(member.name)
            require(name not in members and (member.isdir() or member.isfile() or member.issym()), "duplicate/unsupported tar member")
            members[name] = member
            if name == ".":
                require(member.isdir(), "invalid tar root")
                continue
            parts = PurePosixPath(name).parts
            require(parts[0] not in {"data", "storage", "node_modules", "tmp", ".git"} and
                    not any(part.startswith(".env") or part in {".ssh", ".git-credentials", "id_rsa", "id_ed25519"} for part in parts) and
                    not re.search(r"\.sqlite(?:-shm|-wal)?$", name), "protected file in release")
            if not member.isdir():
                require(name in allowed, f"unexpected release file: {name}")
            if member.issym():
                require(not posixpath.isabs(member.linkname), "absolute link")
                links[name] = safe_path(posixpath.normpath(posixpath.join(posixpath.dirname(name), member.linkname)))
        for name, target in links.items():
            require(target in members and members[target].isfile() and not any(n.startswith(name + "/") for n in members), "escaping/non-file link")
        require(allowed.issubset(members), "missing tracked source or frontend file")
        def read(name):
            require(members[name].isfile(), f"expected regular file: {name}")
            return tar.extractfile(members[name]).read()
        for name, (mode, oid) in tracked.items():
            member = members[name]
            require(member.issym() if mode == "120000" else member.isfile(), "Git/tar type mismatch")
            data = member.linkname.encode() if mode == "120000" else read(name)
            require(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == oid, f"Git blob mismatch: {name}")
        require(digest(read("package-lock.json")) == r["packageLockSha256"], "lockfile mismatch")
        require(read(".video2-build-commit").decode().strip() == sha, "inner target mismatch")
        inside = json.loads(read(".video2-local-verification.json"))
        for key in ["status", "commit", "tests", "audit", "frontend", "packageLockSha256", "testWorkers", *(["testPlan"] if plan else [])]:
            require(inside[key] == r[key], f"inner/outer receipt mismatch: {key}")
        require(inside["steps"] == r["steps"][:7], "inner/outer gate mismatch")
        for name, f in frontend.items():
            data = read(name)
            require(len(data) == f["bytes"] and digest(data) == f["sha256"], f"frontend mismatch: {name}")
        expanded = sum(m.size for m in members.values() if m.isfile())
    return {"status": "verified", "sha": sha, "archive": str(archive), "receipt": str(receipt_path),
            "sha256": digest(packed), "sizeBytes": len(packed), "expandedBytes": expanded,
            "trackedSourceFilesVerified": len(tracked), "testFiles": len(t["testResults"]),
            "testWorkers": workers, "parallelism": parallelism, "tests": r["tests"], "audit": r["audit"],
            "verifiedAt": dt.datetime.now(dt.timezone.utc).isoformat()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="New evidence file; never overwrite an existing receipt")
    args = parser.parse_args()
    try:
        require(not args.output or not args.output.exists(), "output already exists; use a new evidence path")
        result = verify(args.checkout, args.receipt, args.sha)
        encoded = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            with args.output.open("x") as stream:
                stream.write(encoded)
        print(encoded, end="")
        return 0
    except (ValueError, KeyError, IndexError, TypeError, OSError, EOFError, tarfile.TarError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Release verification failed: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
