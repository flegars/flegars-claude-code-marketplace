import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN_DIR = Path(__file__).resolve().parents[1]
SKILL_DIR = PLUGIN_DIR / "skills" / "review-pull-request"
SCRIPTS = PLUGIN_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS))

from dtk.platforms.ado import AzureDevOpsAdapter, parse_remote as ado_remote  # noqa: E402
from dtk.platforms.detect import detect  # noqa: E402
from dtk.platforms.github import GitHubAdapter  # noqa: E402
from dtk.platforms.gitlab import GitLabAdapter  # noqa: E402
from dtk.config import DEFAULTS  # noqa: E402
from dtk.review import regression, routing  # noqa: E402
from dtk.review.merge import apply_verdicts, merge, to_verify  # noqa: E402
from dtk.review.diff import locate, parse_unified_diff  # noqa: E402
from dtk.review.review import ReviewError, build_review, marker, parse_marker  # noqa: E402

DIFF = """diff --git a/src/a.php b/src/a.php
index 111..222 100644
--- a/src/a.php
+++ b/src/a.php
@@ -1,5 +1,6 @@
 line1
-line2
+line2 bis
+line2 ter
 line3
 line4
 line5
@@ -20,3 +21,3 @@ function foo()
 line20
-line21
+line21 bis
 line22
diff --git a/old.txt b/new.txt
similarity index 90%
rename from old.txt
rename to new.txt
--- a/old.txt
+++ b/new.txt
@@ -1,2 +1,2 @@
-x
+y
 z
diff --git a/gone.php b/gone.php
deleted file mode 100644
--- a/gone.php
+++ /dev/null
@@ -1,2 +0,0 @@
-a
-b
"""

FILES = parse_unified_diff(DIFF)


def comment(path="src/a.php", start=2, end=None, side="RIGHT", severity="important", category="generic", rule=None):
    return {"path": path, "line_start": start, "line_end": end or start, "side": side, "severity": severity,
            "category": category, "body": {"problem": "p", "justification": "j", "proposal": "x"}, "rule_ref": rule}


def review_of(comments, existing=(), max_inline=15):
    raw = {"comments": comments, "summary": {"us": {"found": False}, "claude_md_loaded": [], "notes": []}}
    return build_review(raw, FILES, [], [], set(existing), max_inline)


GITHUB_CONTEXT = {"platform": "github", "number": 7, "head_sha": "h" * 40, "diff": DIFF,
                  "native": {"owner": "o", "repo": "r"}}
ADO_CONTEXT = {"platform": "ado", "number": 7, "head_sha": "h" * 40, "diff": DIFF,
               "native": {"org_url": "https://dev.azure.com/org",
                          "route": {"project": "P", "repositoryId": "rid", "pullRequestId": 7},
                          "iteration": 3, "change_tracking": {"src/a.php": 11}}}
GITLAB_CONTEXT = {"platform": "gitlab", "number": 7, "head_sha": "h" * 40, "diff": DIFF,
                  "native": {"project": "g%2Fr", "project_path": "g/r",
                             "diff_refs": {"base_sha": "b", "start_sha": "s", "head_sha": "h"}}}
NO_EXISTING = {"summary": None, "comments": []}


class DiffTest(unittest.TestCase):
    def test_right_side_lines(self):
        right = FILES["src/a.php"].right
        self.assertEqual(right[2].kind, "added")
        self.assertEqual(right[4].kind, "context")
        self.assertEqual((right[4].old_line, right[4].new_line), (3, 4))
        self.assertEqual(right[22].kind, "added")
        self.assertNotIn(10, right)

    def test_rename_and_delete(self):
        self.assertEqual(FILES["new.txt"].old_path, "old.txt")
        self.assertIsNone(FILES["gone.php"].new_path)
        self.assertEqual(FILES["gone.php"].left[2].kind, "deleted")

    def test_range_must_stay_in_one_hunk(self):
        self.assertIsNotNone(locate(FILES, "src/a.php", 1, 6, "RIGHT"))
        self.assertIsNone(locate(FILES, "src/a.php", 5, 22, "RIGHT"))
        self.assertIsNone(locate(FILES, "src/a.php", 10, 10, "RIGHT"))


