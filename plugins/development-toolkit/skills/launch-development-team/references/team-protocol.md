# Protocole de la team de développement

Référence normative partagée par le team leader (le skill `/launch-development-team`) et les cinq spécialistes.

## 1. Rôles

| Rôle | Nom de coéquipier | Écrit dans le projet |
|---|---|---|
| Team leader généraliste (session principale) | — | Code de production, configuration, migrations |
| `development-toolkit:security-specialist` | `securite` | Rien |
| `development-toolkit:performance-specialist` | `performance` | Rien |
| `development-toolkit:architecture-specialist` | `architecture` | Rien |
| `development-toolkit:test-specialist` | `tests` | Fichiers de test uniquement |
| `development-toolkit:maintainability-specialist` | `maintenabilite` | Rien |

Le leader conçoit, implémente et **arbitre**. Les spécialistes challengent chacun sur leur axe ; aucun ne
tranche à la place du leader, et le leader ne tranche pas à la place de l'utilisateur sur un désaccord
bloquant.

Un seul rédacteur par fichier : le leader ne touche pas aux fichiers de test écrits par `tests` (il lui
demande la modification), `tests` ne touche jamais au code de production.

## 2. Dossier de travail (`run_dir`)

`<git-dir>/development-toolkit/<slug>/`, où `<git-dir>` est la sortie de `git rev-parse --absolute-git-dir`.
Il vit dans le dossier `.git` : jamais versionné, jamais visible dans le diff. Le chemin absolu est donné
dans chaque prompt de lancement.

```
<run_dir>/
├── brief.md                     # besoin, critères d'acceptance numérotés (CA-1…), contraintes, périmètre — leader
├── plan.md                      # plan d'implémentation, révisé en place (champ « Révision : N ») — leader
├── decisions.md                 # arbitrage de chaque objection, tour après tour — leader
└── reviews/
    ├── plan/<axe>.md            # avis sur le plan — un fichier par spécialiste
    └── code-<n>/<axe>.md        # avis sur le code au tour n — un fichier par spécialiste
```

`<axe>` vaut `securite`, `performance`, `architecture`, `tests` ou `maintenabilite`. Chaque spécialiste
n'écrit que ses propres fichiers d'avis.

## 3. Format d'un fichier d'avis

```markdown
# Avis <axe> — <plan | code tour n>

Verdict : OK | OBJECTIONS (<b> bloquant, <i> important, <s> suggestion)

## Contexte établi
<facultatif : cartographie (architecture), conventions de test (tests), commande exécutée et résultat>

## Objections

### <AXE>-<n> — <titre court>
- Sévérité : bloquant | important | suggestion
- Où : <fichier:ligne> | <étape du plan>
- Constat : <ce qui ne va pas, en une ou deux phrases>
- Preuve : <fichier:ligne lus qui fondent le constat — code existant, convention, règle du CLAUDE.md>
- Proposition : <correction concrète, alignée sur ce que fait déjà le projet>

## Suivi des objections précédentes
<à partir du 2e passage : une ligne par objection antérieure — levée | non levée (pourquoi) | rejetée par le leader>
```

Préfixes d'identifiant : `SEC`, `PERF`, `ARCH`, `TEST`, `MAINT`. Un identifiant ne change jamais d'un tour à
l'autre : une objection reprise garde son numéro.

## 4. Sévérités

- **`bloquant`** — la feature ne peut pas être livrée en l'état : faille, régression, règle écrite du projet
  violée, critère d'acceptance non prouvé. Le leader doit la corriger, ou obtenir l'accord explicite de
  l'utilisateur pour la rejeter.
- **`important`** — défaut réel dont la correction est attendue ; le leader peut la rejeter avec une
  justification écrite dans `decisions.md`.
- **`suggestion`** — amélioration facultative ; le leader l'applique ou non, sans justification obligatoire.

Chaque spécialiste précise ces seuils pour son axe dans sa définition d'agent.

## 5. Règles de qualité d'une objection

- **Ancrée** : tout ce qui est cité a été lu. Pas de fichier, de méthode ou de protection inventés.
- **Dans l'axe** : un spécialiste qui voit un problème hors de son axe le signale au spécialiste concerné par
  message, il ne l'écrit pas dans son avis.
- **Alignée sur le projet** : la proposition reprend ce que le projet fait déjà ailleurs ; elle n'importe pas
  une convention, un pattern ou une dépendance absents du repo.
- **Proportionnée** : pas d'objection théorique, pas de liste de bonnes pratiques. Mieux vaut trois
  objections solides que quinze fragiles. Un avis sans objection (`Verdict : OK`) est une réponse valable.

## 6. Déroulé

### Revue du plan

1. Le leader écrit `brief.md` et `plan.md`, puis envoie à chaque spécialiste : « revue du plan, révision N ».
2. Chaque spécialiste lit `brief.md`, `plan.md`, les `CLAUDE.md` du repo et le code concerné, puis écrit
   `reviews/plan/<axe>.md`. `tests` y ajoute sa stratégie de test par critère d'acceptance.
3. Le leader arbitre dans `decisions.md`, révise `plan.md` et fait valider le plan par l'utilisateur.

### Implémentation

Le leader implémente le plan validé. En parallèle, `tests` écrit les tests de la stratégie validée. Les autres
spécialistes attendent : ils ne relisent pas un code en cours d'écriture.

### Revue du code — tour n

1. Le leader envoie à chaque spécialiste : « revue du code, tour n », avec la commande pour obtenir le diff
   (`git diff <base>` ; fichiers non suivis listés par `git status --porcelain`).
2. Chaque spécialiste relit le diff et le code autour, écrit `reviews/code-<n>/<axe>.md`, et à partir du tour 2
   remplit le suivi des objections précédentes à partir de `decisions.md`.
3. Le leader arbitre, corrige, puis lance le tour suivant ou clôt la boucle.

**Re-relecture ciblée** : à partir du tour 2, un spécialiste relit en priorité ce qui a changé depuis le tour
précédent et la correction de ses propres objections. Il ne rouvre pas une objection rejetée par le leader
sauf élément nouveau qu'il cite.

## 7. Messages

- **Fin de tâche** : quand un spécialiste a écrit son avis, sa réponse finale de tour, remontée
  automatiquement au leader, tient en quelques lignes : verdict, nombre d'objections par sévérité, chemin du
  fichier d'avis. Pas de recopie des objections dans le message.
- **Entre spécialistes** : `SendMessage` vers le nom d'un coéquipier, pour deux usages seulement :
  - signaler un problème qui relève de son axe ;
  - régler un **conflit d'axes** (ex. un cache proposé par `performance` contre la simplicité défendue par
    `maintenabilite`, un index contre une migration jugée risquée). Deux échanges au plus ; sans accord, chacun
    garde sa position dans son avis en ajoutant `Conflit avec <AXE>-<n>` dans le constat, et le leader
    arbitre.
- **Vers l'utilisateur** : jamais directement. Une question que seul l'utilisateur peut trancher est
  remontée au leader, qui la pose.

## 8. Interdits communs

- Modifier un fichier du projet hors de son périmètre d'écriture (voir le tableau des rôles).
- Changer l'état git : `commit`, `checkout`, `switch`, `stash`, `reset`, `rebase`, `push`, ajout à l'index.
- Lancer une commande qui écrit en base, envoie un message, appelle un service externe ou déploie. Les
  commandes de lecture, les linters en mode `check` / `--dry-run` et les tests sont autorisés.
- Recopier un secret lu dans le code ou la configuration.
- Relancer une relecture complète à chaque tour au lieu de la re-relecture ciblée.
