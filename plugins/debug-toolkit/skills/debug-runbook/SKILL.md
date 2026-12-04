---
name: debug-runbook
description: "Guide le diagnostic et la résolution d'un incident de production récurrent (donnée incohérente, synchro en échec, doublon, entité non créée, event perdu) à partir du runbook de débug du projet courant (docs/debug/runbook-*.md), et enrichit ce runbook à chaque incident nouveau ou chaque trou comblé. Reconnaît la fiche qui correspond au symptôme, déroule le diagnostic, produit les requêtes SQL paramétrées que l'humain exécute (Claude n'écrit jamais en base), rappelle les points d'attention, puis met la fiche à jour. Pour un incident absent du runbook, mène l'entretien (service, symptôme, diagnostic, résolution, fréquence/risque), ancre la fiche dans le code et l'ajoute. Déclencher quand l'utilisateur dit : /debug-runbook, 'j'ai encore le bug de …', 'un commercial me remonte que …', 'la synchro Hubspot/legacy a planté', 'comment je corrige ce doublon', 'ajoute ce bug au runbook', 'documente cet incident', 'quelle requête pour réparer …', ou décrit une anomalie de données en production à corriger à la main — même sans mentionner le runbook."
user_invocable: true
---

# Debug runbook

Ce skill sert deux buts à la fois :

1. **Aider à résoudre un incident maintenant**, en suivant la procédure déjà éprouvée par l'équipe plutôt qu'en la réinventant.
2. **Capitaliser** : chaque intervention complète le runbook, qui sert ensuite de cahier des charges à un outil d'intervention (back-office, commandes console) permettant de ne plus se connecter directement à la base.

Le runbook appartient au projet (il contient des noms de tables, des flux et des procédures internes) : il vit dans le dépôt du projet, jamais dans ce plugin.

## Phase 0 — Localiser le runbook

Chercher dans le projet courant, dans cet ordre : `docs/debug/runbook-*.md`, puis tout `**/runbook*.md` hors `vendor/` et `node_modules/`.

- **Un seul trouvé** : le lire en entier. Il est court et la correspondance symptôme → fiche en dépend.
- **Plusieurs** : demander lequel concerne l'incident (souvent un par service ou par périmètre).
- **Aucun** : proposer d'en créer un à `docs/debug/runbook-<projet>.md` avec l'en-tête de `${CLAUDE_PLUGIN_ROOT}/skills/debug-runbook/references/fiche-template.md`, puis passer en phase 3.

## Phase 1 — Reconnaître l'incident

Comparer ce que décrit l'utilisateur aux sections **Symptôme**, **Déclencheur** et **Cause** de chaque fiche. Annoncer la fiche retenue (`BUG-03 — Dossier non créé après …`) en une ligne, avec la raison du rapprochement, et laisser l'utilisateur corriger si ce n'est pas la bonne.

Les fiches se renvoient souvent l'une à l'autre (une même cause racine produit plusieurs symptômes). Suivre ces liens : si la fiche dit « résolution identique à BUG-01 », dérouler BUG-01.

Si aucune fiche ne colle, ou si le rapprochement est douteux, le dire franchement et passer en phase 3. Forcer un incident dans une fiche voisine produit une correction fausse, ce qui est pire que pas de correction.

## Phase 2 — Dérouler la fiche

### Collecter les identifiants

Demander uniquement ce dont la fiche a besoin pour cet incident précis : uuid de l'entité, immatriculation, id externe (deal, société…). Un identifiant à la fois si l'utilisateur n'a pas tout sous la main.

### Diagnostic d'abord, correction ensuite

Produire les requêtes de **lecture** de la fiche avec les valeurs de l'utilisateur substituées, et attendre leur résultat avant toute requête d'écriture. La correction dépend presque toujours de ce que montre le diagnostic (quelle ligne est la « vraie », quel identifiant conserver), et une écriture lancée à l'aveugle en prod ne se rattrape pas facilement.

Pour chaque requête d'écriture :