class ReviewTest(unittest.TestCase):
    def test_out_of_diff_goes_to_summary(self):
        review = review_of([comment(start=10)])
        self.assertEqual(review["comments"], [])
        self.assertEqual(review["summary"]["not_postable_inline"][0]["reason"], "out_of_diff")

    def test_cap_keeps_most_severe(self):
        review = review_of([comment(start=1, severity="suggestion"), comment(start=2, severity="bloquant"),
                            comment(start=3, severity="question")], max_inline=1)
        self.assertEqual([c["severity"] for c in review["comments"]], ["bloquant"])
        self.assertEqual({i["reason"] for i in review["summary"]["not_postable_inline"]}, {"over_cap"})
        self.assertEqual(review["verdict"], "blocking")

    def test_existing_fingerprint_is_not_reposted(self):
        first = review_of([comment(start=2)])
        fp = first["comments"][0]["fingerprint"]
        second = review_of([comment(start=2)], existing={fp})
        self.assertEqual(second["comments"], [])
        self.assertEqual(second["summary"]["already_posted"], 1)

    def test_rule_category_requires_rule_ref(self):
        with self.assertRaises(ReviewError):
            review_of([comment(category="rule")])

    def test_history_category_requires_a_commit(self):
        with self.assertRaises(ReviewError):
            review_of([comment(category="history")])
        self.assertEqual(len(review_of([{**comment(category="history"), "evidence": ["commit abc1234"]}])["comments"]), 1)

    def test_migration_category_is_valid(self):
        self.assertEqual(review_of([comment(category="migration")])["comments"][0]["category"], "migration")

    def test_history_comment_replaces_the_automatic_regression_question(self):
        raw = {"comments": [{**comment(start=2, end=3, category="history", severity="important"),
                             "evidence": ["abc1234"]}], "summary": {}}
        question = {**comment(start=3, severity="question", category="regression")}
        elsewhere = {**comment(start=22, severity="question", category="regression")}
        review = build_review(raw, FILES, [question, elsewhere], [], set(), 15)
        self.assertEqual([(c["category"], c["line_start"]) for c in review["comments"]],
                         [("history", 2), ("regression", 22)])

    def test_marker_roundtrip(self):
        self.assertEqual(parse_marker("x\n" + marker("comment", "abc")), {"kind": "comment", "fp": "abc"})
        self.assertIsNone(parse_marker("<!-- autre -->"))


class GitHubPayloadTest(unittest.TestCase):
    adapter = GitHubAdapter(Path("."))

    def test_single_review_with_range(self):
        review = review_of([comment(start=1, end=3)])
        payloads = self.adapter.build_payloads(review, GITHUB_CONTEXT, NO_EXISTING, request_changes=False)
        self.assertEqual([p["step"] for p in payloads], ["create_review", "create_summary"])
        body = payloads[0]["body"]
        self.assertEqual(body["event"], "COMMENT")
        self.assertEqual(body["commit_id"], "h" * 40)
        self.assertEqual({k: body["comments"][0][k] for k in ("path", "line", "start_line", "side")},
                         {"path": "src/a.php", "line": 3, "start_line": 1, "side": "RIGHT"})
        self.assertIn("delivery-toolkit:review-v3 kind=comment", body["comments"][0]["body"])

    def test_summary_is_updated_not_duplicated(self):
        existing = {"summary": {"native_id": 99, "body": ""}, "comments": []}
        payloads = self.adapter.build_payloads(review_of([]), GITHUB_CONTEXT, existing, request_changes=False)
        self.assertEqual([(p["step"], p["method"]) for p in payloads], [("update_summary", "PATCH")])
        self.assertTrue(payloads[0]["endpoint"].endswith("issues/comments/99"))

    def test_request_changes_only_with_flag_and_blocking(self):
        blocking = review_of([comment(severity="bloquant")])
        self.assertEqual(self.adapter.build_payloads(blocking, GITHUB_CONTEXT, NO_EXISTING, False)[0]["body"]["event"],
                         "COMMENT")
        self.assertEqual(self.adapter.build_payloads(blocking, GITHUB_CONTEXT, NO_EXISTING, True)[0]["body"]["event"],
                         "REQUEST_CHANGES")
        minor = review_of([comment(severity="suggestion")])
        self.assertEqual(self.adapter.build_payloads(minor, GITHUB_CONTEXT, NO_EXISTING, True)[0]["body"]["event"],
                         "COMMENT")


