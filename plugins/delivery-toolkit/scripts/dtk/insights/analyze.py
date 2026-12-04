import re
from datetime import datetime, timezone

CONVENTIONAL_COMMIT = re.compile(r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\(([^)]+)\))?!?: \S")

_CHECK_OK = {"SUCCESS", "NEUTRAL", "SKIPPED"}
_CHECK_PENDING = {"PENDING", "QUEUED", "IN_PROGRESS", "WAITING", "REQUESTED", "EXPECTED"}


def _days_since(timestamp: str | None, now: datetime) -> int | None:
    if not timestamp:
        return None
    return (now - datetime.fromisoformat(timestamp.replace("Z", "+00:00"))).days


def identity(pr: dict, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    return {
        "number": pr["number"], "title": pr["title"], "url": pr["url"], "state": pr["state"],
        "draft": pr.get("isDraft", False), "author": (pr.get("author") or {}).get("login"),
        "base": pr["baseRefName"], "head": pr["headRefName"],
        "age_days": _days_since(pr.get("createdAt"), now),
        "idle_days": _days_since(pr.get("updatedAt"), now),
        "mergeable": pr.get("mergeable"), "merge_state": pr.get("mergeStateStatus"),
        "review_decision": pr.get("reviewDecision"),
    }


def conventions(pr: dict, branch_pattern: str) -> dict:
    title = CONVENTIONAL_COMMIT.match(pr["title"])
    commits = []
    for commit in pr.get("commits") or []:
        headline = commit.get("messageHeadline") or ""
        if headline.startswith("Merge "):
            continue
        match = CONVENTIONAL_COMMIT.match(headline)
        commits.append({"oid": commit["oid"][:12], "headline": headline, "conventional": bool(match),
                        "scope": bool(match and match.group(3))})
    return {
        "branch": {"name": pr["headRefName"], "pattern": branch_pattern,
                   "follows_convention": bool(re.match(branch_pattern, pr["headRefName"]))},
        "title": {"conventional": bool(title), "scope": bool(title and title.group(3))},
        "commits": commits,
        "non_conventional_commits": [c["oid"] for c in commits if not c["conventional"]],
    }


def metadata(pr: dict, tags: list[str]) -> dict:
    return {
        "labels": [label["name"] for label in pr.get("labels") or []],
        "milestone": (pr.get("milestone") or {}).get("title"),
        "assignees": [user["login"] for user in pr.get("assignees") or []],
        "requested_reviewers": [r.get("login") or r.get("name") or r.get("slug") for r in pr.get("reviewRequests") or []],
        "linked_issues": [f"#{issue['number']} {issue.get('title', '')}".strip()
                          for issue in pr.get("closingIssuesReferences") or []],
        "size": {"files": pr.get("changedFiles"), "additions": pr.get("additions"), "deletions": pr.get("deletions")},
        "released_in_tags": tags,
    }


def checks(rollup: list[dict], required: list[str]) -> dict:
    result = {"success": [], "failure": [], "pending": [], "missing_required": []}
    seen = set()
    for check in rollup or []:
        name = check.get("name") or check.get("context") or "?"
        seen.add(name)
        state = (check.get("conclusion") or check.get("state") or check.get("status") or "").upper()
        if check.get("__typename") == "CheckRun" and (check.get("status") or "").upper() != "COMPLETED":
            state = "PENDING"
        bucket = "success" if state in _CHECK_OK else "pending" if state in _CHECK_PENDING or not state else "failure"
        result[bucket].append(name)
    result["missing_required"] = sorted(set(required) - seen)
    return result


def latest_reviews(reviews: list[dict]) -> list[dict]:
    latest: dict[str, dict] = {}
    for review in sorted(reviews, key=lambda r: r.get("submitted_at") or ""):
        login = (review.get("user") or {}).get("login")
        if not login or review.get("state") == "PENDING":
            continue
        # Un simple commentaire ne remplace pas une approbation ou une demande de changements antérieure.
        if review["state"] == "COMMENTED" and login in latest and latest[login]["state"] != "COMMENTED":
            continue
        latest[login] = {"reviewer": login, "state": review["state"], "commit": review.get("commit_id"),
                         "submitted_at": review.get("submitted_at")}
    return sorted(latest.values(), key=lambda r: r["reviewer"])


def protection_summary(branch_protection: dict | None, rules: list[dict] | None) -> dict:
    summary = {"readable": branch_protection is not None or rules is not None, "dismiss_stale_reviews": False,
               "require_last_push_approval": False, "required_approvals": 0, "required_checks": []}
    reviews = (branch_protection or {}).get("required_pull_request_reviews") or {}
    summary["dismiss_stale_reviews"] = bool(reviews.get("dismiss_stale_reviews"))
    summary["require_last_push_approval"] = bool(reviews.get("require_last_push_approval"))
    summary["required_approvals"] = reviews.get("required_approving_review_count") or 0
    status = (branch_protection or {}).get("required_status_checks") or {}
    summary["required_checks"] = list(status.get("contexts") or [])
    for rule in rules or []:
        parameters = rule.get("parameters") or {}
        if rule.get("type") == "pull_request":
            summary["dismiss_stale_reviews"] |= bool(parameters.get("dismiss_stale_reviews_on_push"))
            summary["require_last_push_approval"] |= bool(parameters.get("require_last_push_approval"))
            summary["required_approvals"] = max(summary["required_approvals"],
                                                parameters.get("required_approving_review_count") or 0)
        elif rule.get("type") == "required_status_checks":
            summary["required_checks"] += [c["context"] for c in parameters.get("required_status_checks") or []]
    summary["required_checks"] = sorted(set(summary["required_checks"]))
    return summary
