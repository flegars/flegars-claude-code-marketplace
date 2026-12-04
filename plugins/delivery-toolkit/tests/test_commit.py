import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN_DIR = Path(__file__).resolve().parents[1]
SCRIPT = PLUGIN_DIR / "scripts" / "commit.py"

ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t"}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, env=ENV, capture_output=True, text=True, check=True).stdout.strip()


def _write(repo: Path, path: str, content: str) -> None:
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text(content)


def _run(repo: Path, *args: str) -> dict:
    result = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=repo, env=ENV, capture_output=True, text=True)
    return json.loads(result.stdout)


class CommitTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        _git(self.repo, "init", "-qb", "main")
        _write(self.repo, "a.txt", "a\nb\n")
        _write(self.repo, "old.txt", "x\n")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-qm", "feat(core): init")

    def tearDown(self):
        self.tmp.cleanup()

    def collect(self, *args: str) -> dict:
        collected = _run(self.repo, "collect", *args)
        self.assertTrue(collected["ok"], collected)
        return collected

    def apply(self, collected: dict, plan: dict, *args: str) -> dict:
        Path(collected["plan_file"]).write_text(json.dumps(plan))
        return _run(self.repo, "apply", "--work-dir", collected["work_dir"], *args)

    def paths(self, collected: dict) -> list[str]:
        return sorted(change["path"] for change in collected["changes"])


class CollectTest(CommitTestCase):
    def test_needs_branch_on_long_lived_branch_only(self):
        _write(self.repo, "a.txt", "a\nB\n")
        self.assertTrue(self.collect()["needs_branch"])
        _git(self.repo, "switch", "-qc", "feature/t/x")
        collected = self.collect()
        self.assertFalse(collected["needs_branch"])
        self.assertIn("feature/t/x", collected["branch_examples"] + [collected["current_branch"]])
        self.assertEqual(collected["conventions"]["commit_style"]["scoped_ratio"], 1.0)

    def test_scope_is_the_index_when_something_is_staged(self):
        _write(self.repo, "a.txt", "a\nB\n")
        _write(self.repo, "new.txt", "n\n")
        everything = self.collect()
        self.assertEqual((everything["scope"], self.paths(everything)), ("tout", ["a.txt", "new.txt"]))
        self.assertTrue(next(c for c in everything["changes"] if c["path"] == "new.txt")["untracked"])
        _git(self.repo, "add", "a.txt")
        staged = self.collect()
        self.assertEqual((staged["scope"], self.paths(staged)), ("index", ["a.txt"]))
        self.assertEqual(self.paths(self.collect("--all")), ["a.txt", "new.txt"])

    def test_rename_split_suggestion_and_nothing_to_commit(self):
        self.assertFalse(_run(self.repo, "collect")["ok"])
        _git(self.repo, "mv", "old.txt", "renamed.txt")
        for index in range(11):
            _write(self.repo, f"src/f{index}.txt", "x\n")
        collected = self.collect("--all")
        rename = next(c for c in collected["changes"] if c["path"] == "renamed.txt")
        self.assertEqual((rename["status"], rename["from"]), ("R", "old.txt"))
        self.assertTrue(collected["split_suggested"])
        self.assertIn("renamed.txt", Path(collected["patch_file"]).read_text())


