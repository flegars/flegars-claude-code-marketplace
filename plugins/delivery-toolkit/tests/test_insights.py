import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_DIR / "scripts"))

from dtk.config import DEFAULTS, ConfigError, load_config  # noqa: E402
from dtk.insights import analyze, re_review  # noqa: E402

SETTINGS = {**DEFAULTS["insights"], "sensitive_paths": ["migrations/"], "re_review_threshold_lines": 5}
NO_PROTECTION = {"require_last_push_approval": False}
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t"}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, env=ENV, capture_output=True, text=True, check=True).stdout.strip()


def _write(repo: Path, path: str, content: str) -> None:
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text(content)


def _commit(repo: Path, message: str) -> str:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", message)
    return _git(repo, "rev-parse", "HEAD")


class ReReviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        _git(self.repo, "init", "-qb", "main")
        _write(self.repo, "src/a.php", "a\nb\nc\n")
        _write(self.repo, "src/other.php", "x\n")
        _commit(self.repo, "init")
        _git(self.repo, "switch", "-qc", "feat/x/y")
        _write(self.repo, "src/a.php", "a\nb modifié\nc\n")
        self.approved = _commit(self.repo, "feat: x")

    def tearDown(self):
        self.tmp.cleanup()

    def _assess(self, state="APPROVED", protection=NO_PROTECTION, commit=None):
        head = _git(self.repo, "rev-parse", "HEAD")
        base = _git(self.repo, "rev-parse", "main")
        reviews = [{"reviewer": "alice", "state": state, "commit": commit or self.approved, "submitted_at": "t"}]
        return re_review.assess(reviews, head, base, self.repo, SETTINGS, protection,
                                lambda sha: subprocess.run(["git", "cat-file", "-e", sha], cwd=self.repo).returncode == 0)

    def test_head_approved(self):
        self.assertEqual(self._assess()["level"], "non_necessaire")

    def test_rebase_only_is_not_a_change(self):
        _git(self.repo, "switch", "-q", "main")
        _write(self.repo, "src/other.php", "x\ny\n")
        _commit(self.repo, "chore: base bouge")
        _git(self.repo, "switch", "-q", "feat/x/y")
        _git(self.repo, "rebase", "-q", "main")
        verdict = self._assess()
        self.assertEqual(verdict["level"], "non_necessaire")
        self.assertEqual(verdict["per_reviewer"][0]["delta"], {})

    def test_tests_only_delta_is_optional(self):
        _write(self.repo, "tests/ATest.php", "assert\n")
        _commit(self.repo, "test: a")
        self.assertEqual(self._assess()["level"], "optionnelle")

    def test_sensitive_path_is_recommended(self):
        _write(self.repo, "migrations/Version1.php", "up\n")
        _commit(self.repo, "feat: migration")
        verdict = self._assess()
        self.assertEqual(verdict["level"], "recommandee")
        self.assertIn("migrations/Version1.php", " ".join(verdict["per_reviewer"][0]["reasons"]))

    def test_large_code_delta_is_recommended(self):
        _write(self.repo, "src/a.php", "a\nb modifié\nc\n" + "".join(f"l{i}\n" for i in range(10)))
        _commit(self.repo, "feat: plus")
        self.assertEqual(self._assess()["level"], "recommandee")

    def test_small_code_delta_is_optional(self):
        _write(self.repo, "src/a.php", "a\nb modifié deux fois\nc\n")
        _commit(self.repo, "fix: typo")
        self.assertEqual(self._assess()["level"], "optionnelle")

    def test_dismissed_approval_is_required(self):
        _write(self.repo, "tests/ATest.php", "assert\n")
        _commit(self.repo, "test: a")
        self.assertEqual(self._assess(state="DISMISSED")["level"], "requise")

    def test_last_push_approval_is_required(self):
        _write(self.repo, "tests/ATest.php", "assert\n")
        _commit(self.repo, "test: a")
        self.assertEqual(self._assess(protection={"require_last_push_approval": True})["level"], "requise")

    def test_changes_requested_then_pushed(self):
        _write(self.repo, "tests/ATest.php", "assert\n")
        _commit(self.repo, "test: a")
        verdict = self._assess(state="CHANGES_REQUESTED")
        self.assertEqual(verdict["level"], "recommandee")
        self.assertIn("redemander", verdict["per_reviewer"][0]["reasons"][0])

    def test_unknown_reviewed_commit(self):
        _write(self.repo, "src/a.php", "z\n")
        _commit(self.repo, "feat: z")
        self.assertEqual(self._assess(commit="0" * 40)["level"], "recommandee")

    def test_no_review_yet(self):
        verdict = re_review.assess([], "h", "b", self.repo, SETTINGS, NO_PROTECTION, lambda sha: True)
        self.assertEqual(verdict["level"], "premiere_review")


