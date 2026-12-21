---
name: write-ticket-from-brief
description: "Rédige un ticket standardisé — User Story, bug ou task — à partir d'un brief externe, sans accès à la codebase, puis le fait challenger par un agent contradicteur avant de le livrer. Sources acceptées : texte collé inline (recueil de besoin, signalement du support, notes), description de maquette / UI, fichier local (.md/.txt/.pdf), URL de doc partagée (Notion, Confluence…), ou un ancien ticket à mettre à jour. Orchestre un flow en 5 phases : cadrage (type de ticket + besoin) → acquisition & lecture des sources → rédaction via l'agent ticket-drafter → challenge via l'agent ticket-challenger → sortie (fichier docs/ ou inline). Chaque type suit obligatoirement son template figé ; la task reprend le bloc de task de /split-us-by-criteria. Pensé pour Claude cowork ou le cadrage amont, quand le code n'est pas disponible. Déclencher quand l'utilisateur dit : /write-ticket-from-brief, 'écris une US sans le code', 'rédige une US à partir de cette maquette', 'transforme ce recueil de besoin en User Story', 'fais un ticket de bug à partir de ce mail', 'transforme ce signalement en bug', 'rédige une task à partir de ce doc', 'mets à jour cette US', ou fournit un brief/maquette/URL/ticket à formaliser ou réviser."
user_invocable: true
argument-hint: "[us|bug|task] [chemin/brief.md | chemin/ancien-ticket.md | lien-maquette | url-doc | texte du besoin]"
---

# Write Ticket From Brief

Orchestre la rédaction d'un ticket standardisé à partir d'un **brief externe**, **sans accès à la codebase**. C'est le pendant « sans code » du skill `write-ticket-from-code` : mêmes types de ticket, mêmes templates figés (partagés), même challenge, même exigence de rigueur ; seule la matière première change (recueil de besoin, signalement, maquette, fichier ou doc externe).

| Type | Template | Quand |
|---|---|---|
| `US` | `${CLAUDE_PLUGIN_ROOT}/skills/write-ticket-from-code/references/us-template.md` | Nouvelle valeur métier pour un persona |
| `Bug` | `${CLAUDE_PLUGIN_ROOT}/skills/write-ticket-from-code/references/bug-template.md` | Écart entre un comportement observé et un comportement attendu déjà établi |
| `Task` | `${CLAUDE_PLUGIN_ROOT}/skills/write-ticket-from-code/references/standalone-task-template.md` | Livrable technique unique et vérifiable, sans valeur métier visible à lui seul |

Cas d'usage typiques : **Claude cowork** (pas de repo monté), cadrage amont par un PO/PM, formalisation d'une maquette ou d'un compte-rendu de réunion en spec, mise en forme d'un signalement du support en ticket de bug.

## Vue d'ensemble du flow

1. **Cadrage** — Déterminer le type de ticket, comprendre le besoin et le reformuler
2. **Acquisition & lecture des sources** — Récupérer la matière (inline / fichier / URL / maquette décrite / ancien ticket)
3. **Rédaction** — Déléguer à l'agent `ticket-drafter` avec le contexte collecté
4. **Challenge** — Faire relire le ticket par l'agent `ticket-challenger`, faire corriger les objections bloquantes
5. **Sortie** — Demander où écrire le résultat (fichier, inline, ou les deux)

---

## Phase 1 — Cadrage

### Type de ticket

