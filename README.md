# flegars-claude-code-marketplace

Marketplace personnelle de plugins [Claude Code](https://claude.com/claude-code).

## Installation

Ajouter la marketplace dans Claude Code :

```bash
/plugin marketplace add legars-florian/flegars-claude-code-marketplace
```

> Remplacer par l'URL ou le chemin local effectif si la marketplace n'est pas (encore) publiée sur GitHub :
>
> ```bash
> /plugin marketplace add /Users/florian/projects/perso/flegars-claude-code-marketplace
> ```

Puis installer un plugin :

```bash
/plugin install <nom-du-plugin>@flegars-perso-marketplace
```

## Plugins disponibles

### [`product-toolkit`](./plugins/product-toolkit)

> Boîte à outils produit, de la spec au plan de travail : tickets standardisés — User Story, bug ou task — rédigés depuis la codebase **ou** un brief externe et challengés par un agent contradicteur, découpage fonctionnel d'une US par critère d'acceptance enregistrable dans Azure DevOps, et découpage technique en tasks par couche (back, front, infra, data, QA).

> ⚠️ **Migration** — Ce plugin regroupe les anciens plugins `spec-writer` (lui-même ex-`us-writer`) et `us-developer` (noms de skills et d'agents inchangés lors du regroupement). Les désinstaller (`/plugin uninstall spec-writer@flegars-perso-marketplace`, `/plugin uninstall us-developer@flegars-perso-marketplace`), puis `/plugin install product-toolkit@flegars-perso-marketplace`. Les commandes complètes sont préfixées : `/product-toolkit:write-ticket-from-code`, `/product-toolkit:split-us-by-criteria`, etc.

> ⚠️ **v2.0.0** — Le skill `/develop-us` et ses agents `us-analyst` / `us-reviewer` ont été retirés du plugin.

> ⚠️ **v3.0.0 — renommage.** Les skills de rédaction ne produisent plus seulement des US : `/write-us-from-code` devient `/write-ticket-from-code`, `/write-us-from-brief` devient `/write-ticket-from-brief`, et leurs agents `us-writer` / `us-drafter` deviennent `ticket-writer` / `ticket-drafter`. Les anciens noms ne sont plus reconnus.

**À quoi ça sert** — Couvrir le cycle produit de bout en bout : transformer un besoin, un défaut ou un travail technique en ticket complet — User Story, bug ou task, chacun structuré selon **sa** grille figée et challengé avant livraison —, puis le décomposer en plan de travail (fonctionnellement ou par couche technique). Quatre points d'entrée selon l'étape :

- **Avec le code** (`/write-ticket-from-code`) — Rédiger une US (forward ou reverse), un bug (localisé dans le code, cause probable, occurrences sœurs) ou une task, ancré dans la codebase courante.
- **Sans le code** (`/write-ticket-from-brief`) — Rédiger une US, un bug ou une task à partir d'un brief externe (recueil de besoin, signalement du support, maquette, fichier, doc). Pensé pour **Claude cowork** ou le cadrage amont, quand aucun repo n'est monté.
- **Découpage fonctionnel** (`/split-us-by-criteria`) — Décomposer une US déjà rédigée en tasks atomiques rattachées à ses critères d'acceptance, et **proposer systématiquement de les créer dans Azure DevOps**, rattachées à l'US parente.
- **Découpage technique** (`/split-spec-by-layer`) — Décomposer une US **ou une spec libre** (spec technique, brief, epic) en tasks **par couche** (`BACK`, `FRONT`, `INFRA`, `DATA`, `QA`), articulées entre elles par des contrats d'interface explicites.

Chaque artefact suit un template figé — US, bug, task (autonome ou issue d'un découpage fonctionnel), task technique — pour garantir cohérence et exhaustivité d'un artefact à l'autre.

**Ce que ça apporte :**

- **Slash command `/write-ticket-from-code`** — US, bug ou task ancré dans le code. Flow en 5 phases :
  1. **Cadrage** — Type de ticket (déduit de l'argument ou demandé), reformulation du besoin ; choix forward / reverse pour une US, recueil de l'environnement et des preuves pour un bug, ticket parent éventuel pour une task
  2. **Exploration codebase** — Identification des fichiers, endpoints, entités et events concernés ; pour un bug, chemin d'exécution jusqu'à l'endroit où l'état invalide est produit (sans rien corriger)
  3. **Rédaction** — Délégation à l'agent `ticket-writer` avec le contexte collecté
  4. **Challenge** — Relecture par l'agent `ticket-challenger`, correction des objections bloquantes par le rédacteur (deux tours au maximum, puis arbitrage de l'utilisateur)
  5. **Sortie** — Écriture dans `docs/user-stories/US-…`, `docs/bugs/BUG-…` ou `docs/tasks/TASK-<domaine>-<slug>.md`, rendu inline, ou les deux
- **Slash command `/write-ticket-from-brief`** — US, bug ou task à partir d'un brief, **sans accès à la codebase**. Flow en 5 phases :
  1. **Cadrage** — Type de ticket et reformulation du besoin (pas de forward / reverse : une US est toujours prospective)
  2. **Acquisition & lecture des sources** — Texte collé inline (recueil de besoin, signalement du support), description de maquette / UI, fichier local (`.md` / `.txt` / `.pdf`), URL de doc externe (Notion, Confluence…) récupérée via `WebFetch`, ou un **ancien ticket à mettre à jour** (réécrit intégralement au format figé). Argument passé au slash command (`$ARGUMENTS`) auto-détecté : chemin / URL / texte
  3. **Rédaction** — Délégation à l'agent `ticket-drafter` avec la synthèse des sources
  4. **Challenge** — Relecture par l'agent `ticket-challenger`, confrontée aux seules sources fournies
  5. **Sortie** — Écriture sous `docs/` selon le type, rendu inline (défaut en cowork), ou les deux
- **Slash command `/split-us-by-criteria`** — Découpe fonctionnellement une US **déjà rédigée** en tasks, puis propose systématiquement de les enregistrer dans Azure DevOps. Flow en 4 phases :
  1. **Acquisition & cadrage** — Récupération de l'US depuis un work item Azure DevOps (`az boards work-item show`), une PR / issue GitHub (`gh`), ou un fichier `.md` local (fallback) ; choix du mode de découpage (fonctionnel pur / ancré codebase)
  2. **Découpage** — Délégation à l'agent `criteria-splitter` qui produit une liste ordonnée de tasks
  3. **Validation** — Présentation et ajustement du découpage (fusionner, scinder, réordonner, ré-estimer)
  4. **Enregistrement Azure DevOps** — Création des tasks via `az boards work-item create` (org `INTERINVEST`) et rattachement à l'US parente via `relation add --relation-type parent`, avec **garde-fou de confirmation** avant toute écriture (seul skill mutant de la marketplace)
- **Slash command `/split-spec-by-layer`** — Découpe une US ou une spec libre en tasks techniques par couche. **Lecture seule** côté Azure DevOps / GitHub. Flow en 4 phases :
  1. **Acquisition & cadrage** — Source auto-détectée (work item Azure DevOps, issue / PR GitHub, fichier `.md`, texte collé) et qualifiée US ou spec libre ; choix du mode (spec pure / ancré codebase), des couches actives et de l'unité d'estimation (heures / story points)
  2. **Découpage** — Délégation à l'agent `layer-splitter`
  3. **Validation** — Tableau récapitulatif, ordre d'implémentation, matrice de couverture et totaux par couche ; ajustements (fusionner, scinder, changer de couche, ré-estimer, revoir un contrat)
  4. **Sortie** — Rendu inline, fichier `docs/specs/<slug>-tech-tasks.md` (jamais d'écrasement silencieux), ou les deux
- **Agent `ticket-writer`** — Product Owner senior virtuel qui **lit la codebase** avant d'écrire (jamais de comportement supposé), suit à la lettre le template du type de ticket, marque toute hypothèse `[HYPOTHÈSE]` et liste les questions ouvertes. Pour un bug, décrit le défaut et sa cause probable sans le corriger.
- **Agent `ticket-drafter`** — Le pendant « sans code » : même rigueur, mais rédige à partir des seules sources fournies. Ne présume jamais d'un comportement système que le brief n'affirme pas ; le moindre trou du brief devient une question ouverte plutôt qu'une invention.
- **Agent `ticket-challenger`** — Contradicteur en lecture seule qui lit le ticket comme le développeur, le testeur et le PO qui devront s'en servir : bon type de ticket, conformité au template, ambiguïtés, critères non testables, cas oubliés, hypothèses présentées comme des faits, incohérences internes, atomicité. En mode codebase, ouvre chaque `fichier:ligne` cité pour vérifier qu'il dit ce que le ticket affirme. Rend un verdict `PRÊT` / `À RETRAVAILLER` et des objections `BLOQUANT` / `SUGGESTION`, chacune avec citation et proposition.
- **Agent `criteria-splitter`** — Découpe une US validée en tasks atomiques : couverture intégrale des critères d'acceptance (aucun critère orphelin), dépendances et ordre d'implémentation explicites, estimation par task, et mapping vers les fichiers du code en mode ancré codebase.
- **Agent `layer-splitter`** — Lead technique full-stack virtuel : une seule couche par task, contrats d'interface (API, event, schéma, configuration) définis une seule fois dans la task productrice et référencés par les consommatrices, ordre `DATA → BACK → FRONT` avec `INFRA` en parallèle et `QA` en dernier, stack réelle détectée en mode ancré codebase (jamais de chemin inventé).
- **Template d'US figé (partagé par les deux commandes de rédaction)** — Structure imposée : Titre `[Domaine] Verbe + Complément` / Description En tant que… / Contexte & Règles métier (avec, selon l'origine, un sous-bloc « Comportement actuel observé dans la codebase » **ou** « Sources analysées ») / Critères d'acceptance Gherkin (nominal + alternatifs + erreurs + bords) / Spécifications techniques / Maquettes / Dépendances / Scope IN-OUT / Estimation en story points / Questions ouvertes.
- **Template de bug figé (partagé par les deux commandes de rédaction)** — Structure imposée : Titre `[Domaine] Symptôme + condition` / Constat / Environnement / Étapes de reproduction (avec reproductibilité) / Résultat observé / Résultat attendu (avec la source de la règle) / Impact & sévérité (`Bloquant` / `Majeur` / `Mineur` / `Cosmétique`, définis) / Preuves / Analyse (« Localisation dans la codebase » **ou** « Sources analysées ») / Critères d'acceptance du correctif en Gherkin (reproduction + non-régression) / Périmètre du correctif / Estimation / Questions ouvertes.
- **Template de task fonctionnelle figé** — Structure imposée pour chaque task issue du découpage : Titre `[Domaine] Verbe court` / Description / Definition of Done (checklist) / Critères d'acceptance couverts / Fichiers concernés (mode ancré codebase) / Dépendances / Estimation.
- **Template de task autonome** — Une task rédigée directement reprend **le bloc de task du template fonctionnel**, par référence et sans copie, pour garder une seule définition de la task dans le plugin. Seules adaptations : pas de numéro, une section Contexte en tête, un ticket parent optionnel, des Questions ouvertes en fin.
- **Template de task technique figé** — Référentiel **fermé** de 5 couches (`BACK` / `FRONT` / `INFRA` / `DATA` / `QA`) avec règles de frontière (tests unitaires dans la couche de dev, migration en `DATA`, déclaration de flag en `INFRA`…) et **socle de Definition of Done par couche**. En-tête imposé : source / stack / exigences recensées (Gherkin ou `EX-XX`) / tableau récapitulatif / ordre et lots parallélisables / matrice de couverture / totaux. Bloc de task imposé : Titre `[COUCHE][Domaine] Verbe + complément` / Objectif & périmètre IN-OUT / Exigences couvertes / Contrat d'interface / Détails d'implémentation / Definition of Done (socle + spécifique) / Dépendances / Estimation / Risques.

**Quand l'utiliser** — `/write-ticket-from-code` avant de démarrer une feature sur un repo existant, pour rattraper la doc d'une feature en place, pour transformer un bug constaté en ticket localisé dans le code, ou pour cadrer une task technique. `/write-ticket-from-brief` en amont (PO/PM sans code sous la main), en Claude cowork, pour formaliser une maquette / un compte-rendu de réunion en spec, ou pour mettre en forme un signalement du support. `/split-us-by-criteria` une fois l'US validée, pour la transformer en plan de travail fonctionnel et créer les tasks dans Azure DevOps. `/split-spec-by-layer` pour préparer la répartition entre développeurs back, front, data, ops et QA, à partir d'une US ou d'une spec technique.

### [`delivery-toolkit`](./plugins/delivery-toolkit)

> Boîte à outils de livraison d'une PR, du premier commit au déploiement : branche de travail et commits découpés aux conventions du repo, création de la PR aux conventions du repo, review de code en commentaires inline, fiche d'état de la PR avec verdict « faut-il redemander une review ? », puis suivi et analyse du déploiement dans chaque environnement.

> ⚠️ **v3.0.0 — renommage.** Ce plugin s'appelait `pr-reviewer`. Le désinstaller (`/plugin uninstall pr-reviewer@flegars-perso-marketplace`), puis `/plugin install delivery-toolkit@flegars-perso-marketplace`. La configuration devient `.claude/delivery-toolkit.json` (organisée en sections) et le marqueur des commentaires change : une PR déjà relue en v2 recevra de nouveaux commentaires au prochain passage. Détail dans la [migration depuis `pr-reviewer` 2.x](./plugins/delivery-toolkit/CHANGELOG.md#migration-depuis-pr-reviewer-2x).

**À quoi ça sert** — Suivre une PR jusqu'en production sans changer d'outil. Cinq points d'entrée, qui partagent la détection de plateforme et la configuration :

- **Committer** — `/create-commit` : une branche de travail nommée selon la convention du projet si on est sur `main` / `develop`, puis un ou plusieurs commits découpés selon la taille et la cohérence du diff.
- **Ouvrir** — `/create-pull-request` : la PR de la branche courante, avec un titre et une description aux conventions du repo, qui rappellent les issues évoquées pendant le développement.
- **Relire** — `/review-pull-request` : une équipe de relecteurs choisis selon le diff (sécurité, tests, migrations de schéma, US, historique récent), chaque commentaire vérifié avant publication, puis des problèmes concrets en inline, une synthèse unique, aucune note et aucune approbation — sur GitHub, Azure DevOps, GitLab ou en local.
- **Faire le point** — `/pull-request-insights` : tout ce qu'il faut savoir d'une PR avant de la merger, et si une approbation obtenue reste valable après les derniers commits.
- **Suivre la mise en production** — `/deployment-status` : dans quels environnements le changement est arrivé, et comment ils se portent depuis.

**Ce que ça apporte :**

#### Commits — `/create-commit [--single] [--all|--staged] [--branch <nom>] [--dry-run] [--yes]`

- **Branche de travail si besoin** — sur une branche longue durée (`main`, `master`, `develop`, branche par défaut, `base` ; liste configurable) ou en HEAD détaché, une branche est créée depuis HEAD avant de committer. Son nom suit, dans l'ordre : les règles des `CLAUDE.md` / `CONTRIBUTING.md`, `insights.branch_pattern` s'il est configuré, la forme dominante des branches existantes, et à défaut `{type}/{description}`. Un ticket évoqué dans la conversation y figure si la convention le prévoit.
- **Un ou plusieurs commits** — un commit par intention (feature, refactoring préparatoire, correctif au passage, dépendances, doc…), même dans un petit diff ; un gros diff homogène n'est découpé qu'en étapes qui tiennent seules (seuils `commit.split_threshold_lines` / `split_threshold_files`). Restent ensemble : le code et ses tests, manifest et lockfile, entité et migration, les deux chemins d'un renommage. Fondations d'abord.
- **Messages au style du repo** — Conventional Commits et scope si l'historique ou commitlint les montrent, langue des commits existants, sujet à l'impératif ≤ 72 caractères, corps seulement pour le « pourquoi ».
- **Sûr** — ne committe que l'index s'il contient quelque chose (les parties non indexées d'un fichier restent intactes), sinon tout le working tree, non suivis inclus et listés ; aperçu avant d'appliquer (`--yes` pour s'en passer) ; hooks toujours exécutés (jamais `--no-verify`), index restauré si un hook refuse un commit ; refuse d'appliquer si le diff a bougé depuis la rédaction ; jamais de push, d'amend ni de rebase.

#### Création de PR — `/create-pull-request [--base <branche>] [--draft|--ready] [--platform github|ado|gitlab|local] [--dry-run] [--yes]`

- **Conventions du repo d'abord** — template de PR (GitHub, Azure DevOps, GitLab, y compris par branche cible), règles des `CLAUDE.md` / `CONTRIBUTING.md`, style des titres de PR récentes et des commits de la base (Conventional Commits, scope), config commitlint. Sans convention : un titre court à l'impératif et une description Résumé / Changements / Issues liées / Points d'attention / Plan de test.
- **Issues rappelées** — toute issue, US, work item ou ticket mentionné dans les commits, le nom de branche ou la conversation est cité dans la description : `#12`, `owner/repo#12`, `GH-12`, URL d'issue, `AB#42`, `US5525`, clés `FS-4567` / Jira. Titre et état vérifiés sur la plateforme ; une PR citée par erreur comme issue est reconnue. Mot-clé de clôture (`Closes #12`) seulement si la PR résout l'issue et cible la branche par défaut ; work items Azure DevOps liés nativement.
- **Sûr** — refuse une PR déjà ouverte pour la branche, pousse la branche si elle est absente ou en retard sur `origin` mais **jamais en force**, refuse de créer si de nouveaux commits sont apparus depuis la rédaction, montre un aperçu avant de créer (`--yes` pour s'en passer), draft par défaut, `--dry-run` pour voir la commande native sans rien envoyer.

#### Review de code — `/review-pull-request [url|numéro|branche] [--platform github|ado|gitlab|local] [--base <branche>] [--reviewers core,security,tests,spec,history,migration] [--quick] [--dry-run] [--request-changes]`

- **Flow en 5 phases** :
  1. **Collecte** — détection de la plateforme, vérification de la CLI, récupération de la PR, diff calculé localement, `CLAUDE.md` à appliquer, linters configurés, risques de régression, commits récents sur les zones touchées, **choix des relecteurs** selon le diff (par script, motif affiché)
  2. **Relecture en parallèle** — chaque relecteur retenu produit ses commentaires au format interne neutre
  3. **Fusion** — doublons de même catégorie fusionnés (sévérité la plus haute, preuves réunies), recouvrements entre catégories signalés au vérificateur
  4. **Vérification** — `pr-finding-verifier` (opus) cherche à réfuter chaque commentaire en relisant le code : gardé, abaissé ou écarté, avec un motif
  5. **Publication** — filtrage des lignes hors diff, plafond priorisé par sévérité, idempotence, puis publication directe (ou rapport local, ou `--dry-run`)
- **Relecteurs**

  | Agent | Axes | Lancé |
  |---|---|---|
  | `pr-reviewer` | règles `CLAUDE.md`, duplication, réutilisation, interfaces, bugs | toujours |
  | `pr-security-reviewer` | contrôle d'accès, injection, validation, secrets, données sensibles — chaque faille décrite de la source au point d'arrivée, protection existante cherchée d'abord | fichier ou code sensible dans le diff, ou chemin de `insights.sensitive_paths` |
  | `pr-test-reviewer` | comportements sans test, tests supprimés / ignorés / affaiblis, tests qui ne prouvent rien — tests proposés dans les conventions du repo | test touché, ou ≥ `review.specialist_min_lines` lignes de production modifiées |
  | `pr-spec-reviewer` | critères d'acceptation non couverts, modifications hors périmètre | US / issue rattachée |
  | `pr-history-reviewer` (opus) | cohérence avec l'historique récent : annulation d'un changement récent, contournement d'une règle tout juste posée, motif retiré réintroduit, propagation incomplète, contrat périmé, comportement fraîchement changé modifié sans l'annoncer — chaque commentaire cite le commit lu | commit récent (fenêtre `review.regression_window_days`) sur les lignes, les hunks ou les fichiers touchés |
  | `pr-migration-reviewer` | migrations de schéma, quel que soit le framework : verrous sur les grosses tables selon le moteur et sa version, expand/contract, perte de données, réversibilité, cohérence migration / modèle — un verrou fondé sur une taille estimée ou un moteur introuvable reste une `question` | migration ou SQL de schéma dans le diff, ou mapping de modèle modifié sans migration |

  `--quick` ne lance que le relecteur principal ; `--reviewers` force la liste ; `review.reviewers` désactive un spécialiste par repo.
- **Vérification indépendante** — preuves citées relues, cas déjà géré cherché, sévérité recalibrée, doublons arbitrés. Les commentaires abaissés ou écartés n'atteignent jamais la PR ; ils sont listés avec leur motif dans le rapport local et en `--dry-run`.
- **Règles du repo d'abord** — les `CLAUDE.md` du repo relu (racine et dossiers parents des fichiers modifiés) priment ; chaque commentaire qui en découle cite la règle.
- **US rattachées** — critères d'acceptation non couverts et modifications hors périmètre, pour les US / issues rattachées directement à la PR (absence signalée, jamais bloquante).
- **Historique récent** — le script repère les commits récents (`fix`, `feat`, `refactor`…) qui ont touché les lignes remplacées, les lignes voisines ou les mêmes fichiers, avec les fichiers qu'ils ont modifiés et que la PR oublie ; `pr-history-reviewer` lit chacun et relève les incohérences avec le diff.
- **Risque de régression** — si une ligne remplacée a été modifiée par un correctif (`fix`, `hotfix`) dans les 14 derniers jours, une `question` cite le commit et la PR d'origine, sauf si `pr-history-reviewer` a déjà analysé ces lignes. Jamais d'affirmation.
- **Axes ciblés** — duplication et réutilisation vérifiées dans tout le repo (chemin cité), interfaces commentées dans deux cas précis seulement, aucun commentaire de style couvert par un linter.
- **Synthèse unique** — US détectée, `CLAUDE.md` chargés, problèmes par sévérité, risques de régression, changements récents examinés, remarques non postables en inline ; mise à jour à chaque passage.
- **Idempotence** — un second passage ne reposte pas un commentaire déjà présent sur la même plage.
- **Non bloquant par défaut** — `--request-changes` traduit un verdict `blocking` en statut natif ; le plugin n'approuve jamais.

**Plateformes**

| Plateforme | CLI (déjà authentifiée) | Statut |
|---|---|---|
| GitHub (github.com, GitHub Enterprise) | `gh` | validé en `--dry-run` sur une PR réelle |
| Azure DevOps | `az` + extension `azure-devops` | **expérimental** |
| GitLab (gitlab.com, auto-hébergé) | `glab` | **expérimental** |
| Toute autre / sans authentification | — | mode local (`reviews/*.md` + `.json`) |

Le plugin ne manipule aucun token. CLI absente ou non authentifiée : la commande d'authentification est affichée et la review continue en local.

**Prérequis** — `git` et Python 3.10+ (bibliothèque standard uniquement).

#### Fiche d'état d'une PR — `/pull-request-insights [url|numéro]`

GitHub, lecture seule.

- **État** — auteur, `base ← head`, draft, âge et inactivité, état de merge et conflits, décision de review.
- **Faut-il redemander une review ?** — pour chaque reviewer, le contenu de la PR au commit approuvé est comparé au contenu actuel, **rebase et merge de la base exclus**. Verdict `non nécessaire` / `optionnelle` (tests, docs, petit delta) / `recommandée` (chemin sensible, nouveau fichier de code, delta au-delà du seuil, commits après une demande de changements) / `requise` (approbation révoquée, `require_last_push_approval`), avec les fichiers en cause et la commande `gh pr edit --add-reviewer` prête à copier.
- **Checks CI** — succès, échecs, en cours, et checks requis manquants.
- **Reviews et discussions** — dernier état par reviewer, reviewers demandés sans réponse, threads non résolus.
- **Tags et métadonnées** — labels, milestone, assignees, US liées, taille, tags qui contiennent déjà le merge.
- **Conventions** — nommage de branche (`{type}/{nom}/{description}` par défaut, configurable), titre et commits Conventional Commits avec scope.
- **Protection de branche** — protection classique et rulesets.

#### Suivi de déploiement — `/deployment-status [url|numéro de PR|sha|tag|branche]`

GitHub, lecture seule.

- **Où en est le changement** — par environnement : déployé (depuis quand, par quel déploiement ou quelle release), en cours, en échec, retiré (rollback) ou pas encore. Sources : GitHub Deployments / Environments, avec repli sur les tags et releases Git pour les environnements sans déploiement GitHub.
- **Analyse de santé** — run GitHub Actions du déploiement et jobs en échec, issues Sentry nouvelles ou régressées depuis le déploiement (MCP Sentry, sinon CLI ; Sentry absent n'est jamais une erreur). Verdict par environnement : sain / à surveiller / dégradé / inconnu.
- **Frontière** — le skill lit l'état des déploiements ; il ne déclenche rien et ne crée ni tag ni release.

**Configuration** (optionnelle, partagée) — `.claude/delivery-toolkit.json` à la racine du repo :

```json
{
  "platform": "github",
  "review":   { "regression_window_days": 14, "max_inline_comments": 15,
                "migration": { "database": "postgresql 15", "large_tables": ["audit_log"] } },
  "insights": { "sensitive_paths": ["migrations/"], "re_review_threshold_lines": 30 },
  "pull_request": { "draft": true },
  "commit": { "split_threshold_lines": 200, "split_threshold_files": 10 },
  "deploy": {
    "environments": [
      { "name": "recette", "github_environment": "staging" },
      { "name": "production", "github_environment": "production", "tag_pattern": "v*" }
    ],
    "sentry": { "org": "mon-org", "project": "mon-api" }
  }
}
```

Détection de la plateforme : `--platform`, puis ce fichier, puis le remote `origin` ; domaine inconnu → mode local (`/review-pull-request`, `/create-pull-request` qui écrit alors le titre et la description dans des fichiers) ou arrêt explicite (`/pull-request-insights`, `/deployment-status`, GitHub uniquement pour l'instant). Détail : [`config.md`](./plugins/delivery-toolkit/references/config.md) et [`platforms.md`](./plugins/delivery-toolkit/skills/review-pull-request/references/platforms.md).

**Tests** — `python3 -m unittest discover -s plugins/delivery-toolkit/tests`.

**Quand l'utiliser** — `/create-commit` à la fin d'un développement (ou d'une étape), pour obtenir une branche correctement nommée et un historique lisible commit par commit sans le composer à la main. `/create-pull-request` quand la branche est prête à être proposée, pour ne plus rédiger la PR à la main ni oublier un ticket. `/review-pull-request` pour relire une PR ouverte, s'auto-relire avant de demander une review humaine (`--platform local`) ou vérifier ce qui serait posté (`--dry-run`). `/pull-request-insights` avant de merger, après un push sur une PR déjà approuvée, ou quand une PR stagne. `/deployment-status` après un merge pour savoir quand le changement arrive en recette puis en production, et juste après une mise en production pour vérifier que tout va bien.

### [`codebase-toolkit`](./plugins/codebase-toolkit)

> Boîte à outils pour travailler sur la codebase courante en s'alignant strictement sur ses patterns : experts back Symfony et front React, feature fullstack pilotée par un contrat d'API, audit back-end, cartographie d'onboarding et traçage d'un flux de bout en bout.

> ⚠️ **Migration** — Ce plugin regroupe les anciens plugins `frontend-specialist`, `backend-specialist` et `audit-codebase` (noms de skills et d'agents inchangés). Les désinstaller (`/plugin uninstall <nom>@flegars-perso-marketplace`), puis `/plugin install codebase-toolkit@flegars-perso-marketplace`. Les commandes complètes sont préfixées : `/codebase-toolkit:backend-specialist`, etc.

**À quoi ça sert** — Intervenir sur un repo existant sans jamais inventer de convention : chaque skill lit le code avant de proposer, ancre ses affirmations sur `path:line` et signale explicitement ce qui n'est pas observable. Six points d'entrée :

- **Comprendre** — `/map-codebase` (cartographie d'onboarding du repo) et `/trace-flow` (suivi d'un flux réel, de l'écran à la base de données).
- **Intervenir** — `/backend-specialist` (Symfony, curseur simplicité ↔ SOLID), `/frontend-specialist` (React) et `/fullstack-specialist` (feature back + front autour d'un contrat d'API validé d'abord).
- **Évaluer** — `/audit-codebase` (audit back-end module par module).

Les trois agents (`backend-specialist`, `frontend-specialist`, `flow-tracer`) sont mutualisés : `/map-codebase`, `/audit-codebase` et `/fullstack-specialist` délèguent aux deux spécialistes plutôt que de dupliquer leur expertise.

**Ce que ça apporte :**

#### Expert back-end — `/backend-specialist`

- **Slash command `/backend-specialist`** — Orchestre un flow en 6 phases :
  1. **Cadrage** — Reformulation du besoin et choix du mode (`analyse` / `proposition` / `implementation`)
  2. **Qualification du régime** — `simple` vs `perenne`, avec une grille d'aide à la décision si l'utilisateur hésite
  3. **Vérification stack** — PHP + Symfony + Doctrine + API Platform + Messenger + tests + PHPStan
  4. **Cartographie des patterns** — Architecture (DDD/hexagonal ou classique), CQRS, API Platform, Doctrine, sécurité, Domain Events / outbox — chaque item ancré sur des fichiers du repo
  5. **Intervention** — Délégation à l'agent `backend-specialist` avec toute la cartographie + le régime
  6. **Sortie** — Rapport inline, proposition à valider, ou édition effective des fichiers (avec validation intermédiaire avant écriture, et checks PHPStan / PHPUnit ciblés)
- **Agent `backend-specialist`** — Un développeur back senior qui s'arrête et signale tout mismatch entre le régime déclaré et le périmètre réel (ex : régime `simple` demandé alors que le périmètre touche `src/Domain/`). En régime `simple`, il trace explicitement les abstractions non posées. En régime `perenne`, il applique SRP / OCP / LSP / ISP / DIP et respecte les patterns hexagonal/CQRS du projet.
- **Référence figée d'arbitrage `simplicity-vs-solid.md`** — Définition des deux régimes, tableau de décision rapide, liste des mismatches typiques, format de traçabilité des abstractions non posées.
- **Checklist de cartographie figée `symfony-pattern-checklist.md`** — Guide systématique : stack, structure, CQRS/Messenger, API Platform, Doctrine, tests, sécurité, Domain Events / outbox, conventions de code. Format de synthèse standardisé pour nourrir l'agent.

#### Expert front-end — `/frontend-specialist`

- **Slash command `/frontend-specialist`** — Orchestre un flow en 5 phases :
  1. **Cadrage** — Reformulation du besoin et choix du mode (`analyse` / `proposition` / `implementation`)
  2. **Vérification stack** — Détection React + bundler + TS + lib d'état + lib de tests, mise en garde si Next.js / React Native (hors périmètre validé)
  3. **Cartographie des patterns** — Structure de dossiers, hooks, gestion d'état, tests, styling, typage — chaque item ancré sur des fichiers du repo
  4. **Intervention** — Délégation à l'agent `frontend-specialist` avec toute la cartographie
  5. **Sortie** — Rapport inline, proposition à valider, ou édition effective des fichiers (avec validation intermédiaire avant écriture)
- **Agent `frontend-specialist`** — Un développeur front senior qui refuse d'inventer un pattern : toute affirmation pointe un fichier précis (`src/path/file.tsx:42`). Présente des alternatives quand plusieurs approches sont raisonnables, recommande une option, et liste les risques.
- **Checklist de cartographie figée** — Référence `react-pattern-checklist.md` qui guide systématiquement l'analyse : stack, structure, composition, hooks, état (local/partagé/serveur), effets, erreurs, tests, typage, styling. Format de synthèse standardisé pour nourrir l'agent.

#### Feature fullstack — `/fullstack-specialist`

- **Slash command `/fullstack-specialist`** — Feature back Symfony + front React, **contrat d'API d'abord**. Flow en 6 phases :
  1. **Cadrage** — Besoin, mode (`analyse` / `proposition` / `implementation`), régime back (`simple` / `perenne`), emplacement du front (même repo ou autre repo). Accepte en entrée un découpage `/product-toolkit:split-spec-by-layer` et reprend ses contrats
  2. **Vérification des stacks** — Symfony côté back, React côté front ; arrêt explicite si un côté est hors périmètre ; repérage des conventions API existantes (format d'erreur, pagination, casse, client API front)
  3. **Contrat d'API** — Rédigé selon le template figé et **validé par l'utilisateur avant toute délégation**
  4. **Délégation en parallèle** — `backend-specialist` produit le contrat, `frontend-specialist` le consomme ; validation intermédiaire avant toute écriture ; retour au contrat si un agent le juge irréalisable
  5. **Contrôle de cohérence** — Tableau ✅ / ❌ par opération : route, champs de requête et de réponse, codes d'erreur traités à l'écran, sécurité, pagination
  6. **Sortie** — Selon le mode, avec checks ciblés des deux côtés
- **Template figé `api-contract-template.md`** — Un bloc par opération : sécurité / requête (types, obligatoire, nullable, validations) / réponse / erreurs avec leur traitement front attendu / compatibilité / exemple. Aligné sur les conventions observées, cohérent avec la section « Contrat d'interface » de `product-toolkit`.

#### Audit back-end — `/audit-codebase`

- **Slash command `/audit-codebase [--modules=<liste>] [--full]`** — Orchestre un flow en 6 phases :
  1. **Cadrage** — Périmètre : toute la codebase / liste de modules / un seul module
  2. **Vérification stack** — PHP + Symfony + Doctrine + API Platform + Messenger + tests + PHPStan (arrêt explicite si stack non Symfony)
  3. **Auto-détection des modules** — Bounded contexts DDD si présents, fallback sur dossiers métier de `src/`, ou bundles
  4. **Confirmation** — L'utilisateur valide ou ajuste la liste des modules à auditer
  5. **Audit module par module** — Délégation à l'agent `backend-specialist` (en régime `perenne`, mode `analyse`) avec la grille d'audit figée en input
  6. **Agrégation & sortie** — Fusion des findings dans le template, écriture dans `docs/audit/<YYYY-MM-DD>-audit-codebase.md` (jamais d'écrasement)
- **Grille d'audit figée `audit-grid.md`** — 6 axes obligatoires par module, dans l'ordre : ✅ **Points forts à conserver** (boussole pour les évolutions futures) / ⚠️ **Risques & dette technique** (god classes, fuites de couche, magic strings, sécurité, TODO/FIXME) / 🪓 **Opportunités de simplification** (interfaces à 1 impl, indirections gratuites, DDD cargo-cult, abstractions prématurées — avec condition de vérification systématique avant de proposer de retirer) / 🧪 **Tests & qualité** (couverture par couche, fragilité, sur-mock, PHPStan, fixtures) / 🚀 **Performance & scalabilité** (N+1, pagination absente, sync vs async Messenger, sérialisation) / 🧭 **Cohérence architecturale** (couches étanches, CQRS effectif, Domain Events bien câblés). Chaque finding est ancré sur `path:line`, avec **sévérité** (`bloquant`/`important`/`mineur`) et **effort** (`S`/`M`/`L`).
- **Template figé du rapport `audit-template.md`** — Structure imposée : front-matter YAML / titre / 🧭 **Synthèse exécutive** (Top 3 forces/risques/simplifications + tableau de scoring qualitatif par axe) / 🗺️ **Cartographie générale** (stack + architecture + tableau des modules) / 📦 **Audit module par module** (un sous-bloc complet avec les 6 axes par module, dans l'ordre) / 🔁 **Recommandations transverses** (findings inter-modules) / 🛣️ **Roadmap suggérée** (Court / Moyen / Long terme — chaque finding une seule fois) / ⚠️ **Limitations de l'audit** (ce qui n'a pas été couvert, traçabilité).
- **Réutilisation du `backend-specialist`** — Pas d'agent dédié dupliqué : le skill délègue chaque module à l'agent `backend-specialist` du même plugin, avec la grille en input et le format de sortie imposé par le template.

#### Cartographie d'onboarding — `/map-codebase`

- **Slash command `/map-codebase [sous-dossier]`** — Lecture seule. Flow en 5 phases :
  1. **Cadrage** — Périmètre (repo entier / sous-dossier) et public (nouvel arrivant / revue d'architecture)
  2. **Détection de stack** — `composer.json`, `package.json`, Docker, Makefile, CI, `.env.dist` (noms de variables uniquement)
  3. **Cartographie** — Déléguée **en parallèle** à `backend-specialist` et `frontend-specialist` (mode `analyse`, avec leurs checklists), le skill couvrant lui-même le transverse (démarrage, CI/CD, variables, services externes, diagramme d'architecture)
  4. **Assemblage** — Selon le template figé
  5. **Sortie** — Inline et/ou `docs/codebase-map.md` (jamais d'écrasement silencieux)
- **Template figé `codebase-map-template.md`** — 11 sections : stack / démarrage rapide / architecture (Mermaid) / modules / flux principaux / conventions back et front / tests / CI/CD & déploiement / glossaire métier / pièges & zones de dette / limitations. Toute affirmation est ancrée `path:line` ou marquée `[NON VÉRIFIÉ]` ; aucun secret recopié.

#### Traçage de flux — `/trace-flow`

- **Slash command `/trace-flow <point d'entrée>`** — Lecture seule. Point d'entrée : route HTTP / URL, composant front, commande console, message Messenger, ou description fonctionnelle (au plus 3 candidats proposés). Flow en 4 phases :
  1. **Cadrage** — Scénario (nominal ou une erreur précise) et profondeur (frontière du repo ou appels sortants décrits)
  2. **Résolution du point d'entrée** — Localisé dans le code et confirmé par l'utilisateur, jamais deviné
  3. **Traçage** — Délégation à l'agent `flow-tracer`
  4. **Sortie** — Inline et/ou `docs/flows/<slug>.md`
- **Agent `flow-tracer`** — Suit le chemin d'exécution fichier après fichier ; une étape n'existe que si elle a été lue, et toute incertitude (plusieurs handlers possibles, appel dynamique, code hors repo) est marquée `[RUPTURE]` avec la façon de la lever.
- **Template figé `flow-template.md`** — Résumé / point d'entrée / diagramme de séquence Mermaid / tableau des étapes `# | Couche | Fichier:ligne | Rôle | Données` / effets de bord (base, events, appels externes, frontière transactionnelle) / branches d'erreur / points d'attention / fichiers lus.

**Quand l'utiliser** — `/map-codebase` à l'arrivée sur un repo ou avant une revue d'architecture. `/trace-flow` pour déboguer, préparer une revue ou rédiger une US à partir d'un comportement existant. `/backend-specialist` et `/frontend-specialist` pour une intervention d'un seul côté qui doit éviter à la fois le sur-engineering et la dette. `/fullstack-specialist` dès qu'une feature exige un endpoint et un écran. `/audit-codebase` pour un état des lieux back-end ou pour cadrer un chantier de réduction de complexité.

### [`debug-toolkit`](./plugins/debug-toolkit)

> Boîte à outils de recherche et de résolution de bugs : recherche de la cause racine d'un bug avec correction de fond plutôt que rustine, et diagnostic guidé des incidents de production récurrents à partir du runbook de débug du projet courant.

**À quoi ça sert** — Regrouper dans un même plugin les outils dédiés à la chasse aux bugs. Il embarque deux skills complémentaires.

`deep-debugging` traite un bug **dans le code** : à partir d'une issue Sentry, d'une issue GitHub ou d'une simple description, il remonte du point de crash jusqu'à l'endroit où l'état invalide est produit, prouve la cause par un test de reproduction et propose une correction qui rend le défaut impossible — pas un null-check au point de crash ni un `try/catch` qui fait taire Sentry. Le bug est consigné dans le runbook du projet, qui sert de mémoire commune aux deux skills.

`debug-runbook` traite les **données** laissées en mauvais état. Les incidents de données récurrents (doublon créé par une synchro, identifiant externe devenu invalide, entité jamais créée dans un système aval) se corrigent souvent à la main en base, selon une procédure que seuls quelques développeurs connaissent. Le plugin s'appuie sur un **runbook versionné dans le dépôt du projet** (`docs/debug/runbook-*.md`) : il reconnaît la fiche qui correspond au symptôme décrit, déroule le diagnostic, puis la résolution. Chaque intervention complète le runbook, qui devient le cahier des charges d'un futur outil d'intervention qui évitera la connexion directe à la base. Le contenu métier (tables, flux, procédures) reste dans le dépôt du projet, jamais dans le plugin.

**Ce que ça apporte :**

- **Slash command `/deep-debugging`** (forme complète : `/debug-toolkit:deep-debugging`) — Analyse en lecture seule, puis implémentation sur accord :
  1. **Acquisition** — Issue Sentry (MCP Sentry, puis CLI/API, puis copier-coller), issue GitHub (`gh issue view`, commentaires et issues liées compris) ou description libre ; séparation explicite des **faits** et des **hypothèses**
  2. **Localisation** — Frames → `fichier:ligne` lus, sur le code de la release concernée ; recherche du commit de régression (`git log -S`, `blame`)
  3. **Origine** — Remontée à rebours du symptôme jusqu'à l'invariant rompu, chaque maillon ancré dans le code, niveau de confiance annoncé (prouvée / probable / hypothèse)
  4. **Reproduction** — Test minimal qui échoue pour la raison identifiée
  5. **Solution de fond** — Grille anti-rustine (null-check, `try/catch` qui avale, cas particulier, retry, correction de la donnée seule), correction à l'origine, état invalide rendu irreprésentable si proportionné, **occurrences sœurs** recherchées
  6. **Consignation** — Réponse courte dans la conversation (pas de rapport à part), puis proposition d'une fiche `BUG-NN` (ajout ou mise à jour) dans le runbook du projet, au format de `debug-runbook`, écrite seulement après accord
  7. **Implémentation en TDD sur accord**, sans commit ; renvoi vers `/debug-runbook` quand des données de prod sont à réparer
- **Guide d'acquisition** (`references/sources.md`) — Accès et données à extraire pour Sentry, GitHub et description libre.
- **Slash command `/debug-runbook`** (forme complète : `/debug-toolkit:debug-runbook`) — Flow en 4 phases :
  1. **Localisation** — Recherche du runbook du projet (`docs/debug/runbook-*.md`), proposition d'en créer un s'il n'existe pas
  2. **Reconnaissance** — Rapprochement du symptôme avec une fiche `BUG-NN`, suivi des fiches liées (même cause racine), refus de forcer un incident dans une fiche voisine
  3. **Déroulé** — Requêtes de lecture d'abord, écriture seulement après lecture du diagnostic : SQL paramétré, encadré `BEGIN` / contrôle / `COMMIT` ou `ROLLBACK`, ciblé par uuid, nombre de lignes attendu annoncé. **Claude n'écrit jamais en base** : il produit la requête, l'humain l'exécute
  4. **Enrichissement** — Mise à jour de la fiche existante (questions ouvertes résolues, points d'attention découverts) ou entretien en 5 questions pour un incident nouveau, puis ajout d'une fiche ancrée dans le code
- **Template de fiche figé** (`references/fiche-template.md`) — Services / Déclencheur / Fréquence / Lien, puis Symptôme, Flux, Cause identifiée, Diagnostic, Résolution manuelle, Outillage existant, Points d'attention, Ce que l'outil d'intervention devrait proposer (détection, actions, garde-fous), Questions ouvertes.

**Quand l'utiliser** — `/deep-debugging` dès qu'une issue Sentry, un ticket de bug ou un comportement anormal demande une vraie correction, surtout quand la tentation est de « juste ajouter un check ». `/debug-runbook` dès qu'un incident de données en production se présente (« j'ai encore le bug de … », « un commercial me remonte que … »), pour suivre la procédure éprouvée au lieu de la réinventer. Ou pour documenter un incident qu'on vient de corriger à la main, afin que le suivant ne reparte pas de zéro.

### [`development-toolkit`](./plugins/development-toolkit)

> Développement d'une feature par une Agent Team : un team leader généraliste qui planifie et implémente, entouré de cinq coéquipiers spécialisés (sécurité, performance, architecture, tests, maintenabilité) qui challengent le plan, écrivent les tests et relisent le code jusqu'à zéro objection bloquante.

**À quoi ça sert** — Développer une feature en faisant porter chaque exigence transverse par un expert dédié, **pendant** le développement plutôt qu'après. La session devient le team leader : elle cadre le besoin, écrit le plan et le code de production, et arbitre. Les spécialistes interviennent deux fois : avant toute écriture, sur le plan (c'est là qu'une faille, un N+1 ou une fuite de couche coûte le moins cher à corriger), puis sur le code, tour après tour. Grâce aux [Agent Teams](https://code.claude.com/docs/en/agent-teams), ils se répondent entre eux quand leurs axes se contredisent (un cache contre la simplicité, un index contre une migration risquée) ; le leader arbitre, l'utilisateur tranche tout désaccord bloquant. Stack-agnostique : chaque spécialiste juge à l'aune des `CLAUDE.md` et des patterns du repo, jamais d'un idéal.

**Ce que ça apporte :**

- **Slash command `/launch-development-team [feature | chemin d'US | gh#123] [--max-rounds N]`** (forme complète : `/development-toolkit:launch-development-team`) — Flow en 8 phases :
  0. **Prérequis** — Agent Teams activé (`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, proposé via `update-config` sinon), branche de travail, base du diff
  1. **Cadrage** — Besoin reformulé et critères d'acceptance `CA-n` validés par l'utilisateur
  2. **Plan** — Exploration du code (`CLAUDE.md`, fichiers comparables), plan d'implémentation : approche, fichiers, étapes, contrats, risques
  3. **Lancement de la team** — Cinq coéquipiers lancés en parallèle, revue du plan par chacun sur son axe
  4. **Arbitrage du plan** — Chaque objection acceptée, rejetée (avec raison) ou reportée dans `decisions.md` ; validation du plan par l'utilisateur
  5. **Implémentation** — Le leader écrit le code de production pendant que le spécialiste tests écrit les tests de la stratégie validée
  6. **Revue du code** — Tours de relecture (3 au plus par défaut, re-relecture ciblée à partir du 2e) jusqu'à zéro objection bloquante et tests verts
  7. **Clôture** — Synthèse courte, arrêt de la team, proposition de `/create-commit` puis `/review-pull-request`. Aucun commit, aucun push
- **Agents spécialisés**, lancés comme coéquipiers, en lecture seule sur le projet (sauf `test-specialist`, limité aux fichiers de test) :
  - `security-specialist` — contrôle d'accès, injection, validation, secrets et données sensibles, appels sortants, webhooks ; chaque objection décrit un chemin de la source au point d'arrivée, après recherche de la protection existante
  - `performance-specialist` — N+1, hydratation excessive, pagination, index, synchrone vs asynchrone, réseau, mémoire, cache, rendus front ; pas d'objection sans volume plausible
  - `architecture-specialist` — couches, placement, patterns du projet (CQRS, hexagonal, API Platform, Messenger), frontières, contrats publics, sur-construction ; n'impose jamais un pattern absent du repo
  - `test-specialist` — stratégie de test par critère d'acceptance, écriture des tests, exécution de la suite, régressions et tests qui ne prouvent rien
  - `maintainability-specialist` — réutilisation de l'existant, duplication, nommage métier, responsabilités, erreurs avalées, commentaires inutiles, règles des linters
- **Protocole figé `team-protocol.md`** — Rôles et périmètres d'écriture (un rédacteur par fichier), dossier de travail dans `.git` (hors du diff), format des avis et des objections (`SEC-n`, `PERF-n`…, sévérité `bloquant` / `important` / `suggestion`, preuve ancrée `fichier:ligne`, proposition alignée sur le projet), messages entre coéquipiers et règlement des conflits d'axes, interdits communs (aucune commande git qui modifie l'état, aucun secret recopié).

**Quand l'utiliser** — Pour une feature qui mérite plus qu'une relecture après coup : code sensible (droits, données financières ou personnelles), volume de données réel, nouveau module qui doit s'insérer proprement dans l'architecture. Pour une petite modification, une relecture `/review-pull-request` en fin de développement suffit et coûte bien moins de tokens : chaque coéquipier consomme un contexte complet.

## Structure

```
flegars-claude-code-marketplace/
├── .claude-plugin/
│   └── marketplace.json     # Manifest de la marketplace
├── plugins/
│   ├── product-toolkit/
│   │   ├── .claude-plugin/
│   │   │   └── plugin.json
│   │   ├── agents/
│   │   │   ├── ticket-writer.md      # US, bug ou task ancré dans le code
│   │   │   ├── ticket-drafter.md     # US, bug ou task à partir d'un brief (sans code)
│   │   │   ├── ticket-challenger.md  # contradicteur des tickets rédigés
│   │   │   ├── criteria-splitter.md  # découpage fonctionnel d'une US par critère
│   │   │   └── layer-splitter.md     # découpage technique par couche
│   │   └── skills/
│   │       ├── write-ticket-from-code/
│   │       │   ├── SKILL.md
│   │       │   ├── metadata.json
│   │       │   └── references/          # templates partagés par les deux skills de rédaction
│   │       │       ├── us-template.md
│   │       │       ├── bug-template.md
│   │       │       └── standalone-task-template.md   # reprend le bloc de task de split-us-by-criteria
│   │       ├── write-ticket-from-brief/
│   │       │   ├── SKILL.md
│   │       │   └── metadata.json
│   │       ├── split-us-by-criteria/
│   │       │   ├── SKILL.md
│   │       │   ├── metadata.json
│   │       │   └── references/
│   │       │       └── task-template.md        # template de task fonctionnelle figé
│   │       └── split-spec-by-layer/
│   │           ├── SKILL.md
│   │           ├── metadata.json
│   │           └── references/
│   │               └── tech-task-template.md   # template de task technique figé
│   ├── delivery-toolkit/
│   │   ├── .claude-plugin/
│   │   │   └── plugin.json
│   │   ├── CHANGELOG.md                # historique + migrations (v1 → v2, pr-reviewer → delivery-toolkit)
│   │   ├── agents/
│   │   │   ├── pr-reviewer.md          # relecteur principal, sans référence de plateforme
│   │   │   ├── pr-security-reviewer.md # relecteur sécurité
│   │   │   ├── pr-test-reviewer.md     # relecteur tests
│   │   │   ├── pr-spec-reviewer.md     # relecteur conformité à l'US
│   │   │   ├── pr-history-reviewer.md  # relecteur cohérence avec l'historique récent (opus)
│   │   │   ├── pr-migration-reviewer.md # relecteur migrations de schéma
│   │   │   └── pr-finding-verifier.md  # vérificateur des commentaires (opus)
│   │   ├── references/
│   │   │   └── config.md               # .claude/delivery-toolkit.json, partagé par les 5 skills
│   │   ├── scripts/                    # premier plugin à mutualiser des scripts entre skills
│   │   │   ├── commit.py               # /create-commit : collect / apply
│   │   │   ├── pull_request.py         # /create-pull-request : collect / create
│   │   │   ├── review.py               # /review-pull-request : collect / merge / apply-verdicts / publish
│   │   │   ├── insights.py             # /pull-request-insights : collect
│   │   │   ├── deploy.py               # /deployment-status : collect
│   │   │   └── dtk/
│   │   │       ├── commit/             # périmètre du diff, validation et application du plan de commits
│   │   │       ├── platforms/          # détection, adaptateurs github / ado / gitlab / local, lecteur GitHub
│   │   │       ├── pull_request/       # issues mentionnées, conventions du repo, état du push
│   │   │       ├── review/             # diff, choix des relecteurs, fusion et verdicts, sélection, régression, rendu
│   │   │       ├── insights/           # métadonnées, verdict de nouvelle review
│   │   │       └── deploy/             # statut par environnement
│   │   ├── skills/
│   │   │   ├── create-commit/
│   │   │   │   ├── SKILL.md
│   │   │   │   ├── metadata.json
│   │   │   │   └── references/
│   │   │   │       └── commit-rules.md     # nom de branche, découpage, messages
│   │   │   ├── create-pull-request/
│   │   │   │   ├── SKILL.md
│   │   │   │   ├── metadata.json
│   │   │   │   └── references/
│   │   │   │       └── pr-writing-rules.md # titre, description, écriture des issues
│   │   │   ├── review-pull-request/
│   │   │   │   ├── SKILL.md
│   │   │   │   ├── metadata.json
│   │   │   │   └── references/
│   │   │   │       ├── review-format.md    # format interne neutre et chaîne de fichiers entre agents
│   │   │   │       ├── review-rules.md     # socle commun à tous les relecteurs
│   │   │   │       ├── axes/               # core.md, security.md, tests.md, spec.md, history.md, migration.md : axes de chaque relecteur
│   │   │   │       ├── verification.md     # règles du vérificateur
│   │   │   │       └── platforms.md        # contrat et matrice des adaptateurs
│   │   │   ├── pull-request-insights/
│   │   │   │   ├── SKILL.md
│   │   │   │   ├── metadata.json
│   │   │   │   └── references/
│   │   │   │       └── re-review-rules.md  # règles du verdict de nouvelle review
│   │   │   └── deployment-status/
│   │   │       ├── SKILL.md
│   │   │       ├── metadata.json
│   │   │       └── references/
│   │   │           └── deploy-sources.md   # sources, statuts, verdict de santé
│   │   └── tests/                      # unittest, bibliothèque standard
│   ├── codebase-toolkit/
│   │   ├── .claude-plugin/
│   │   │   └── plugin.json
│   │   ├── agents/
│   │   │   ├── backend-specialist.md
│   │   │   ├── frontend-specialist.md
│   │   │   └── flow-tracer.md          # traçage d'un flux (lecture seule)
│   │   └── skills/
│   │       ├── backend-specialist/
│   │       │   ├── SKILL.md
│   │       │   ├── metadata.json
│   │       │   └── references/
│   │       │       ├── simplicity-vs-solid.md
│   │       │       └── symfony-pattern-checklist.md
│   │       ├── frontend-specialist/
│   │       │   ├── SKILL.md
│   │       │   ├── metadata.json
│   │       │   └── references/
│   │       │       └── react-pattern-checklist.md
│   │       ├── fullstack-specialist/
│   │       │   ├── SKILL.md
│   │       │   ├── metadata.json
│   │       │   └── references/
│   │       │       └── api-contract-template.md
│   │       ├── audit-codebase/
│   │       │   ├── SKILL.md
│   │       │   ├── metadata.json
│   │       │   └── references/
│   │       │       ├── audit-grid.md
│   │       │       └── audit-template.md
│   │       ├── map-codebase/
│   │       │   ├── SKILL.md
│   │       │   ├── metadata.json
│   │       │   └── references/
│   │       │       └── codebase-map-template.md
│   │       └── trace-flow/
│   │           ├── SKILL.md
│   │           ├── metadata.json
│   │           └── references/
│   │               └── flow-template.md
│   ├── debug-toolkit/
│   │   ├── .claude-plugin/
│   │   │   └── plugin.json
│   │   └── skills/
│   │       ├── deep-debugging/
│   │       │   ├── SKILL.md
│   │       │   ├── metadata.json
│   │       │   └── references/
│   │       │       └── sources.md           # acquisition Sentry / GitHub / description
│   │       └── debug-runbook/
│   │           ├── SKILL.md
│   │           ├── metadata.json
│   │           └── references/
│   │               └── fiche-template.md   # template de fiche incident figé
│   └── development-toolkit/
│       ├── .claude-plugin/
│       │   └── plugin.json
│       ├── agents/                          # coéquipiers de l'Agent Team
│       │   ├── security-specialist.md
│       │   ├── performance-specialist.md
│       │   ├── architecture-specialist.md
│       │   ├── test-specialist.md           # seul autorisé à écrire, dans les fichiers de test
│       │   └── maintainability-specialist.md
│       └── skills/
│           └── launch-development-team/
│               ├── SKILL.md
│               ├── metadata.json
│               └── references/
│                   └── team-protocol.md    # rôles, format des avis, sévérités, messages, interdits
└── README.md
```

## Licence

MIT
