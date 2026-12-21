---
name: review-pull-request
description: "Review de code d'une Pull Request / Merge Request : relève des problèmes concrets en commentaires inline (sévérité, justification, proposition), poste une synthèse unique mise à jour à chaque passage, sans jamais approuver ni noter. Équipe de relecteurs lancés en parallèle selon le diff (principal toujours ; sécurité, tests, migrations de schéma et conformité à l'US quand le diff le justifie), fusion des doublons puis vérification indépendante de chaque commentaire avant publication. Applique les CLAUDE.md du repo relu, confronte le diff aux US rattachées, relève les changements qui annulent, contournent ou modifient un comportement récemment changé. GitHub (et GitHub Enterprise), Azure DevOps et GitLab via leur CLI officielle (gh, az, glab) ; mode local universel (rapport Markdown + JSON) pour toute autre plateforme ou sans authentification ; --dry-run montre le payload natif sans rien poster. Déclencher quand l'utilisateur dit : /review-pull-request, 'review cette PR', 'review cette MR', 'fais une review', 'relis ma branche', 'review en local', 'dry-run de la review', ou fournit une URL de PR GitHub / Azure DevOps ou de MR GitLab."
user_invocable: true
argument-hint: "[url|numéro|branche] [--platform github|ado|gitlab|local] [--base <branche>] [--reviewers core,security,tests,spec,history,migration] [--quick] [--dry-run] [--request-changes]"
---

# Review PR

Review de code orientée problèmes : chaque commentaire inline vise des lignes du diff, porte une sévérité
(`bloquant` | `important` | `suggestion` | `question`), une justification vérifiable et une proposition. Une
synthèse unique accompagne les commentaires. Aucune note, aucune approbation.

Architecture : un **cœur** neutre (relecteurs, vérificateur et scripts `dtk/review`) et des **adaptateurs** de
plateforme (`dtk/platforms`). Le skill ne fait qu'orchestrer : les scripts décident (relecteurs à lancer,
fusion, application des verdicts, publication), les agents relisent.

| Agent | Rôle | Lancé |
|---|---|---|
| `pr-reviewer` | Règles CLAUDE.md, duplication, réutilisation, interfaces, bugs | toujours |
| `pr-security-reviewer` | Contrôle d'accès, injection, validation, secrets, données sensibles | code ou fichier sensible dans le diff |
| `pr-test-reviewer` | Comportements sans test, tests affaiblis | test touché, ou diff de production assez gros |
| `pr-spec-reviewer` | Critères d'acceptation, périmètre de l'US | US / issue rattachée |
| `pr-history-reviewer` | Annulation, contournement, réintroduction ou propagation incomplète d'un comportement récemment changé | commit récent sur les zones ou fichiers touchés |
| `pr-migration-reviewer` | Verrous, expand/contract, perte de données, réversibilité, cohérence migration / modèle | migration, SQL de schéma, ou mapping modifié sans migration dans le diff |
| `pr-finding-verifier` | Réfute chaque commentaire avant publication | dès qu'il y a un commentaire à vérifier |

```
REVIEW="${CLAUDE_PLUGIN_ROOT}/scripts/review.py"
```

## Arguments

```
/review-pull-request [url|numéro|branche] [--platform github|ado|gitlab|local] [--base <branche>] [--reviewers core,security,tests,spec,history,migration] [--quick] [--dry-run] [--request-changes]
```

| Argument | Effet |
|---|---|
| `url` / `numéro` / `branche` | PR ou MR à relire. Omis : PR ouverte de la branche courante. |
| `--platform` | Force la plateforme. Sinon : `.claude/delivery-toolkit.json`, puis URL / remote `origin`, sinon `local`. |
| `--base` | Branche cible du mode local (défaut : branche par défaut du remote). |
| `--reviewers` | Force la liste des relecteurs (le principal est toujours inclus), sans tenir compte du diff ni de la configuration. `spec` est ignoré, avec un message, si aucune US n'est rattachée ; `history`, si aucun commit récent ne touche les fichiers modifiés. |
| `--quick` | Relecteur principal seul (plus la vérification). Une US rattachée est alors signalée comme non analysée. |
| `--dry-run` | N'écrit rien sur la plateforme : rapport local + payloads natifs qui auraient été envoyés. |
| `--request-changes` | Traduit un verdict `blocking` en statut natif « changements demandés ». Sans cette option, la review n'est **jamais** bloquante. |
| `--local` *(déprécié)* | Alias de `--platform local`. |
| `--inline` *(déprécié)* | Ignoré : publier sur la PR est le comportement par défaut. Le signaler à l'utilisateur. |

Configuration du repo relu : `${CLAUDE_PLUGIN_ROOT}/references/config.md` (section `review`).

## Phase 1 — Collecte

Depuis la racine du clone du repo relu :

```bash
python3 "$REVIEW" collect [--platform <p>] [--ref <url|numéro|branche>] [--base <branche>] [--reviewers <liste>] [--quick]
```

