import re
import time
from pathlib import Path

from .diff import FileDiff
from ..git import GitError, git
from .render import age_label

_MERGE_PREFIXES = [
    re.compile(r"^Merged PR \d+:\s*", re.IGNORECASE),
    re.compile(r"^Merge pull request #\d+ from \S+\s*", re.IGNORECASE),
    re.compile(r"^Merge branch '[^']*'\s*", re.IGNORECASE),
]
_FIX_SUBJECT = re.compile(r"^(fix|hotfix|bugfix)(\([^)]*\))?!?:", re.IGNORECASE)
_FIX_BRANCH = re.compile(r"(?:from \S+/|Merge branch ')(hotfix|fix|bugfix)/", re.IGNORECASE)
_PR_REFS = [
    (re.compile(r"\(#(\d+)\)"), "PR #{}"),
    (re.compile(r"Merge pull request #(\d+)", re.IGNORECASE), "PR #{}"),
    (re.compile(r"Merged PR (\d+)", re.IGNORECASE), "PR {}"),
    (re.compile(r"!(\d+)\b"), "MR !{}"),
]
_ISSUE_REF = re.compile(r"(?<![\w(])#(\d+)\b")
_TYPE_SUBJECT = re.compile(r"^(\w+)(\([^)]*\))?!?:")
_KINDS = {"feat", "refactor", "perf", "revert"}
_OVERLAP_RANK = {"replaced": 0, "nearby": 1, "same_file": 2}
MAX_RECENT_CHANGES = 15
MAX_OTHER_FILES = 20


def _strip_merge(subject: str) -> str:
    for prefix in _MERGE_PREFIXES:
        subject = prefix.sub("", subject)
    return subject


def is_fix(subject: str) -> bool:
    if _FIX_BRANCH.search(subject):
        return True
    stripped = _strip_merge(subject)
    return bool(_FIX_SUBJECT.match(stripped)) or stripped.lower().startswith("hotfix")


def kind(subject: str) -> str:
    if is_fix(subject):
        return "fix"
    stripped = _strip_merge(subject)
    match = _TYPE_SUBJECT.match(stripped)
    if match and match.group(1).lower() in _KINDS:
        return match.group(1).lower()
    return "revert" if stripped.lower().startswith("revert") else "other"


def references(subject: str) -> str | None:
    for pattern, label in _PR_REFS:
        match = pattern.search(subject)
        if match:
            return label.format(match.group(1))
    match = _ISSUE_REF.search(subject)
    return f"#{match.group(1)}" if match else None


def _deleted_runs(diff: FileDiff) -> list[tuple[list[int], int | None]]:
    runs = []
    for hunk in diff.hunks:
        index = 0
        while index < len(hunk):
            if hunk[index].kind != "deleted":
                index += 1
                continue
            run = []
            while index < len(hunk) and hunk[index].kind == "deleted":
                run.append(hunk[index].old_line)
                index += 1
            anchor = None
            for entry in hunk[index:]:
                if entry.kind == "added":
                    anchor = entry.new_line
                    break
                if entry.kind == "context":
                    break
            runs.append((run, anchor))
    return runs


def _blame(path: str, start: int, end: int, revision: str, cwd: Path) -> dict[str, dict]:
    output = git("blame", "--porcelain", "-L", f"{start},{end}", revision, "--", path, cwd=cwd)
    commits: dict[str, dict] = {}
    current = None
    for line in output.splitlines():
        head = line.split(" ")
        if len(head) >= 3 and re.fullmatch(r"[0-9a-f]{40}", head[0]):
            current = commits.setdefault(head[0], {"sha": head[0], "lines": []})
            current["lines"].append(int(head[2]))
        elif current is not None and line.startswith("committer-time "):
            current["time"] = int(line.split(" ", 1)[1])
        elif current is not None and line.startswith("summary "):
            current["subject"] = line.split(" ", 1)[1]
    return commits