class AdoPayloadTest(unittest.TestCase):
    adapter = AzureDevOpsAdapter(Path("."))

    def test_thread_context(self):
        review = review_of([comment(start=1, end=3), comment(path="gone.php", start=2, side="LEFT")])
        payloads = self.adapter.build_payloads(review, ADO_CONTEXT, NO_EXISTING, request_changes=False)
        threads = [p["body"] for p in payloads if p["step"] == "create_thread"]
        right = next(t for t in threads if t["threadContext"]["filePath"] == "/src/a.php")
        self.assertEqual(right["threadContext"]["rightFileStart"], {"line": 1, "offset": 1})
        self.assertEqual(right["threadContext"]["rightFileEnd"], {"line": 3, "offset": 1})
        self.assertEqual(right["pullRequestThreadContext"]["changeTrackingId"], 11)
        left = next(t for t in threads if t["threadContext"]["filePath"] == "/gone.php")
        self.assertIn("leftFileStart", left["threadContext"])
        fingerprints = {c["path"]: c["fingerprint"] for c in review["comments"]}
        self.assertEqual(right["properties"]["delivery-toolkit.fp"]["$value"], fingerprints["src/a.php"])

    def test_non_blocking_by_default(self):
        review = review_of([comment(severity="bloquant")])
        payloads = self.adapter.build_payloads(review, ADO_CONTEXT, NO_EXISTING, request_changes=False)
        self.assertTrue(all(p["body"]["status"] == "closed" for p in payloads if "body" in p and "status" in p["body"]))
        self.assertFalse(any("cli" in p for p in payloads))
        with_flag = self.adapter.build_payloads(review, ADO_CONTEXT, NO_EXISTING, request_changes=True)
        cli = with_flag[-1]["cli"]
        self.assertEqual(cli[cli.index("--vote") + 1], "wait-for-author")


class GitLabPayloadTest(unittest.TestCase):
    adapter = GitLabAdapter(Path("."))

    def test_positions(self):
        review = review_of([comment(start=2), comment(start=4), comment(path="gone.php", start=1, side="LEFT")])
        payloads = self.adapter.build_payloads(review, GITLAB_CONTEXT, NO_EXISTING, request_changes=False)
        positions = {(p["body"]["position"].get("new_line"), p["body"]["position"].get("old_line"))
                     for p in payloads if p["step"] == "create_discussion"}
        self.assertEqual(positions, {(2, None), (4, 3), (None, 1)})
        first = next(p for p in payloads if p["step"] == "create_discussion")["body"]["position"]
        self.assertEqual((first["base_sha"], first["start_sha"], first["head_sha"], first["position_type"]),
                         ("b", "s", "h", "text"))

    def test_request_changes_only_with_flag(self):
        review = review_of([comment(severity="bloquant")])
        steps = [p["step"] for p in self.adapter.build_payloads(review, GITLAB_CONTEXT, NO_EXISTING, False)]
        self.assertNotIn("request_changes", steps)
        steps = [p["step"] for p in self.adapter.build_payloads(review, GITLAB_CONTEXT, NO_EXISTING, True)]
        self.assertIn("request_changes", steps)


class NeverApproveTest(unittest.TestCase):
    def test_no_adapter_can_approve(self):
        review = review_of([comment(severity="bloquant")])
        for adapter, context in ((GitHubAdapter(Path(".")), GITHUB_CONTEXT), (AzureDevOpsAdapter(Path(".")), ADO_CONTEXT),
                                 (GitLabAdapter(Path(".")), GITLAB_CONTEXT)):
            for flag in (False, True):
                dumped = json.dumps(adapter.build_payloads(review, context, NO_EXISTING, flag))
                self.assertNotIn("APPROVE", dumped)
                self.assertNotRegex(dumped, r'"approve|"vote": (10|5)|/approve')
        sources = " ".join(p.read_text() for p in (SCRIPTS / "dtk" / "platforms").glob("*.py"))
        self.assertNotIn('"APPROVE"', sources)
        self.assertNotRegex(sources, r'"approve"|"approve-with-suggestions"|merge_requests/[^"]*/approve')


