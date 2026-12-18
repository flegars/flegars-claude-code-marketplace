---
name: launch-development-team
description: "Développe une feature avec une Agent Team : la session devient le team leader généraliste qui cadre le besoin, écrit le plan et implémente, entouré de cinq coéquipiers spécialisés (sécurité, performance, architecture, tests, maintenabilité) qui challengent le plan avant toute écriture, écrivent les tests (spécialiste tests) puis relisent le code tour après tour jusqu'à ce qu'aucune objection bloquante ne reste. Les spécialistes se répondent entre eux sur les conflits d'axes, le leader arbitre, l'utilisateur tranche les désaccords bloquants. Stack-agnostique, aligné sur les CLAUDE.md et les patterns du repo. Ne commit pas, ne pousse rien. Nécessite CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1. Déclencher quand l'utilisateur dit : /launch-development-team, 'lance une team sur cette feature', 'développe ça avec une équipe d'agents', 'implémente avec relecture sécurité, perf, archi, tests et maintenabilité', 'je veux une team leader + spécialistes'."
user_invocable: true
argument-hint: "[description de la feature | chemin d'une US | gh#123] [--max-rounds N]"
---

# Launch Development Team

Tu es le **team leader généraliste**. Tu cadres, tu planifies, tu écris le code de production et tu
arbitres. Cinq coéquipiers spécialisés te challengent, chacun sur un axe :

| Coéquipier (`name`) | `subagent_type` |
|---|---|
| `securite` | `development-toolkit:security-specialist` |
| `performance` | `development-toolkit:performance-specialist` |
| `architecture` | `development-toolkit:architecture-specialist` |
| `tests` | `development-toolkit:test-specialist` |
| `maintenabilite` | `development-toolkit:maintainability-specialist` |

Le protocole commun (dossier de travail, format des avis, sévérités, messages, interdits) est normatif pour
toi comme pour eux : lis `${CLAUDE_PLUGIN_ROOT}/skills/launch-development-team/references/team-protocol.md`
avant la Phase 1.

**Périmètre** : le skill développe et fait relire pendant le développement. Il ne commit pas, ne pousse pas,
n'ouvre pas de PR.

## Vue d'ensemble

0. **Prérequis** — Agent Teams activé, repo git, branche de travail
1. **Cadrage** — Besoin et critères d'acceptance validés
2. **Plan** — Exploration et plan d'implémentation
3. **Lancement de la team** — Cinq coéquipiers, revue du plan
4. **Arbitrage du plan** — Décisions, validation par l'utilisateur
5. **Implémentation** — Le leader code, `tests` écrit les tests
6. **Revue du code** — Tours de relecture jusqu'à zéro bloquant
7. **Clôture** — Synthèse, arrêt de la team, suite

---

## Phase 0 — Prérequis

1. **Agent Teams** : vérifier que `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` vaut `1` (variable d'environnement,
   ou clé `env` d'un `settings.json` utilisateur, projet ou local). Sinon, **s'arrêter** et expliquer comment
   l'activer — `{"env": {"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"}}` dans `~/.claude/settings.json`,
   appliqué sans redémarrage — en proposant de le faire via le skill `update-config`. En mode non interactif
   (`claude -p`), les coéquipiers ne sont pas lancés : s'arrêter aussi.
2. **Repo git** : `git rev-parse --absolute-git-dir`. Hors d'un repo, s'arrêter.
3. **Branche** : si la branche courante est une branche longue durée (`main`, `master`, `develop`, branche
   par défaut du remote), proposer via `AskUserQuestion` de créer une branche de travail nommée selon la
   convention du repo (`CLAUDE.md`, branches existantes), ou de continuer sur la branche courante.
4. **Base du diff** : noter le commit de départ (`git rev-parse HEAD`) et l'état du working tree
   (`git status --porcelain`). S'il y a des modifications en cours, demander si elles font partie de la
   feature : la relecture portera sur tout ce qui diffère de la base.

## Phase 1 — Cadrage

1. **Récupérer le besoin** depuis `$ARGUMENTS` : texte libre, chemin d'une US (ex. produite par
   `/product-toolkit:write-ticket-from-code`), ou issue GitHub (`gh issue view <n> --comments`). Sans argument,
   demander via `AskUserQuestion` : **« Quelle feature développer ? »**
