---
name: write-ticket-from-code
description: "Rédige un ticket standardisé — User Story, bug ou task — à partir de l'analyse de la codebase courante, puis le fait challenger par un agent contradicteur avant de le livrer. Orchestre un flow en 5 phases : cadrage (type de ticket + besoin) → exploration codebase → rédaction via l'agent ticket-writer → challenge via l'agent ticket-challenger → sortie (fichier docs/ ou inline). Chaque type suit obligatoirement son template figé ; la task reprend le bloc de task de /split-us-by-criteria. Déclencher quand l'utilisateur dit : /write-ticket-from-code, 'écris une US', 'rédige une US à partir du code', 'transforme ce besoin en User Story', 'rédige le ticket de ce bug', 'écris une issue pour ce bug', 'crée une task pour …', 'fais un ticket', ou veut formaliser une feature, un défaut ou un travail technique en ticket ancré dans le code existant."
user_invocable: true
argument-hint: "[us|bug|task] [description du besoin, du bug ou de la task]"
---

# Write Ticket From Code

Orchestre la rédaction d'un ticket standardisé à partir de l'analyse de la codebase courante. Trois types de ticket, chacun avec son template figé :

| Type | Template | Quand |
|---|---|---|
| `US` | `references/us-template.md` | Nouvelle valeur métier pour un persona (forward), ou documentation d'une feature existante (reverse) |
| `Bug` | `references/bug-template.md` | Écart entre un comportement observé et un comportement attendu déjà établi |
| `Task` | `references/standalone-task-template.md` | Livrable technique unique et vérifiable, sans valeur métier visible à lui seul |

Le template de task autonome reprend le bloc de task de `${CLAUDE_PLUGIN_ROOT}/skills/split-us-by-criteria/references/task-template.md` : une task rédigée directement et une task issue d'un découpage ont la même structure.

Chaque ticket est challengé par l'agent `ticket-challenger` avant d'être livré.

## Vue d'ensemble du flow

1. **Cadrage** — Déterminer le type de ticket, comprendre le besoin et le reformuler
2. **Exploration codebase** — Identifier le code concerné
3. **Rédaction** — Déléguer à l'agent `ticket-writer` avec le contexte collecté
4. **Challenge** — Faire relire le ticket par l'agent `ticket-challenger`, faire corriger les objections bloquantes
5. **Sortie** — Demander où écrire le résultat (fichier, inline, ou les deux)

---

## Phase 1 — Cadrage

### Type de ticket

Déduire le type de `$ARGUMENTS` ou de la demande quand il est explicite (`us`, `bug`, `task` en premier mot ; « ce bug », « cette erreur », une stacktrace → `Bug` ; « une task pour », « monter de version », « configurer » → `Task` ; « une US », « une feature » → `US`). Sinon, demander via `AskUserQuestion` :

**« Quel type de ticket rédiger ? »**
- **User Story** — une nouvelle valeur métier pour un persona, ou la documentation d'une feature existante
- **Bug** — un comportement qui s'écarte de ce qui était attendu
- **Task** — un travail technique unique (montée de version, configuration, script, nettoyage, investigation bornée)

### Besoin

Si l'utilisateur n'a pas fourni de description, demander via `AskUserQuestion` la question adaptée au type :
- **US** : « Quel est le besoin métier à transformer en US ? »
- **Bug** : « Quel est le symptôme constaté, et comment le reproduire ? »
- **Task** : « Quel est le travail à faire, et à quoi verra-t-on qu'il est fait ? »

Puis, selon le type :
- **US** — Déterminer le **mode** via `AskUserQuestion` :
  - **Forward US** — L'US décrit une feature à venir (codebase = contexte/contraintes existantes).
  - **Reverse US** — L'US documente une feature **déjà implémentée** (pour rattrapage documentaire).
- **Bug** — Recueillir ce que l'utilisateur sait déjà : environnement, résultat attendu et sa source, preuves (log, stacktrace, issue Sentry, capture), sévérité ressentie. Ne pas bloquer si une partie manque : elle deviendra une question ouverte.
- **Task** — Demander si la task est rattachée à un ticket parent (US, epic, bug) et, si oui, lequel.

Reformuler en 3-5 lignes (US : persona, déclencheur, résultat attendu · Bug : symptôme, condition, attendu · Task : livrable, déclencheur, vérification) et confirmer avec `AskUserQuestion` : « Ma reformulation est-elle correcte ? » (Oui / Non, je précise).