class CoreIsPlatformAgnosticTest(unittest.TestCase):
    FORBIDDEN = re.compile(r"\b(gh|az|glab)\b|api\.github|github\.com|dev\.azure|visualstudio\.com|gitlab\.com"
                           r"|/_apis/|/api/v4", re.IGNORECASE)

    def test_core_has_no_platform_reference(self):
        targets = [*(SCRIPTS / "dtk" / "review").glob("*.py"), *(PLUGIN_DIR / "agents").glob("pr-*.md"),
                   *(SKILL_DIR / "references").rglob("*.md")]
        targets.remove(SKILL_DIR / "references" / "platforms.md")
        for path in targets:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                self.assertIsNone(self.FORBIDDEN.search(line), f"{path.name}:{number} : {line.strip()}")


def file_diff(path, added, deleted=()):
    lines = [f"diff --git a/{path} b/{path}", f"--- a/{path}", f"+++ b/{path}",
             f"@@ -1,{len(deleted)} +1,{len(added)} @@", *(f"-{d}" for d in deleted), *(f"+{a}" for a in added)]
    return "\n".join(lines) + "\n"


def routed(diff, linked=(), review=None, sensitive=(), forced=None):
    config = {"review": {**DEFAULTS["review"], **(review or {})},
              "insights": {**DEFAULTS["insights"], "sensitive_paths": list(sensitive)}}
    context = {"diff": diff, "linked_items": list(linked)}
    return {r["name"]: r for r in routing.select(parse_unified_diff(diff), context, config, forced)}


