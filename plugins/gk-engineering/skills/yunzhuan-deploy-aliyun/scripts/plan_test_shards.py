#!/usr/bin/env python3
"""Plan duration-balanced, complete-file shards offline; performs no CI actions."""
import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import statistics
import sys


def test_path(value):
    if not isinstance(value, str):
        return False
    path = PurePosixPath(value)
    return (value.startswith("src/tests/") and value.endswith((".test.ts", ".test.tsx"))
            and str(path) == value and ".." not in path.parts
            and not any(char in value for char in ("\\", "\n", "\r", "\x00")))


def nonnegative(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value >= 0)


def plan_shards(manifest, timings, target_sha, shard_count=10, file_overhead_seconds=5):
    if not isinstance(manifest, list) or not manifest or not all(test_path(f) for f in manifest):
        raise ValueError("manifest must contain nonempty repository-relative complete test paths")
    if len(manifest) != len(set(manifest)):
        raise ValueError("duplicate test file")
    if not isinstance(target_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", target_sha):
        raise ValueError("target-sha must be an immutable 40-character Git SHA")
    if not isinstance(shard_count, int) or isinstance(shard_count, bool) or shard_count < 1:
        raise ValueError("shards must be a positive integer")
    if not nonnegative(file_overhead_seconds):
        raise ValueError("file overhead must be finite and nonnegative")
    if not isinstance(timings, dict) or not all(test_path(k) and nonnegative(v) for k, v in timings.items()):
        raise ValueError("timings must map complete test paths to finite nonnegative seconds")
    observed = [timings[f] for f in manifest if f in timings]
    fallback = max(1.0, statistics.median(observed)) if observed else 1.0
    weights = {f: timings.get(f, fallback) + file_overhead_seconds for f in manifest}
    count = min(shard_count, len(manifest))
    groups, loads = [[] for _ in range(count)], [0.0] * count
    for name in sorted(manifest, key=lambda f: (-weights[f], f)):
        index = min(range(count), key=lambda i: (loads[i], i))
        groups[index].append(name)
        loads[index] += weights[name]
    actual = [f for group in groups for f in group]
    if sorted(actual) != sorted(manifest) or len(set(actual)) != len(actual) or not all(groups):
        raise ValueError("invalid shard coverage")
    return {"schemaVersion": 1, "targetSha": target_sha,
            "requestedShardCount": shard_count, "shardCount": count,
            "testFileCount": len(manifest), "unknownDurationSeconds": fallback,
            "fileOverheadSeconds": file_overhead_seconds,
            "shards": [{"job": "test-%d" % (i + 1), "files": sorted(group),
                        "estimatedSeconds": round(loads[i], 3)}
                       for i, group in enumerate(groups)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True,
                        help="JSON array of the exact ordinary/recovery test selection")
    parser.add_argument("--timings", type=Path,
                        help="Optional JSON object mapping paths to measured test seconds")
    parser.add_argument("--target-sha", required=True)
    parser.add_argument("--shards", type=int, default=10)
    parser.add_argument("--file-overhead-seconds", type=float, default=5)
    parser.add_argument("--output", type=Path, help="New file only; default prints JSON")
    args = parser.parse_args()
    try:
        raw = args.manifest.read_bytes()
        timings_raw = args.timings.read_bytes() if args.timings else None
        result = plan_shards(json.loads(raw), json.loads(timings_raw) if timings_raw is not None else {},
                             args.target_sha, args.shards, args.file_overhead_seconds)
        result["inputDigests"] = {"manifestSha256": hashlib.sha256(raw).hexdigest(),
                                  "timingsSha256": hashlib.sha256(timings_raw).hexdigest() if timings_raw is not None else None}
        text = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(text)
        else:
            print(text, end="")
    except (OSError, ValueError) as error:
        print("Shard plan rejected: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
