# Sources et règles de /deployment-status

## Résolution de la cible

| Argument | Commit suivi |
|---|---|
| URL ou numéro de PR | commit de merge (`mergeCommit`) ; PR non mergée → rien de déployable |
| sha, tag, branche | `repos/{owner}/{repo}/commits/{ref}` |
| rien | dernier commit de la branche par défaut |

## Environnements

Pris dans `deploy.environments` de `.claude/delivery-toolkit.json` ; sans configuration, tous les GitHub
Environments du dépôt (`repos/{owner}/{repo}/environments`), suivis par l'API Deployments.

Pour chaque environnement :

1. **GitHub Deployments** (`github_environment`) — les 20 derniers déploiements et le dernier statut de chacun.
   Le déploiement **courant** est le plus récent au statut `success`. La cible est **déployée** si elle est
   ancêtre (`git merge-base --is-ancestor`) du commit courant ; `deployed_at` est la date du plus ancien
   déploiement réussi qui la contient.
2. **Repli sur les tags** (`tag_pattern`, glob `git tag -l`) — utilisé quand l'environnement n'a aucun
   déploiement. La cible est déployée si le tag le plus récent la contient ; le premier tag qui la contient
   donne la version et la date (date de publication de la release GitHub, sinon date du tag). Release en
   **brouillon** → pas encore déployé.

## Statuts

| Statut | Signification |
|---|---|
| `deploye` | Contenue dans le déploiement courant (ou dans le tag le plus récent). |
| `en_cours` | Un déploiement plus récent que le courant la contient et n'est pas terminé. |
| `en_echec` | Le dernier déploiement qui la contient a échoué (`failure`, `error`). |
| `retire` | Elle a été déployée, puis un déploiement plus ancien a été remis en place (rollback). |
| `pas_encore` | Aucun déploiement ni tag ne la contient. |
| `aucun_deploiement` | Aucun déploiement ni tag connu pour cet environnement. |
| `inconnu` | Le commit déployé est introuvable, même après un fetch : impossible de comparer. |

## Run GitHub Actions

Extrait de l'URL de log du statut de déploiement (`/actions/runs/{id}`) : nom, conclusion, lien et jobs en échec
(`failure`, `timed_out`, `cancelled`). Absent si le déploiement n'est pas piloté par GitHub Actions.

## Verdict de santé

| Verdict | Quand |
|---|---|
| **dégradé** | Statut `en_echec`, run en échec, ou issue Sentry **nouvelle** dont la fréquence dépasse 100 événements depuis le déploiement. |
| **à surveiller** | Issues Sentry nouvelles ou régressées en plus faible volume, déploiement de moins de 30 minutes (trop tôt pour conclure), ou statut `retire`. |
| **sain** | Déployé, run réussi, aucune issue nouvelle ni régressée depuis le déploiement. |
| **inconnu** | Statut `inconnu`, ou Sentry indisponible **et** aucun run à examiner. |

Les seuils (100 événements, 30 minutes) sont des repères : les citer quand ils pèsent dans le verdict.
