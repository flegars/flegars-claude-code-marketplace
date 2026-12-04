import fnmatch
import re
from collections import Counter
from pathlib import Path

from .. import git as gitcore

LEVELS = ["non_necessaire", "optionnelle", "recommandee", "requise"]

_TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec)/|Test\.php$|\.(test|spec)\.[jt]sx?$|_test\.(py|go)$")
_DOC_PATH = re.compile(r"(^|/)docs?/|\.(md|rst|txt|adoc)$|(^|/)(README|CHANGELOG|LICENSE)[^/]*$", re.IGNORECASE)


def pr_patch(base_sha: str, tip_sha: str, cwd: Path) -> dict[str, Counter]:
    fork = gitcore.merge_base(base_sha, tip_sha, cwd)
    text = gitcore.git("diff", "--no-color", "--no-ext-diff", "-U0", "-M", fork, tip_sha, cwd=cwd)
    patch: dict[str, Counter] = {}
    path = None
    for line in text.splitlines():
        if line.startswith("diff --git "):
            path = None
        elif line.startswith("--- "):
            old = line[4:].strip()
            path = None if old == "/dev/null" else old[2:]
        elif line.startswith("+++ "):
            new = line[4:].strip()
            if new != "/dev/null":
                path = new[2:]
            patch.setdefault(path, Counter())
        elif path and line[:1] in "+-" and not line.startswith(("+++", "---")):
            patch[path][line] += 1
    return patch


def interdiff(before: dict[str, Counter], after: dict[str, Counter]) -> dict[str, dict]:
    changed = {}
    for path in sorted(set(before) | set(after)):
        old, new = before.get(path, Counter()), after.get(path, Counter())
        lines = sum(((new - old) + (old - new)).values())
        if lines or (path in before) != (path in after):
            changed[path] = {"lines": lines, "added_to_pr": path not in before, "removed_from_pr": path not in after}
    return changed


def classify(path: str, sensitive_paths: list[str]) -> str:
    if any(path.startswith(pattern) or fnmatch.fnmatch(path, pattern) for pattern in sensitive_paths):
        return "sensitive"
    if _TEST_PATH.search(path):
        return "test"
    if _DOC_PATH.search(path):
        return "doc"
    return "code"


def _verdict_for_delta(delta: dict[str, dict], settings: dict) -> tuple[str, list[str]]:
    if not delta:
        return "non_necessaire", ["Contenu de la PR identique à la version approuvée (rebase ou merge de la base uniquement)."]
    kinds = {path: classify(path, settings["sensitive_paths"]) for path in delta}
    total = sum(item["lines"] for item in delta.values())
    reasons = []
    sensitive = sorted(p for p, k in kinds.items() if k == "sensitive")
    new_code = sorted(p for p, k in kinds.items() if k == "code" and delta[p]["added_to_pr"])
    code_lines = sum(delta[p]["lines"] for p, k in kinds.items() if k in ("code", "sensitive"))
    if sensitive:
        reasons.append(f"Chemins sensibles modifiés : {', '.join(sensitive)}.")
    if new_code:
        reasons.append(f"Nouveaux fichiers de code dans la PR : {', '.join(new_code)}.")
    if code_lines > settings["re_review_threshold_lines"]:
        reasons.append(f"{code_lines} ligne(s) de code modifiée(s) depuis l'approbation "
                       f"(seuil : {settings['re_review_threshold_lines']}).")
    if reasons:
        return "recommandee", reasons
    scope = "tests / docs uniquement" if code_lines == 0 else f"{code_lines} ligne(s) de code, sous le seuil"
    return "optionnelle", [f"Delta limité depuis l'approbation : {total} ligne(s), {scope}."]


def assess(reviews: list[dict], head_sha: str, base_sha: str, cwd: Path, settings: dict,
           protection: dict, has_commit) -> dict:
    per_reviewer = []
    head_patch = None
    for review in reviews:
        if review["state"] not in ("APPROVED", "DISMISSED", "CHANGES_REQUESTED"):
            continue
        entry = {"reviewer": review["reviewer"], "state": review["state"], "commit": review["commit"],
                 "submitted_at": review["submitted_at"], "delta": {}}
        if review["commit"] == head_sha:
            entry["level"], entry["reasons"] = "non_necessaire", ["Dernière review faite sur le head actuel."]
            if review["state"] == "DISMISSED":
                entry["level"], entry["reasons"] = "requise", ["Approbation révoquée manuellement sur le head actuel."]
        elif not has_commit(review["commit"]):
            entry["level"] = "recommandee"
            entry["reasons"] = [f"Commit relu ({review['commit'][:12]}) introuvable (force-push ?) : delta non mesurable."]
        else:
            head_patch = head_patch if head_patch is not None else pr_patch(base_sha, head_sha, cwd)
            entry["delta"] = interdiff(pr_patch(base_sha, review["commit"], cwd), head_patch)
            entry["level"], entry["reasons"] = _verdict_for_delta(entry["delta"], settings)
            if review["state"] == "DISMISSED":
                entry["level"] = "requise"
                entry["reasons"].insert(0, "Approbation révoquée par GitHub après un push (dismiss_stale_reviews) : "
                                           "elle ne compte plus pour le merge.")
            elif review["state"] == "APPROVED" and protection.get("require_last_push_approval"):
                entry["level"] = "requise"
                entry["reasons"].insert(0, "La protection de branche exige l'approbation du dernier push.")
        if review["state"] == "CHANGES_REQUESTED" and entry["level"] != "non_necessaire":
            entry["level"] = max(entry["level"], "recommandee", key=LEVELS.index)
            entry["reasons"].insert(0, "Des commits ont suivi la demande de changements : redemander la review à ce reviewer.")
        per_reviewer.append(entry)

    if not per_reviewer:
        return {"level": "premiere_review", "reasons": ["Aucune approbation ni demande de changements : "
                                                        "la PR attend sa première review."], "per_reviewer": []}
    level = max((entry["level"] for entry in per_reviewer), key=LEVELS.index)
    reasons = [f"{entry['reviewer']} : {entry['level']}" for entry in per_reviewer if entry["level"] == level]
    return {"level": level, "reasons": reasons, "per_reviewer": per_reviewer}
