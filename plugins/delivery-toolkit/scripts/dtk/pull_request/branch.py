from pathlib import Path

from .. import git as gitcore


def remote_sha(branch: str, root: Path) -> str | None:
    listed = gitcore.git("ls-remote", "--heads", "origin", f"refs/heads/{branch}", cwd=root, check=False).split()
    return listed[0] if listed else None


def push_state(branch: str, head_sha: str, root: Path) -> dict:
    remote = remote_sha(branch, root)
    if not remote:
        return {"state": "absente", "remote_sha": None}
    if remote == head_sha:
        return {"state": "a_jour", "remote_sha": remote}
    if not gitcore.has_commit(remote, root):
        gitcore.git("fetch", "--quiet", "--no-tags", "origin", f"refs/heads/{branch}", cwd=root, check=False)
    ahead = gitcore.is_ancestor(remote, head_sha, root)
    if ahead:
        return {"state": "en_avance", "remote_sha": remote}
    return {"state": "divergente" if ahead is False else "inconnue", "remote_sha": remote}


def commits(base_sha: str, head_sha: str, root: Path) -> list[dict]:
    output = gitcore.git("log", "--reverse", "--format=%H%x1f%s%x1f%b%x1e", f"{base_sha}..{head_sha}", cwd=root)
    result = []
    for record in output.split("\x1e"):
        if record.strip():
            sha, subject, body = record.strip("\n").split("\x1f", 2)
            result.append({"sha": sha, "subject": subject, "body": body.strip()})
    return result


def diff_stat(base_sha: str, head_sha: str, root: Path) -> dict:
    numstat = gitcore.git("diff", "--numstat", "-M", base_sha, head_sha, cwd=root)
    files = []
    for line in numstat.splitlines():
        added, deleted, path = line.split("\t", 2)
        files.append({"path": path, "additions": int(added) if added.isdigit() else None,
                      "deletions": int(deleted) if deleted.isdigit() else None})
    return {"files": files, "additions": sum(f["additions"] or 0 for f in files),
            "deletions": sum(f["deletions"] or 0 for f in files)}
