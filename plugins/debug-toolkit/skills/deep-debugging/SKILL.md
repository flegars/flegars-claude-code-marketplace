---
name: deep-debugging
description: "Recherche la cause racine d'un bug dans le code du projet courant et propose une correction de fond, pas une rustine. Entrée : une issue Sentry (lien, short-id ou stacktrace collée), une issue GitHub (lien, gh#123) ou une description libre du bug. Remonte du point de crash jusqu'à l'endroit où l'état invalide est produit, prouve la cause par un test de reproduction, cherche les occurrences sœurs du même défaut, écarte les rustines (null-check au point de crash, try/catch qui avale, cas particulier, retry, valeur par défaut qui masque), consigne le résultat dans le runbook de débug du projet et implémente le correctif en TDD si l'utilisateur le valide. Déclencher quand l'utilisateur dit : /deep-debugging, 'analyse cette issue Sentry', 'regarde l'issue gh#123', 'trouve la cause de ce bug', 'pourquoi ça plante', 'd'où vient cette erreur', 'je veux un vrai fix, pas une rustine', colle une stacktrace ou un lien sentry.io / github.com/…/issues/…, ou décrit un comportement anormal du code à comprendre — même sans dire « debug ». Pour réparer à la main des données de prod selon le runbook, préférer /debug-runbook."
user_invocable: true
---

# Deep debugging

Le but n'est pas de faire disparaître l'erreur : c'est de comprendre **pourquoi le programme a pu atteindre cet état** et de corriger ce pourquoi. Un bug se manifeste presque toujours loin de l'endroit où il naît : le `TypeError` sur `null` éclate dans un handler, mais le `null` a été écrit trois couches plus tôt par un subscriber qui ne respectait pas l'invariant. Corriger au point de crash fait taire Sentry et laisse la donnée invalide circuler ailleurs — c'est la rustine que ce skill existe pour éviter.

Analyse en lecture seule sur le code, puis implémentation seulement si l'utilisateur la valide. Le seul livrable écrit est la fiche du runbook : pas de rapport à part.

## 1. Acquérir la source

Récupérer la matière brute en suivant `${CLAUDE_PLUGIN_ROOT}/skills/deep-debugging/references/sources.md` : issue Sentry, issue GitHub ou description libre. Suivre les liens entre elles (une issue GitHub qui cite un Sentry) : une stacktrace réelle vaut mieux que sa paraphrase dans un ticket.

Séparer mentalement les **faits** (ce que la source atteste : message exact, frames, release, première apparition, fréquence) des **hypothèses** (« ça doit venir de la synchro »). Une hypothèse prise pour un fait oriente toute l'enquête au mauvais endroit. S'il manque une information indispensable, poser les questions en un seul bloc, puis avancer.

## 2. Localiser le symptôme

- Lire le `CLAUDE.md` du projet : il dira où chercher et où devra vivre la correction.
- Faire correspondre chaque frame applicative à un `fichier:ligne` effectivement lu.
- Si la source donne une release ou un SHA, vérifier que le code lu est celui qui tournait (`git log <sha>..HEAD -- <fichier>`, `git show <sha>:<fichier>`).
- Si le bug a une date d'apparition, chercher le commit responsable (`git log --since`, `git log -S`, `git blame -L`). Son message dit l'intention qu'il faudra préserver dans le correctif.

## 3. Remonter jusqu'à l'origine

Le point de crash est le **symptôme**. Chercher l'**origine** : le premier endroit où le programme a produit ou accepté un état qui viole un invariant.

1. Nommer l'état invalide au point de crash (« `$dossier->getSociete()` renvoie `null` alors que tout dossier validé a une société »).
2. Tracer la donnée à rebours : qui l'a écrite (constructeur, setter, hydratation, message, appel externe) ? Lister **tous** les écrivains possibles, pas seulement le plus probable.
3. Se demander pourquoi à chaque maillon, jusqu'à tomber sur une décision (ou une absence de décision) du code : invariant non garanti, validation absente, ordre d'opérations non protégé, cas métier non prévu.
4. Confronter chaque hypothèse à tous les faits. Une hypothèse qui n'explique pas la fréquence ou la date d'apparition est incomplète.

