import re
from fnmatch import fnmatch
from pathlib import PurePosixPath

from .diff import FileDiff, strip_prefix

AGENTS = {
    "core": "pr-reviewer",
    "security": "pr-security-reviewer",
    "tests": "pr-test-reviewer",
    "spec": "pr-spec-reviewer",
    "history": "pr-history-reviewer",
    "migration": "pr-migration-reviewer",
}
SPECIALISTS = ("security", "tests", "spec", "history", "migration")

CONFIG_EXTENSIONS = {".yaml", ".yml", ".xml", ".neon", ".toml", ".ini", ".conf"}
CODE_EXTENSIONS = {".php", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".py", ".go", ".rb", ".java",
                   ".kt", ".cs", ".swift", ".rs", ".scala"}

_TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|specs)/|(Test|Tests|TestCase)\.php$|\.(test|spec)\.[jt]sx?$"
                        r"|(^|/)test_[^/]+\.py$|_test\.(py|go)$|Test\.(java|kt|cs)$")

_SECURITY_PATH = re.compile(r"controller|security|voter|auth|firewall|login|password|token|permission|acl|upload"
                            r"|download|webhook|crypt", re.IGNORECASE)

# Signaux recherchés dans les seules lignes ajoutées : une ligne supprimée n'expose plus rien.
_SECURITY_CODE = re.compile(
    r"->(query|executeQuery|executeStatement|createNativeQuery|prepare)\s*\("
    r"|\b(SELECT|INSERT\s+INTO|UPDATE|DELETE\s+FROM)\b.*\b(FROM|SET|WHERE|VALUES)\b"
    r"|\$_(GET|POST|REQUEST|COOKIE|FILES|SERVER)\b|\$request->(get|query|request|files)\b"
    r"|\b(shell_exec|exec|system|passthru|proc_open|popen|eval|unserialize)\s*\("
    r"|dangerouslySetInnerHTML|\.innerHTML\s*=|v-html"
    r"|\b(file_get_contents|fopen|move_uploaded_file|readfile)\s*\("
    r"|HttpClient|->request\s*\(\s*['\"](GET|POST|PUT|PATCH|DELETE)|\bfetch\s*\(|\baxios\b"
    r"|#\[IsGranted|isGranted\s*\(|denyAccessUnlessGranted|@Security|#\[Security"
    r"|(password|secret|api[_-]?key|private[_-]?key|token)\s*[=:]",
    re.IGNORECASE)

_MIGRATION_PATH = re.compile(r"(^|/)(migrations?|db/migrate|resources/db)/|\.sql$"
                             r"|(^|/)changelog[^/]*\.(xml|ya?ml|json)$", re.IGNORECASE)

# Le DDL n'est cherché que dans les lignes ajoutées, ancré sur un contexte de schéma : `$table->` seul est trop large.
_SCHEMA_CODE = re.compile(
    r"\b(CREATE|ALTER|DROP)\s+TABLE\b|\bCREATE\s+(UNIQUE\s+)?INDEX\b|\bDROP\s+INDEX\b|\bRENAME\s+COLUMN\b"
    r"|Schema::(create|table|drop|rename)\b|\bextends\s+(AbstractMigration|Migration)\b",
    re.IGNORECASE)

_MAPPING_PATH = re.compile(r"\.orm\.(xml|ya?ml)$|(^|/)schema\.(xml|prisma)$")

# Une colonne retirée du modèle compte autant qu'une colonne ajoutée : lignes ajoutées et supprimées.
_MAPPING_CODE = re.compile(
    r"[#@]\[?ORM\\(Column|Table|Index|UniqueConstraint|JoinColumn|JoinTable|Id|ManyToOne|OneToMany|ManyToMany"
    r"|OneToOne|Embedded)\b|@(Column|Table|JoinColumn)\s*\(")


def is_test(path: str) -> bool:
    return bool(_TEST_PATH.search(path))


def is_code(path: str) -> bool:
    return PurePosixPath(path).suffix in CODE_EXTENSIONS


def _is_sensitive_file(path: str) -> bool:
    name = PurePosixPath(path).name
    if name.startswith(".env"):
        return True
    return (is_code(path) or PurePosixPath(path).suffix in CONFIG_EXTENSIONS) and bool(_SECURITY_PATH.search(path))


def changed_lines(files: dict[str, FileDiff]) -> int:
    return sum(1 for diff in files.values() for hunk in diff.hunks for line in hunk if line.kind != "context")


def _added_lines(diff_text: str) -> dict[str, list[str]]:
    added: dict[str, list[str]] = {}
    current = None
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            current = strip_prefix(line[4:])
        elif line.startswith("+") and current is not None:
            added.setdefault(current, []).append(line[1:])
    return added


