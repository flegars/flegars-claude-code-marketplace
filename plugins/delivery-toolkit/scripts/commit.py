#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dtk import git as gitcore  # noqa: E402
from dtk.commit import changes as changescore  # noqa: E402
from dtk.commit import plan as plancore  # noqa: E402
from dtk.config import ConfigError, is_configured, load_config  # noqa: E402
from dtk.pull_request import conventions  # noqa: E402

PLAN_FILE = "plan.json"
PATCH_FILE = "scope.diff"


def _emit(payload: dict) -> None:
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


def _fail(message: str, **extra) -> int:
    _emit({"ok": False, "error": message, **extra})
    return 1


def _work_dir(root: Path) -> Path:
    path = changescore.git_dir(root) / "delivery-toolkit" / "commit"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _scope(args, root: Path) -> str:
    if args.scope:
        return args.scope
    return "index" if changescore.has_staged(root) else "tout"


def _conventions(root: Path) -> dict:
    files = [line for line in gitcore.git("ls-files", cwd=root).splitlines() if line]
    subjects = gitcore.git("log", "--no-merges", "-50", "--format=%s", cwd=root, check=False).splitlines()
    return {"guides": conventions.guides(files), "commitlint": conventions.commitlint(files),
            "commit_style": conventions.commit_style(subjects)}


def collect(args) -> int:
    try:
        root = gitcore.repo_root(Path.cwd())
        config = load_config(root)
    except (gitcore.GitError, ConfigError) as error:
        return _fail(str(error))
    operation = changescore.operation_in_progress(root)
    if operation:
        return _fail(f"Un {operation} est en cours : le terminer ou l'annuler avant de committer.")
    work_dir = _work_dir(root)
    for stale in work_dir.glob("message-*.txt"):
        stale.unlink()
    (work_dir / PLAN_FILE).unlink(missing_ok=True)
    scope = _scope(args, root)
    env = changescore.scope_env(root, scope, work_dir)
    found = changescore.collect(root, scope, env)
    if not found:
        return _fail("Rien à committer : aucune modification dans le périmètre.")

    settings = config["commit"]
    current = gitcore.current_branch(root)
    default = changescore.default_branch(root, config.get("base"))
    long_lived = set(settings["long_lived_branches"]) | {b for b in (default, config.get("base")) if b}
    unborn = changescore.head_sha(root) is None
    needs_branch = not unborn and (current is None or current in long_lived)
    additions = sum(c["additions"] or 0 for c in found)
    deletions = sum(c["deletions"] or 0 for c in found)
    messages = []
    if scope == "index" and not args.scope:
        messages.append("Des fichiers sont indexés : seul l'index sera committé (--all pour tout prendre).")
    partial = [c["path"] for c in found if c["partially_staged"]]
    if partial:
        messages.append(f"Partiellement indexés (seule la partie indexée sera committée) : {', '.join(partial)}")
    if unborn:
        messages.append("Premier commit du dépôt : pas de branche de travail à créer.")
    patch_file = work_dir / PATCH_FILE
    patch_file.write_text(changescore.patch(root, env), encoding="utf-8")
    context = {
        "current_branch": current, "default_branch": default, "needs_branch": needs_branch,
        "long_lived_branches": sorted(long_lived), "scope": scope, "changes": found,
        "totals": {"files": len(found), "additions": additions, "deletions": deletions},
        "split_suggested": additions + deletions > settings["split_threshold_lines"]
        or len(found) > settings["split_threshold_files"],
        "thresholds": {"lines": settings["split_threshold_lines"], "files": settings["split_threshold_files"]},
        "conventions": _conventions(root),
        "branch_pattern": config["insights"]["branch_pattern"],
        "branch_pattern_configured": is_configured(root, "insights", "branch_pattern"),
        "branch_examples": changescore.branch_examples(root, long_lived),
        "git_user": gitcore.git("config", "user.name", cwd=root, check=False).strip() or None,
        "fingerprint": changescore.fingerprint(root, env),
    }
    (work_dir / "context.json").write_text(json.dumps(context, ensure_ascii=False, indent=2), encoding="utf-8")
    _emit({"ok": True, "messages": messages, "work_dir": str(work_dir), "plan_file": str(work_dir / PLAN_FILE),
           "patch_file": str(patch_file), **context})
    return 0


def apply(args) -> int:
    work_dir = Path(args.work_dir)
    try:
        context = json.loads((work_dir / "context.json").read_text(encoding="utf-8"))
        raw_plan = json.loads((work_dir / PLAN_FILE).read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        return _fail(f"Fichier manquant : {error.filename}. Relance la collecte ou écris le plan.")
    except json.JSONDecodeError as error:
        return _fail(f"{PLAN_FILE} n'est pas un JSON valide : {error}")
    root = gitcore.repo_root(Path.cwd())
    try:
        plan = plancore.validate(raw_plan, context)
    except plancore.PlanError as error:
        return _fail(str(error))
    env = changescore.scope_env(root, context["scope"], work_dir)
    if changescore.fingerprint(root, env) != context["fingerprint"]:
        return _fail("Les modifications ont changé depuis la collecte : relance-la pour que le plan reflète le diff.")
    if args.dry_run:
        _emit({"ok": True, "mode": "dry-run", **plan})
        return 0
    try:
        result = plancore.apply(root, context, plan, work_dir, env)
    except plancore.PlanError as error:
        return _fail(str(error))
    except gitcore.GitError as error:
        return _fail(f"Erreur git : {error}")
    _emit({"mode": "applied", **result})
    return 0 if result["ok"] else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="commit", description="delivery-toolkit /create-commit")
    sub = parser.add_subparsers(dest="command", required=True)
    collect_parser = sub.add_parser("collect")
    scope = collect_parser.add_mutually_exclusive_group()
    scope.add_argument("--all", dest="scope", action="store_const", const="tout", help="tout le working tree")
    scope.add_argument("--staged", dest="scope", action="store_const", const="index", help="seulement l'index")
    apply_parser = sub.add_parser("apply")
    apply_parser.add_argument("--work-dir", required=True)
    apply_parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    return collect(args) if args.command == "collect" else apply(args)


if __name__ == "__main__":
    sys.exit(main())