Déduire le type de `$ARGUMENTS` ou de la demande quand il est explicite (`us`, `bug`, `task` en premier mot ; « ce bug », « ça plante », un signalement d'erreur → `Bug` ; « une task pour », « monter de version », « configurer » → `Task` ; « une US », une maquette, un recueil de besoin → `US` ; un ancien ticket → le type de ce ticket). Sinon, demander via `AskUserQuestion` :

**« Quel type de ticket rédiger ? »**
- **User Story** — une nouvelle valeur métier pour un persona
- **Bug** — un comportement qui s'écarte de ce qui était attendu
- **Task** — un travail technique unique (montée de version, configuration, script, nettoyage, investigation bornée)

### Besoin

Si l'utilisateur n'a pas fourni de description, demander via `AskUserQuestion` la question adaptée au type :
- **US** : « Quel est le besoin métier à transformer en US ? »
- **Bug** : « Quel est le symptôme constaté, et comment le reproduire ? »
- **Task** : « Quel est le travail à faire, et à quoi verra-t-on qu'il est fait ? »

Pour une **task**, demander aussi si elle est rattachée à un ticket parent (US, epic, bug) et, si oui, lequel.

Reformuler en 3-5 lignes (US : persona, déclencheur, résultat attendu · Bug : symptôme, condition, attendu · Task : livrable, déclencheur, vérification) et confirmer avec `AskUserQuestion` : « Ma reformulation est-elle correcte ? » (Oui / Non, je précise).

Si la reformulation révèle un autre type que celui annoncé, le dire et proposer de basculer.

> Ce skill ne propose pas le choix forward / reverse US : sans codebase, il n'y a pas de « reverse » (documenter du code existant). Une US est toujours prospective et ancrée dans le brief.

---

## Phase 2 — Acquisition & lecture des sources

Identifier **d'où vient la matière** puis la récupérer. Si un argument a été passé au slash command (`$ARGUMENTS`), l'interpréter directement sans reposer la question :
- un **chemin de fichier** (`.md` / `.txt` / `.pdf`) → source « fichier local » (ou « ancien ticket à mettre à jour » si le fichier est déjà un ticket au format du plugin) ;
- une **URL** → source « URL / doc externe » (ou « maquette » si c'est un lien de maquette) ;
- du **texte libre** → source « texte collé inline ».

Si la source n'est pas évidente (aucun argument, ou argument ambigu), demander via `AskUserQuestion` : **« Quelle est la source du besoin ? »** (choix multiple) :

- **Texte collé inline** — résumé de recueil de besoin, signalement du support, notes de réunion, description libre déjà dans la conversation.
- **Description de maquette / UI** — écran(s) décrits (champs, ordre, états, messages) pour dériver les critères UI.
- **Fichier local** — un `.md` / `.txt` / `.pdf` dans le répertoire de travail (à lire avec `Read` ; localiser avec `Glob`/`Grep` au besoin ; un PDF se lit via `Read` avec le paramètre de pages).
- **URL / doc externe** — Notion, Confluence, doc partagée (à récupérer avec `WebFetch`).
- **Ancien ticket à mettre à jour** — un fichier de ticket existant (souvent sous `docs/user-stories/`, `docs/bugs/` ou `docs/tasks/`) à faire évoluer : on repart du ticket actuel comme base, on applique les changements demandés, et on réécrit le ticket complet au même format figé (jamais un patch partiel). Signaler dans « Questions ouvertes » ce qui a changé si ce n'est pas explicite.

Récupérer effectivement le contenu des sources retenues (lecture fichier, fetch URL). **Ne pas explorer de codebase** : ce skill part du brief, même si un repo est présent.

Garder en mémoire :
- La liste des sources exploitées (avec identifiant lisible : nom de fichier, titre de maquette, URL)
- Les éléments concrets retenus de chaque source (champs, écrans, règles, contraintes ; pour un bug : symptôme, étapes, messages, environnement, preuves)
- Le **besoin / gap** à combler tel qu'il ressort des sources
- Les **zones muettes** des sources (ce qu'elles ne précisent pas) → deviendront des « Questions ouvertes »

Si une ambiguïté ne peut être levée qu'en lisant du code (typiquement : la cause d'un bug), le noter : suggérer à l'utilisateur le skill `write-ticket-from-code` (mode codebase) pour cette partie.

---

## Phase 3 — Rédaction via l'agent ticket-drafter

Déléguer la rédaction à l'agent `ticket-drafter` via le tool `Agent` (subagent_type=`ticket-drafter`).

**Prompt à fournir à l'agent** — inclure :
- Le **type** de ticket (`US`, `Bug` ou `Task`)
- Le besoin reformulé et confirmé en Phase 1
- **US** : le persona ciblé · **Task** : le ticket parent s'il existe
- La synthèse des sources (sources exploitées + éléments retenus + gap + zones muettes)
- Le contenu brut pertinent des sources (texte collé, extraits de fichier, contenu fetché)
- L'instruction explicite : « Lire d'abord le template du type (voir le tableau « Structure obligatoire selon le type » de ta définition) puis rédiger le ticket en suivant ce template à la lettre, en utilisant le sous-bloc « Sources analysées ». »

L'agent retourne le ticket complet en Markdown.

---

## Phase 4 — Challenge via l'agent ticket-challenger

Déléguer la relecture à l'agent `ticket-challenger` via le tool `Agent` (subagent_type=`ticket-challenger`), avec : le type, le mode `brief`, le ticket rédigé, la synthèse des sources et leur contenu brut transmis au rédacteur en Phase 3.

L'agent retourne un verdict (`PRÊT` / `À RETRAVAILLER`), des objections graduées (`BLOQUANT` / `SUGGESTION`) et, si besoin, des questions pour l'utilisateur.

1. **Questions pour l'utilisateur** — S'il y en a, les poser via `AskUserQuestion` (4 au maximum par appel, les plus structurantes d'abord) avant toute correction.
2. **Verdict `À RETRAVAILLER`** — Renvoyer à l'agent `ticket-drafter` le ticket, les objections et les réponses de l'utilisateur. Il corrige chaque objection bloquante ou justifie de l'écarter, et retourne le ticket complet. Puis relancer `ticket-challenger` sur la nouvelle version en lui transmettant ses objections précédentes.
3. **Deux tours de correction au maximum.** S'il reste des objections bloquantes après le second tour, les présenter à l'utilisateur et demander via `AskUserQuestion` : « Livrer tel quel (les objections restantes sont ajoutées aux Questions ouvertes) » / « Je tranche maintenant » / « Un tour de plus ».
4. **Verdict `PRÊT`** — Passer à la sortie. Les suggestions non appliquées sont listées à l'utilisateur en une ligne chacune, sans relancer de tour.

Ne jamais réécrire le ticket soi-même pendant cette phase : seul `ticket-drafter` le modifie.

---

## Phase 5 — Sortie

Demander à l'utilisateur via `AskUserQuestion` :

**« Où écrire le ticket ? »**
- **Fichier dans le répertoire courant** (recommandé si un répertoire de travail est disponible) — chemin selon le type, voir ci-dessous
- **Inline dans la conversation uniquement** (par défaut en Claude cowork si aucun répertoire n'est monté)
- **Les deux**

### Convention de nommage du fichier

| Type | Dossier | Nom |
|---|---|---|
| `US` | `docs/user-stories/` | `US-<domaine>-<slug>.md` |
| `Bug` | `docs/bugs/` | `BUG-<domaine>-<slug>.md` |
| `Task` | `docs/tasks/` | `TASK-<domaine>-<slug>.md` |

- Domaine : extrait du titre `[Domaine] …`, en kebab-case (`Société` → `societe`, `Webhook Hubspot` → `webhook-hubspot`).
- Slug : 3-6 mots résumant l'action ou le symptôme, en kebab-case ASCII (`creer-avec-validation-siret`, `erreur-500-siret-avec-espaces`).

Si le dossier n'existe pas, le créer. Si le fichier existe déjà (hors mise à jour d'un ancien ticket demandée explicitement), demander avant d'écraser.

### Si sortie fichier

- `Write` le fichier
- Afficher à l'utilisateur le chemin créé
- Proposer (sans agir) de commiter via le skill `git-workflow` si disponible

### Si sortie inline

Restituer directement le ticket dans la réponse, formaté en Markdown.

---

## Règles transverses

- **Langue** : tout le flow et toutes les questions sont en français.
- **Sans codebase par construction** : ce skill n'explore jamais de code. Pour ancrer un ticket dans du code existant, utiliser `write-ticket-from-code`.
- **Pas d'écriture prématurée** : aucun fichier n'est créé avant la Phase 5.
- **Pas de devinette** : si les sources ne suffisent pas à lever une ambiguïté, l'agent `ticket-drafter` la liste en « Questions ouvertes » (et tague `[HYPOTHÈSE]` dans le corps) plutôt que d'inventer.
- **Un seul ticket par invocation** : si le besoin couvre plusieurs sujets, proposer à l'utilisateur de le découper et relancer le skill pour chaque ticket.