def _touched_lines(diff_text: str) -> dict[str, list[str]]:
    touched: dict[str, list[str]] = {}
    current = old = None
    for line in diff_text.splitlines():
        if line.startswith("--- "):
            old = strip_prefix(line[4:])
        elif line.startswith("+++ "):
            # Fichier supprimé : `+++ /dev/null`, ses lignes appartiennent au chemin d'origine.
            current = strip_prefix(line[4:]) or old
        elif line[:1] in ("+", "-") and current is not None:
            touched.setdefault(current, []).append(line[1:])
    return touched


def _migration_reason(files: dict[str, FileDiff], diff_text: str) -> str | None:
    files = {p: d for p, d in files.items() if not is_test(p)}
    migrations = sorted(p for p in files if _MIGRATION_PATH.search(p))
    if migrations:
        return f"migration modifiée : {migrations[0]}"
    added = _added_lines(diff_text)
    for path in sorted(p for p in files if is_code(p)):
        if any(_SCHEMA_CODE.search(line) for line in added.get(path, [])):
            return f"SQL de schéma ajouté dans {path}"
    touched = _touched_lines(diff_text)
    for path in sorted(files):
        mapped = is_code(path) and any(_MAPPING_CODE.search(line) for line in touched.get(path, []))
        if mapped or _MAPPING_PATH.search(path):
            return f"mapping modifié sans migration : {path}"
    return None


def _security_reason(files: dict[str, FileDiff], diff_text: str, sensitive_paths: list[str]) -> str | None:
    for path in sorted(files):
        if any(path.startswith(p) or fnmatch(path, p) for p in sensitive_paths):
            return f"chemin sensible configuré : {path}"
        if _is_sensitive_file(path):
            return f"fichier sensible : {path}"
    added = _added_lines(diff_text)
    for path in sorted(p for p in files if is_code(p)):
        for line in added.get(path, []):
            if _SECURITY_CODE.search(line):
                return f"code sensible ajouté dans {path}"
    return None


def _tests_reason(files: dict[str, FileDiff], size: int, min_lines: int) -> str | None:
    weakened = sorted(p for p, d in files.items()
                      if is_test(p) and any(line.kind == "deleted" for line in d.left.values()))
    if weakened:
        return f"test supprimé ou modifié : {weakened[0]}"
    production = sorted(p for p in files if is_code(p) and not is_test(p))
    if production and size >= min_lines:
        return f"{len(production)} fichier(s) de production, {size} lignes modifiées"
    return None


def _has_material(name: str, context: dict) -> bool:
    if name == "spec":
        return bool(context.get("linked_items"))
    if name == "history":
        return bool(context.get("recent_changes"))
    return True


def _history_reason(recent: list[dict]) -> str:
    overlaps = {zone["overlap"] for change in recent for zone in change["zones"]}
    where = "lignes remplacées" if "replaced" in overlaps else "zones voisines" if "nearby" in overlaps \
        else "mêmes fichiers"
    return f"{len(recent)} commit(s) récent(s) sur les {where}"


def select(files: dict[str, FileDiff], context: dict, config: dict, forced: list[str] | None = None) -> list[dict]:
    if forced is not None:
        # pr-spec-reviewer sans US rattachée, ou pr-history-reviewer sans changement récent, n'aurait rien à relire.
        names = ["core", *[name for name in SPECIALISTS
                           if name in forced and _has_material(name, context)]]
        return [{"name": name, "agent": AGENTS[name], "reason": "demandé explicitement"} for name in names]

    review = config["review"]
    enabled = set(review["reviewers"])
    size = changed_lines(files)
    reasons = {"core": "toujours lancé"}
    if "spec" in enabled and context.get("linked_items"):
        reasons["spec"] = f"{len(context['linked_items'])} US / issue(s) rattachée(s)"
    if "security" in enabled:
        reason = _security_reason(files, context["diff"], config["insights"]["sensitive_paths"])
        if reason:
            reasons["security"] = reason
    if "tests" in enabled:
        reason = _tests_reason(files, size, review["specialist_min_lines"])
        if reason:
            reasons["tests"] = reason
    if "history" in enabled and context.get("recent_changes"):
        reasons["history"] = _history_reason(context["recent_changes"])
    if "migration" in enabled:
        reason = _migration_reason(files, context["diff"])
        if reason:
            reasons["migration"] = reason
    return [{"name": name, "agent": AGENTS[name], "reason": reasons[name]} for name in AGENTS if name in reasons]
