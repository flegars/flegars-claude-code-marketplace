import hashlib
import os
import shutil
from pathlib import Path

from .. import git as gitcore

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
_OPERATIONS = {"MERGE_HEAD": "merge", "rebase-merge": "rebase", "rebase-apply": "rebase",
               "CHERRY_PICK_HEAD": "cherry-pick", "REVERT_HEAD": "revert"}


def git_dir(root: Path) -> Path:
    return Path(gitcore.git("rev-parse", "--absolute-git-dir", cwd=root).strip())


def operation_in_progress(root: Path) -> str | None:
    directory = git_dir(root)
    return next((name for marker, name in _OPERATIONS.items() if (directory / marker).exists()), None)


def head_sha(root: Path) -> str | None:
    return gitcore.git("rev-parse", "--verify", "--quiet", "HEAD", cwd=root, check=False).strip() or None


def has_staged(root: Path) -> bool:
    return bool(gitcore.git("diff", "--cached", "--name-only", "-z", cwd=root))


def scope_env(root: Path, scope: str, work_dir: Path) -> dict | None:
    if scope == "index":
        return None
    temporary = work_dir / "scope.index"
    real = git_dir(root) / "index"
    if real.is_file():
        shutil.copy2(real, temporary)
    else:
        temporary.unlink(missing_ok=True)
    env = {**os.environ, "GIT_INDEX_FILE": str(temporary)}
    gitcore.git("add", "-A", cwd=root, env=env)
    return env


def _name_status(root: Path, env: dict | None) -> list[dict]:
    tokens = gitcore.git("diff", "--cached", "-M", "--name-status", "-z", cwd=root, env=env).split("\0")
    entries, index = [], 0
    while index < len(tokens) and tokens[index]:
        status = tokens[index]
        if status[0] in "RC":
            entries.append({"status": status[0], "from": tokens[index + 1], "path": tokens[index + 2]})
            index += 3
        else:
            entries.append({"status": status[0], "from": None, "path": tokens[index + 1]})
            index += 2
    return entries


def _numstat(root: Path, env: dict | None) -> dict[str, tuple[int | None, int | None]]:
    tokens = gitcore.git("diff", "--cached", "-M", "--numstat", "-z", cwd=root, env=env).split("\0")
    stats, index = {}, 0
    while index < len(tokens) and tokens[index]:
        added, deleted, path = tokens[index].split("\t", 2)
        if path:
            index += 1
        else:
            path = tokens[index + 2]
            index += 3
        stats[path] = (int(added) if added.isdigit() else None, int(deleted) if deleted.isdigit() else None)
    return stats


def collect(root: Path, scope: str, env: dict | None) -> list[dict]:
    stats = _numstat(root, env)
    unstaged = set(filter(None, gitcore.git("diff", "--name-only", "-z", cwd=root).split("\0")))
    untracked = set(filter(None, gitcore.git("ls-files", "--others", "--exclude-standard", "-z", cwd=root).split("\0")))
    changes = []
    for entry in _name_status(root, env):
        added, deleted = stats.get(entry["path"], (None, None))
        changes.append({
            **entry,
            "additions": added,
            "deletions": deleted,
            "binary": added is None,
            "untracked": entry["path"] in untracked,
            "partially_staged": scope == "index" and entry["path"] in unstaged,
        })
    return changes


def patch(root: Path, env: dict | None) -> str:
    return gitcore.git("diff", "--cached", "-M", "--no-color", "--no-ext-diff", cwd=root, env=env)


def fingerprint(root: Path, env: dict | None) -> str:
    digest = hashlib.sha256()
    for part in (gitcore.current_branch(root) or "", head_sha(root) or "",
                 gitcore.git("diff", "--cached", "-M", "--binary", "--no-ext-diff", cwd=root, env=env)):
        digest.update(part.encode("utf-8", errors="surrogateescape"))
        digest.update(b"\0")
    return digest.hexdigest()


def default_branch(root: Path, configured: str | None) -> str | None:
    if configured:
        return configured
    symbolic = gitcore.git("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD", cwd=root, check=False).strip()
    if symbolic:
        return symbolic.removeprefix("origin/")
    for candidate in ("main", "master"):
        if gitcore.git("rev-parse", "--verify", "--quiet", f"refs/heads/{candidate}", cwd=root, check=False).strip():
            return candidate
    return None


def branch_examples(root: Path, excluded: set[str], limit: int = 30) -> list[str]:
    refs = gitcore.git("for-each-ref", "--sort=-committerdate", "--format=%(refname)", "refs/remotes/origin",
                       "refs/heads", cwd=root, check=False).splitlines()
    names = []
    for ref in refs:
        name = ref.removeprefix("refs/remotes/origin/").removeprefix("refs/heads/")
        if name != "HEAD" and name not in excluded and name not in names:
            names.append(name)
    return names[:limit]
