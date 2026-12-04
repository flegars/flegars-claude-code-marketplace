import re

DONE = {"success", "inactive"}
RUNNING = {"pending", "queued", "in_progress"}
FAILED = {"failure", "error"}

_RUN_URL = re.compile(r"/actions/runs/(\d+)")


def run_id(*urls: str | None) -> int | None:
    for url in urls:
        match = _RUN_URL.search(url or "")
        if match:
            return int(match.group(1))
    return None


def _brief(deployment: dict | None) -> dict | None:
    if not deployment:
        return None
    return {key: deployment.get(key) for key in ("id", "sha", "ref", "state", "created_at", "log_url", "environment_url")}


def from_deployments(target: str, deployments: list[dict], is_ancestor) -> dict:
    if not deployments:
        return {"status": "aucun_deploiement", "source": "deployments"}
    current_index = next((i for i, d in enumerate(deployments) if d["state"] == "success"), None)
    current = deployments[current_index] if current_index is not None else None
    result = {"source": "deployments", "current": _brief(current), "latest": _brief(deployments[0])}

    contained = {d["id"]: is_ancestor(target, d["sha"]) for d in deployments}
    if current and contained[current["id"]]:
        first = [d for d in deployments if d["state"] in DONE and contained[d["id"]]][-1]
        return {**result, "status": "deploye", "deployed_by": _brief(first), "deployed_at": first["created_at"]}

    newer = deployments[:current_index] if current_index is not None else deployments
    attempts = [d for d in newer if contained[d["id"]]]
    if attempts:
        attempt = attempts[0]
        if attempt["state"] in RUNNING:
            return {**result, "status": "en_cours", "attempt": _brief(attempt)}
        if attempt["state"] in FAILED:
            return {**result, "status": "en_echec", "attempt": _brief(attempt)}
    if current and contained[current["id"]] is None:
        return {**result, "status": "inconnu",
                "reason": f"commit déployé {current['sha'][:12]} introuvable dans le clone local"}
    older = deployments[current_index + 1:] if current_index is not None else []
    rolled_back = next((d for d in older if d["state"] in DONE and contained[d["id"]]), None)
    if rolled_back:
        return {**result, "status": "retire", "previously": _brief(rolled_back)}
    return {**result, "status": "pas_encore"}


def from_tags(target: str, tags: list[dict], is_ancestor, release_of) -> dict:
    if not tags:
        return {"status": "aucun_deploiement", "source": "tags"}
    latest = tags[0]
    result = {"source": "tags", "latest_tag": latest["name"]}
    if not is_ancestor(target, latest["sha"]):
        return {**result, "status": "pas_encore"}
    first = next(tag for tag in reversed(tags) if is_ancestor(target, tag["sha"]))
    release = release_of(first["name"])
    status = "pas_encore" if release and release.get("isDraft") else "deploye"
    return {**result, "status": status, "tag": first["name"], "deployed_at": (release or {}).get("publishedAt") or first["date"],
            "release": release}