def scan(files: dict[str, FileDiff], revision: str, cwd: Path, window_days: int, now: float | None = None) -> list[dict]:
    if window_days <= 0:
        return []
    now = now if now is not None else time.time()
    threshold = now - window_days * 86400
    risks = []
    for diff in files.values():
        if not diff.old_path:
            continue
        for run, anchor in _deleted_runs(diff):
            try:
                commits = _blame(diff.old_path, min(run), max(run), revision, cwd)
            except GitError:
                continue
            fixes = [c for c in commits.values()
                     if c.get("time", 0) >= threshold and is_fix(c.get("subject", ""))]
            for commit in sorted(fixes, key=lambda c: -c["time"]):
                risks.append({
                    "path": diff.path,
                    "line": anchor if anchor is not None else min(run),
                    "side": "RIGHT" if anchor is not None else "LEFT",
                    "base_lines": [min(run), max(run)],
                    "commit": commit["sha"],
                    "subject": commit["subject"],
                    "ref": references(commit["subject"]),
                    "age_days": max(0, int((now - commit["time"]) // 86400)),
                })
    return risks


def _log(paths: list[str], revision: str, cwd: Path) -> list[dict]:
    output = git("log", "--no-merges", "--max-count=200", "--format=%x1e%H%x1f%ct%x1f%s", "--name-only",
                 revision, "--", *paths, cwd=cwd)
    commits = []
    for record in output.split("\x1e")[1:]:
        head, *names = record.strip("\n").split("\n")
        sha, timestamp, subject = head.split("\x1f", 2)
        commits.append({"sha": sha, "time": int(timestamp), "subject": subject, "paths": [n for n in names if n]})
    return commits


def _commit_files(sha: str, cwd: Path) -> list[str]:
    return [line for line in git("show", "--no-renames", "--name-only", "--format=", sha, cwd=cwd).splitlines() if line]


def recent_changes(files: dict[str, FileDiff], revision: str, cwd: Path, window_days: int,
                   now: float | None = None) -> list[dict]:
    if window_days <= 0:
        return []
    now = now if now is not None else time.time()
    threshold = now - window_days * 86400
    commits: dict[str, dict] = {}

    def entry(sha: str, subject: str, timestamp: int) -> dict:
        return commits.setdefault(sha, {"sha": sha, "subject": subject, "time": timestamp, "zones": []})

    existing = {diff.old_path: diff.path for diff in files.values() if diff.old_path}
    for diff in files.values():
        if not diff.old_path:
            continue
        for hunk in diff.hunks:
            base_lines = [line.old_line for line in hunk if line.old_line is not None]
            if not base_lines:
                continue
            replaced = {line.old_line for line in hunk if line.kind == "deleted"}
            try:
                blamed = _blame(diff.old_path, min(base_lines), max(base_lines), revision, cwd)
            except GitError:
                continue
            for commit in blamed.values():
                if commit.get("time", 0) < threshold:
                    continue
                lines = commit["lines"]
                entry(commit["sha"], commit.get("subject", ""), commit["time"])["zones"].append({
                    "path": diff.path,
                    "base_lines": [min(lines), max(lines)],
                    "overlap": "replaced" if replaced & set(lines) else "nearby",
                })
    if existing:
        try:
            logged = _log(sorted(existing), revision, cwd)
        except GitError:
            logged = []
        for commit in logged:
            if commit["time"] < threshold or commit["sha"] in commits:
                continue
            item = entry(commit["sha"], commit["subject"], commit["time"])
            item["zones"] += [{"path": existing[p], "base_lines": None, "overlap": "same_file"}
                              for p in commit["paths"] if p in existing]

    def strength(commit: dict) -> tuple[int, int]:
        return min(_OVERLAP_RANK[zone["overlap"]] for zone in commit["zones"]), -commit["time"]

    selected = sorted((c for c in commits.values() if c["zones"]), key=strength)[:MAX_RECENT_CHANGES]
    changed = set(files) | set(existing)
    result = []
    for commit in selected:
        try:
            others = [p for p in _commit_files(commit["sha"], cwd) if p not in changed]
        except GitError:
            others = []
        result.append({
            "commit": commit["sha"],
            "subject": commit["subject"],
            "ref": references(commit["subject"]),
            "kind": kind(commit["subject"]),
            "age_days": max(0, int((now - commit["time"]) // 86400)),
            "zones": commit["zones"],
            "other_files": others[:MAX_OTHER_FILES],
        })
    return result


def to_comments(risks: list[dict]) -> list[dict]:
    comments = []
    for risk in risks:
        short = risk["commit"][:7]
        origin = f"{short} ({risk['ref']})" if risk["ref"] else short
        start, end = risk["base_lines"]
        lines = f"ligne {start}" if start == end else f"lignes {start}–{end}"
        comments.append({
            "path": risk["path"],
            "line_start": risk["line"],
            "line_end": risk["line"],
            "side": risk["side"],
            "severity": "question",
            "category": "regression",
            "body": {
                "problem": f"Cette zone ({lines} avant la PR) a été modifiée {age_label(risk['age_days'])} "
                           f"par {origin}. Ce changement annule-t-il ce correctif ?",
                "justification": f"Commit {short} — « {risk['subject']} », correctif récent sur les lignes remplacées ici.",
                "proposal": "Vérifier que le comportement corrigé par ce commit est conservé (idéalement par un test), "
                            "ou expliquer dans la PR pourquoi il est volontairement modifié.",
            },
            "rule_ref": None,
            "evidence": [f"commit {risk['commit']}"],
        })
    return comments
