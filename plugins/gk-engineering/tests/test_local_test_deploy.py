"""Offline release-evidence fixtures; no package installs or production calls."""

import copy
import importlib.util
import io
import json
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/local-test-deploy/scripts/verify_artifact.py"
SPEC = importlib.util.spec_from_file_location("local_release_verifier", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class LocalReleaseEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="gk-local-release-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.run = self.root / "tmp/run"
        self.run.mkdir(parents=True)
        self.source = {".gitignore": b"tmp/\n", "package-lock.json": b"{}\n",
                       "src/app/data/fixture.txt": b"nested source must survive packaging\n"}
        self.source.update({f"src/tests/fixture-{i}.test.ts": b"// tracked test fixture\n" for i in range(1, 8)})
        for name, data in self.source.items():
            f = self.root / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(data)
        self.git("init", "-q")
        self.git("add", ".")
        self.git("-c", "user.name=Skill Test", "-c", "user.email=skill@example.invalid",
                 "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
        self.sha = self.git("rev-parse", "HEAD").decode().strip()
        reports = []
        self.manifest = {"schemaVersion": 1, "status": "verified", "commit": self.sha,
                         "workerBudget": 14, "shardWorkers": 2, "concurrency": 7, "shards": []}
        files = sorted(name for name in self.source if name.startswith("src/tests/"))
        inventory = [{"file": str(self.root / name)} for name in files]
        (self.run / "test-inventory.json").write_text(json.dumps(inventory))
        (self.run / "test-inventory.log").write_text("unfiltered test inventory")
        self.manifest["inventory"] = {"executable": "npm", "args": ["exec", "--", "vitest", "list",
            "--config=config/vitest.config.ts", "--filesOnly", f"--json={self.run}/test-inventory.json"],
            "exitCode": 0, "report": "test-inventory.json", "reportSha256": MODULE.digest((self.run / "test-inventory.json").read_bytes()),
            "log": "test-inventory.log", "logSha256": MODULE.digest((self.run / "test-inventory.log").read_bytes()), "files": files}
        for i, name in enumerate(files, 1):
            lane_name = f"shard-{i}"
            report = {"success": True, "numTotalTests": 2, "numPassedTests": 1, "numPendingTests": 1,
                      "numFailedTests": 0, "numFailedTestSuites": 0, "numTodoTests": 0,
                      "testResults": [{"name": str(self.root / name), "status": "passed",
                                       "assertionResults": [{"status": "passed"}, {"status": "pending"}]}]}
            reports.append(report)
            (self.run / f"{lane_name}.json").write_text(json.dumps(report))
            (self.run / f"{lane_name}.log").write_text(f"actual shard {i}")
            lane = {"name": lane_name, "executable": "npm", "args": ["test", "--", "--allowOnly=false",
                    "--maxWorkers=2", "--minWorkers=2", "--pool=forks", f"--shard={i}/7", "--reporter=default", "--reporter=json",
                    f"--outputFile={self.run}/{lane_name}.json"], "workers": 2, "pid": 100+i,
                    "startedAt": "2026-10-20T00:00:00Z", "finishedAt": "2026-10-20T00:01:00Z",
                    "exitCode": 0, "log": f"{lane_name}.log", "report": f"{lane_name}.json",
                    "logSha256": MODULE.digest((self.run / f"{lane_name}.log").read_bytes()),
                    "reportSha256": MODULE.digest((self.run / f"{lane_name}.json").read_bytes())}
            self.manifest["shards"].append(lane)
            (self.run / f"{lane_name}.receipt.json").write_text(json.dumps({**lane, "commit": self.sha}))
        self.manifest["processSamples"] = [{"at": "2026-10-20T00:00:30Z", "shards": [
            {"pid": 100+i, "workerPids": [200+2*i, 201+2*i]} for i in range(1, 8)]}]
        (self.run / "test-shards.json").write_text(json.dumps(self.manifest))
        merged = {**reports[0], "numTotalTests": 14, "numPassedTests": 7, "numPendingTests": 7,
                  "testResults": [result for report in reports for result in report["testResults"]]}
        (self.run / "tests.json").write_text(json.dumps(merged))
        (self.run / "source.tar").write_bytes(b"source archive fixture")
        audit_metadata = {"vulnerabilities": {"critical": 0}, "dependencies": {"total": 1}}
        steps = []
        for name in MODULE.STEPS:
            log = f"{name}.log"
            (self.run / log).write_bytes(name.encode())
            if name == "audit":
                (self.run / log).write_text(json.dumps({"metadata": audit_metadata}))
            args = []
            if name == "tests":
                args = [str(self.root / "scripts/run-local-test-shards.mjs"), self.sha, str(self.run),
                        "--workers=14", "--shard-workers=2", "--shards=7"]
            if name == "verify":
                args = ["run", "verify"]
            if name == "audit":
                args = list(MODULE.AUDIT_ARGS)
            steps.append({"name": name, "log": log, "logSha256": MODULE.digest((self.run / log).read_bytes()),
                          "exitCode": 0, "executable": "node" if name == "tests" else "npm", "args": args})
        front = [{"path": "index.html", "bytes": 5, "sha256": MODULE.digest(b"index")}]
        self.receipt = {"status": "verified", "commit": self.sha, "testWorkers": 14, "steps": steps,
                        "testPlan": {"mode": "vitest-shards-v1", "workerBudget": 14, "shardWorkers": 2, "shards": 7,
                                     "manifest": "test-shards.json", "manifestSha256": MODULE.digest((self.run / "test-shards.json").read_bytes())},
                        "tests": {"total": 14, "passed": 7, "pending": 7, "failed": 0,
                                  "reportSha256": MODULE.digest((self.run / "tests.json").read_bytes())},
                        "audit": audit_metadata,
                        "frontend": {"files": front, "sha256": MODULE.digest(json.dumps(front, separators=(",", ":")).encode())},
                        "packageLockSha256": MODULE.digest(self.source["package-lock.json"]),
                        "sourceArchiveSha256": MODULE.digest((self.run / "source.tar").read_bytes())}
        self.files = {**self.source, "dist/app/index.html": b"index", ".video2-build-commit": self.sha.encode()}
        self.pack()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, stderr=subprocess.PIPE)

    def pack(self, extra=None):
        inside = copy.deepcopy(self.receipt)
        inside["steps"] = inside["steps"][:7]
        files = {**self.files, ".video2-local-verification.json": json.dumps(inside).encode(), **(extra or {})}
        archive = self.run / "release.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            for name, data in files.items():
                member = tarfile.TarInfo(name)
                member.size = len(data)
                tar.addfile(member, io.BytesIO(data))
        self.receipt["archive"] = {"file": archive.name, "bytes": archive.stat().st_size,
                                   "sha256": MODULE.digest(archive.read_bytes())}
        self.save()

    def save(self):
        (self.run / "receipt.json").write_text(json.dumps(self.receipt))

    def verify(self):
        return MODULE.verify(self.root, self.run / "receipt.json", self.sha)

    def test_accepts_complete_release_including_nested_data_source(self):
        result = self.verify()
        self.assertEqual(result["trackedSourceFilesVerified"], 10)
        self.assertEqual(result["tests"]["total"], 14)
        self.assertEqual(result["parallelism"], {"shards": 7, "shardWorkers": 2, "concurrency": 7, "workerBudget": 14, "observedWorkers": 14})

    def save_manifest(self):
        (self.run / "test-shards.json").write_text(json.dumps(self.manifest))
        self.receipt["testPlan"]["manifestSha256"] = MODULE.digest((self.run / "test-shards.json").read_bytes())
        self.save()

    def save_lane_report(self, index, report):
        lane = self.manifest["shards"][index]
        (self.run / lane["report"]).write_text(json.dumps(report))
        lane["reportSha256"] = MODULE.digest((self.run / lane["report"]).read_bytes())
        (self.run / (lane["name"]+".receipt.json")).write_text(json.dumps({**lane, "commit": self.sha}))
        self.save_manifest()

    def test_rejects_old_two_worker_success(self):
        self.receipt["testWorkers"] = 2
        self.receipt.pop("testPlan")
        self.save()
        with self.assertRaisesRegex(ValueError, "worker budget 14"):
            self.verify()

    def test_rejects_old_five_shard_plan(self):
        self.receipt["testPlan"]["shards"] = 5
        self.save()
        with self.assertRaisesRegex(ValueError, "seven shards"):
            self.verify()

    def test_rejects_single_worker_shards(self):
        self.receipt["testPlan"]["shardWorkers"] = 1
        self.save()
        with self.assertRaisesRegex(ValueError, "two workers"):
            self.verify()

    def test_rejects_missing_seventh_shard(self):
        self.manifest["shards"].pop()
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "expected seven"):
            self.verify()

    def test_rejects_serial_shards_even_with_budget_fourteen(self):
        for i, lane in enumerate(self.manifest["shards"]):
            lane["startedAt"] = f"2026-10-20T00:{i:02d}:00Z"
            lane["finishedAt"] = f"2026-10-20T00:{i+1:02d}:00Z"
            (self.run / (lane["name"]+".receipt.json")).write_text(json.dumps({**lane, "commit": self.sha}))
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "never overlapped"):
            self.verify()

    def test_rejects_declared_workers_without_actual_samples(self):
        self.manifest.pop("processSamples")
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "actual worker process samples"):
            self.verify()

    def test_rejects_thirteen_actual_workers(self):
        self.manifest["processSamples"][0]["shards"][0]["workerPids"].pop()
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "7x2 workers never observed"):
            self.verify()

    def test_rejects_same_worker_counted_for_two_shards(self):
        sample = self.manifest["processSamples"][0]["shards"]
        sample[1]["workerPids"][0] = sample[0]["workerPids"][0]
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "reused actual worker PID"):
            self.verify()

    def test_rejects_sample_outside_shard_lifetime(self):
        self.manifest["processSamples"][0]["at"] = "2026-10-20T00:02:00Z"
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "outside shard lifetime"):
            self.verify()

    def test_rejects_inventory_omission_even_with_updated_digest(self):
        self.manifest["inventory"]["files"].pop()
        inv = self.manifest["inventory"]
        (self.run / inv["report"]).write_text(json.dumps([{"file": str(self.root / f)} for f in inv["files"]]))
        inv["reportSha256"] = MODULE.digest((self.run / inv["report"]).read_bytes())
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "complete inventory"):
            self.verify()

    def test_rejects_duplicate_test_coverage(self):
        lane = self.manifest["shards"][0]
        report = json.loads((self.run / lane["report"]).read_text())
        report["testResults"][0]["name"] = str(self.root / "src/tests/fixture-2.test.ts")
        self.save_lane_report(0, report)
        with self.assertRaisesRegex(ValueError, "duplicate/extra test coverage"):
            self.verify()

    def test_rejects_todo_hidden_in_assertions(self):
        lane = self.manifest["shards"][0]
        report = json.loads((self.run / lane["report"]).read_text())
        report["testResults"][0]["assertionResults"][1]["status"] = "todo"
        self.save_lane_report(0, report)
        with self.assertRaisesRegex(ValueError, "TODO assertion"):
            self.verify()

    def test_rejects_poisoned_lane_and_receipt_commit(self):
        lane = self.manifest["shards"][0]
        lane["commit"] = "0" * 40
        (self.run / (lane["name"]+".receipt.json")).write_text(json.dumps(lane))
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "shard receipt identity"):
            self.verify()

    def test_rejects_manifest_sha_substitution(self):
        self.manifest["commit"] = "0" * 40
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "shard identity"):
            self.verify()

    def test_rejects_other_sha_receipt(self):
        self.receipt["commit"] = "0" * 40
        self.save()
        with self.assertRaisesRegex(ValueError, "target/status"):
            self.verify()

    def test_rejects_missing_nested_source_even_with_new_archive_checksum(self):
        del self.files["src/app/data/fixture.txt"]
        self.pack()
        with self.assertRaisesRegex(ValueError, "missing tracked"):
            self.verify()

    def test_rejects_changed_source_blob(self):
        self.files["src/app/data/fixture.txt"] = b"different source"
        self.pack()
        with self.assertRaisesRegex(ValueError, "Git blob mismatch"):
            self.verify()

    def test_rejects_changed_frontend(self):
        self.files["dist/app/index.html"] = b"wrong frontend"
        self.pack()
        with self.assertRaisesRegex(ValueError, "frontend mismatch"):
            self.verify()

    def test_rejects_protected_state_and_traversal(self):
        for name in ["data/state.txt", "../outside", ".env"]:
            with self.subTest(name=name):
                self.pack({name: b"unsafe"})
                with self.assertRaises(ValueError):
                    self.verify()

    def test_rejects_filtered_full_test_command(self):
        self.receipt["steps"][4]["args"].append("--exclude=src/tests/slow.test.ts")
        self.save()
        with self.assertRaisesRegex(ValueError, "filtered sharded test entry"):
            self.verify()

    def test_rejects_changed_stage_log(self):
        (self.run / "verify.log").write_text("changed")
        with self.assertRaisesRegex(ValueError, "stage log digest"):
            self.verify()

    def test_rejects_audit_scope_reduction_or_option_override(self):
        for option in ["--workspace=subset", "--omit=optional", "--package-lock-only=false"]:
            with self.subTest(option=option):
                self.receipt["steps"][6]["args"] = [*MODULE.AUDIT_ARGS, option]
                self.save()
                with self.assertRaisesRegex(ValueError, "filtered audit"):
                    self.verify()

    def test_rejects_audit_summary_not_matching_actual_report(self):
        audit = {"metadata": {"vulnerabilities": {"critical": 1}, "dependencies": {"total": 1}}}
        (self.run / "audit.log").write_text(json.dumps(audit))
        self.receipt["steps"][6]["logSha256"] = MODULE.digest((self.run / "audit.log").read_bytes())
        self.save()
        with self.assertRaisesRegex(ValueError, "audit report/summary"):
            self.verify()


if __name__ == "__main__":
    unittest.main()
