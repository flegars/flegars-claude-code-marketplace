import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN_DIR = Path(__file__).resolve().parents[1]
SCRIPTS = PLUGIN_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS))

from dtk.platforms.ado import AzureDevOpsAdapter  # noqa: E402
from dtk.platforms.base import AdapterError  # noqa: E402
from dtk.platforms.github import GitHubAdapter  # noqa: E402
from dtk.platforms.gitlab import GitLabAdapter  # noqa: E402
from dtk.pull_request import branch as branchcore  # noqa: E402
from dtk.pull_request import conventions, mentions  # noqa: E402

ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t"}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, env=ENV, capture_output=True, text=True, check=True).stdout.strip()


def _commit(repo: Path, path: str, content: str, message: str) -> str:
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text(content)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", message)
    return _git(repo, "rev-parse", "HEAD")


def commit(subject: str, body: str = "", sha: str = "abcdef1234") -> dict:
    return {"sha": sha, "subject": subject, "body": body}


class MentionsTest(unittest.TestCase):
    def refs(self, branch="feature/x", commits=(), platform="github"):
        return {m["ref"]: m for m in mentions.extract(branch, list(commits), platform)}

    def test_github_references_and_closing_intent(self):
        found = self.refs(commits=[commit("fix(api): corrige le calcul (closes #12)",
                                          "Voir aussi o/r#7, GH-9 et https://github.com/o/r/issues/3")])
        self.assertEqual(sorted(found), ["#12", "#9", "o/r#3", "o/r#7"])
        self.assertTrue(found["#12"]["closing"])
        self.assertFalse(found["o/r#7"]["closing"])

    def test_work_items_and_tracker_keys(self):
        found = self.refs(commits=[commit("feat: x", "US5525, AB#42, FS-4567, US-12 ; encodage UTF-8, SHA-256, RFC-7231")])
        self.assertEqual(sorted(found), ["AB#12", "AB#42", "AB#5525", "FS-4567"])
        self.assertEqual(found["FS-4567"]["kind"], "tracker")

    def test_hash_is_a_work_item_on_azure_devops(self):
        found = self.refs(commits=[commit("fix: x #77")], platform="ado")
        self.assertEqual(list(found), ["AB#77"])

    def test_branch_mentions(self):
        found = self.refs(branch="fix/florian/fs-4567-doublon")
        self.assertEqual(found["FS-4567"]["sources"], ["branche"])
        found = self.refs(branch="feature/123-export")
        self.assertTrue(found["#123"]["inferred"])
        self.assertIn("AB#5525", self.refs(branch="feature/florian/us5525-export"))

    def test_inferred_flag_drops_when_confirmed_by_a_commit(self):
        found = self.refs(branch="feature/123-export", commits=[commit("feat: export (#123)", sha="1234567aaa")])
        self.assertFalse(found["#123"]["inferred"])
        self.assertEqual(found["#123"]["sources"], ["branche", "commit 1234567"])

    def test_merge_commits_and_anchors_are_ignored(self):
        found = self.refs(commits=[commit("Merge pull request #15 from o/feature"),
                                   commit("docs: lien vers la section README.md#install et &#39;")])
        self.assertEqual(found, {})


class ConventionsTest(unittest.TestCase):
    FILES = [".github/PULL_REQUEST_TEMPLATE.md", ".github/pull_request_template/bugfix.md", "docs/x.md",
             ".azuredevops/pull_request_template.md", ".azuredevops/pull_request_template/branches/develop.md",
             ".gitlab/merge_request_templates/Default.md", "CLAUDE.md", "src/CLAUDE.md", "a/b/CLAUDE.md",
             ".github/CONTRIBUTING.md", "commitlint.config.js", "src/commitlint.config.js"]

    def paths(self, platform, target="main"):
        return [t["path"] for t in conventions.templates(self.FILES, platform, target, lambda path: "contenu")]

    def test_templates_per_platform(self):
        self.assertEqual(self.paths("github"), [".github/PULL_REQUEST_TEMPLATE.md", ".github/pull_request_template/bugfix.md"])
        self.assertEqual(self.paths("ado", "develop"), [".azuredevops/pull_request_template.md",
                                                       ".azuredevops/pull_request_template/branches/develop.md"])
        self.assertEqual(self.paths("gitlab"), [".gitlab/merge_request_templates/Default.md"])
        self.assertEqual(len(self.paths("local", "develop")), 5)

    def test_guides_and_commitlint(self):
        self.assertEqual(conventions.guides(self.FILES), [".github/CONTRIBUTING.md", "CLAUDE.md", "src/CLAUDE.md"])
        self.assertEqual(conventions.commitlint(self.FILES), ["commitlint.config.js"])

    def test_commit_style(self):
        style = conventions.commit_style(["feat(api): a", "fix: b", "Merge branch 'main'", "wip"])
        self.assertEqual((style["sampled"], style["conventional_ratio"], style["scoped_ratio"]), (3, 0.67, 0.5))