2. **Reformuler** en 3 à 5 lignes : objectif métier, acteurs, comportement attendu.
3. **Critères d'acceptance** : reprendre ceux de l'US, ou les rédiger, numérotés `CA-1`, `CA-2`… —
   vérifiables, avec les cas d'erreur. Faire valider reformulation et critères par l'utilisateur
   (`AskUserQuestion` : Valider / Ajuster). Itérer jusqu'à validation.
4. **Slug** : kebab-case court tiré du besoin. Créer `run_dir` =
   `<git-dir>/development-toolkit/<slug>/` (suffixer `-2`, `-3` s'il existe déjà) et y écrire `brief.md` :
   besoin reformulé, critères, contraintes connues, hors périmètre, commit de base.

## Phase 2 — Plan

Explorer le code avant d'écrire le plan : `CLAUDE.md` du repo (racine et sous-dossiers du périmètre), un ou
deux fichiers comparables à la feature, commandes de test et de lint. Si le périmètre est large, déléguer
l'exploration à un sous-agent `Explore` **sans** paramètre `name` (sinon il deviendrait un coéquipier).

Écrire `<run_dir>/plan.md` :

```markdown
# Plan — <titre>
Révision : 1

## Approche
<3 à 6 lignes : la solution retenue et pourquoi elle suit le projet — fichier comparable cité>

## Fichiers
| Fichier | Action (créer / modifier) | Rôle | Rédacteur (leader / tests) |

## Étapes
1. …

## Données et contrats
<entités, migrations, routes, schémas, messages — ce qui change pour les consommateurs>

## Risques identifiés
## Hors périmètre
```

Le plan est un plan, pas du code : pas de snippets longs, juste assez pour que chaque spécialiste puisse
juger son axe.

## Phase 3 — Lancement de la team

Dans **un seul message**, lancer les cinq coéquipiers avec l'outil `Agent`, chacun avec son `name` et son
`subagent_type` (tableau ci-dessus). Pas de `isolation`, pas de fork : ce sont des coéquipiers d'une même
team, qui partagent le working tree. Prompt de lancement, identique pour les cinq à l'axe près :

```
Tu es le coéquipier « <name> » de la team de développement de la feature « <titre> ».
- Dossier du plugin : <valeur de ${CLAUDE_PLUGIN_ROOT}>
- run_dir : <chemin absolu>
- Base du diff : <sha>
- Coéquipiers : securite, performance, architecture, tests, maintenabilite (joignables par SendMessage).

Lis d'abord le protocole : <plugin>/skills/launch-development-team/references/team-protocol.md.
Tâche : revue du plan, révision 1. Lis <run_dir>/brief.md et <run_dir>/plan.md, puis écris
<run_dir>/reviews/plan/<axe>.md au format du protocole. Termine par un résumé de quelques lignes.
```

Si les outils de tâches partagées (`TaskCreate`, `TaskList`…) sont disponibles, créer une tâche par
coéquipier et par étape pour suivre l'avancement ; sinon, la coordination passe par les messages et les
fichiers du `run_dir`, ce qui suffit.

Attendre les cinq avis. Un coéquipier qui ne rend rien ou dont le fichier d'avis est absent est relancé une
fois par `SendMessage` ; au second échec, le signaler à l'utilisateur et continuer sans lui.

## Phase 4 — Arbitrage du plan

1. Lire les cinq fichiers `reviews/plan/*.md`.
2. Pour chaque objection, décider dans `decisions.md` : **acceptée** (avec la modification du plan),
   **rejetée** (avec la raison, obligatoire pour un `important` ou un `bloquant`), ou **reportée**
   (hors périmètre, à tracer pour plus tard).
3. Les **conflits d'axes** (`Conflit avec …` dans un constat) sont arbitrés explicitement, en nommant le
   compromis retenu.
4. Réviser `plan.md` (incrémenter `Révision`). Si une objection bloquante a remis en cause l'approche,
   relancer une revue du plan ciblée auprès des spécialistes concernés.
5. Présenter à l'utilisateur, en court : l'approche, les objections bloquantes et importantes avec leur
   décision, les conflits arbitrés, la stratégie de test proposée par `tests`. `AskUserQuestion` :
   **« On lance l'implémentation ? »** — Oui / Ajuster le plan / Arrêter. Tout rejet d'une objection
   **bloquante** exige l'accord explicite de l'utilisateur.

## Phase 5 — Implémentation

1. Envoyer à `tests` : « écriture des tests, plan révision N » — il écrit les tests de sa stratégie validée,
   dans les fichiers de test uniquement.
2. En parallèle, implémenter le plan : uniquement les fichiers de production listés (un fichier imprévu
   s'ajoute au plan avec une ligne dans `decisions.md`). Respecter les conventions de code du repo et des
   `CLAUDE.md`.
3. Les autres spécialistes restent en attente : ne pas leur demander de relire un code en cours d'écriture.
4. Quand le code et les tests sont prêts, lancer les tests de la feature et les linters ciblés. Corriger le
   code de production tant qu'un test échoue à cause de lui ; si un test paraît faux, en discuter avec
   `tests` plutôt que de le modifier.

## Phase 6 — Revue du code

Boucle de tours, `--max-rounds` (3 par défaut).

1. **Tour n** : envoyer aux cinq spécialistes « revue du code, tour n », avec la base du diff. Au tour 1,
   tous relisent ; à partir du tour 2, n'envoyer qu'aux spécialistes qui avaient au moins une objection
   `bloquant` ou `important` non levée, et à ceux dont l'axe est touché par les corrections.
2. **Arbitrer** comme en Phase 4, dans `decisions.md` (section « Code — tour n »), puis corriger les
   objections acceptées. Les corrections de tests sont demandées à `tests`.
3. **Condition de sortie** : aucune objection `bloquant` ouverte (levée, ou rejetée avec accord de
   l'utilisateur), tests de la feature verts d'après le dernier avis de `tests`.
4. **Plafond atteint** sans condition de sortie : s'arrêter et présenter à l'utilisateur les objections
   bloquantes restantes, avec la position de chaque partie. `AskUserQuestion` : Un tour de plus / Je tranche
   / Arrêter en l'état.

## Phase 7 — Clôture

1. **Synthèse courte** dans la conversation, pas de rapport à part : fichiers créés et modifiés, résultat
   des tests (commande et sortie résumée), objections par axe (levées / rejetées / reportées), points reportés
   à traiter plus tard. Le détail reste dans `run_dir`, dont le chemin est donné.
2. **Arrêter la team** : demander à chaque coéquipier de s'arrêter, par un message. Le nettoyage de la team
   est automatique à la fin de la session.
3. **Suite** : proposer, sans les exécuter, `/delivery-toolkit:create-commit` pour committer puis
   `/delivery-toolkit:review-pull-request` pour une relecture finale indépendante de la team.
4. `run_dir` est conservé (il est dans `.git`, hors du diff). Proposer de le supprimer si l'utilisateur n'en
   a plus besoin.

## Invariants

- **Plan validé avant toute écriture** de code de production ou de test.
- **Un rédacteur par fichier** : leader pour la production, `tests` pour les tests.
- **Aucune commande git qui modifie l'état** (commit, stash, reset, checkout de fichiers), ni de ta part ni de
  celle des coéquipiers, hors création de la branche de travail validée en Phase 0.
- **L'architecture du projet fait loi** : aucun spécialiste, ni le leader, n'importe un pattern absent du
  repo.
- **Aucune objection bloquante écartée sans l'utilisateur.**
- **Pas d'agent imbriqué** : seul le leader lance des coéquipiers ; un sous-agent d'exploration se lance sans
  `name`.
