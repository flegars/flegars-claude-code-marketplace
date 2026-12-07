from .review import SEVERITIES, ReviewError, _normalize, _validate_comment
from .routing import AGENTS

DECISIONS = ("keep", "downgrade", "drop")
_RANK = {severity: rank for rank, severity in enumerate(SEVERITIES)}


def _overlap(a: dict, b: dict) -> bool:
    return (a["path"], a["side"]) == (b["path"], b["side"]) \
        and a["line_start"] <= b["line_end"] and b["line_start"] <= a["line_end"]


def _collect(reviews: dict[str, dict | None], ran: list[str]) -> list[dict]:
    errors, comments = [], []
    for name in ran:
        raw = reviews.get(name)
        if not isinstance(raw, dict):
            errors.append(f"[{name}] agent-review.{name}.json manquant ou invalide")
            continue
        raw_comments = raw.get("comments") or []
        found = [f"[{name}] {e}" for i, c in enumerate(raw_comments) for e in _validate_comment(i, c)]
        errors += found
        if not found:
            for comment in raw_comments:
                normalized = _normalize(comment)
                normalized.pop("fingerprint")
                normalized["reviewer"] = AGENTS[name]
                comments.append(normalized)
    if errors:
        raise ReviewError("Review invalide :\n- " + "\n- ".join(errors))
    return comments


def _dedupe(comments: list[dict]) -> list[dict]:
    kept: list[dict] = []
    for comment in sorted(comments, key=lambda c: _RANK[c["severity"]]):
        twin = next((k for k in kept if k["category"] == comment["category"] and _overlap(k, comment)), None)
        if twin is None:
            kept.append(comment)
            continue
        twin["evidence"] += [e for e in comment["evidence"] if e not in twin["evidence"]]
        if comment["reviewer"] != twin["reviewer"]:
            twin.setdefault("also_reported_by", [])
            if comment["reviewer"] not in twin["also_reported_by"]:
                twin["also_reported_by"].append(comment["reviewer"])
    return kept


def _us_summary(reviews: dict[str, dict | None], ran: list[str], linked_items: list[dict]) -> tuple[dict, list[str]]:
    if "spec" in ran:
        us = dict((reviews["spec"].get("summary") or {}).get("us") or {})
        us["analyzed"] = True
        return us, []
    if not linked_items:
        return {"found": False}, []
    first = linked_items[0]
    us = {"found": True, "analyzed": False, "id": first.get("id"), "title": first.get("title"),
          "source": "linked_item"}
    return us, ["US rattachée non analysée : le relecteur de conformité à l'US n'a pas été lancé."]


def merge(reviews: dict[str, dict | None], ran: list[str], linked_items: list[dict]) -> dict:
    comments = _dedupe(_collect(reviews, ran))
    comments.sort(key=lambda c: (c["path"], c["line_start"], _RANK[c["severity"]]))
    for index, comment in enumerate(comments, 1):
        comment["id"] = f"c{index}"
    for comment in comments:
        others = [o["id"] for o in comments if o is not comment and _overlap(o, comment)]
        if others:
            comment["overlaps"] = others

    us, notes = _us_summary(reviews, ran, linked_items)
    claude_md = []
    for name in ran:
        summary = reviews[name].get("summary") or {}
        claude_md += [p for p in summary.get("claude_md_loaded") or [] if p not in claude_md]
        notes += [n for n in summary.get("notes") or [] if n not in notes]
    reviewers = [{"agent": AGENTS[name],
                  "comments": sum(1 for c in comments if AGENTS[name] in (c["reviewer"], *c.get("also_reported_by", [])))}
                 for name in ran]
    return {"comments": comments,
            "summary": {"us": us, "claude_md_loaded": claude_md, "notes": notes, "reviewers": reviewers}}


def to_verify(candidates: dict) -> list[str]:
    return [c["id"] for c in candidates["comments"] if c["severity"] != "question"]


def _check_verdicts(candidates: dict, verdicts: list) -> dict[str, dict]:
    by_id = {c["id"]: c for c in candidates["comments"]}
    expected = set(to_verify(candidates))
    errors, seen = [], {}
    for index, verdict in enumerate(verdicts):
        where = f"verdicts[{index}]"
        if not isinstance(verdict, dict) or not isinstance(verdict.get("id"), str) or verdict["id"] not in expected:
            errors.append(f"{where}.id doit désigner un commentaire à vérifier ({', '.join(sorted(expected)) or 'aucun'})")
            continue
        if verdict["id"] in seen:
            errors.append(f"{where} : {verdict['id']} a déjà un verdict")
        if verdict.get("decision") not in DECISIONS:
            errors.append(f"{where}.decision doit valoir {' | '.join(DECISIONS)}")
        elif verdict["decision"] != "keep" and not str(verdict.get("reason") or "").strip():
            errors.append(f"{where}.reason est obligatoire pour {verdict['decision']}")
        if verdict.get("decision") == "downgrade":
            original = by_id[verdict["id"]]["severity"]
            if verdict.get("severity") not in SEVERITIES or _RANK[verdict["severity"]] <= _RANK[original]:
                errors.append(f"{where}.severity doit être moins grave que {original}")
        seen[verdict["id"]] = verdict
    errors += [f"{missing} n'a pas de verdict" for missing in sorted(expected - set(seen))]
    if errors:
        raise ReviewError("Verdicts invalides :\n- " + "\n- ".join(errors))
    return seen


def apply_verdicts(candidates: dict, raw_verdicts: dict | None) -> dict:
    verdicts = (raw_verdicts or {}).get("verdicts") or []
    if not isinstance(verdicts, list):
        raise ReviewError("Verdicts invalides :\n- verdicts doit être une liste")
    decided = _check_verdicts(candidates, verdicts)
    kept, downgraded, dropped = [], [], []
    for candidate in candidates["comments"]:
        comment = {k: v for k, v in candidate.items() if k not in ("id", "overlaps")}
        verdict = decided.get(candidate["id"], {"decision": "keep"})
        if verdict["decision"] == "drop":
            dropped.append({"comment": comment, "reason": verdict["reason"].strip()})
            continue
        if verdict["decision"] == "downgrade":
            downgraded.append({"comment": dict(comment), "to": verdict["severity"], "reason": verdict["reason"].strip()})
            comment["severity"] = verdict["severity"]
        kept.append(comment)
    summary = dict(candidates["summary"])
    summary["verification"] = {"checked": len(decided), "kept": len(kept), "downgraded": downgraded,
                               "dropped": dropped}
    return {"comments": kept, "summary": summary}