class RoutingTest(unittest.TestCase):
    def test_small_plain_diff_runs_core_only(self):
        self.assertEqual(list(routed(file_diff("src/Money.php", ["return $a + $b;"]))), ["core"])

    def test_spec_runs_when_items_are_linked(self):
        selected = routed(file_diff("src/Money.php", ["x"]), linked=[{"id": "#3"}])
        self.assertEqual(list(selected), ["core", "spec"])
        self.assertEqual(selected["spec"]["agent"], "pr-spec-reviewer")

    def test_security_on_path_code_or_configured_path(self):
        self.assertIn("security", routed(file_diff("src/Controller/InvoiceController.php", ["x"])))
        self.assertIn("security", routed(file_diff("src/Repo.php", ['$conn->executeQuery("SELECT 1 FROM t WHERE id=" . $id);'])))
        self.assertIn("security", routed(file_diff("migrations/V1.php", ["x"]), sensitive=["migrations/"]))
        self.assertNotIn("security", routed(file_diff("src/Repo.php", ["x"], deleted=["shell_exec($cmd);"])))
        self.assertIn("security", routed(file_diff("config/packages/security.yaml", ["x"])))
        self.assertIn("security", routed(file_diff(".env.local", ["x"])))
        self.assertNotIn("security", routed(file_diff("docs/security.md", ["$_GET['id']"])))

    def test_tests_on_size_or_weakened_test(self):
        big = file_diff("src/Billing.php", [f"line {i}" for i in range(50)])
        self.assertIn("tests", routed(big))
        self.assertNotIn("tests", routed(big, review={"specialist_min_lines": 51}))
        self.assertIn("tests", routed(file_diff("tests/BillingTest.php", ["x"], deleted=["$this->assertTrue($ok);"])))
        self.assertNotIn("tests", routed(file_diff("docs/guide.md", [f"l{i}" for i in range(80)])))

    def test_disabled_in_config_and_forced(self):
        self.assertEqual(list(routed(file_diff("src/AuthController.php", ["x"]), review={"reviewers": []})), ["core"])
        self.assertEqual(list(routed(file_diff("a.md", ["x"]), forced=["security"])), ["core", "security"])

    def test_history_runs_on_recent_changes(self):
        recent = [{"zones": [{"overlap": "nearby"}, {"overlap": "same_file"}]}]
        config = {"review": dict(DEFAULTS["review"]), "insights": dict(DEFAULTS["insights"])}
        diff = file_diff("src/Money.php", ["x"])
        selected = routing.select(parse_unified_diff(diff), {"diff": diff, "linked_items": [], "recent_changes": recent},
                                  config)
        self.assertEqual([(r["name"], r["reason"]) for r in selected],
                         [("core", "toujours lancé"), ("history", "1 commit(s) récent(s) sur les zones voisines")])
        self.assertEqual(list(routed(diff, forced=["history"])), ["core"])

    def test_migration_on_path_or_schema_code(self):
        for path in ("migrations/Version20261221.php", "database/migrations/2026_12_21_create_x.php",
                     "db/migrate/20261221_add.rb", "src/Migrations/Version1.php", "db/V3__add_index.sql",
                     "resources/db/changelog-master.xml", "sql/schema.sql"):
            self.assertEqual(routed(file_diff(path, ["x"]))["migration"]["reason"], f"migration modifiée : {path}")
        selected = routed(file_diff("src/Repo/Setup.php", ["$this->addSql('ALTER TABLE invoice ADD total INT');"]))
        self.assertEqual(selected["migration"]["reason"], "SQL de schéma ajouté dans src/Repo/Setup.php")
        self.assertIn("migration", routed(file_diff("app/Install.php", ["Schema::table('users', function ($t) {"])))
        self.assertNotIn("migration", routed(file_diff("src/Grid.php", ["$table->render();"])))
        self.assertNotIn("migration", routed(file_diff("src/Money.php", ["return $a + $b;"])))
        self.assertNotIn("migration", routed(file_diff("docs/guide.md", ["ALTER TABLE x ADD y INT;"])))

    def test_migration_on_mapping_without_migration(self):
        column = "#[ORM\\Column(type: 'string', length: 64)]"
        self.assertEqual(routed(file_diff("src/Entity/Invoice.php", [column]))["migration"]["reason"],
                         "mapping modifié sans migration : src/Entity/Invoice.php")
        self.assertIn("migration", routed(file_diff("src/Entity/Invoice.php", [], deleted=[column])))
        self.assertIn("migration", routed(file_diff("src/Entity/Invoice.php", [" * @ORM\\Column(type=\"string\")"])))
        self.assertIn("migration", routed(file_diff("config/doctrine/Invoice.orm.xml", ["x"])))
        self.assertIn("migration", routed(file_diff("prisma/schema.prisma", ["x"])))
        self.assertIn("migration", routed(file_diff("src/main/java/Invoice.java", ['@Column(name = "total")'])))
        self.assertNotIn("migration", routed(file_diff("src/Entity/Invoice.php", [" * @ORM\\"])))
        both = file_diff("src/Entity/Invoice.php", [column]) + file_diff("migrations/Version2.php", ["x"])
        self.assertEqual(routed(both)["migration"]["reason"], "migration modifiée : migrations/Version2.php")

    def test_migration_on_deleted_entity_file(self):
        diff = ("diff --git a/src/Entity/Invoice.php b/src/Entity/Invoice.php\ndeleted file mode 100644\n"
                "--- a/src/Entity/Invoice.php\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-#[ORM\\Table(name: 'invoice')]\n"
                "-class Invoice {}\n")
        self.assertEqual(routed(diff)["migration"]["reason"], "mapping modifié sans migration : src/Entity/Invoice.php")

    def test_migration_ignores_test_files(self):
        self.assertNotIn("migration", routed(file_diff("tests/fixtures/invoices.sql", ["INSERT INTO t VALUES (1);"])))
        self.assertNotIn("migration", routed(file_diff("tests/Functional/BaseTest.php", ["CREATE TABLE t (id INT);"])))

    def test_migration_disabled_or_forced(self):
        diff = file_diff("migrations/V1.php", ["x"])
        self.assertNotIn("migration", routed(diff, review={"reviewers": ["security", "tests", "spec", "history"]}))
        self.assertEqual(list(routed(file_diff("a.md", ["x"]), forced=["migration"])), ["core", "migration"])

    def test_forced_spec_needs_a_linked_item(self):
        self.assertEqual(list(routed(file_diff("a.md", ["x"]), forced=["spec"])), ["core"])
        self.assertEqual(list(routed(file_diff("a.md", ["x"]), linked=[{"id": "#3"}], forced=["spec"])),
                         ["core", "spec"])

    def test_quoted_path_keeps_code_signals(self):
        diff = ('diff --git "a/src/my repo.php" "b/src/my repo.php"\n--- "a/src/my repo.php"\n'
                '+++ "b/src/my repo.php"\n@@ -0,0 +1 @@\n+shell_exec($cmd);\n')
        self.assertIn("security", routed(diff))


def agent_review(comments, us=None, claude_md=(), notes=()):
    return {"comments": comments, "summary": {"us": us or {"found": False}, "claude_md_loaded": list(claude_md),
                                              "notes": list(notes)}}