class AnalyzeTest(unittest.TestCase):
    def test_latest_reviews_keeps_approval_over_later_comment(self):
        reviews = [
            {"user": {"login": "alice"}, "state": "APPROVED", "commit_id": "c1", "submitted_at": "2026-01-01T00:00:00Z"},
            {"user": {"login": "alice"}, "state": "COMMENTED", "commit_id": "c2", "submitted_at": "2026-01-02T00:00:00Z"},
            {"user": {"login": "bob"}, "state": "PENDING", "commit_id": "c2", "submitted_at": None},
        ]
        self.assertEqual(analyze.latest_reviews(reviews),
                         [{"reviewer": "alice", "state": "APPROVED", "commit": "c1", "submitted_at": "2026-01-01T00:00:00Z"}])

    def test_checks_buckets_and_missing_required(self):
        rollup = [
            {"__typename": "CheckRun", "name": "phpunit", "status": "COMPLETED", "conclusion": "SUCCESS"},
            {"__typename": "CheckRun", "name": "phpstan", "status": "COMPLETED", "conclusion": "FAILURE"},
            {"__typename": "CheckRun", "name": "e2e", "status": "IN_PROGRESS", "conclusion": ""},
            {"__typename": "StatusContext", "context": "ci/legacy", "state": "PENDING"},
        ]
        result = analyze.checks(rollup, ["phpunit", "deploy-preview"])
        self.assertEqual(result["success"], ["phpunit"])
        self.assertEqual(result["failure"], ["phpstan"])
        self.assertEqual(result["pending"], ["e2e", "ci/legacy"])
        self.assertEqual(result["missing_required"], ["deploy-preview"])

    def test_conventions(self):
        pr = {"title": "feat(api): ajoute X", "headRefName": "feature/florian/ajout-x",
              "commits": [{"oid": "a" * 40, "messageHeadline": "feat(api): x"},
                          {"oid": "b" * 40, "messageHeadline": "wip"},
                          {"oid": "c" * 40, "messageHeadline": "Merge branch 'main' into feature/florian/ajout-x"}]}
        result = analyze.conventions(pr, DEFAULTS["insights"]["branch_pattern"])
        self.assertTrue(result["branch"]["follows_convention"])
        self.assertTrue(result["title"]["scope"])
        self.assertEqual(result["non_conventional_commits"], ["b" * 12])
        self.assertFalse(analyze.conventions({**pr, "headRefName": "ma-branche"}, DEFAULTS["insights"]["branch_pattern"])
                         ["branch"]["follows_convention"])

    def test_protection_merges_classic_and_rulesets(self):
        classic = {"required_pull_request_reviews": {"dismiss_stale_reviews": False, "required_approving_review_count": 1},
                   "required_status_checks": {"contexts": ["phpunit"]}}
        rules = [{"type": "pull_request", "parameters": {"dismiss_stale_reviews_on_push": True,
                                                         "require_last_push_approval": False,
                                                         "required_approving_review_count": 2}},
                 {"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "phpstan"}]}}]
        summary = analyze.protection_summary(classic, rules)
        self.assertTrue(summary["dismiss_stale_reviews"])
        self.assertEqual(summary["required_approvals"], 2)
        self.assertEqual(summary["required_checks"], ["phpstan", "phpunit"])
        self.assertFalse(analyze.protection_summary(None, None)["readable"])

    def test_identity_ages(self):
        pr = {"number": 1, "title": "t", "url": "u", "state": "OPEN", "baseRefName": "main", "headRefName": "h",
              "createdAt": "2026-11-01T00:00:00Z", "updatedAt": "2026-11-30T00:00:00Z"}
        result = analyze.identity(pr, now=datetime(2026, 12, 4, tzinfo=timezone.utc))
        self.assertEqual((result["age_days"], result["idle_days"]), (33, 4))


class ConfigTest(unittest.TestCase):
    def _load(self, payload):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".claude").mkdir()
            (Path(tmp) / ".claude" / "delivery-toolkit.json").write_text(json.dumps(payload))
            return load_config(Path(tmp))

    def test_defaults_are_merged_per_section(self):
        config = self._load({"review": {"max_inline_comments": 5}, "insights": {"sensitive_paths": ["migrations/"]}})
        self.assertEqual(config["review"], {"regression_window_days": 14, "max_inline_comments": 5,
                                            "reviewers": ["security", "tests", "spec", "history", "migration"],
                                            "specialist_min_lines": 50,
                                            "migration": {"database": None, "large_tables": []}})
        self.assertEqual(config["insights"]["re_review_threshold_lines"], 30)
        self.assertEqual(DEFAULTS["review"]["max_inline_comments"], 15)

    def test_migration_section_is_merged_with_defaults(self):
        config = self._load({"review": {"migration": {"database": "mysql 8.0"}}})
        self.assertEqual(config["review"]["migration"], {"database": "mysql 8.0", "large_tables": []})
        config = self._load({"review": {"migration": {"large_tables": ["audit_log",
                                                                        {"table": "operation", "rows": "40M"}]}}})
        self.assertEqual(config["review"]["migration"]["large_tables"][1], {"table": "operation", "rows": "40M"})
        self.assertEqual(DEFAULTS["review"]["migration"], {"database": None, "large_tables": []})
        self.assertEqual(self._load({"review": {"reviewers": ["migration"]}})["review"]["reviewers"], ["migration"])

    def test_commit_section(self):
        config = self._load({"commit": {"long_lived_branches": ["trunk"]}})
        self.assertEqual(config["commit"], {"split_threshold_lines": 200, "split_threshold_files": 10,
                                            "long_lived_branches": ["trunk"]})

    def test_v2_flat_keys_are_rejected(self):
        with self.assertRaisesRegex(ConfigError, "max_inline_comments"):
            self._load({"max_inline_comments": 5})

    def test_invalid_values(self):
        for payload in ({"review": {"regression_window_days": -1}},
                        {"review": {"reviewers": ["core"]}},
                        {"review": {"specialist_min_lines": -5}},
                        {"review": {"migration": []}},
                        {"review": {"migration": {"engine": "x"}}},
                        {"review": {"migration": {"database": 8}}},
                        {"review": {"migration": {"large_tables": "audit_log"}}},
                        {"review": {"migration": {"large_tables": [""]}}},
                        {"review": {"migration": {"large_tables": [{"rows": "1M"}]}}},
                        {"review": {"migration": {"large_tables": [{"table": "t", "size": 1}]}}},
                        {"review": {"migration": {"large_tables": [{"table": "t", "rows": 40}]}}},
                        {"insights": {"branch_pattern": "("}},
                        {"deploy": {"environments": [{"github_environment": "prod"}]}},
                        {"deploy": {"environments": [{"name": "prod", "url": "x"}]}},
                        {"deploy": {"sentry": {"org": "o"}}},
                        {"commit": {"split_threshold_lines": "200"}},
                        {"commit": {"long_lived_branches": "main"}}):
            with self.assertRaises(ConfigError, msg=payload):
                self._load(payload)


if __name__ == "__main__":
    unittest.main()
