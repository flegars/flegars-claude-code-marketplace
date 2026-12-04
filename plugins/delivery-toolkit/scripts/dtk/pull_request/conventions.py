import re
from pathlib import Path, PurePosixPath

from .. import git as gitcore
from ..insights.analyze import CONVENTIONAL_COMMIT

MAX_TEMPLATE_CHARS = 8000

_TEMPLATE_DIRS = {
    "github": ["", ".github/", "docs/"],
    "ado": ["", ".azuredevops/", ".vsts/", "docs/"],
    "gitlab": [".gitlab/merge_request_templates/"],
}
_GUIDES = re.compile(r"^(?:\.github/|docs/)?(?:CONTRIBUTING|CLAUDE|AGENTS)(?:\.md)?$|(?:^|/)CLAUDE\.md$", re.IGNORECASE)
_COMMITLINT = re.compile(r"^(?:\.?commitlint(?:rc)?(?:\.config)?(?:\.(?:js|cjs|mjs|ts|json|ya?ml))?|\.czrc|\.cz\.toml)$")


def _is_template_for(lower: str, platform: str, target: str) -> bool:
    name = PurePosixPath(lower).name
    if platform == "gitlab":
        return lower.startswith(".gitlab/merge_request_templates/") and lower.endswith(".md")
    for prefix in _TEMPLATE_DIRS[platform]:
        if lower in (f"{prefix}pull_request_template.md", f"{prefix}pull_request_template.txt"):
            return True
        if platform == "github" and lower.startswith(f"{prefix}pull_request_template/") and name.endswith(".md"):
            return True
        if platform == "ado" and lower == f"{prefix}pull_request_template/branches/{target.lower()}.md":
            return True
    return False


def _is_template(path: str, platform: str, target: str) -> bool:
    platforms = [platform] if platform in _TEMPLATE_DIRS else list(_TEMPLATE_DIRS)
    return any(_is_template_for(path.lower(), p, target) for p in platforms)


def templates(files: list[str], platform: str, target: str, read) -> list[dict]:
    found = []
    for path in sorted(p for p in files if _is_template(p, platform, target)):
        content = read(path)
        found.append({"path": path, "content": content[:MAX_TEMPLATE_CHARS], "truncated": len(content) > MAX_TEMPLATE_CHARS})
    return found


def guides(files: list[str]) -> list[str]:
    return sorted(path for path in files if _GUIDES.search(path) and path.count("/") <= 1)


def commitlint(files: list[str]) -> list[str]:
    return sorted(path for path in files if "/" not in path and _COMMITLINT.match(path))


def commit_style(subjects: list[str]) -> dict:
    subjects = [s for s in subjects if not s.startswith(("Merge ", "Revert \""))]
    matches = [CONVENTIONAL_COMMIT.match(s) for s in subjects]
    conventional = [m for m in matches if m]
    return {
        "sampled": len(subjects),
        "conventional_ratio": round(len(conventional) / len(subjects), 2) if subjects else None,
        "scoped_ratio": round(sum(1 for m in conventional if m.group(3)) / len(conventional), 2) if conventional else None,
        "examples": subjects[:5],
    }


def collect(root: Path, platform: str, target_ref: str, target_branch: str, recent_titles: list[str]) -> dict:
    files = [line for line in gitcore.git("ls-files", cwd=root).splitlines() if line]

    def read(path: str) -> str:
        return (root / path).read_text(encoding="utf-8", errors="replace")

    subjects = gitcore.git("log", "--no-merges", "-50", "--format=%s", target_ref, cwd=root, check=False).splitlines()
    return {
        "templates": templates(files, platform, target_branch, read),
        "guides": guides(files),
        "commitlint": commitlint(files),
        "base_commit_style": commit_style(subjects),
        "recent_pull_request_titles": recent_titles,
    }
