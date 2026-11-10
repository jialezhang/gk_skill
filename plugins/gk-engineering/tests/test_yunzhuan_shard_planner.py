"""Offline planning invariants; never starts tests, Flow jobs or a deployment."""
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/yunzhuan-deploy-aliyun/scripts/plan_test_shards.py"
spec = importlib.util.spec_from_file_location("yunzhuan_shards", SCRIPT)
planner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(planner)
SHA = "a" * 40

def files(count):
    return ["src/tests/case_%03d.test.ts" % n for n in range(count)]

class ShardPlannerTests(unittest.TestCase):
    def test_default_ten_shards_cover_every_file_once(self):
        selected = files(340)
        result = planner.plan_shards(selected, {}, SHA)
        actual = [f for group in result["shards"] for f in group["files"]]
        self.assertEqual(result["shardCount"], 10)
        self.assertCountEqual(actual, selected)
        self.assertEqual(len(actual), len(set(actual)))
        self.assertTrue(all(group["files"] for group in result["shards"]))

    def test_heavy_files_are_distributed_by_duration(self):
        selected = files(100)
        timings = {f: (90 if n < 10 else 1) for n, f in enumerate(selected)}
        result = planner.plan_shards(selected, timings, SHA)
        heavy = set(selected[:10])
        self.assertTrue(all(len(set(group["files"]) & heavy) == 1 for group in result["shards"]))
        loads = [group["estimatedSeconds"] for group in result["shards"]]
        self.assertLessEqual(max(loads) - min(loads), 6)

    def test_manifest_order_does_not_change_allocation(self):
        selected = files(51)
        first = planner.plan_shards(selected, {}, SHA)
        second = planner.plan_shards(list(reversed(selected)), {}, SHA)
        self.assertEqual(first["shards"], second["shards"])

    def test_small_affected_selection_has_no_empty_jobs(self):
        result = planner.plan_shards(files(3), {}, SHA)
        self.assertEqual(result["requestedShardCount"], 10)
        self.assertEqual(result["shardCount"], 3)
        self.assertTrue(all(group["files"] for group in result["shards"]))

    def test_unknown_file_uses_observed_median_not_zero(self):
        result = planner.plan_shards(files(3), {files(3)[0]: 20, files(3)[1]: 40}, SHA)
        self.assertEqual(result["unknownDurationSeconds"], 30)
        self.assertEqual(sum(group["estimatedSeconds"] for group in result["shards"]), 105)

    def test_explicit_small_recovery_selection_only(self):
        selected = files(32)
        result = planner.plan_shards(selected, {}, SHA, shard_count=10)
        self.assertEqual(result["testFileCount"], 32)
        self.assertEqual(result["targetSha"], SHA)
        self.assertCountEqual([f for g in result["shards"] for f in g["files"]], selected)

    def test_invalid_manifest_is_rejected(self):
        for bad in [[], [files(1)[0]] * 2, ["../src/tests/a.test.ts"], ["src/tests/../a.test.ts"], ["/src/tests/a.test.ts"], ["src/tests/a.test.ts\n"], ["src/tests/a.ts"], [True], "src/tests/a.test.ts"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                planner.plan_shards(bad, {}, SHA)

    def test_invalid_timing_and_options_are_rejected(self):
        for value in [-1, math.inf, math.nan, True, "3"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                planner.plan_shards(files(1), {files(1)[0]: value}, SHA)
        for count in [0, -1, True, 1.5]:
            with self.subTest(count=count), self.assertRaises(ValueError):
                planner.plan_shards(files(1), {}, SHA, shard_count=count)
        for overhead in [-1, math.nan, True]:
            with self.subTest(overhead=overhead), self.assertRaises(ValueError):
                planner.plan_shards(files(1), {}, SHA, file_overhead_seconds=overhead)
        with self.assertRaises(ValueError):
            planner.plan_shards(files(1), {}, "main")

    def test_cli_rejects_explicit_empty_timings_file(self):
        with tempfile.TemporaryDirectory(prefix="yunzhuan-shards-") as folder:
            manifest, timings = Path(folder) / "manifest.json", Path(folder) / "timings.json"
            manifest.write_text(json.dumps(files(3)))
            timings.write_text("")
            result = subprocess.run([sys.executable, str(SCRIPT), "--manifest", str(manifest),
                                     "--timings", str(timings), "--target-sha", SHA],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")

    def test_cli_writes_input_digests_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory(prefix="yunzhuan-shards-") as folder:
            root = Path(folder)
            manifest, timings, output = [root / name for name in ["manifest.json", "timings.json", "shards.json"]]
            manifest.write_text(json.dumps(files(23)))
            timings.write_text(json.dumps({files(1)[0]: 30}))
            command = [sys.executable, str(SCRIPT), "--manifest", str(manifest), "--timings", str(timings), "--target-sha", SHA, "--output", str(output)]
            first = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            result = json.loads(output.read_text())
            self.assertEqual(result["shardCount"], 10)
            self.assertEqual(len(result["inputDigests"]["manifestSha256"]), 64)
            self.assertEqual(len(result["inputDigests"]["timingsSha256"]), 64)
            before = output.read_bytes()
            second = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(output.read_bytes(), before)

if __name__ == "__main__":
    unittest.main()
