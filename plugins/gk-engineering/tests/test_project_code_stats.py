"""Behavioral checks for the project-code-stats counting contract."""

from __future__ import annotations

import copy
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/project-code-stats/scripts/count_lines.py"
SPEC = importlib.util.spec_from_file_location("count_lines", SCRIPT)
assert SPEC and SPEC.loader
count_lines = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(count_lines)


class ProjectCodeStatsTests(unittest.TestCase):
    def test_source_tests_docs_and_comments_have_distinct_counts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "src/tests").mkdir(parents=True)
            (root / "docs").mkdir()
            (root / "dist").mkdir()
            (root / "src/app.ts").write_text(
                "// comment\nconst url = 'https://example.com'; // code\n/* block\nend */\n\nconst n = 1",
                encoding="utf-8",
            )
            (root / "src/tests/app.test.ts").write_text("// test comment\nit('works', () => {});\n", encoding="utf-8")
            (root / "index.html").write_text("<!-- comment -->\n<main>Hi</main>\n", encoding="utf-8")
            (root / "docs/guide.md").write_text("# Heading\n\nText\n", encoding="utf-8")
            (root / "docs/state.json").write_text("{\"data\": 1}\n", encoding="utf-8")
            (root / "dist/bundle.js").write_text("generated\n", encoding="utf-8")

            report = count_lines.summarize(root, ("src", "scripts", "config"), count_lines.DEFAULT_EXTS, True)
            self.assertEqual(report["groups"]["production_and_tooling"]["files"], 2)
            self.assertEqual(report["groups"]["production_and_tooling"]["net_code"], 3)
            self.assertEqual(report["groups"]["tests"]["net_code"], 1)
            self.assertEqual(report["groups"]["docs"]["physical"], 3)
            self.assertEqual(report["groups"]["docs"]["nonblank"], 2)
            self.assertEqual(report["total"]["physical"], 13)
            self.assertEqual(report["total"]["net_code"], 4)
            self.assertEqual(report["test_share_of_net_code_percent"], 25.0)

    def test_git_working_tree_includes_untracked_and_edited_but_excludes_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "src").mkdir()
            (root / ".gitignore").write_text("src/ignored.ts\n", encoding="utf-8")
            (root / "src/main.ts").write_text("let a = 1;\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(["git", "-C", str(root), "add", ".gitignore", "src/main.ts"], check=True)
            (root / "src/main.ts").write_text("let a = 1;\nlet b = 2;\n", encoding="utf-8")
            (root / "src/new.ts").write_text("let c = 3;\n", encoding="utf-8")
            (root / "src/ignored.ts").write_text("let d = 4;\n", encoding="utf-8")
            report = count_lines.summarize(root, ("src",), count_lines.DEFAULT_EXTS, False)
            self.assertEqual(report["total"]["files"], 2)
            self.assertEqual(report["total"]["net_code"], 3)

    def test_baseline_rejects_scope_change_and_reports_deltas(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "src").mkdir()
            source = root / "src/main.py"
            source.write_text("x = 1\n", encoding="utf-8")
            before = count_lines.summarize(root, ("src",), count_lines.DEFAULT_EXTS, False)
            source.write_text("x = 1\ny = 2\n", encoding="utf-8")
            after = count_lines.summarize(root, ("src",), count_lines.DEFAULT_EXTS, False)
            self.assertEqual(count_lines.compare(after, before)["total"]["net_code"], 1)
            changed_scope = copy.deepcopy(before)
            changed_scope["scope"]["docs"] = True
            with self.assertRaisesRegex(ValueError, "scope differs"):
                count_lines.compare(after, changed_scope)


if __name__ == "__main__":
    unittest.main()