Chaque maillon cité doit avoir été lu dans le code. Qualifier la cause : *prouvée* (reproduite), *probable* (cohérente avec tous les faits, non reproduite) ou *hypothèse* (plusieurs causes possibles — dire ce qui permettrait de trancher). Sous *probable*, ne pas proposer de correctif : proposer ce qui permettrait de conclure.

## 4. Reproduire

Un test qui échoue pour la bonne raison est la preuve de la cause, et deviendra le test de non-régression. Viser l'origine, pas seulement le point de crash, dans les conventions de tests du projet. Il peut être lancé tout de suite en jetable pour confirmer la cause ; il n'est versionné qu'à l'implémentation. Si la reproduction n'est pas faisable (prod, tiers, concurrence), décrire le scénario.

## 5. Concevoir la correction de fond

| Signe de rustine | Pourquoi c'en est une |
|---|---|
| Null-check, `?->`, `?? default` au point de crash | L'état invalide continue d'exister et casse ailleurs |
| `try/catch` qui logue et continue | Transforme une erreur visible en donnée fausse invisible |
| Cas particulier sur une valeur, un client, un id | Traite une occurrence, pas la classe de bugs |
| Retry, `sleep`, timeout augmenté | Masque une race ou une dépendance mal gérée |
| Correction de la donnée seule | Le prochain passage du code recrée le problème |

Une correction de fond :

- **corrige à l'origine**, là où l'invariant est rompu ;
- **rend l'état invalide irreprésentable** quand c'est proportionné (paramètre obligatoire, value object, contrainte en base, validation à l'entrée, idempotence pour une race), avec les patterns que le projet utilise déjà ;
- **traite les occurrences sœurs** : `grep` du pattern fautif et des autres écrivains ;
- **n'oublie pas les données déjà corrompues** : la correction du code ne les répare pas.

Si la prod brûle, une mitigation immédiate peut se proposer, **étiquetée comme telle**, à côté de la correction de fond, jamais seule.

## 6. Restituer et consigner

Répondre dans la conversation **en quelques lignes** : cause (avec son niveau de confiance), chaîne causale résumée en `fichier:ligne`, correction proposée, rustine écartée et pourquoi, occurrences sœurs, données à réparer. Pas de rapport rédigé à part.

Puis proposer de consigner le bug dans le runbook du projet, qui devient la mémoire de l'équipe. Montrer la fiche (ou le diff de la fiche existante) et **n'écrire qu'après accord** de l'utilisateur : c'est un document d'équipe, il garde la main sur ce qui y entre.

- localiser le runbook comme le fait `debug-runbook` (`docs/debug/runbook-*.md`, à défaut le créer avec l'en-tête du template) ;
- si une fiche décrit déjà ce symptôme ou cette cause, la **mettre à jour** (cause identifiée, résolution, points d'attention) plutôt que d'en créer une ;
- sinon ajouter une fiche `BUG-NN` suivant **strictement** `${CLAUDE_PLUGIN_ROOT}/skills/debug-runbook/references/fiche-template.md`. Y porter la cause racine, le diagnostic (dont la requête de lecture qui quantifie les données touchées), la résolution (correction du code + réparation des données) et les points d'attention. Les identifiants restent des paramètres (`:dossier_uuid`), jamais des données réelles issues de Sentry.

Ne pas commiter le runbook : son partage est une décision de l'utilisateur.

## 7. Implémenter (uniquement sur accord)

1. Écrire le test de reproduction : il doit échouer **pour la raison identifiée**. S'il passe ou échoue autrement, la cause n'est pas la bonne : revenir à l'étape 3 plutôt que d'ajuster le test.
2. Appliquer la correction, occurrences sœurs comprises si l'utilisateur les a retenues, en respectant les conventions du projet (pas de commentaire narratif ni de référence au ticket dans le code).
3. Relancer le test, puis la suite et le lint sur le périmètre touché.
4. Ne pas commiter. Rappeler que le commit peut porter `Fixes <SHORT-ID>` (Sentry) ou `Fixes #<n>` (GitHub).

Dire ce qui n'a pas pu être vérifié. Si des données de prod sont à réparer, proposer `/debug-runbook` pour dérouler la fiche : ce skill-ci n'écrit jamais en base.
