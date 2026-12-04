import re

_CLOSING_WORD = r"(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?\s+"

_PATTERNS = [
    ("issue", re.compile(r"https?://[^\s/]+/([\w.-]+/[\w.-]+)/issues/(\d+)")),
    ("issue", re.compile(r"https?://[^\s/]+/([\w./-]+?)/-/issues/(\d+)")),
    ("work_item", re.compile(r"https?://\S+?/_workitems/edit/(\d+)")),
    ("work_item", re.compile(r"\bAB#(\d+)\b")),
    ("work_item", re.compile(r"\bUS[-_ ]?(\d{2,})\b", re.IGNORECASE)),
    ("issue", re.compile(r"\b(?:GH-|gh#)(\d+)\b", re.IGNORECASE)),
    ("issue", re.compile(r"(?<![\w/#&])([\w.-]+/[\w.-]+)?#(\d+)\b")),
    ("tracker", re.compile(r"\b([A-Z][A-Z0-9]{1,9})-(\d+)\b")),
]

# Sigles courants qui ressemblent à une clé de ticket (UTF-8, SHA-256…) sans en être.
_NOT_TRACKERS = {"UTF", "SHA", "ISO", "RFC", "HTTP", "TLS", "SSL", "MD", "AES", "RSA", "PHP", "PSR", "ES", "CVE",
                 "TCP", "UDP", "IPV", "X", "WIP", "US", "AB", "GH"}

_BRANCH_TRACKER = re.compile(r"(?:^|[/_-])([a-z][a-z0-9]{1,9})-(\d+)(?=$|[/_-])", re.IGNORECASE)
_BRANCH_NUMBER = re.compile(r"(?:^|/)(\d+)(?=[-_]|$)")


def _ref(kind: str, match: re.Match, platform: str) -> tuple[str, dict] | None:
    groups = match.groups()
    if kind == "work_item":
        number = int(groups[-1])
        return f"AB#{number}", {"kind": "work_item", "number": number}
    if kind == "tracker":
        key = groups[0].upper()
        if key in _NOT_TRACKERS:
            return None
        return f"{key}-{groups[1]}", {"kind": "tracker", "key": key, "number": int(groups[1])}
    repo, number = (groups[0], int(groups[1])) if len(groups) == 2 else (None, int(groups[0]))
    if platform == "ado" and not repo:
        # Sur Azure DevOps, `#123` dans un commit désigne un work item.
        return f"AB#{number}", {"kind": "work_item", "number": number}
    label = f"{repo}#{number}" if repo else f"#{number}"
    return label, {"kind": "issue", "repo": repo, "number": number}


def _scan(text: str, platform: str) -> list[tuple[str, dict, bool]]:
    found, taken = [], []
    for kind, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            if any(start <= match.start() < end for start, end in taken):
                continue
            ref = _ref(kind, match, platform)
            if not ref:
                continue
            taken.append(match.span())
            closing = bool(re.search(_CLOSING_WORD + r"$", text[max(0, match.start() - 20):match.start()], re.IGNORECASE))
            found.append((*ref, closing))
    return found


def _scan_branch(branch: str, platform: str) -> list[tuple[str, dict, bool]]:
    found = []
    for match in _BRANCH_TRACKER.finditer(branch):
        key = match.group(1).upper()
        if key in ("US", "AB"):
            found.append((f"AB#{int(match.group(2))}", {"kind": "work_item", "number": int(match.group(2))}, False))
        elif key not in _NOT_TRACKERS and not key.isdigit():
            found.append((f"{key}-{match.group(2)}", {"kind": "tracker", "key": key, "number": int(match.group(2))}, False))
    for match in re.finditer(r"(?:^|[/_-])us(\d{2,})(?=$|[/_-])", branch, re.IGNORECASE):
        found.append((f"AB#{int(match.group(1))}", {"kind": "work_item", "number": int(match.group(1))}, False))
    for match in _BRANCH_NUMBER.finditer(branch):
        number = int(match.group(1))
        label = f"AB#{number}" if platform == "ado" else f"#{number}"
        kind = {"kind": "work_item", "number": number} if platform == "ado" else {"kind": "issue", "repo": None, "number": number}
        found.append((label, {**kind, "inferred": True}, False))
    return found


def extract(branch: str, commits: list[dict], platform: str) -> list[dict]:
    mentions: dict[str, dict] = {}

    def add(label: str, ref: dict, closing: bool, source: str) -> None:
        entry = mentions.setdefault(label, {"ref": label, "inferred": False, **ref, "closing": False, "sources": []})
        entry["closing"] |= closing
        entry["inferred"] &= ref.get("inferred", False)
        if source not in entry["sources"]:
            entry["sources"].append(source)

    for label, ref, closing in _scan_branch(branch, platform):
        add(label, ref, closing, "branche")
    for commit in commits:
        if commit["subject"].startswith("Merge "):
            continue
        for label, ref, closing in _scan(f"{commit['subject']}\n{commit['body']}", platform):
            add(label, ref, closing, f"commit {commit['sha'][:7]}")
    return sorted(mentions.values(), key=lambda m: (m["kind"], m["ref"]))