Le script détecte la plateforme, vérifie la CLI et son authentification, récupère la PR, calcule le diff en
local, liste les CLAUDE.md à charger, les linters configurés, les risques de régression et les changements
récents sur les zones touchées (`recent_changes`), et **choisit les
relecteurs** à lancer (`reviewers` : `name`, `agent`, `reason`, `output_file`). Il renvoie un JSON.

- `ok: false` → afficher `error` à l'utilisateur et s'arrêter.
- Afficher chaque entrée de `messages` telle quelle. Si `fallback` est renseigné, la review continue **en mode
  local** : le dire clairement, avec la commande d'authentification (`fallback.auth_command`) quand elle existe.
- Afficher les relecteurs retenus avec leur motif (`reviewers[].reason`).
- Garder `work_dir`, `context_file`, `agent_review_file` et `reviewers` pour la suite.

## Phase 2 — Relecture en parallèle

Lancer **tous** les agents de `reviewers` **dans un seul message** (un appel Agent par relecteur), pour qu'ils
tournent en parallèle. `subagent_type: delivery-toolkit:<agent>`, avec ce prompt :

> Dossier du plugin : `${CLAUDE_PLUGIN_ROOT}`.
> `context_file` : `<context_file>`.
> `output_file` : `<reviewers[i].output_file>`.
> Motif de ton lancement : `<reviewers[i].reason>`.
> Lis les références indiquées dans ta définition, puis produis ta review au format `agent-review.<relecteur>.json`.

Ne rien ajouter qui concerne la plateforme : le cœur n'en a pas besoin.

## Phase 3 — Fusion

```bash
python3 "$REVIEW" merge --work-dir <work_dir>
```

Le script valide chaque fichier, fusionne les doublons de même catégorie, numérote les candidats et écrit
`candidates.json`.

- Une erreur `agent-review.<relecteur>.json manquant` ou `Review invalide` préfixée `[<relecteur>]` : relancer
  **ce relecteur seulement**, une fois, avec la liste de ses erreurs, puis relancer `merge`.

## Phase 4 — Vérification

Si `to_verify` vaut `0`, passer directement à `apply-verdicts`. Sinon, déléguer à l'agent
`pr-finding-verifier` (`subagent_type: delivery-toolkit:pr-finding-verifier`) :

> Dossier du plugin : `${CLAUDE_PLUGIN_ROOT}`.
> `candidates_file` : `<candidates_file>`.
> `context_file` : `<context_file>`.
> `verdicts_file` : `<verdicts_file>`.
> Lis `verification.md` dans `${CLAUDE_PLUGIN_ROOT}/skills/review-pull-request/references/`, puis écris un
> verdict par candidat hors `question`.

Puis :

```bash
python3 "$REVIEW" apply-verdicts --work-dir <work_dir>
```

Si `error` commence par « Verdicts invalides », renvoyer la liste d'erreurs au vérificateur pour qu'il corrige
`<verdicts_file>`, puis relancer `apply-verdicts` une seule fois. Le script écrit `<agent_review_file>`.

## Phase 5 — Publication

```bash
python3 "$REVIEW" publish --work-dir <work_dir> [--dry-run] [--request-changes]
```

Le script valide la review, ajoute les questions de régression (sauf là où un commentaire `history` couvre déjà
les mêmes lignes), écarte les lignes hors diff vers la synthèse,
plafonne les commentaires inline (en gardant les plus sévères), retire ceux déjà postés, puis :

- **plateforme distante** : publie directement, sans confirmation préalable — une review inline et la synthèse
  (créée, ou mise à jour si elle existe déjà) ;
- **`local`** : écrit `reviews/<nom>-<horodatage>.md` et `.json` dans le repo relu ;
- **`--dry-run`** : écrit les mêmes fichiers plus `…-payload.json`, et ne fait **aucun appel d'écriture**.

Les commentaires ont déjà été validés à la fusion : une erreur « Review invalide » ici signale une anomalie du
plugin, à afficher telle quelle.

## Phase 6 — Restitution

Afficher en français, sans recopier tout le JSON :

- le mode (`posted`, `local` ou `dry-run`) et la plateforme ;
- les relecteurs lancés et le bilan de la vérification (gardés, abaissés, écartés) ;
- le verdict, le nombre de commentaires par sévérité, le nombre de commentaires postés en inline, le nombre déjà
  présents (`already_posted`) ;
- les liens (`url` de la PR) ou les chemins des fichiers écrits ;
- les `messages` (avertissements, repli de `REQUEST_CHANGES`, statut indisponible sur l'instance…) ;
- en `local` et en `--dry-run` : le contenu du rapport Markdown ; en `--dry-run`, les payloads natifs (`payloads`).

## Règles transverses

- **Langue** : tout en français.
- **Jamais d'approbation**, quel que soit le verdict.
- **Non bloquant par défaut** : seul `--request-changes` produit un statut bloquant, et seulement si le verdict
  est `blocking`.
- **Idempotence** : relancer la review sur la même PR ne reposte pas un commentaire déjà présent sur la même
  plage et met à jour la synthèse existante.
- **Aucun token** : le plugin s'appuie uniquement sur `gh`, `az` ou `glab` déjà authentifiés.
- **Une PR par invocation.**