class MergeTest(unittest.TestCase):
    def test_same_category_overlap_is_merged_keeping_most_severe(self):
        core = comment(start=2, end=3, severity="suggestion", category="generic")
        core["evidence"] = ["a.php:1"]
        security = comment(start=3, severity="bloquant", category="generic")
        security["evidence"] = ["b.php:2"]
        merged = merge({"core": agent_review([core]), "security": agent_review([security])}, ["core", "security"], [])
        self.assertEqual(len(merged["comments"]), 1)
        kept = merged["comments"][0]
        self.assertEqual((kept["severity"], kept["reviewer"]), ("bloquant", "pr-security-reviewer"))
        self.assertEqual(kept["also_reported_by"], ["pr-reviewer"])
        self.assertEqual(kept["evidence"], ["b.php:2", "a.php:1"])
        self.assertEqual(merged["summary"]["reviewers"], [{"agent": "pr-reviewer", "comments": 1},
                                                          {"agent": "pr-security-reviewer", "comments": 1}])

    def test_other_category_overlap_is_flagged_for_the_verifier(self):
        merged = merge({"core": agent_review([comment(start=2)]),
                        "tests": agent_review([comment(start=2, category="tests")])}, ["core", "tests"], [])
        self.assertEqual([c["overlaps"] for c in merged["comments"]], [["c2"], ["c1"]])

    def test_us_comes_from_spec_or_is_marked_unanalyzed(self):
        us = {"found": True, "id": "#3", "uncovered_criteria": ["UTF-8"]}
        merged = merge({"core": agent_review([], us={"found": True, "id": "#9"}, claude_md=["CLAUDE.md"]),
                        "spec": agent_review([], us=us, claude_md=["CLAUDE.md", "src/CLAUDE.md"])},
                       ["core", "spec"], [{"id": "#3"}])
        self.assertEqual(merged["summary"]["us"]["id"], "#3")
        self.assertEqual(merged["summary"]["claude_md_loaded"], ["CLAUDE.md", "src/CLAUDE.md"])
        quick = merge({"core": agent_review([])}, ["core"], [{"id": "#3", "title": "Export"}])
        self.assertFalse(quick["summary"]["us"]["analyzed"])
        built = build_review(apply_verdicts(quick, None), FILES, [], [], set(), 15)
        self.assertFalse(built["summary"]["us"]["analyzed"])

    def test_errors_name_the_reviewer(self):
        with self.assertRaisesRegex(ReviewError, r"\[security\] comments\[0\]\.severity"):
            merge({"core": agent_review([]), "security": agent_review([comment(severity="grave")])},
                  ["core", "security"], [])
        with self.assertRaisesRegex(ReviewError, "agent-review.tests.json manquant"):
            merge({"core": agent_review([])}, ["core", "tests"], [])


class VerdictTest(unittest.TestCase):
    def setUp(self):
        self.candidates = merge({"core": agent_review([comment(start=2, severity="bloquant"),
                                                       comment(start=21, severity="important"),
                                                       comment(start=22, severity="question")])}, ["core"], [])

    def test_questions_are_not_verified(self):
        self.assertEqual(to_verify(self.candidates), ["c1", "c2"])

    def test_keep_downgrade_drop(self):
        review = apply_verdicts(self.candidates, {"verdicts": [
            {"id": "c1", "decision": "downgrade", "severity": "important", "reason": "cas géré en amont"},
            {"id": "c2", "decision": "drop", "reason": "le fichier cité n'existe pas"}]})
        self.assertEqual([c["severity"] for c in review["comments"]], ["important", "question"])
        self.assertTrue(all("id" not in c for c in review["comments"]))
        verification = review["summary"]["verification"]
        self.assertEqual((verification["checked"], len(verification["downgraded"]), len(verification["dropped"])),
                         (2, 1, 1))
        built = build_review(review, FILES, [], [], set(), 15)
        self.assertEqual(built["verdict"], "non_blocking")
        self.assertEqual(built["comments"][0]["reviewer"], "pr-reviewer")

    def test_invalid_verdicts(self):
        cases = [
            [{"id": "c1", "decision": "keep"}],
            [{"id": "c1", "decision": "keep"}, {"id": "c2", "decision": "drop"}],
            [{"id": "c1", "decision": "downgrade", "severity": "bloquant", "reason": "r"}, {"id": "c2", "decision": "keep"}],
            [{"id": "c1", "decision": "keep"}, {"id": "c2", "decision": "keep"}, {"id": "c3", "decision": "keep"}],
            [{"id": ["c1"], "decision": "keep"}, {"id": "c2", "decision": "keep"}],
        ]
        for verdicts in cases:
            with self.assertRaisesRegex(ReviewError, "Verdicts invalides", msg=verdicts):
                apply_verdicts(self.candidates, {"verdicts": verdicts})


