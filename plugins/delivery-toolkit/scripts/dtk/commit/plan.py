from pathlib import Path

from .. import git as gitcore
from . import changes as changescore

_REMOVED = "0 0000000000000000000000000000000000000000\t"


class PlanError(Exception):
    pass


def _message(commit: dict, position: int) -> str:
    message = commit.get("message")
    if not isinstance(message, str) or not message.strip():
        raise PlanError(f"Le commit {position} n'a pas de message.")
    return message.strip() + "\n"


def validate(plan: dict, context: dict) -> dict:
    by_path = {change["path"]: change for change in context["changes"]}
    commits = plan.get("commits")
    if not isinstance(commits, list) or not commits:
        raise PlanError("Le plan doit contenir au moins un commit dans `commits`.")
    excluded = plan.get("excluded", [])
    if not isinstance(excluded, list):
        raise PlanError("`excluded` doit être une liste de chemins.")
    seen: dict[str, str] = {}
    groups = [(f"commit {position}", commit.get("files")) for position, commit in enumerate(commits, 1)]
    for label, files in groups + [("excluded", excluded)]:
        if label != "excluded" and (not isinstance(files, list) or not files):
            raise PlanError(f"Le {label} ne liste aucun fichier.")
        for path in files:
            if path not in by_path:
                renamed = next((c["path"] for c in context["changes"] if c["from"] == path), None)
                hint = f" (renommé : lister `{renamed}`, l'ancien chemin suit)" if renamed else ""
                raise PlanError(f"`{path}` ne fait pas partie des changements collectés{hint}.")
            if path in seen:
                raise PlanError(f"`{path}` apparaît deux fois ({seen[path]} et {label}).")
            seen[path] = label
    missing = sorted(set(by_path) - set(seen))
    if missing:
        raise PlanError(f"Fichiers absents du plan (les mettre dans un commit ou dans `excluded`) : {', '.join(missing)}")
    branch = plan.get("branch") or {}
    create = bool(branch.get("create"))
    name = branch.get("name") if create else context["current_branch"]
    if create:
        if not isinstance(name, str) or not name:
            raise PlanError("`branch.create` est vrai mais `branch.name` est vide.")
        if gitcore.git("check-ref-format", "--branch", name, check=False).strip() == "":
            raise PlanError(f"`{name}` n'est pas un nom de branche valide.")
    elif context["needs_branch"] and not plan.get("stay_on_branch"):
        raise PlanError(f"La branche courante ({context['current_branch'] or 'HEAD détaché'}) est une branche longue "
                        "durée : renseigner `branch` ou, sur demande explicite, `stay_on_branch: true`.")
    return {
        "branch": name, "create": create,
        "commits": [{"message": _message(commit, position), "files": list(commit["files"])}
                    for position, commit in enumerate(commits, 1)],
        "excluded": list(excluded),
    }


def _paths(files: list[str], by_path: dict) -> list[str]:
    result = []
    for path in files:
        result.append(path)
        if by_path[path]["from"]:
            result.append(by_path[path]["from"])
    return result


def _snapshot(root: Path, paths: list[str], env: dict | None = None) -> dict[str, str]:
    staged = {}
    output = gitcore.git("ls-files", "-s", "-z", "--", *paths, cwd=root, env=env) if paths else ""
    for record in filter(None, output.split("\0")):
        info, path = record.split("\t", 1)
        staged[path] = f"{info}\t{path}"
    return {path: staged.get(path, f"{_REMOVED}{path}") for path in paths}


def _stage(root: Path, entries: list[str]) -> None:
    head = changescore.head_sha(root)
    gitcore.git("read-tree", *(["HEAD"] if head else ["--empty"]), cwd=root)
    if entries:
        gitcore.git("update-index", "--index-info", cwd=root, input="\n".join(entries) + "\n")


def apply(root: Path, context: dict, plan: dict, work_dir: Path, scope_env: dict | None) -> dict:
    by_path = {change["path"]: change for change in context["changes"]}
    if plan["create"]:
        if gitcore.git("rev-parse", "--verify", "--quiet", f"refs/heads/{plan['branch']}", cwd=root, check=False).strip():
            raise PlanError(f"La branche `{plan['branch']}` existe déjà : choisir un autre nom.")
        gitcore.git("switch", "-c", plan["branch"], cwd=root)
    included = [path for commit in plan["commits"] for path in _paths(commit["files"], by_path)]
    snapshot = _snapshot(root, included, scope_env)
    kept = _snapshot(root, _paths(plan["excluded"], by_path))
    created = []
    for position, commit in enumerate(plan["commits"], 1):
        message_file = work_dir / f"message-{position}.txt"
        message_file.write_text(commit["message"], encoding="utf-8")
        _stage(root, [snapshot[path] for path in _paths(commit["files"], by_path)])
        try:
            gitcore.git("commit", "-q", "-F", str(message_file), cwd=root)
        except gitcore.GitError as error:
            remaining = [snapshot[path] for c in plan["commits"][position - 1:] for path in _paths(c["files"], by_path)]
            _stage(root, remaining + list(kept.values()))
            return {"ok": False, "branch": plan["branch"], "created_branch": plan["create"], "commits": created,
                    "failed_commit": position, "error": f"Le commit {position} a échoué : {error}",
                    "messages": ["Les fichiers des commits restants sont de nouveau indexés."]}
        created.append({"sha": changescore.head_sha(root), "subject": commit["message"].splitlines()[0],
                        "files": commit["files"]})
    if kept:
        _stage(root, list(kept.values()))
    return {"ok": True, "branch": plan["branch"], "created_branch": plan["create"], "commits": created}
