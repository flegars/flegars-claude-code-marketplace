import copy
import json
import re
from pathlib import Path

CONFIG_RELATIVE_PATH = Path(".claude") / "delivery-toolkit.json"

DEFAULTS = {
    "platform": None,
    "host": None,
    "base": None,
    "review": {
        "regression_window_days": 14,
        "max_inline_comments": 15,
        "reviewers": ["security", "tests", "spec", "history", "migration"],
        "specialist_min_lines": 50,
        "migration": {"database": None, "large_tables": []},
    },
    "insights": {
        "sensitive_paths": [],
        "re_review_threshold_lines": 30,
        "branch_pattern": r"^(feature|feat|fix|hotfix|bugfix|chore|docs|refactor|test|ci|perf|build|release)/[^/]+/.+$",
    },
    "pull_request": {
        "draft": True,
    },
    "commit": {
        "split_threshold_lines": 200,
        "split_threshold_files": 10,
        "long_lived_branches": ["main", "master", "develop"],
    },
    "deploy": {
        "environments": [],
        "sentry": None,
    },
}

ENVIRONMENT_KEYS = {"name", "github_environment", "tag_pattern", "sentry_environment"}
SENTRY_KEYS = {"org", "project"}
MIGRATION_KEYS = {"database", "large_tables"}
LARGE_TABLE_KEYS = {"table", "rows"}


class ConfigError(Exception):
    pass


def _check_keys(raw: dict, allowed, where: str) -> None:
    unknown = sorted(set(raw) - set(allowed))
    if unknown:
        raise ConfigError(f"Clés inconnues dans {where} : {', '.join(unknown)}")


def _check_section(raw: dict, name: str) -> dict:
    section = raw.get(name, {})
    if not isinstance(section, dict):
        raise ConfigError(f"{name} doit être un objet JSON.")
    _check_keys(section, DEFAULTS[name], f"{CONFIG_RELATIVE_PATH} ({name})")
    return section


def _positive_int(section: dict, key: str) -> None:
    if key in section and (not isinstance(section[key], int) or isinstance(section[key], bool) or section[key] < 0):
        raise ConfigError(f"{key} doit être un entier positif ou nul.")


def _check_deploy(deploy: dict) -> None:
    environments = deploy.get("environments", [])
    if not isinstance(environments, list):
        raise ConfigError("deploy.environments doit être une liste.")
    for environment in environments:
        if not isinstance(environment, dict) or not isinstance(environment.get("name"), str):
            raise ConfigError("Chaque entrée de deploy.environments doit être un objet avec un `name`.")
        _check_keys(environment, ENVIRONMENT_KEYS, f"deploy.environments ({environment['name']})")
    sentry = deploy.get("sentry")
    if sentry is not None:
        if not isinstance(sentry, dict) or not SENTRY_KEYS <= set(sentry):
            raise ConfigError("deploy.sentry doit être un objet avec `org` et `project`.")
        _check_keys(sentry, SENTRY_KEYS, "deploy.sentry")


def _check_commit(commit: dict) -> None:
    for key in ("split_threshold_lines", "split_threshold_files"):
        _positive_int(commit, key)
    branches = commit.get("long_lived_branches", [])
    if not isinstance(branches, list) or not all(isinstance(b, str) and b for b in branches):
        raise ConfigError("commit.long_lived_branches doit être une liste de noms de branche.")


def _check_reviewers(review: dict) -> None:
    allowed = DEFAULTS["review"]["reviewers"]
    reviewers = review.get("reviewers", allowed)
    if not isinstance(reviewers, list) or not set(reviewers) <= set(allowed):
        raise ConfigError(f"review.reviewers doit être une liste parmi : {', '.join(allowed)}.")


def _check_migration(review: dict) -> None:
    migration = review.get("migration", {})
    if not isinstance(migration, dict):
        raise ConfigError("review.migration doit être un objet JSON.")
    _check_keys(migration, MIGRATION_KEYS, "review.migration")
    if migration.get("database") is not None and not isinstance(migration["database"], str):
        raise ConfigError("review.migration.database doit être une chaîne (ex. `postgresql 15`).")
    tables = migration.get("large_tables", [])
    if not isinstance(tables, list):
        raise ConfigError("review.migration.large_tables doit être une liste.")
    for table in tables:
        if isinstance(table, str) and table:
            continue
        if not isinstance(table, dict) or not isinstance(table.get("table"), str) or not table["table"]:
            raise ConfigError("Chaque entrée de review.migration.large_tables doit être un nom de table "
                              "ou un objet avec un `table`.")
        _check_keys(table, LARGE_TABLE_KEYS, f"review.migration.large_tables ({table['table']})")
        if not isinstance(table.get("rows", ""), str):
            raise ConfigError("review.migration.large_tables[].rows doit être une chaîne (ex. `40M`).")


def _read_raw(repo_root: Path) -> dict | None:
    path = repo_root / CONFIG_RELATIVE_PATH
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ConfigError(f"{CONFIG_RELATIVE_PATH} n'est pas un JSON valide : {error}") from error
    if not isinstance(raw, dict):
        raise ConfigError(f"{CONFIG_RELATIVE_PATH} doit contenir un objet JSON.")
    return raw


def is_configured(repo_root: Path, section: str, key: str) -> bool:
    raw = _read_raw(repo_root) or {}
    return isinstance(raw.get(section), dict) and key in raw[section]


def load_config(repo_root: Path) -> dict:
    config = copy.deepcopy(DEFAULTS)
    raw = _read_raw(repo_root)
    if raw is None:
        return config
    _check_keys(raw, DEFAULTS, str(CONFIG_RELATIVE_PATH))
    review = _check_section(raw, "review")
    for key in ("regression_window_days", "max_inline_comments", "specialist_min_lines"):
        _positive_int(review, key)
    _check_reviewers(review)
    _check_migration(review)
    insights = _check_section(raw, "insights")
    _positive_int(insights, "re_review_threshold_lines")
    if not isinstance(insights.get("sensitive_paths", []), list):
        raise ConfigError("insights.sensitive_paths doit être une liste de chemins.")
    if "branch_pattern" in insights:
        try:
            re.compile(insights["branch_pattern"])
        except (re.error, TypeError) as error:
            raise ConfigError(f"insights.branch_pattern n'est pas une regex valide : {error}") from error
    pull_request = _check_section(raw, "pull_request")
    if not isinstance(pull_request.get("draft", True), bool):
        raise ConfigError("pull_request.draft doit être un booléen.")
    deploy = _check_section(raw, "deploy")
    _check_deploy(deploy)
    commit = _check_section(raw, "commit")
    _check_commit(commit)
    for key in ("platform", "host", "base"):
        if key in raw:
            config[key] = raw[key]
    config["review"].update(review)
    config["review"]["migration"] = {**copy.deepcopy(DEFAULTS["review"]["migration"]),
                                     **review.get("migration", {})}
    config["insights"].update(insights)
    config["pull_request"].update(pull_request)
    config["deploy"].update(deploy)
    config["commit"].update(commit)
    return config
