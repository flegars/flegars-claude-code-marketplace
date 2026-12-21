# Changelog — delivery-toolkit

Format : [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), versionnement [SemVer](https://semver.org/lang/fr/).

Le plugin s'appelait `pr-reviewer` jusqu'à la 2.0.0.

## [4.3.0] — 2026-12-21

### Ajouté

- **Relecteur `pr-migration-reviewer`** : lancé quand le diff modifie une migration (`migrations/`,
  `database/migrations/`, `db/migrate/`, `*.sql`, changelog Liquibase…), ajoute du SQL de schéma dans du code,
  ou modifie un mapping de modèle (Doctrine, Propel, Prisma, JPA) sans migration. Il juge le SQL réellement
  exécuté, quel que soit le framework, selon le moteur et sa version : verrous sur les grosses tables,
  expand/contract, perte de données, réversibilité, cohérence migration / modèle. Catégorie `migration`.
  Axes : `references/axes/migration.md`.
- Configuration `review.migration` : `database` (moteur et version) et `large_tables` (tables à traiter comme
  grosses). Un verrou fondé sur une taille estimée ou un moteur introuvable reste une `question` ; le
  vérificateur le contrôle.

### Modifié

- `migration` rejoint les relecteurs par défaut de `review.reviewers`. Un repo qui fixe déjà cette liste doit
  l'y ajouter pour en profiter.

## [4.2.0] — 2026-12-11

### Ajouté

- **Relecteur `pr-history-reviewer`** (modèle `opus`) : lancé quand des commits récents ont touché les zones ou
  les fichiers de la PR. Il lit chacun (`git show`) et relève, en catégorie `history`, les changements qui
  annulent un changement récent, contournent une règle tout juste posée, réintroduisent un motif retiré,
  propagent mal un changement fait ailleurs, s'appuient sur un contrat périmé ou modifient à nouveau un
  comportement fraîchement changé sans l'annoncer. Axes : `references/axes/history.md`.
- `context.recent_changes` (calculé par `dtk/review/regression.py`) : commits de la fenêtre
  `review.regression_window_days`, tous types confondus, avec leur recouvrement (`replaced`, `nearby`,
  `same_file`) et les fichiers qu'ils ont modifiés hors de la PR. Synthèse : section « Changements récents
  examinés ».
- Un commentaire `history` doit citer un SHA de commit dans `evidence` ; le vérificateur relit le commit cité.

### Modifié

- `history` rejoint les relecteurs par défaut de `review.reviewers`. Un repo qui fixe déjà cette liste doit
  l'y ajouter pour en profiter.
- La `question` automatique de régression n'est plus postée sur des lignes déjà couvertes par un commentaire
  `history`.

## [4.1.0] — 2026-12-07

### Ajouté

- **`/review-pull-request` relit avec une équipe de relecteurs** lancés en parallèle selon le diff :
  `pr-reviewer` (toujours), `pr-security-reviewer` (code ou fichier sensible), `pr-test-reviewer` (test touché
  ou diff de production d'au moins `review.specialist_min_lines` lignes), `pr-spec-reviewer` (US rattachée).
  Le choix est fait par script (`dtk/review/routing.py`) et affiché avec son motif.
- **Vérification avant publication** : l'agent `pr-finding-verifier` (modèle `opus`) cherche à réfuter chaque
  commentaire hors `question` et décide `keep`, `downgrade` ou `drop` avec un motif. Les commentaires abaissés
  ou écartés apparaissent dans la section « Vérification » du rapport local et en `--dry-run`, jamais sur la PR.
- Commandes `review.py merge` (validation par relecteur, fusion des doublons de même catégorie, signalement des
  recouvrements entre catégories) et `review.py apply-verdicts`.
- Options `--reviewers <liste>` et `--quick` ; clés de configuration `review.reviewers` et
  `review.specialist_min_lines`.
- Catégories de commentaire `security` et `tests` ; champ `reviewer` sur chaque commentaire ; synthèse avec
  les relecteurs lancés et le bilan de la vérification.

### Modifié

- `pr-reviewer` ne traite plus la conformité à l'US (reprise par `pr-spec-reviewer`) ni la sécurité quand
  `pr-security-reviewer` est lancé. Une US rattachée non analysée (`--quick`, relecteur désactivé) est
  signalée comme telle dans la synthèse.
- `review-rules.md` devient le socle commun à tous les relecteurs ; les axes de chacun sont dans
  `references/axes/`, les règles du vérificateur dans `references/verification.md`.
- Écrire directement `agent-review.json` puis lancer `publish` reste possible : le format et le marqueur
  d'idempotence ne changent pas.

## [4.0.0] — 2026-12-07

### ⚠️ Changements cassants

- **Skills renommés** : `/review-pr` → `/review-pull-request` et `/pr-insights` → `/pull-request-insights`.
  Comportement, arguments et configuration inchangés.

| Avant | Après |
|---|---|
| `/review-pr …` | `/review-pull-request …` |
| `/pr-insights …` | `/pull-request-insights …` |

## [3.1.0] — 2026-12-04

### Ajouté

- **`/create-commit`** : crée une branche de travail si on est sur une branche longue durée (nom selon les
  `CLAUDE.md` / `CONTRIBUTING.md`, `insights.branch_pattern` s'il est configuré, la forme des branches
  existantes), puis un ou plusieurs commits découpés selon la taille et la cohérence du diff, avec des messages
  au style du repo. Ne committe que l'index s'il contient quelque chose (parties non indexées préservées),
  sinon tout le working tree ; aperçu avant d'appliquer, hooks toujours exécutés et index restauré en cas de
  refus, refus si le diff a bougé depuis la collecte, jamais de push. Script `scripts/commit.py`
  (`collect` / `apply`).
- Section `commit` de la configuration : `split_threshold_lines`, `split_threshold_files`,
  `long_lived_branches`.

## [3.0.0] — 2026-12-04

Le plugin `pr-reviewer` devient **`delivery-toolkit`** : il accompagne la livraison d'une PR de la review au
déploiement. `/review-pr` garde son comportement ; trois skills s'ajoutent.

### ⚠️ Changements cassants

- **Nouveau nom de plugin** : `pr-reviewer` → `delivery-toolkit`. L'agent devient
  `delivery-toolkit:pr-reviewer`.
- **Fichier de configuration** : `.claude/pr-reviewer.json` → `.claude/delivery-toolkit.json`, réorganisé en
  sections. Les clés de review passent sous `review` ; les anciennes clés à plat sont refusées.
- **Marqueur des commentaires** : `<!-- pr-reviewer:v2 … -->` → `<!-- delivery-toolkit:review-v3 … -->` (et
  `properties` `delivery-toolkit.*` sur Azure DevOps). Sur une PR déjà relue en v2, le prochain passage ne
  reconnaît pas les anciens commentaires : il les **reposte** et crée une nouvelle synthèse. Supprimer
  l'ancienne synthèse à la main si besoin.
- **Format neutre** : schéma `pr-reviewer/review@2` → `delivery-toolkit/review@3` (contenu inchangé).
- **Dossier de travail** : `.git/pr-reviewer/` → `.git/delivery-toolkit/review/`.
- **Scripts** : `skills/review-pr/scripts/prr.py` → `scripts/review.py` (package `dtk` partagé par les
  quatre skills) ; tests déplacés dans `tests/`.

### Ajouté

- **`/create-pull-request`** (GitHub, Azure DevOps et GitLab expérimentaux, mode local) : crée la PR de la
  branche courante avec un titre et une description qui suivent les conventions du repo (template de PR,
  `CLAUDE.md` / `CONTRIBUTING.md`, style des commits et des PR récentes). Rappelle les issues, US, work items
  et tickets mentionnés dans les commits, le nom de branche et la conversation, avec un mot-clé de clôture
  quand la PR les résout. Pousse la branche si besoin (jamais de push forcé), refuse un doublon, montre un
  aperçu avant de créer, draft par défaut (`pull_request.draft`), `--dry-run`.
- **`/pr-insights [url|numéro]`** (GitHub, lecture seule) : identité et état de merge, labels, milestone,
  assignees, reviewers demandés, US liées, taille, tags contenant déjà le merge, conventions (branche, titre et
  commits Conventional Commits), checks CI (échecs, en cours, checks requis manquants), dernier état de review
  par reviewer, threads non résolus, protection de la branche cible (classique et rulesets).
- **Verdict « faut-il redemander une review ? »** : delta réel du contenu de la PR depuis chaque approbation
  (rebase et merge de la base exclus), classé en `non_necessaire` / `optionnelle` / `recommandee` / `requise`,
  avec raisons et fichiers. Tient compte des chemins sensibles, des approbations révoquées et de
  `require_last_push_approval`.
- **`/deployment-status [PR|sha|tag|branche]`** (GitHub, lecture seule) : statut par environnement (déployé,
  en cours, en échec, retiré, pas encore) via GitHub Deployments, repli sur les tags et releases ; run GitHub
  Actions et jobs en échec ; analyse Sentry (issues nouvelles et régressées depuis le déploiement) via le MCP
  Sentry ou la CLI ; verdict de santé sain / à surveiller / dégradé / inconnu.
- Sections `insights` (`sensitive_paths`, `re_review_threshold_lines`, `branch_pattern`), `pull_request`
  (`draft`) et `deploy` (`environments`, `sentry`) dans la configuration.

### Migration depuis `pr-reviewer` 2.x

| 2.x | 3.0.0 |
|---|---|
| `/plugin install pr-reviewer@flegars-perso-marketplace` | `/plugin uninstall pr-reviewer@flegars-perso-marketplace` puis `/plugin install delivery-toolkit@flegars-perso-marketplace` |
| `.claude/pr-reviewer.json` | `.claude/delivery-toolkit.json` |
| `{ "max_inline_comments": 15, "regression_window_days": 14 }` | `{ "review": { "max_inline_comments": 15, "regression_window_days": 14 } }` |
| `subagent_type: pr-reviewer:pr-reviewer` | `subagent_type: delivery-toolkit:pr-reviewer` |
| `python3 plugins/pr-reviewer/skills/review-pr/tests/test_prr.py` | `python3 -m unittest discover -s plugins/delivery-toolkit/tests` |

## [2.0.0] — `pr-reviewer` — 2026-11-24

Refonte : le plugin passe d'une **notation de PR** à une **review de code** qui relève des problèmes concrets en
commentaires inline, quelle que soit la plateforme d'hébergement.

### ⚠️ Changements cassants

- **Plus de note /20 ni de rapport figé.** La grille de notation (`scoring-rubric.md`), le template de rapport
  (`review-template.md`), la détection de stack et les sections « Points forts » / « Recommandations » sont
  supprimés.
- **Le commentaire global noté est remplacé** par une synthèse unique, mise à jour à chaque passage, sans note.
- **Azure DevOps passe par la CLI `az`** (extension `azure-devops`) au lieu du MCP `devops`.
- **Options** : `--inline` est ignoré (publier est le comportement par défaut) ; `--local` devient un alias
  déprécié de `--platform local`.
- **Plus de question sur le mode de sortie ni de confirmation avant publication**, y compris sur GitHub.
- **Fichiers locaux** : `reviews/PR-<id>.md` devient `reviews/<pr-id|branche>-<horodatage>.md`, accompagné d'un
  `.json` au format neutre.

### Ajouté

- Commentaires inline structurés : sévérité (`bloquant` | `important` | `suggestion` | `question`), problème,
  justification (règle CLAUDE.md, fichier existant ou commit cité), proposition.
- Application des `CLAUDE.md` **du repo relu** (racine + dossiers parents des fichiers modifiés), citation de
  la règle (`rule_ref`) dans chaque commentaire qui en découle.
- Contexte fonctionnel limité aux US / issues **rattachées directement** à la PR : critères non couverts et
  modifications hors périmètre.
- Détection de risque de régression : `git blame` des lignes remplacées, question posée quand un correctif
  (`fix`, `hotfix`, `bugfix`) les a modifiées dans les 14 derniers jours (configurable).
- Axes de review : duplication et réutilisation vérifiées dans tout le repo, interfaces (deux cas précis),
  silence sur le style couvert par un linter configuré.
- Architecture cœur / adaptateurs : format interne neutre, adaptateurs **GitHub** (une seule review via
  `POST …/pulls/{n}/reviews`), **Azure DevOps** et **GitLab** (expérimentaux).
- Détection de la plateforme : `--platform`, puis `.claude/pr-reviewer.json`, puis remote `origin` ; domaine
  inconnu → mode local.
- **Mode local** universel, sans authentification (`--platform local`, `--base`).
- **`--dry-run`** : rapport local + payloads natifs, aucun appel d'écriture.
- **`--request-changes`** : statut natif « changements demandés » si le verdict est `blocking`. Sans cette
  option, la review n'est jamais bloquante. Le plugin n'approuve jamais.
- Plafond de commentaires inline (15 par défaut), priorisés par sévérité ; surplus et lignes hors diff dans la
  synthèse.
- Idempotence : marqueur caché `<!-- pr-reviewer:v2 … -->` (et `properties` de thread sur Azure DevOps), pas de
  doublon sur la même plage, synthèse mise à jour.
- Fichier de configuration `.claude/pr-reviewer.json` (`platform`, `host`, `base`, `regression_window_days`,
  `max_inline_comments`).
- Tests (`skills/review-pr/tests`) : analyse du diff, sélection, payloads des trois adaptateurs, absence
  d'approbation, cœur sans référence de plateforme, mode local de bout en bout.

### Migration depuis la v1 (0.x)

| v1 | v2 |
|---|---|
| `/review-pr <url>` (note + commentaires) | `/review-pr <url>` (commentaires inline + synthèse) |
| `/review-pr --inline` | `/review-pr` (option ignorée) |
| `/review-pr --local` | `/review-pr --platform local` (l'ancienne forme reste acceptée) |
| Question « mode de sortie » / confirmation GitHub | Publication directe ; `--dry-run` pour voir avant de poster |
| MCP `devops` pour Azure DevOps | `az login` puis `az extension add --name azure-devops` |
| Note /20 et grille par stack | Supprimées ; la synthèse donne le nombre de problèmes par sévérité et un verdict |
| `reviews/PR-<id>.md` | `reviews/pr-<id>-<horodatage>.md` + `.json` (mode local et `--dry-run`) |

Les anciens commentaires notés de la v1 ne sont ni modifiés ni supprimés : la v2 ne gère que ses propres
commentaires, reconnus par leur marqueur.

Prérequis : Python 3.10+ (bibliothèque standard uniquement) et `git`. Pour publier : `gh`, `az` ou `glab`
authentifié.