class DetectTest(unittest.TestCase):
    def test_remote_hosts(self):
        cases = {
            "git@github.com:o/r.git": "github",
            "https://github.com/o/r": "github",
            "https://org@dev.azure.com/org/Projet/_git/repo": "ado",
            "git@ssh.dev.azure.com:v3/org/Projet/repo": "ado",
            "https://org.visualstudio.com/Projet/_git/repo": "ado",
            "git@gitlab.com:groupe/sous/r.git": "gitlab",
            "git@git.mon-entreprise.fr:o/r.git": "local",
        }
        for url, expected in cases.items():
            self.assertEqual(detect(None, {}, None, url)["platform"], expected, url)
        self.assertEqual(detect(None, {}, None, None)["platform"], "local")

    def test_precedence(self):
        config = {"platform": "gitlab", "host": "git.mon-entreprise.fr"}
        self.assertEqual(detect(None, config, None, "git@github.com:o/r.git")["platform"], "gitlab")
        self.assertEqual(detect("local", config, None, "git@github.com:o/r.git")["platform"], "local")
        self.assertEqual(detect(None, {}, "https://gitlab.com/g/r/-/merge_requests/3", None)["platform"], "gitlab")

    def test_ado_remote_parts(self):
        self.assertEqual(ado_remote("https://dev.azure.com/org/Mon%20Projet/_git/repo.git")["project"], "Mon Projet")


def _git(cwd, *args, env=None):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env=env)


class LocalEndToEndTest(unittest.TestCase):
    def test_local_mode_without_remote_or_auth(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                   "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin"}
            _git(repo, "init", "-q", "-b", "main", env=env)
            (repo / "CLAUDE.md").write_text("Pas de var_dump.\n")
            (repo / "src").mkdir()
            (repo / "src" / "x.php").write_text("a\nb\nc\n")
            _git(repo, "add", ".", env=env)
            _git(repo, "commit", "-qm", "init", env=env)
            (repo / "src" / "x.php").write_text("a\nb corrigé\nc\n")
            _git(repo, "commit", "-qam", "fix(x): corrige b (#42)", env=env)
            _git(repo, "switch", "-qc", "feat/y", env=env)
            (repo / "src" / "x.php").write_text("a\nb2\nc\nvar_dump(1);\n")
            _git(repo, "commit", "-qam", "feat: y", env=env)

            review = [sys.executable, str(SCRIPTS / "review.py")]
            collected = json.loads(subprocess.run([*review, "collect", "--quick"], cwd=repo, env=env,
                                                  capture_output=True, text=True, check=True).stdout)
            self.assertEqual(collected["platform"], "local")
            self.assertEqual(collected["claude_md"], ["CLAUDE.md"])
            self.assertEqual(collected["regression_risks"], 1)
            self.assertEqual(collected["recent_changes"], 2)
            self.assertEqual([r["name"] for r in collected["reviewers"]], ["core"])
            Path(collected["reviewers"][0]["output_file"]).write_text(json.dumps({
                "comments": [comment(path="src/x.php", start=4, severity="bloquant", category="rule",
                                     rule={"file": "CLAUDE.md", "rule": "Pas de var_dump."}),
                             comment(path="src/x.php", start=2, severity="suggestion")],
                "summary": {"us": {"found": False}, "claude_md_loaded": ["CLAUDE.md"], "notes": []}}))
            merged = json.loads(subprocess.run([*review, "merge", "--work-dir", collected["work_dir"]], cwd=repo,
                                               env=env, capture_output=True, text=True, check=True).stdout)
            self.assertEqual(merged["to_verify"], 2)
            Path(merged["verdicts_file"]).write_text(json.dumps({"verdicts": [
                {"id": "c1", "decision": "drop", "reason": "nommage déjà conforme"},
                {"id": "c2", "decision": "keep"}]}))
            settled = json.loads(subprocess.run([*review, "apply-verdicts", "--work-dir", collected["work_dir"]],
                                                cwd=repo, env=env, capture_output=True, text=True, check=True).stdout)
            self.assertEqual((settled["kept"], settled["dropped"]), (1, 1))
            published = json.loads(subprocess.run([*review, "publish", "--work-dir", collected["work_dir"]], cwd=repo,
                                                  env=env, capture_output=True, text=True, check=True).stdout)
            self.assertEqual(published["mode"], "local")
            self.assertEqual(published["verdict"], "blocking")
            self.assertEqual(published["counts"]["question"], 1)
            report = Path(published["files"]["markdown"]).read_text()
            self.assertIn("src/x.php:4", report)
            self.assertIn("(PR #42)", report)
            self.assertIn("Relecteurs** : `pr-reviewer` (2)", report)
            self.assertIn("Écarté `src/x.php:2`", report)
            neutral = json.loads(Path(published["files"]["json"]).read_text())
            self.assertEqual(neutral["schema"], "delivery-toolkit/review@3")