class PushStateTest(unittest.TestCase):
    def test_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            remote, repo = Path(tmp) / "remote.git", Path(tmp) / "repo"
            _git(Path(tmp), "init", "-q", "--bare", str(remote))
            _git(Path(tmp), "init", "-qb", "main", str(repo))
            _git(repo, "remote", "add", "origin", str(remote))
            _commit(repo, "a.txt", "a\n", "init")
            _git(repo, "switch", "-qc", "feat/x")
            head = _commit(repo, "a.txt", "b\n", "feat: b")
            self.assertEqual(branchcore.push_state("feat/x", head, repo)["state"], "absente")
            _git(repo, "push", "-q", "origin", "feat/x")
            self.assertEqual(branchcore.push_state("feat/x", head, repo)["state"], "a_jour")
            ahead = _commit(repo, "a.txt", "c\n", "feat: c")
            self.assertEqual(branchcore.push_state("feat/x", ahead, repo)["state"], "en_avance")
            _git(repo, "reset", "-q", "--hard", "HEAD~2")
            diverged = _commit(repo, "a.txt", "d\n", "feat: d")
            self.assertEqual(branchcore.push_state("feat/x", diverged, repo)["state"], "divergente")
            self.assertEqual([c["subject"] for c in branchcore.commits(_git(repo, "rev-parse", "main"), ahead, repo)],
                             ["feat: b", "feat: c"])


class CreateRequestTest(unittest.TestCase):
    REQUEST = {"source": "feat/x", "target": "main", "title": "feat(api): x", "body": "## Résumé\n",
               "body_file": "/tmp/body.md", "draft": True, "work_items": [42]}

    def adapter(self, cls, remote):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = Path(tmp.name)
        _git(repo, "init", "-q")
        _git(repo, "remote", "add", "origin", remote)
        return cls(repo)

    def test_github(self):
        command = self.adapter(GitHubAdapter, "git@github.com:o/r.git").create_request(self.REQUEST)["cli"]
        self.assertEqual(command[:5], ["gh", "pr", "create", "-R", "github.com/o/r"])
        self.assertIn("--draft", command)
        ready = self.adapter(GitHubAdapter, "git@github.com:o/r.git").create_request({**self.REQUEST, "draft": False})
        self.assertNotIn("--draft", ready["cli"])

    def test_azure_devops(self):
        command = self.adapter(AzureDevOpsAdapter, "https://org@dev.azure.com/org/Projet/_git/repo").create_request(
            self.REQUEST)["cli"]
        self.assertEqual(command[command.index("--draft") + 1], "true")
        self.assertEqual(command[command.index("--work-items") + 1:], ["42"])
        with self.assertRaises(AdapterError):
            self.adapter(AzureDevOpsAdapter, "https://dev.azure.com/org/Projet/_git/repo").create_request(
                {**self.REQUEST, "body": "x" * 4001})

    def test_gitlab(self):
        native = self.adapter(GitLabAdapter, "git@gitlab.com:groupe/sous/r.git").create_request(self.REQUEST)
        self.assertEqual(native["endpoint"], "projects/groupe%2Fsous%2Fr/merge_requests")
        self.assertEqual(native["body"]["title"], "Draft: feat(api): x")


class LocalFlowTest(unittest.TestCase):
    def test_collect_then_create_in_local_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _git(repo, "init", "-qb", "main")
            _commit(repo, ".github/pull_request_template.md", "## Contexte\n## Tests\n", "chore: template")
            _git(repo, "switch", "-qc", "feature/florian/us5525-export")
            _commit(repo, "src/a.php", "a\n", "feat(export): ajoute l'export (refs FS-12)")
            script = [sys.executable, str(SCRIPTS / "pull_request.py")]
            collected = json.loads(subprocess.run([*script, "collect", "--base", "main"], cwd=repo, env=ENV,
                                                  capture_output=True, text=True, check=True).stdout)
            self.assertEqual(collected["platform"], "local")
            self.assertEqual([t["path"] for t in collected["conventions"]["templates"]], [".github/pull_request_template.md"])
            self.assertEqual(sorted(m["ref"] for m in collected["mentions"]), ["AB#5525", "FS-12"])
            self.assertEqual(collected["diff_stat"]["additions"], 1)

            failed = subprocess.run([*script, "create", "--work-dir", collected["work_dir"]], cwd=repo, env=ENV,
                                    capture_output=True, text=True)
            self.assertEqual(json.loads(failed.stdout)["ok"], False)
            Path(collected["title_file"]).write_text("feat(export): ajouter l'export\n")
            Path(collected["body_file"]).write_text("## Contexte\nExport.\n")
            created = json.loads(subprocess.run([*script, "create", "--work-dir", collected["work_dir"]], cwd=repo,
                                                env=ENV, capture_output=True, text=True, check=True).stdout)
            self.assertEqual(created["mode"], "local")

    def test_refuses_target_branch(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _git(repo, "init", "-qb", "main")
            _commit(repo, "a.txt", "a\n", "init")
            result = subprocess.run([sys.executable, str(SCRIPTS / "pull_request.py"), "collect", "--base", "main"],
                                    cwd=repo, env=ENV, capture_output=True, text=True)
            self.assertIn("branche cible", json.loads(result.stdout)["error"])


if __name__ == "__main__":
    unittest.main()
