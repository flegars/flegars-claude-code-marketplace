---
name: create-pull-request
description: "Crée la Pull Request / Merge Request de la branche courante sur le remote (GitHub, Azure DevOps, GitLab), avec un titre et une description clairs qui suivent les conventions du repo quand elles existent (template de PR, CLAUDE.md / CONTRIBUTING, style des commits et des PR récentes). Rappelle dans la description toutes les issues, US, work items ou tickets mentionnés pendant le développement — dans les commits, le nom de branche ou la conversation — avec le bon mot-clé de clôture quand la PR les résout. Pousse la branche si besoin (jamais de push forcé), détecte une PR déjà ouverte, montre le titre et la description avant de créer, en draft par défaut. Déclencher quand l'utilisateur dit : /create-pull-request, 'crée la PR', 'ouvre une PR', 'ouvre la pull request', 'crée la MR', 'propose ma branche', 'pousse et ouvre la PR'."
user_invocable: true
argument-hint: "[--base <branche>] [--draft|--ready] [--platform github|ado|gitlab|local] [--dry-run] [--yes]"
---

# Create pull request

Ouvre la PR de la branche courante avec un titre et une description rédigés pour le reviewer, alignés sur
les conventions du repo, et qui n'oublient aucune issue évoquée pendant le développement.

```
PR="${CLAUDE_PLUGIN_ROOT}/scripts/pull_request.py"
```

## Arguments

```
/create-pull-request [--base <branche>] [--draft|--ready] [--platform github|ado|gitlab|local] [--dry-run] [--yes]
```

| Argument | Effet |
|---|---|
| `--base` | Branche cible. Sinon : `base` de `.claude/delivery-toolkit.json`, puis branche par défaut du remote. |
| `--draft` / `--ready` | Force le mode. Sinon : `pull_request.draft` de la configuration (**draft** par défaut). |
| `--platform` | Force la plateforme (même détection que `/review-pull-request`). |
| `--dry-run` | Rédige et affiche la commande native, sans pousser ni créer. |
| `--yes` | Crée sans demander de confirmation après l'aperçu. |

Configuration : `${CLAUDE_PLUGIN_ROOT}/references/config.md`. Règles de rédaction :
`${CLAUDE_PLUGIN_ROOT}/skills/create-pull-request/references/pr-writing-rules.md` — **les lire avant la phase 3**.

## Phase 1 — Collecte

Depuis la racine du clone :

```bash
python3 "$PR" collect [--base <branche>] [--platform <p>]
```

- `ok: false` → afficher `error` (et `auth_command` s'il est présent) puis s'arrêter.
- Afficher chaque entrée de `messages`.
- `existing_pull_request` renseigné → donner son lien et **s'arrêter** : pas de doublon. Proposer de la relire
  avec `/review-pull-request` si c'est utile.
- `push.state = divergente` → prévenir dès maintenant : la création échouera tant que la branche locale et
  `origin` n'auront pas été réconciliées (jamais de push forcé par ce skill).

Garder `work_dir`, `title_file`, `body_file`.

## Phase 2 — Conventions et issues

1. **Conventions** (champ `conventions`) :
   - `templates` : template(s) de PR du repo. S'il y en a plusieurs, choisir celui qui correspond au type de
     changement (bugfix, feature…) et dire lequel.
   - `guides` : lire les `CLAUDE.md`, `CONTRIBUTING.md`, `AGENTS.md` listés et n'en retenir que les règles sur
     les PR, les titres et les commits.
   - `base_commit_style`, `recent_pull_request_titles`, `commitlint` : convention de titre observée et langue
     du repo.
2. **Issues mentionnées** — partir de `mentions` (commits et nom de branche), puis **ajouter celles évoquées
   dans la conversation en cours** pendant le développement (ticket donné au départ, issue citée en passant,
   bug lié…) qui n'y figurent pas. Pour chacune :
   - `details.is_pull_request: true` → c'est une PR, pas une issue : la citer comme PR liée, jamais avec un
     mot-clé de clôture ;
   - `inferred: true` (numéro déduit du seul nom de branche) et `details` vide → ne la citer que si la
     conversation la confirme ;
   - `details` vide hors cas précédent → la citer telle quelle, sans inventer de titre.

## Phase 3 — Rédaction

Suivre `pr-writing-rules.md`. Écrire :

- le titre, sur une seule ligne, dans `title_file` ;
- la description en Markdown dans `body_file`.

## Phase 4 — Aperçu et confirmation

Afficher le titre, la description, la branche source → cible, le mode (draft / prête), la plateforme et si un
push sera fait (`push.state` : `absente` ou `en_avance` → push).

Sauf `--yes` ou `--dry-run`, demander confirmation (AskUserQuestion : *Créer la PR* / *Modifier* / *Annuler*).
Sur *Modifier*, appliquer les retours dans les fichiers puis réafficher l'aperçu.

## Phase 5 — Création

```bash
python3 "$PR" create --work-dir <work_dir> [--draft|--ready] [--dry-run] [--work-item <id> …]
```

- Azure DevOps : passer un `--work-item <id>` par work item cité dans la description, pour qu'ils soient liés
  nativement.
- `mode: created` → afficher le lien de la PR, le mode et si la branche a été poussée.
- `mode: dry-run` → afficher `push_command` et `request` (commande ou appel API natif), rien n'a été envoyé.
- `mode: local` → plateforme non supportée : donner les chemins des fichiers à copier.
- `ok: false` → afficher l'erreur. « De nouveaux commits sont apparus » → relancer la phase 1 et mettre la
  description à jour.

## Règles transverses

- **Langue de l'échange** : français. **Langue de la PR** : celle du repo (voir les règles de rédaction).
- **Jamais de push forcé**, jamais de création sans aperçu (hors `--yes`), jamais de doublon de PR.
- **Rien d'inventé** : ni issue, ni test exécuté, ni comportement non présent dans le diff.
- **Une PR par invocation**, pour la branche courante.
