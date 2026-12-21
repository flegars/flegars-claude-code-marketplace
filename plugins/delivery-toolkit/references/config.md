# Configuration : `.claude/delivery-toolkit.json`

Fichier **optionnel**, placé dans le repo concerné (pas dans le plugin) et partagé par les cinq skills. Sans
lui, les valeurs par défaut s'appliquent et la plateforme est déduite du remote `origin`.

```json
{
  "platform": "github",
  "host": "github.mon-entreprise.fr",
  "base": "develop",
  "review": {
    "regression_window_days": 14,
    "max_inline_comments": 15,
    "reviewers": ["security", "tests", "spec", "history", "migration"],
    "specialist_min_lines": 50,
    "migration": {
      "database": "postgresql 15",
      "large_tables": ["audit_log", { "table": "operation", "rows": "40M" }]
    }
  },
  "insights": {
    "sensitive_paths": ["migrations/", "config/packages/security.yaml"],
    "re_review_threshold_lines": 30,
    "branch_pattern": "^(feature|fix|hotfix|chore)/[^/]+/.+$"
  },
  "pull_request": {
    "draft": true
  },
  "commit": {
    "split_threshold_lines": 200,
    "split_threshold_files": 10,
    "long_lived_branches": ["main", "master", "develop"]
  },
  "deploy": {
    "environments": [
      { "name": "recette", "github_environment": "staging" },
      { "name": "production", "github_environment": "production", "tag_pattern": "v*", "sentry_environment": "production" }
    ],
    "sentry": { "org": "mon-org", "project": "mon-api" }
  }
}
```

## Racine

| Clé | Défaut | Rôle |
|---|---|---|
| `platform` | déduite du remote | `github` \| `ado` \| `gitlab` \| `local`. Prioritaire sur la déduction depuis le remote ; `--platform` reste prioritaire sur elle. |
| `host` | déduit du remote | Domaine d'une instance auto-hébergée (GitHub Enterprise, GitLab self-managed). Nécessaire dès que le domaine n'est ni `github.com` ni `gitlab.com`. |
| `base` | branche par défaut du remote | Branche cible de `/create-pull-request` et du mode local de `/review-pull-request` (équivalent de `--base`). |

## `review` — `/review-pull-request`

| Clé | Défaut | Rôle |
|---|---|---|
| `regression_window_days` | `14` | Fenêtre de détection des correctifs et changements récents (questions de régression et `pr-history-reviewer`). `0` désactive la détection. |
| `max_inline_comments` | `15` | Plafond de commentaires inline par exécution ; le surplus va dans la synthèse. |
| `reviewers` | `["security", "tests", "spec", "history", "migration"]` | Relecteurs spécialisés autorisés sur ce repo. Le relecteur principal est toujours lancé ; un spécialiste retiré de la liste n'est jamais lancé automatiquement (`--reviewers` reste possible). `[]` revient au relecteur principal seul. Un repo qui fixe déjà cette liste sans `migration` ne reçoit pas `pr-migration-reviewer` : l'y ajouter. |
| `migration.database` | détecté | Moteur et version de la base (`mysql 8.0`, `mariadb 10.11`, `postgresql 15`), prioritaire sur la détection dans le repo. `pr-migration-reviewer` adapte son jugement des verrous ; introuvable, ses commentaires de verrou restent des `question`. |
| `migration.large_tables` | `[]` | Tables à traiter comme grosses par `pr-migration-reviewer` : nom seul ou `{ "table": …, "rows": "40M" }` (volume indicatif). Hors de cette liste, il estime la taille par heuristique et plafonne ses commentaires de verrou à `question`. |
| `specialist_min_lines` | `50` | Lignes modifiées (ajouts + suppressions) en dessous desquelles `pr-test-reviewer` n'est lancé que si un test est supprimé ou modifié. N'affecte ni la sécurité (déclenchée par le contenu du diff) ni la conformité à l'US. |

## `insights` — `/pull-request-insights`

| Clé | Défaut | Rôle |
|---|---|---|
| `sensitive_paths` | `[]` | Préfixes ou motifs glob : un changement dessus après approbation rend une nouvelle review **recommandée**. |
| `re_review_threshold_lines` | `30` | Lignes de code modifiées depuis l'approbation au-delà desquelles une nouvelle review est **recommandée**. |
| `branch_pattern` | `^(feature\|feat\|fix\|hotfix\|bugfix\|chore\|docs\|refactor\|test\|ci\|perf\|build\|release)/[^/]+/.+$` | Regex de la convention de nommage de branche (`{type}/{nom}/{description}` par défaut). Utilisée aussi par `/create-commit` pour nommer la branche, **seulement si elle est renseignée** dans ce fichier. |

## `pull_request` — `/create-pull-request`

| Clé | Défaut | Rôle |
|---|---|---|
| `draft` | `true` | Ouvre la PR en draft. `--draft` / `--ready` restent prioritaires. |

## `commit` — `/create-commit`

| Clé | Défaut | Rôle |
|---|---|---|
| `split_threshold_lines` | `200` | Lignes modifiées (ajouts + suppressions) au-delà desquelles le diff est signalé comme gros : le skill cherche alors un découpage en étapes. Un diff qui mélange plusieurs intentions est découpé quelle que soit sa taille. |
| `split_threshold_files` | `10` | Même seuil, en nombre de fichiers. |
| `long_lived_branches` | `["main", "master", "develop"]` | Branches sur lesquelles on ne committe pas directement : une branche de travail est créée d'abord. La branche par défaut du remote et `base` s'y ajoutent toujours. |

## `deploy` — `/deployment-status`

| Clé | Défaut | Rôle |
|---|---|---|
| `environments` | GitHub Environments du dépôt | Liste ordonnée (de la recette à la prod) des environnements à suivre. |
| `environments[].name` | — (obligatoire) | Nom affiché. |
| `environments[].github_environment` | — | Nom du GitHub Environment suivi par l'API Deployments. |
| `environments[].tag_pattern` | — | Glob de tags (`v*`) utilisé quand l'environnement n'a aucun déploiement GitHub. |
| `environments[].sentry_environment` | `name` | Environnement Sentry correspondant. |
| `sentry` | `null` | `{ "org", "project" }` du projet Sentry. Sans lui, le skill cherche le projet via le MCP Sentry. |

Une clé inconnue ou une valeur invalide arrête la commande avec un message explicite. Les clés à plat de la v2
(`regression_window_days`, `max_inline_comments` à la racine) sont refusées : les déplacer sous `review`.

## Ordre de détection de la plateforme

1. Option `--platform`.
2. `platform` de ce fichier.
3. URL de PR passée en argument, si son domaine est reconnu.
4. URL du remote `origin` : `github.com` → `github` ; `dev.azure.com`, `ssh.dev.azure.com`, `*.visualstudio.com`
   → `ado` ; `gitlab.com` → `gitlab`.
5. Domaine inconnu ou pas de remote : mode `local`, avec l'explication de la configuration à ajouter.

`/create-pull-request` crée la PR sur GitHub, Azure DevOps (expérimental) et GitLab (expérimental) ; en local, il
écrit seulement le titre et la description. `/pull-request-insights` et `/deployment-status` ne couvrent que GitHub pour l'instant : sur une autre plateforme, ils
s'arrêtent avec un message explicite.
