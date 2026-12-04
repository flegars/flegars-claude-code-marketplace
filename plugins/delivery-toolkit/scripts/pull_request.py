#!/usr/bin/env python3
import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dtk import git as gitcore  # noqa: E402
from dtk.config import ConfigError, load_config  # noqa: E402
from dtk.platforms import ADAPTERS, EXPERIMENTAL, AdapterError, PlatformUnavailable  # noqa: E402
from dtk.platforms.base import CommandError  # noqa: E402
from dtk.platforms.detect import detect  # noqa: E402
from dtk.pull_request import branch as branchcore  # noqa: E402
from dtk.pull_request import conventions, mentions  # noqa: E402

TITLE_FILE = "title.txt"
BODY_FILE = "body.md"
MAX_DESCRIBED_MENTIONS = 15


def _emit(payload: dict) -> None:
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


def _fail(message: str, **extra) -> int:
    _emit({"ok": False, "error": message, **extra})
    return 1


def _slug(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-")[:60] or "branche"


def _work_dir(root: Path, branch: str) -> Path:
    git_dir = Path(gitcore.git("rev-parse", "--absolute-git-dir", cwd=root).strip())
    path = git_dir / "delivery-toolkit" / "pull-request" / _slug(branch)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _target_ref(root: Path, target: str) -> str:
    gitcore.git("fetch", "--quiet", "--no-tags", "origin", target, cwd=root, check=False)
    for candidate in (f"origin/{target}", target):
        sha = gitcore.git("rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}", cwd=root, check=False).strip()
        if sha:
            return sha
    raise AdapterError(f"Branche cible `{target}` introuvable, ni sur origin ni en local : précise --base.")


def _adapter(platform: str, root: Path, host: str | None):
    adapter = ADAPTERS[platform](root, host)
    adapter.check()
    return adapter


def collect(args) -> int:
    try:
        root = gitcore.repo_root(Path.cwd())
        config = load_config(root)
    except (gitcore.GitError, ConfigError) as error:
        return _fail(str(error))
    detection = detect(args.platform, config, None, gitcore.remote_url("origin", root))
    platform = detection["platform"]
    messages = [f"Plateforme : {platform} — {detection['reason']}"]
    if platform in EXPERIMENTAL:
        messages.append(f"L'adaptateur {platform} est expérimental (non validé sur un dépôt réel).")
    if platform == "local":
        messages.append("Plateforme locale : la PR ne pourra pas être créée, le titre et la description seront "
                        "seulement écrits dans des fichiers.")

    source = gitcore.current_branch(root)
    if not source:
        return _fail("HEAD détaché : place-toi sur la branche à proposer.")
    try:
        adapter = _adapter(platform, root, detection.get("host"))
        target = args.base or config.get("base") or adapter.default_branch()
        if not target:
            return _fail("Branche cible introuvable : précise-la avec --base <branche>.")
        if target == source:
            return _fail(f"La branche courante est la branche cible ({target}) : crée d'abord une branche de travail.")
        target_sha = _target_ref(root, target)
        head_sha = gitcore.git("rev-parse", "HEAD", cwd=root).strip()
        fork = gitcore.merge_base(target_sha, head_sha, root)
        commits = branchcore.commits(fork, head_sha, root)
        if not commits:
            return _fail(f"Aucun commit sur {source} par rapport à {target} : rien à proposer.")
        try:
            existing = adapter.find_open_pull_request(source)
        except CommandError as error:
            existing = None
            messages.append(f"Recherche d'une PR existante impossible : {error.stderr.strip()}")
        found = mentions.extract(source, commits, platform)
        for mention in found[:MAX_DESCRIBED_MENTIONS]:
            mention["details"] = adapter.describe_issue(mention)
        repo_conventions = conventions.collect(root, platform, target_sha, target, adapter.recent_titles())
    except PlatformUnavailable as error:
        return _fail(str(error), auth_command=error.auth_command)
    except (AdapterError, gitcore.GitError) as error:
        return _fail(str(error), messages=messages)

    if gitcore.git("status", "--porcelain", cwd=root).strip():
        messages.append("Des modifications ne sont pas commitées : elles ne feront pas partie de la PR.")
    context = {
        "platform": platform, "host": detection.get("host"), "source_branch": source, "target_branch": target,
        "base_sha": fork, "head_sha": head_sha, "commits": commits,
        "diff_stat": branchcore.diff_stat(fork, head_sha, root),
        "push": branchcore.push_state(source, head_sha, root) if platform != "local" else None,
        "existing_pull_request": existing, "mentions": found, "conventions": repo_conventions,
        "draft_default": config["pull_request"]["draft"],
    }
    work_dir = _work_dir(root, source)
    (work_dir / "context.json").write_text(json.dumps(context, ensure_ascii=False, indent=2), encoding="utf-8")
    for name in (TITLE_FILE, BODY_FILE):
        (work_dir / name).unlink(missing_ok=True)
    _emit({"ok": True, "messages": messages, "work_dir": str(work_dir), "title_file": str(work_dir / TITLE_FILE),
           "body_file": str(work_dir / BODY_FILE), **context})
    return 0


def _read_draft(work_dir: Path) -> tuple[str, str]:
    title_path, body_path = work_dir / TITLE_FILE, work_dir / BODY_FILE
    if not title_path.is_file() or not body_path.is_file():
        raise ValueError(f"Écris d'abord {title_path} et {body_path}.")
    title = title_path.read_text(encoding="utf-8").strip()
    if not title or "\n" in title:
        raise ValueError(f"{TITLE_FILE} doit contenir un titre non vide, sur une seule ligne.")
    body = body_path.read_text(encoding="utf-8").strip()
    if not body:
        raise ValueError(f"{BODY_FILE} est vide.")
    return title, body + "\n"


def create(args) -> int:
    work_dir = Path(args.work_dir)
    try:
        context = json.loads((work_dir / "context.json").read_text(encoding="utf-8"))
        title, body = _read_draft(work_dir)
    except FileNotFoundError as error:
        return _fail(f"Fichier manquant : {error.filename}. Relance la collecte.")
    except ValueError as error:
        return _fail(str(error))
    files = {"title": str(work_dir / TITLE_FILE), "body": str(work_dir / BODY_FILE)}
    if context["platform"] == "local":
        _emit({"ok": True, "mode": "local", "files": files,
               "messages": ["Plateforme locale : aucune PR créée. Copie le titre et la description depuis ces fichiers."]})
        return 0

    root = gitcore.repo_root(Path.cwd())
    source = context["source_branch"]
    if gitcore.current_branch(root) != source:
        return _fail(f"La branche courante n'est plus {source} : relance la collecte.")
    head_sha = gitcore.git("rev-parse", "HEAD", cwd=root).strip()
    if head_sha != context["head_sha"]:
        return _fail("De nouveaux commits sont apparus depuis la collecte : relance-la pour que la description "
                     "reflète tout le contenu de la branche.")
    draft = context["draft_default"] if args.draft is None else args.draft
    request = {"source": source, "target": context["target_branch"], "title": title, "body": body,
               "body_file": files["body"], "draft": draft, "work_items": args.work_item or []}
    try:
        adapter = _adapter(context["platform"], root, context.get("host"))
        existing = adapter.find_open_pull_request(source)
        if existing:
            return _fail(f"Une PR est déjà ouverte pour {source} : {existing['url']}", existing=existing)
        push = branchcore.push_state(source, head_sha, root)
        if push["state"] in ("divergente", "inconnue"):
            return _fail(f"La branche distante origin/{source} a divergé de la branche locale : réconcilie-les "
                         "(pull --rebase ou push forcé, à ta main) avant de créer la PR.", push=push)
        push_command = ["git", "push", "--set-upstream", "origin", source] if push["state"] != "a_jour" else None
        if args.dry_run:
            _emit({"ok": True, "mode": "dry-run", "draft": draft, "push_command": push_command,
                   "request": adapter.create_request(request), "files": files})
            return 0
        if push_command:
            gitcore.git(*push_command[1:], cwd=root)
        created = adapter.create_pull_request(request)
    except PlatformUnavailable as error:
        return _fail(str(error), auth_command=error.auth_command)
    except gitcore.GitError as error:
        return _fail(f"Push impossible : {error}")
    except (AdapterError, CommandError) as error:
        return _fail(str(error))
    _emit({"ok": True, "mode": "created", "platform": context["platform"], "draft": draft, "pushed": bool(push_command),
           **created})
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pull_request", description="delivery-toolkit /create-pull-request")
    sub = parser.add_subparsers(dest="command", required=True)
    collect_parser = sub.add_parser("collect")
    collect_parser.add_argument("--platform", choices=sorted(ADAPTERS))
    collect_parser.add_argument("--base", help="branche cible (défaut : branche par défaut du remote)")
    create_parser = sub.add_parser("create")
    create_parser.add_argument("--work-dir", required=True)
    mode = create_parser.add_mutually_exclusive_group()
    mode.add_argument("--draft", dest="draft", action="store_true", default=None)
    mode.add_argument("--ready", dest="draft", action="store_false")
    create_parser.add_argument("--work-item", type=int, action="append", help="work item Azure DevOps à lier")
    create_parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    return collect(args) if args.command == "collect" else create(args)


if __name__ == "__main__":
    sys.exit(main())