Si la reformulation révèle un autre type que celui annoncé (un « bug » dont le comportement attendu n'a jamais été spécifié est une US ; une « task » qui porte une valeur métier visible est une US), le dire et proposer de basculer.

---

## Phase 2 — Exploration codebase

Identifier les artefacts du code pertinents **avant** de rédiger.

1. **Stack du projet** — Lire rapidement `composer.json`, `package.json`, `README.md`, ou équivalent, pour identifier la techno et adapter les spécifications techniques.
2. **Recherche ciblée** — Selon le besoin formulé :
   - Endpoints API existants liés → `Grep` sur les routes / contrôleurs
   - Entités / agrégats concernés → `Glob` sur `src/Domain/`, `src/Entity/`, etc.
   - Events / messages liés → `Grep` sur `Event`, `Message`, `Handler`
   - Tests existants couvrant la zone → `Glob` sur `tests/`
3. **Comportement actuel** — `Read` les 2-5 fichiers les plus pertinents pour comprendre le comportement existant.
4. **Spécifique au bug** — Partir du point d'entrée de la reproduction (route, commande, message) ou de la stacktrace, suivre le chemin d'exécution jusqu'au point de défaillance, puis remonter jusqu'à l'endroit où l'état invalide est produit. `git log` / `git blame` sur la zone pour repérer un changement récent. Ne rien corriger.

Garder en mémoire :
- La liste des fichiers consultés (avec lignes pertinentes : `path/file.php:42`)
- Le résumé du comportement actuel observé
- **US / Task** : le gap entre l'existant et le besoin · **Bug** : le chemin d'exécution, la cause probable, le commit d'introduction s'il est identifié

Si la codebase ne contient rien de pertinent (feature totalement neuve), le noter et continuer.

---

## Phase 3 — Rédaction via l'agent ticket-writer

Déléguer la rédaction à l'agent `ticket-writer` via le tool `Agent` (subagent_type=`ticket-writer`).

**Prompt à fournir à l'agent** — inclure :
- Le **type** de ticket (`US`, `Bug` ou `Task`)
- Le besoin reformulé et confirmé en Phase 1
- **US** : le mode (forward / reverse) et le persona ciblé · **Bug** : les éléments recueillis (environnement, attendu et sa source, preuves) · **Task** : le ticket parent s'il existe
- La synthèse de l'exploration codebase (Phase 2)
- L'instruction explicite : « Lire d'abord le template du type (voir le tableau « Structure obligatoire selon le type » de ta définition) puis rédiger le ticket en suivant ce template à la lettre. »

L'agent retourne le ticket complet en Markdown.

---

## Phase 4 — Challenge via l'agent ticket-challenger

Déléguer la relecture à l'agent `ticket-challenger` via le tool `Agent` (subagent_type=`ticket-challenger`), avec : le type, le mode `codebase`, le ticket rédigé, et la synthèse transmise au rédacteur en Phase 3.

L'agent retourne un verdict (`PRÊT` / `À RETRAVAILLER`), des objections graduées (`BLOQUANT` / `SUGGESTION`) et, si besoin, des questions pour l'utilisateur.

1. **Questions pour l'utilisateur** — S'il y en a, les poser via `AskUserQuestion` (4 au maximum par appel, les plus structurantes d'abord) avant toute correction.
2. **Verdict `À RETRAVAILLER`** — Renvoyer à l'agent `ticket-writer` le ticket, les objections et les réponses de l'utilisateur. Il corrige chaque objection bloquante ou justifie de l'écarter, et retourne le ticket complet. Puis relancer `ticket-challenger` sur la nouvelle version en lui transmettant ses objections précédentes.
3. **Deux tours de correction au maximum.** S'il reste des objections bloquantes après le second tour, les présenter à l'utilisateur et demander via `AskUserQuestion` : « Livrer tel quel (les objections restantes sont ajoutées aux Questions ouvertes) » / « Je tranche maintenant » / « Un tour de plus ».
4. **Verdict `PRÊT`** — Passer à la sortie. Les suggestions non appliquées sont listées à l'utilisateur en une ligne chacune, sans relancer de tour.

Ne jamais réécrire le ticket soi-même pendant cette phase : seul `ticket-writer` le modifie.

---

## Phase 5 — Sortie

Demander à l'utilisateur via `AskUserQuestion` :

**« Où écrire le ticket ? »**
- **Fichier dans le repo courant** (recommandé) — chemin selon le type, voir ci-dessous
- **Inline dans la conversation uniquement**
- **Les deux**

### Convention de nommage du fichier

| Type | Dossier | Nom |
|---|---|---|
| `US` | `docs/user-stories/` | `US-<domaine>-<slug>.md` |
| `Bug` | `docs/bugs/` | `BUG-<domaine>-<slug>.md` |
| `Task` | `docs/tasks/` | `TASK-<domaine>-<slug>.md` |

- Domaine : extrait du titre `[Domaine] …`, en kebab-case (`Société` → `societe`, `Webhook Hubspot` → `webhook-hubspot`).
- Slug : 3-6 mots résumant l'action ou le symptôme, en kebab-case ASCII (`creer-avec-validation-siret`, `erreur-500-siret-avec-espaces`).

Si le dossier n'existe pas dans le repo, le créer. Si le fichier existe déjà, demander avant d'écraser.

### Si sortie fichier

- `Write` le fichier
- Afficher à l'utilisateur le chemin créé
- Proposer (sans agir) de commiter via le skill `git-workflow` si disponible

### Si sortie inline

Restituer directement le ticket dans la réponse, formaté en Markdown.

### Suites possibles

- **US** : `/split-us-by-criteria` pour la découper en tasks fonctionnelles, `/split-spec-by-layer` pour un découpage par couche.
- **Bug** : `/debug-toolkit:deep-debugging` pour prouver la cause et corriger en TDD, si le plugin est installé.

---

## Règles transverses

- **Langue** : tout le flow et toutes les questions sont en français.
- **Pas d'écriture prématurée** : aucun fichier n'est créé avant la Phase 5.
- **Lecture seule sur le code** : même pour un bug, ce skill décrit le défaut et ne modifie aucun fichier du projet.
- **Pas de devinette** : si l'exploration codebase ne suffit pas à lever une ambiguïté, l'agent `ticket-writer` la liste en « Questions ouvertes » dans le ticket plutôt que d'inventer.
- **Un seul ticket par invocation** : si le besoin couvre plusieurs sujets, proposer à l'utilisateur de le découper et relancer le skill pour chaque ticket.
