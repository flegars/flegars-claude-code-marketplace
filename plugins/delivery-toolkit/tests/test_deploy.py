import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_DIR / "scripts"))

from dtk.deploy import status  # noqa: E402

# Historique linéaire c1 → c2 → c3 → c4 : un commit est « contenu » dans tous ceux qui le suivent.
ORDER = ["c1", "c2", "c3", "c4"]


def is_ancestor(ancestor: str, descendant: str) -> bool | None:
    if descendant not in ORDER:
        return None
    return ORDER.index(ancestor) <= ORDER.index(descendant)


def deployment(id_: int, sha: str, state: str, created_at: str = "t") -> dict:
    return {"id": id_, "sha": sha, "ref": "main", "state": state, "created_at": created_at,
            "log_url": f"https://github.com/o/r/actions/runs/{id_}/job/9", "environment_url": None}


class FromDeploymentsTest(unittest.TestCase):
    def test_deployed_reports_first_deployment_containing_target(self):
        deployments = [deployment(3, "c4", "success", "t3"), deployment(2, "c3", "inactive", "t2"),
                       deployment(1, "c1", "inactive", "t1")]
        result = status.from_deployments("c2", deployments, is_ancestor)
        self.assertEqual(result["status"], "deploye")
        self.assertEqual(result["deployed_at"], "t2")
        self.assertEqual(result["deployed_by"]["sha"], "c3")

    def test_not_yet(self):
        result = status.from_deployments("c3", [deployment(1, "c2", "success")], is_ancestor)
        self.assertEqual(result["status"], "pas_encore")

    def test_in_progress_and_failed(self):
        running = [deployment(2, "c4", "in_progress"), deployment(1, "c2", "success")]
        self.assertEqual(status.from_deployments("c3", running, is_ancestor)["status"], "en_cours")
        failed = [deployment(2, "c4", "failure"), deployment(1, "c2", "success")]
        result = status.from_deployments("c3", failed, is_ancestor)
        self.assertEqual(result["status"], "en_echec")
        self.assertEqual(result["attempt"]["id"], 2)

    def test_rolled_back(self):
        deployments = [deployment(2, "c1", "success"), deployment(1, "c3", "inactive")]
        self.assertEqual(status.from_deployments("c2", deployments, is_ancestor)["status"], "retire")

    def test_unknown_when_deployed_commit_is_missing(self):
        result = status.from_deployments("c2", [deployment(1, "zz", "success")], is_ancestor)
        self.assertEqual(result["status"], "inconnu")

    def test_no_deployment(self):
        self.assertEqual(status.from_deployments("c2", [], is_ancestor)["status"], "aucun_deploiement")


class FromTagsTest(unittest.TestCase):
    TAGS = [{"name": "v1.2.0", "sha": "c4", "date": "d4"}, {"name": "v1.1.0", "sha": "c3", "date": "d3"},
            {"name": "v1.0.0", "sha": "c1", "date": "d1"}]

    def test_first_tag_containing_target(self):
        result = status.from_tags("c2", self.TAGS, is_ancestor, lambda tag: {"isDraft": False, "publishedAt": "p3"})
        self.assertEqual((result["status"], result["tag"], result["deployed_at"]), ("deploye", "v1.1.0", "p3"))

    def test_draft_release_is_not_deployed(self):
        result = status.from_tags("c2", self.TAGS, is_ancestor, lambda tag: {"isDraft": True})
        self.assertEqual(result["status"], "pas_encore")

    def test_after_latest_tag(self):
        tags = self.TAGS[1:]
        self.assertEqual(status.from_tags("c4", tags, is_ancestor, lambda tag: None)["status"], "pas_encore")

    def test_without_release_uses_tag_date(self):
        result = status.from_tags("c1", self.TAGS, is_ancestor, lambda tag: None)
        self.assertEqual((result["tag"], result["deployed_at"]), ("v1.0.0", "d1"))


class RunIdTest(unittest.TestCase):
    def test_extracts_run_from_log_url(self):
        self.assertEqual(status.run_id(None, "https://github.com/o/r/actions/runs/4723/job/1447"), 4723)
        self.assertIsNone(status.run_id("https://example.com/deploy/12"))


if __name__ == "__main__":
    unittest.main()
