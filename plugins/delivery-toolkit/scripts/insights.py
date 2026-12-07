#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dtk import git as gitcore  # noqa: E402
from dtk.config import ConfigError, load_config  # noqa: E402
from dtk.insights import analyze, re_review  # noqa: E402
from dtk.platforms import AdapterError, PlatformUnavailable  # noqa: E402
from dtk.platforms.detect import detect  # noqa: E402
from dtk.platforms.github_reader import GitHubReader  # noqa: E402

PR_FIELDS = ("number,title,url,state,isDraft,author,createdAt,updatedAt,baseRefName,headRefName,baseRefOid,"
             "headRefOid,mergeable,mergeStateStatus,reviewDecision,labels,milestone,assignees,reviewRequests,"
             "statusCheckRollup,closingIssuesReferences,additions,deletions,changedFiles,commits,mergeCommit")

THREADS_QUERY = """
query($owner: String!, $repo: String!, $number: Int!) {
  repository(owner: $owner, name: $repo) {
    pullRequest(number: $number) {
      reviewThreads(first: 100) {
        nodes { isResolved isOutdated path line comments(first: 1) { nodes { author { login } body } } }
      }
    }
  }
}
"""


def _emit(payload: dict) -> None:
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


def _fail(message: str, **extra) -> int:
    _emit({"ok": False, "error": message, **extra})
    return 1


def _unresolved_threads(reader: GitHubReader, number: int) -> list[dict]:
    owner, repo = reader.owner_repo.split("/")
    data = reader.graphql(THREADS_QUERY, {"owner": owner, "repo": repo, "number": number})
    threads = []
    for node in data["repository"]["pullRequest"]["reviewThreads"]["nodes"]:
        if node["isResolved"]:
            continue
        first = (node["comments"]["nodes"] or [{}])[0]
        threads.append({"path": node["path"], "line": node["line"], "outdated": node["isOutdated"],
                        "author": (first.get("author") or {}).get("login"), "excerpt": (first.get("body") or "")[:160]})
    return threads


def _released_tags(root: Path, pr: dict) -> list[str]:
    merge_commit = (pr.get("mergeCommit") or {}).get("oid")
    if not merge_commit or not gitcore.has_commit(merge_commit, root):
        return []
    return gitcore.git("tag", "--contains", merge_commit, "--sort=creatordate", cwd=root, check=False).split()


def collect(args) -> int:
    try:
        root = gitcore.repo_root(Path.cwd())
        config = load_config(root)
    except (gitcore.GitError, ConfigError) as error:
        return _fail(str(error))
    detection = detect(args.platform, config, args.ref, gitcore.remote_url("origin", root))
    if detection["platform"] != "github":
        return _fail(f"/pull-request-insights ne supporte que GitHub pour l'instant (plateforme détectée : "
                     f"{detection['platform']} — {detection['reason']}).")
    reader = GitHubReader(root, detection.get("host"))
    messages = []
    try:
        reader.check()
        pr = reader.pull_request(args.ref, PR_FIELDS)
        reviews = analyze.latest_reviews(reader.api_list(f"repos/{reader.owner_repo}/pulls/{pr['number']}/reviews"))
        protection = analyze.protection_summary(
            reader.api(f"repos/{reader.owner_repo}/branches/{pr['baseRefName']}/protection", allow_missing=True),
            reader.api(f"repos/{reader.owner_repo}/rules/branches/{pr['baseRefName']}", allow_missing=True))
        threads = _unresolved_threads(reader, pr["number"])
    except PlatformUnavailable as error:
        return _fail(str(error), auth_command=error.auth_command)
    except AdapterError as error:
        return _fail(str(error))
    if not protection["readable"]:
        messages.append(f"Protection de la branche {pr['baseRefName']} illisible (droits insuffisants ou absente) : "
                        "le verdict ne tient pas compte d'une éventuelle révocation automatique des approbations.")

    reader.fetch("--tags", f"refs/pull/{pr['number']}/head", f"refs/heads/{pr['baseRefName']}")
    if not (reader.ensure_commit(pr["headRefOid"]) and reader.ensure_commit(pr["baseRefOid"])):
        return _fail("Impossible de récupérer les commits de la PR dans le clone local.")
    settings = config["insights"]
    verdict = re_review.assess(reviews, pr["headRefOid"], pr["baseRefOid"], root, settings, protection,
                               reader.ensure_commit)
    _emit({
        "ok": True,
        "messages": messages,
        "identity": analyze.identity(pr),
        "metadata": analyze.metadata(pr, _released_tags(root, pr)),
        "conventions": analyze.conventions(pr, settings["branch_pattern"]),
        "checks": analyze.checks(pr.get("statusCheckRollup"), protection["required_checks"]),
        "reviews": reviews,
        "unresolved_threads": threads,
        "protection": protection,
        "re_review": verdict,
    })
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="insights", description="delivery-toolkit /pull-request-insights : collecte")
    sub = parser.add_subparsers(dest="command", required=True)
    collect_parser = sub.add_parser("collect")
    collect_parser.add_argument("--platform", choices=["github", "ado", "gitlab", "local"])
    collect_parser.add_argument("--ref", help="URL ou numéro de PR (défaut : PR de la branche courante)")
    return collect(parser.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
