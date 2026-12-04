---
name: deployment-status
description: "Suivi et analyse de déploiement GitHub, en lecture seule : pour une PR mergée, un commit, un tag ou une branche, dit dans quels environnements le changement est déployé, en cours, en échec, retiré (rollback) ou pas encore — via les GitHub Deployments / Environments, avec repli sur les tags et releases Git — puis analyse la santé de chaque environnement déployé : run GitHub Actions et jobs en échec, et erreurs Sentry nouvelles ou régressées depuis le déploiement. Verdict par environnement : sain / à surveiller / dégradé / inconnu. Déclencher quand l'utilisateur dit : /deployment-status, 'ma PR est-elle en prod', 'où est déployée la PR', 'est-ce que c'est déployé en recette', 'suivi de déploiement', 'le déploiement s'est-il bien passé', 'analyse le déploiement', 'santé de la prod après la release'."
user_invocable: true
argument-hint: "[url|numéro de PR|sha|tag|branche]"
---

# Deployment status

Où un changement est déployé, et comment se portent les environnements où il l'est. **Lecture seule** : ne
déclenche, ne relance et n'annule aucun déploiement, ne crée ni tag ni release (pour publier une release, voir
le skill de release de l'équipe).

```
DEPLOY="${CLAUDE_PLUGIN_ROOT}/scripts/deploy.py"
```

## Arguments

```
/deployment-status [url|numéro de PR|sha|tag|branche]
```

Omis : dernier commit de la branche par défaut. Une PR non mergée n'est pas déployable : le dire et s'arrêter.
Environnements et projet Sentry (section `deploy`) : `${CLAUDE_PLUGIN_ROOT}/references/config.md`.

## Phase 1 — Collecte

Depuis la racine du clone du repo :

```bash
python3 "$DEPLOY" collect [--ref <cible>]
```

- `ok: false` → afficher `error` (et `auth_command` s'il est présent) puis s'arrêter.
- Afficher chaque entrée de `messages`. `environments` vide → expliquer comment déclarer les environnements
  (`deploy.environments`) et s'arrêter.

## Phase 2 — Santé Sentry

Lire `${CLAUDE_PLUGIN_ROOT}/skills/deployment-status/references/deploy-sources.md`.

Pour chaque environnement dont `sentry` est renseigné (statut `deploye`) :

1. **MCP Sentry disponible** (outils `sentry`) : chercher les issues de `sentry.org` / `sentry.project` dans
   `sentry.environment`, vues pour la première fois depuis `sentry.since` (nouvelles) ou passées en régression
   depuis cette date ; filtrer sur `sentry.release` quand le projet renseigne les releases. Sans `org` /
   `project` en config, identifier le projet avec l'outil de recherche du MCP à partir du nom du repo et le dire.
2. **Sinon**, CLI `sentry` ou `sentry-cli` authentifiée : même requête via l'API.
3. **Sinon** : « Sentry indisponible » pour cet environnement. Ce n'est jamais une erreur.

Garder pour chaque environnement : nombre d'issues nouvelles, régressées, et les 3 plus fréquentes (titre,
nombre d'événements, lien).

## Phase 3 — Restitution

En français, sans recopier le JSON :

1. **Cible** — PR (lien, titre) ou ref, commit (12 caractères), date du merge ou du commit.
2. **Tableau des environnements** — environnement, statut, depuis quand (`deployed_at`), par quoi (déploiement
   ou tag / release, avec lien), run associé (conclusion, lien), verdict de santé.
   Libellés de statut : `deploye` → déployé, `en_cours` → déploiement en cours, `en_echec` → déploiement en
   échec, `retire` → retiré (rollback), `pas_encore` → pas encore déployé, `aucun_deploiement` → aucun
   déploiement connu, `inconnu` → indéterminable (donner `reason`).
3. **Analyse par environnement déployé ou en échec** — verdict de santé selon les règles de
   `deploy-sources.md`, avec les faits qui le justifient : jobs en échec, issues Sentry nouvelles et régressées.
4. **Prochaine étape** — une ligne : environnement suivant à atteindre, run à regarder, ou issue Sentry à
   ouvrir en priorité.

## Règles transverses

- **Langue** : tout en français.
- **Lecture seule** sur GitHub et Sentry.
- **Faits uniquement** : une issue Sentry n'est pas attribuée au changement sans preuve (release, fichier du
  diff dans la stack trace) ; sinon dire « apparue après le déploiement ».
- **Une cible par invocation.**
