#!/usr/bin/env python3
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dtk import git as gitcore  # noqa: E402
from dtk.config import ConfigError, load_config  # noqa: E402
from dtk.deploy import status  # noqa: E402
from dtk.platforms import AdapterError, PlatformUnavailable  # noqa: E402
from dtk.platforms.base import CommandError, run_json  # noqa: E402
from dtk.platforms.detect import detect  # noqa: E402
from dtk.platforms.github_reader import GitHubReader  # noqa: E402

MAX_DEPLOYMENTS = 20


def _emit(payload: dict) -> None:
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


def _fail(message: str, **extra) -> int:
    _emit({"ok": False, "error": message, **extra})
    return 1


def _is_pr_ref(ref: str) -> bool:
    return ref.isdigit() or bool(re.search(r"/pull/\d+", ref))


def resolve_target(reader: GitHubReader, ref: str | None) -> dict:
    if ref and _is_pr_ref(ref):
        pr = reader.pull_request(ref, "number,title,url,state,mergedAt,mergeCommit,baseRefName")
        target = {"kind": "pr", "ref": ref, "pr": {k: pr[k] for k in ("number", "title", "url", "state", "baseRefName")}}
        if not pr.get("mergeCommit"):
            return {**target, "sha": None, "reason": f"PR #{pr['number']} non mergée ({pr['state']}) : rien n'est déployable."}
        return {**target, "sha": pr["mergeCommit"]["oid"], "date": pr["mergedAt"]}
    if not ref:
        ref = reader.api(f"repos/{reader.owner_repo}")["default_branch"]
    commit = reader.api(f"repos/{reader.owner_repo}/commits/{quote(ref, safe='')}")
    return {"kind": "ref", "ref": ref, "sha": commit["sha"], "date": commit["commit"]["committer"]["date"],
            "headline": commit["commit"]["message"].splitlines()[0]}


def _environments(reader: GitHubReader, configured: list[dict]) -> list[dict]:
    if configured:
        return configured
    listed = reader.api(f"repos/{reader.owner_repo}/environments", allow_missing=True) or {}
    return [{"name": env["name"], "github_environment": env["name"]} for env in listed.get("environments", [])]


def _deployments(reader: GitHubReader, environment: str) -> list[dict]:
    endpoint = f"repos/{reader.owner_repo}/deployments?environment={quote(environment, safe='')}&per_page={MAX_DEPLOYMENTS}"
    deployments = []
    for deployment in reader.api(endpoint) or []:
        statuses = reader.api(f"repos/{reader.owner_repo}/deployments/{deployment['id']}/statuses?per_page=1") or []
        latest = statuses[0] if statuses else {}
        deployments.append({"id": deployment["id"], "sha": deployment["sha"], "ref": deployment["ref"],
                            "created_at": deployment["created_at"], "state": latest.get("state", "pending"),
                            "log_url": latest.get("log_url") or latest.get("target_url"),
                            "environment_url": latest.get("environment_url")})
    return deployments


def _tags(root: Path, pattern: str) -> list[dict]:
    output = gitcore.git("tag", "-l", pattern, "--sort=-creatordate",
                         "--format=%(refname:short)|%(objectname)|%(*objectname)|%(creatordate:iso-strict)", cwd=root)
    tags = []
    for line in output.splitlines():
        name, sha, peeled, date = line.split("|", 3)
        tags.append({"name": name, "sha": peeled or sha, "date": date})
    return tags


def _gh_json(reader: GitHubReader, *args: str) -> dict | None:
    try:
        return run_json(["gh", *args, "-R", f"{reader.host}/{reader.owner_repo}"], cwd=reader.repo_root)
    except CommandError:
        return None


def _run(reader: GitHubReader, run_id: int | None) -> dict | None:
    if not run_id:
        return None
    run = _gh_json(reader, "run", "view", str(run_id), "--json", "name,status,conclusion,url,createdAt,updatedAt,jobs")
    if not run:
        return None
    failed = [job["name"] for job in run.pop("jobs", []) if job.get("conclusion") in ("failure", "timed_out", "cancelled")]
    return {**run, "failed_jobs": failed}


def _sentry(env: dict, result: dict, target: dict, sentry: dict | None) -> dict | None:
    if result["status"] != "deploye":
        return None
    release = result.get("tag") or (result.get("deployed_by") or {}).get("sha") or target["sha"]
    return {"org": (sentry or {}).get("org"), "project": (sentry or {}).get("project"),
            "environment": env.get("sentry_environment") or env["name"], "release": release,
            "since": result.get("deployed_at")}


def collect(args) -> int:
    try:
        root = gitcore.repo_root(Path.cwd())
        config = load_config(root)
    except (gitcore.GitError, ConfigError) as error:
        return _fail(str(error))
    detection = detect(args.platform, config, args.ref, gitcore.remote_url("origin", root))
    if detection["platform"] != "github":
        return _fail(f"/deployment-status ne supporte que GitHub pour l'instant (plateforme détectée : "
                     f"{detection['platform']} — {detection['reason']}).")
    reader = GitHubReader(root, detection.get("host"))
    messages = []
    try:
        reader.check()
        target = resolve_target(reader, args.ref)
        if not target["sha"]:
            _emit({"ok": True, "target": target, "environments": [], "messages": [target["reason"]]})
            return 0
        if not reader.ensure_commit(target["sha"]):
            return _fail(f"Commit {target['sha'][:12]} introuvable, même après un fetch depuis origin.")
        environments = _environments(reader, config["deploy"]["environments"])
        if any(env.get("tag_pattern") for env in environments):
            reader.fetch("--tags")

        def is_ancestor(ancestor: str, descendant: str) -> bool | None:
            if not reader.ensure_commit(descendant):
                return None
            return gitcore.is_ancestor(ancestor, descendant, root)

        results = []
        for env in environments:
            deployments = _deployments(reader, env["github_environment"]) if env.get("github_environment") else []
            if deployments or not env.get("tag_pattern"):
                result = status.from_deployments(target["sha"], deployments, is_ancestor)
            else:
                result = status.from_tags(target["sha"], _tags(root, env["tag_pattern"]), is_ancestor,
                                          lambda tag: _gh_json(reader, "release", "view", tag, "--json",
                                                               "isDraft,isPrerelease,publishedAt,url"))
            watched = result.get("attempt") or result.get("current") or {}
            result["run"] = _run(reader, status.run_id(watched.get("log_url")))
            result["sentry"] = _sentry(env, result, target, config["deploy"]["sentry"])
            results.append({"name": env["name"], "github_environment": env.get("github_environment"),
                            "tag_pattern": env.get("tag_pattern"), **result})
    except PlatformUnavailable as error:
        return _fail(str(error), auth_command=error.auth_command)
    except AdapterError as error:
        return _fail(str(error))
    if not environments:
        messages.append("Aucun environnement : ni `deploy.environments` dans .claude/delivery-toolkit.json, "
                        "ni GitHub Environments sur le dépôt.")
    _emit({"ok": True, "target": target, "environments": results, "messages": messages})
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="deploy", description="delivery-toolkit /deployment-status : collecte")
    sub = parser.add_subparsers(dest="command", required=True)
    collect_parser = sub.add_parser("collect")
    collect_parser.add_argument("--platform", choices=["github", "ado", "gitlab", "local"])
    collect_parser.add_argument("--ref", help="URL ou numéro de PR, sha, tag ou branche (défaut : branche par défaut)")
    return collect(parser.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