class RegressionTest(unittest.TestCase):
    def test_fix_detection(self):
        self.assertTrue(regression.is_fix("fix(api): corrige le calcul (#12)"))
        self.assertTrue(regression.is_fix("hotfix: urgence"))
        self.assertTrue(regression.is_fix("Merged PR 123: fix: plantage"))
        self.assertTrue(regression.is_fix("Merge pull request #5 from org/hotfix/plantage"))
        self.assertFalse(regression.is_fix("feat: prefix fix"))
        self.assertEqual(regression.references("fix: x (#12)"), "PR #12")
        self.assertEqual(regression.references("Merged PR 123: fix"), "PR 123")
        self.assertIsNone(regression.references("fix: rien"))

    def test_window_disabled(self):
        self.assertEqual(regression.scan(FILES, "HEAD", Path("."), 0, now=time.time()), [])
        self.assertEqual(regression.recent_changes(FILES, "HEAD", Path("."), 0, now=time.time()), [])

    def test_kind(self):
        self.assertEqual(regression.kind("Merged PR 12: fix: plantage"), "fix")
        self.assertEqual(regression.kind("feat(billing)!: arrondi bancaire (#8)"), "feat")
        self.assertEqual(regression.kind("refactor: extrait le calcul"), "refactor")
        self.assertEqual(regression.kind('Revert "feat: x"'), "revert")
        self.assertEqual(regression.kind("chore: deps"), "other")

    def test_recent_changes_in_touched_zones(self):
        now = 1_800_000_000
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            base_env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin"}

            def commit(message, days_ago, **contents):
                for name, text in contents.items():
                    (repo / name.replace("__", "/")).write_text(text)
                stamp = f"@{now - days_ago * 86400} +0000"
                env = {**base_env, "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}
                _git(repo, "add", ".", env=env)
                _git(repo, "commit", "-qm", message, env=env)

            _git(repo, "init", "-q", "-b", "main", env=base_env)
            lines = [f"l{i}" for i in range(1, 21)]
            commit("init", 90, **{"a.php": "\n".join(lines) + "\n", "b.php": "b\n"})
            lines[1] = "l2 arrondi"
            commit("feat(billing): arrondi bancaire (#8)", 3, **{"a.php": "\n".join(lines) + "\n"})
            lines[17] = "l18 garde"
            commit("fix: garde sur l18", 2, **{"a.php": "\n".join(lines) + "\n", "b.php": "b garde\n"})
            commit("chore: autre fichier", 1, **{"c.php": "c\n"})
            base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True,
                                  check=True).stdout.strip()
            diff = file_diff("a.php", ["l2 tronqué"], deleted=["l2 arrondi"]).replace("@@ -1,1 +1,1 @@",
                                                                                       "@@ -2,1 +2,1 @@")
            recent = regression.recent_changes(parse_unified_diff(diff), base, repo, 14, now=now)

            self.assertEqual([(c["kind"], c["ref"], c["age_days"]) for c in recent],
                             [("feat", "PR #8", 3), ("fix", None, 2)])
            self.assertEqual(recent[0]["zones"], [{"path": "a.php", "base_lines": [2, 2], "overlap": "replaced"}])
            self.assertEqual(recent[1]["zones"], [{"path": "a.php", "base_lines": None, "overlap": "same_file"}])
            self.assertEqual(recent[1]["other_files"], ["b.php"])
            self.assertEqual(regression.recent_changes(parse_unified_diff(diff), base, repo, 1, now=now), [])


if __name__ == "__main__":
    unittest.main()