class ApplyTest(CommitTestCase):
    def test_creates_branch_and_splits_commits(self):
        _write(self.repo, "a.txt", "a\nB\n")
        _git(self.repo, "mv", "old.txt", "renamed.txt")
        _write(self.repo, "left.txt", "l\n")
        collected = self.collect("--all")
        result = self.apply(collected, {
            "branch": {"name": "feature/t/split", "create": True},
            "commits": [{"message": "refactor: renomme old", "files": ["renamed.txt"]},
                        {"message": "feat: modifie a\n\nCorps.", "files": ["a.txt"]}],
            "excluded": ["left.txt"],
        })
        self.assertTrue(result["ok"], result)
        self.assertEqual(_git(self.repo, "branch", "--show-current"), "feature/t/split")
        self.assertEqual(_git(self.repo, "log", "--format=%s", "-2").splitlines(), ["feat: modifie a", "refactor: renomme old"])
        self.assertEqual(_git(self.repo, "show", "--name-status", "--format=", "HEAD~1"), "R100\told.txt\trenamed.txt")
        self.assertEqual(_git(self.repo, "status", "--porcelain"), "?? left.txt")

    def test_partially_staged_file_keeps_its_unstaged_part(self):
        _git(self.repo, "switch", "-qc", "feature/t/partial")
        _write(self.repo, "a.txt", "a\nB\n")
        _git(self.repo, "add", "a.txt")
        _write(self.repo, "a.txt", "a\nB\nC\n")
        collected = self.collect()
        self.assertTrue(collected["changes"][0]["partially_staged"])
        self.assertTrue(self.apply(collected, {"commits": [{"message": "fix: b", "files": ["a.txt"]}]})["ok"])
        self.assertEqual(_git(self.repo, "show", "HEAD:a.txt"), "a\nB")
        self.assertEqual((self.repo / "a.txt").read_text(), "a\nB\nC\n")
        self.assertEqual(_git(self.repo, "status", "--porcelain"), "M a.txt")

    def test_excluded_staged_file_stays_staged(self):
        _git(self.repo, "switch", "-qc", "feature/t/kept")
        _write(self.repo, "a.txt", "a\nB\n")
        _write(self.repo, "b.txt", "b\n")
        _git(self.repo, "add", "-A")
        collected = self.collect()
        result = self.apply(collected, {"commits": [{"message": "fix: a", "files": ["a.txt"]}], "excluded": ["b.txt"]})
        self.assertTrue(result["ok"], result)
        self.assertEqual(_git(self.repo, "status", "--porcelain"), "A  b.txt")

    def test_refusals(self):
        _write(self.repo, "a.txt", "a\nB\n")
        _git(self.repo, "mv", "old.txt", "renamed.txt")
        collected = self.collect("--all")
        branch = {"name": "feature/t/x", "create": True}
        cases = {
            "absents du plan": {"branch": branch, "commits": [{"message": "m", "files": ["a.txt"]}]},
            "deux fois": {"branch": branch, "commits": [{"message": "m", "files": ["a.txt", "renamed.txt"]},
                                                        {"message": "n", "files": ["a.txt"]}]},
            "l'ancien chemin suit": {"branch": branch, "commits": [{"message": "m", "files": ["a.txt", "old.txt"]}]},
            "pas de message": {"branch": branch, "commits": [{"message": " ", "files": ["a.txt", "renamed.txt"]}]},
            "branche longue": {"commits": [{"message": "m", "files": ["a.txt", "renamed.txt"]}]},
            "pas un nom de branche": {"branch": {"name": "a..b", "create": True},
                                      "commits": [{"message": "m", "files": ["a.txt", "renamed.txt"]}]},
        }
        for expected, plan in cases.items():
            with self.subTest(expected):
                result = self.apply(collected, plan)
                self.assertFalse(result["ok"])
                self.assertIn(expected, result["error"])
        _git(self.repo, "branch", "feature/t/x")
        existing = self.apply(collected, {"branch": branch, "commits": [{"message": "m", "files": ["a.txt", "renamed.txt"]}]})
        self.assertIn("existe déjà", existing["error"])
        self.assertEqual(_git(self.repo, "rev-list", "--count", "HEAD"), "1")

    def test_refuses_when_changes_moved_since_collect(self):
        _write(self.repo, "a.txt", "a\nB\n")
        collected = self.collect()
        _write(self.repo, "a.txt", "a\nZ\n")
        result = self.apply(collected, {"branch": {"name": "fix/x", "create": True},
                                        "commits": [{"message": "m", "files": ["a.txt"]}]})
        self.assertIn("ont changé", result["error"])
        self.assertEqual(_git(self.repo, "branch", "--show-current"), "main")

    def test_failing_hook_restores_the_index(self):
        _git(self.repo, "switch", "-qc", "feature/t/hook")
        hook = self.repo / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\ngit diff --cached --name-only | grep -q b.txt && exit 1\nexit 0\n")
        hook.chmod(0o755)
        _write(self.repo, "a.txt", "a\nB\n")
        _write(self.repo, "b.txt", "b\n")
        _git(self.repo, "add", "-A")
        collected = self.collect()
        result = self.apply(collected, {"commits": [{"message": "fix: a", "files": ["a.txt"]},
                                                    {"message": "feat: b", "files": ["b.txt"]}]})
        self.assertFalse(result["ok"])
        self.assertEqual((result["failed_commit"], len(result["commits"])), (2, 1))
        self.assertEqual(_git(self.repo, "status", "--porcelain"), "A  b.txt")

    def test_dry_run_changes_nothing(self):
        _write(self.repo, "a.txt", "a\nB\n")
        collected = self.collect()
        result = self.apply(collected, {"branch": {"name": "fix/x", "create": True},
                                        "commits": [{"message": "fix: a", "files": ["a.txt"]}]}, "--dry-run")
        self.assertEqual((result["mode"], result["branch"]), ("dry-run", "fix/x"))
        self.assertEqual(_git(self.repo, "branch", "--show-current"), "main")
        self.assertEqual(_git(self.repo, "status", "--porcelain"), "M a.txt")


if __name__ == "__main__":
    unittest.main()