- l'encadrer dans `BEGIN; … ` puis un `SELECT` de contrôle, et laisser l'humain choisir `COMMIT` ou `ROLLBACK` ;
- cibler par identifiant public stable (uuid), jamais par un critère large qui pourrait toucher d'autres lignes ;
- annoncer le nombre de lignes attendu (« doit affecter exactement 1 ligne ») ;
- rappeler les **Points d'attention** de la fiche juste avant : contrainte d'unicité, event non publié, effets sur d'autres systèmes.

**Claude n'exécute jamais lui-même une écriture en base**, même si un accès semble disponible : il produit la requête, l'humain la lance. Les lectures ne s'exécutent elles aussi que sur demande explicite de l'utilisateur.

Quand une étape se fait dans une interface (legacy, Hubspot, back-office), décrire l'action à mener plutôt que d'inventer une requête sur un schéma que la fiche ne documente pas.

### Ancrer dans le code quand c'est utile

Si la fiche laisse un trou (« à préciser ») que le code peut combler — nom exact d'une colonne, valeur d'un discriminant, contrainte d'unicité, flux qui publie un event —, aller lire le code du projet (entités, mapping, processors) plutôt que deviner. Citer le fichier lu.

## Phase 3 — Enrichir le runbook

C'est ce qui donne de la valeur au skill dans la durée : chaque passage doit laisser le runbook plus juste qu'avant.

### Incident déjà documenté

À la fin de l'intervention, proposer les mises à jour que l'incident a révélées, et les appliquer après accord :

- une question ouverte (`*à préciser*`, « Questions ouvertes ») à laquelle l'utilisateur a répondu ;
- une étape de diagnostic ou de résolution qui différait de la fiche ;
- un nouveau point d'attention rencontré (contrainte qui a bloqué, effet de bord observé) ;
- la fréquence, si l'utilisateur la donne.

Modifier la fiche existante plutôt que d'ajouter une note en bas : le runbook doit rester lisible d'un bloc.

### Incident nouveau

Mener l'entretien, une question groupée à la fois, sans tout redemander si l'utilisateur a déjà donné une partie des réponses :

1. **Service(s)** concerné(s).
2. **Symptôme** : ce qui est observé, qui le remonte, par quel canal.
3. **Diagnostic** : ce que l'utilisateur regarde pour confirmer (tables, requêtes, logs, interfaces).
4. **Résolution** : les actions exactes, dans l'ordre.
5. **Fréquence et risque** : à quel rythme, et ce qui casse si la correction est mal faite.

Une réponse partielle suffit pour écrire la fiche : marquer les manques `*à préciser*` et les lister en « Questions ouvertes ». Ancrer ensuite la fiche dans le code (tables, colonnes, contraintes, events, commandes console existantes qui couvrent déjà une partie du besoin), puis l'ajouter au runbook en suivant **strictement** `${CLAUDE_PLUGIN_ROOT}/skills/debug-runbook/references/fiche-template.md`, avec le prochain numéro `BUG-NN` libre.

Mettre aussi à jour la section de synthèse du runbook si elle existe (tableau d'ensemble, actions attendues de l'outil d'intervention) : une nouvelle fiche qui n'y apparaît pas sera oubliée.

### Ce qu'on ne fait pas

- Ne pas commiter le runbook sans demande : c'est un document d'équipe, son partage est une décision de l'utilisateur.
- Ne pas recopier dans la fiche de données personnelles ou métier réelles (noms de clients, uuid de prod, montants) : on y documente la procédure, pas un cas particulier. Les identifiants restent des paramètres (`:societe_uuid`).

## Sortie

Pendant l'intervention, rester conversationnel et court : fiche retenue, prochaine requête ou action, ce qu'on attend en retour.

À la fin, récapituler en quelques lignes : incident traité (`BUG-NN`), ce qui a été corrigé, ce qui a été ajouté ou modifié dans le runbook, et les questions ouvertes restantes sur cette fiche. Si une version publiée du runbook existe (artifact, page wiki), signaler qu'elle n'est plus à jour et proposer de la régénérer.
