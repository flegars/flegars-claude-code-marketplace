import json
from pathlib import Path

from .. import git as gitcore
from .base import AdapterError, CommandError, json_file, run, run_json
from .github import check_gh, origin, parse_pr_url


class GitHubReader:
    def __init__(self, repo_root: Path, host: str | None = None):
        self.repo_root = repo_root
        self.host = host or "github.com"
        self._origin = None

    def check(self) -> None:
        check_gh(self.host)

    @property
    def owner_repo(self) -> str:
        if self._origin is None:
            self._origin = origin(self.repo_root)
        return f"{self._origin['owner']}/{self._origin['repo']}"

    def api(self, endpoint: str, allow_missing: bool = False):
        try:
            return run_json(["gh", "api", "--hostname", self.host, endpoint], cwd=self.repo_root)
        except CommandError as error:
            # 403 : droits insuffisants (protection de branche lisible par les admins seulement).
            if allow_missing and ("HTTP 404" in error.stderr or "HTTP 403" in error.stderr):
                return None
            raise AdapterError(f"GitHub {endpoint} : {error.stderr.strip()}") from error

    def api_list(self, endpoint: str) -> list:
        output = run(["gh", "api", "--hostname", self.host, "--paginate", endpoint, "--jq", ".[] | @json"],
                     cwd=self.repo_root)
        return [json.loads(line) for line in output.splitlines() if line.strip()]

    def graphql(self, query: str, variables: dict) -> dict:
        payload = {"query": query, "variables": variables}
        try:
            return run_json(["gh", "api", "--hostname", self.host, "graphql", "--input", json_file(payload)],
                            cwd=self.repo_root)["data"]
        except CommandError as error:
            raise AdapterError(f"GitHub GraphQL : {error.stderr.strip()}") from error

    def pull_request(self, ref: str | None, fields: str) -> dict:
        target = parse_pr_url(ref) if ref and ref.startswith("http") else None
        if target and f"{target['owner']}/{target['repo']}".lower() != self.owner_repo.lower():
            raise AdapterError(f"La PR vise {target['owner']}/{target['repo']} mais le clone courant est "
                               f"{self.owner_repo} : lance la commande depuis un clone du bon dépôt.")
        selector = str(target["number"]) if target else (ref or gitcore.current_branch(self.repo_root) or "")
        if not selector:
            raise AdapterError("HEAD détaché : précise la PR (numéro ou URL).")
        try:
            return run_json(["gh", "pr", "view", selector, "-R", f"{self.host}/{self.owner_repo}", "--json", fields],
                            cwd=self.repo_root)
        except CommandError as error:
            raise AdapterError(f"Aucune PR trouvée ({selector}) : {error.stderr.strip()}") from error

    def ensure_commit(self, sha: str) -> bool:
        if gitcore.has_commit(sha, self.repo_root):
            return True
        gitcore.git("fetch", "--quiet", "--no-tags", "origin", sha, cwd=self.repo_root, check=False)
        return gitcore.has_commit(sha, self.repo_root)

    def fetch(self, *refspecs: str) -> None:
        gitcore.git("fetch", "--quiet", "origin", *refspecs, cwd=self.repo_root, check=False)
