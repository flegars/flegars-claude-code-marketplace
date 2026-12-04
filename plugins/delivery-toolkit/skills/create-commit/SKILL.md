---
name: create-commit
description: "Committe le travail en cours aux conventions du repo : crée d'abord une branche de travail si on est sur une branche longue durée (main, master, develop, branche par défaut) — nommée selon la convention du projet (CLAUDE.md / CONTRIBUTING, regex configurée, branches existantes) —, puis crée un ou plusieurs commits selon la taille du diff et sa cohérence (un commit par changement logique, un seul si le diff est petit et homogène), avec des messages au style du repo (Conventional Commits, commitlint, langue). Ne committe que l'index s'il y a des fichiers indexés, sinon tout le working tree. Aperçu avant de committer, hooks toujours exécutés, jamais de push. Déclencher quand l'utilisateur dit : /create-commit, 'committe', 'commit mes changements', 'fais un commit', 'fais les commits', 'découpe en commits', 'crée une branche et committe', 'enregistre mon travail dans git', ou après un développement quand il faut committer avant d'ouvrir la PR."
user_invocable: true
argument-hint: "[--single] [--all|--staged] [--branch <nom>] [--dry-run] [--yes]"
---

# Create commit

Transforme les modifications en cours en une branche de travail (si besoin) et en commits lisibles, que le
reviewer pourra suivre un par un.

```
COMMIT="${CLAUDE_PLUGIN_ROOT}/scripts/commit.py"
```

## Arguments

```
/create-commit [--single] [--all|--staged] [--branch <nom>] [--dry-run] [--yes]
```

| Argument | Effet |
|---|---|
| `--single` | Un seul commit, quel que soit le diff. |
| `--all` / `--staged` | Force le périmètre : tout le working tree / seulement l'index. Sinon : l'index s'il contient quelque chose, tout le working tree sinon. |
| `--branch <nom>` | Nom de la branche à créer (vérifié, pas réinventé). |
| `--dry-run` | Valide le plan et l'affiche, sans créer ni branche ni commit. |
| `--yes` | Applique sans demander de confirmation après l'aperçu. |

Configuration (section `commit` et `insights.branch_pattern`) : `${CLAUDE_PLUGIN_ROOT}/references/config.md`.
Règles de nommage, de découpage et de rédaction :
`${CLAUDE_PLUGIN_ROOT}/skills/create-commit/references/commit-rules.md` — **les lire avant la phase 2**.

## Phase 1 — Collecte

Depuis la racine du clone :

```bash
python3 "$COMMIT" collect [--all|--staged]
```

- `ok: false` → afficher `error` et s'arrêter (rien à committer, merge ou rebase en cours…).
- Afficher chaque entrée de `messages`.
- Garder `work_dir`, `plan_file`, `patch_file`.
- **Lire `patch_file`** (le diff exact de ce qui sera committé) — par morceaux s'il est long. Le découpage et
  les messages se décident sur le contenu, pas sur les seuls noms de fichiers.

## Phase 2 — Branche

- `needs_branch: false` → rester sur `current_branch`, ne rien créer.
- `needs_branch: true` (branche longue durée ou HEAD détaché) → choisir un nom selon `commit-rules.md`
  (ou `--branch`). La branche part du HEAD courant : les modifications la suivent.

## Phase 3 — Plan de commits

Suivre `commit-rules.md` pour grouper les fichiers et rédiger les messages, puis écrire `plan_file` :

```json
{
  "branch": { "name": "feature/florian/export-csv", "create": true },
  "commits": [
    { "message": "refactor(export): extraire le formateur de dates", "files": ["src/Export/DateFormatter.php"] },
    { "message": "feat(export): ajouter l'export CSV des dossiers\n\nCorps facultatif.", "files": ["src/Export/CsvExporter.php", "tests/Export/CsvExporterTest.php"] }
  ],
  "excluded": []
}
```

- Chaque chemin de `changes` va dans **exactement un** commit, ou dans `excluded` (laissé tel quel, non
  committé) — uniquement si l'utilisateur l'a demandé ou si le fichier n'a clairement rien à faire dans un
  commit (secret, fichier local, artefact de build) : le signaler alors dans l'aperçu.
- Fichier renommé : lister le nouveau chemin seulement, l'ancien suit.
- Les commits sont appliqués dans l'ordre de la liste.
- `"branch"` omis quand `needs_branch` est faux. Rester sur une branche longue durée n'est possible que sur
  demande explicite : `"stay_on_branch": true`.

## Phase 4 — Aperçu et confirmation

Afficher :

- la branche : créée (`nom`, depuis `current_branch`) ou conservée ;
- le périmètre (`scope`) et les fichiers partiellement indexés (seule la partie indexée part) ;
- pour chaque commit : le message complet et ses fichiers (`+`/`-`) ;
- les fichiers exclus, les non suivis embarqués (`untracked: true`) ;
- en une ligne, pourquoi ce découpage (ou pourquoi un seul commit).

Sauf `--yes` ou `--dry-run`, demander confirmation (AskUserQuestion : *Committer* / *Modifier* / *Annuler*).
Sur *Modifier*, réécrire `plan_file` selon les retours et réafficher l'aperçu.

## Phase 5 — Application

```bash
python3 "$COMMIT" apply --work-dir <work_dir> [--dry-run]
```

- `ok: true`, `mode: applied` → afficher la branche (créée ou non) et la liste `sha court — sujet`. Proposer
  ensuite `/create-pull-request`.
- `mode: dry-run` → afficher le plan validé, rien n'a été modifié.
- `ok: false` avec `failed_commit` → un hook a refusé un commit : afficher `error`, les commits déjà créés,
  et rappeler que les fichiers restants sont réindexés. Corriger la cause (lint, test…) avec l'utilisateur
  puis relancer la phase 1 ; **jamais** `--no-verify`.
- « Les modifications ont changé depuis la collecte » → relancer la phase 1 et refaire le plan.
- Autre `ok: false` (fichier oublié, branche existante…) → corriger `plan_file` et relancer `apply`.

## Règles transverses

- **Langue de l'échange** : français. **Langue des commits et de la branche** : celle du repo.
- **Jamais** de push, d'amend, de rebase, de reset, de `--no-verify` : ce skill ne fait qu'ajouter des
  commits au-dessus de HEAD.
- **Rien d'inventé** : un message décrit ce que le diff fait, pas ce qu'on aurait voulu faire.
- Les commits passent par `commit.py apply` : ne jamais lancer `git add` / `git commit` à la main, le script
  garantit que les parties non indexées et les fichiers exclus restent intacts.
