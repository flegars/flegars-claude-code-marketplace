# Template standardisé d'un ticket de bug

> Ce template est la **structure de référence figée** utilisée par le plugin `product-toolkit` pour les tickets de type **bug**. Tout bug généré par le plugin DOIT respecter intégralement cette structure et l'ordre des sections.

Un bug décrit un **écart entre un comportement observé et un comportement attendu déjà établi** (US, règle métier, documentation, comportement antérieur). Si le comportement attendu n'a jamais été spécifié ni livré, ce n'est pas un bug : c'est une User Story (`us-template.md`).

Chaque section ci-dessous est obligatoire sauf mention explicite « *(si applicable)* ».

---

## Titre

Un titre qui décrit le **symptôme**, pas la cause supposée ni le correctif.

**Format obligatoire** : `[Domaine] Symptôme constaté + condition de déclenchement`

Exemples :
- `[Société] La création renvoie une erreur 500 quand le SIRET contient des espaces`
- `[Partenaire] La liste des deals en cours affiche les deals clôturés après un changement de filtre`
- `[Webhook Hubspot] L'événement contact.created est traité deux fois quand Hubspot le rejoue`

---

## Constat

2 à 4 lignes : qui rencontre le problème, sur quelle action, ce qui se passe, depuis quand (date du premier signalement si connue).

---

## Environnement

- **Environnement** : production, recette, préproduction, dev local
- **Version / commit déployé** *(si connu)*
- **Client** : navigateur et version, application, appelant d'API ou système externe
- **Compte / rôle** utilisé pour reproduire (jamais d'identifiant personnel réel : un rôle ou un compte de test)
- **Données concernées** : identifiants techniques des entités en cause, masqués si sensibles

---

## Étapes de reproduction

Liste numérotée, avec des **valeurs concrètes** à chaque étape :

1. Se connecter en tant que `administrateur back-office`
2. Ouvrir `/societes/nouvelle`
3. Saisir le SIRET `123 456 789 01234`
4. Cliquer sur « Créer »

**Reproductibilité** : systématique · intermittente (préciser la fréquence observée, ex. 3 essais sur 10) · non reproduite (préciser ce qui a été tenté).

---

## Résultat observé

Ce qui se passe exactement : message affiché mot pour mot, code HTTP, valeur incorrecte, état de l'entité en base, absence d'effet attendu.

---

## Résultat attendu

Ce qui devrait se passer exactement, avec la **source de la règle** : US (`US-XXX`, scénario « … »), règle métier documentée, documentation d'API, ou comportement antérieur (version / date où cela fonctionnait). Sans source identifiable, taguer `[HYPOTHÈSE]` et reporter en « Questions ouvertes ».

---

## Impact & sévérité

- **Sévérité** (une seule valeur, justifiée) :
  - `Bloquant` — un processus métier est impossible et aucun contournement n'existe, ou des données sont corrompues / perdues, ou une faille de sécurité est exposée.
  - `Majeur` — un processus métier est dégradé ; un contournement existe mais il est coûteux ou risqué.
  - `Mineur` — gêne réelle, contournement simple, aucune donnée affectée.
  - `Cosmétique` — affichage, libellé, alignement, sans effet sur le processus.
- **Utilisateurs touchés** : persona(s) et volume estimé
- **Fréquence** : à chaque occurrence de l'action, sous condition (laquelle), ponctuelle
- **Contournement** : procédure exacte, ou « Aucun »
- **Régression** : oui / non / inconnu — si oui, version, date ou commit d'introduction s'il est identifié

---

## Preuves *(si applicable)*

Logs, stacktrace, issue Sentry (lien ou short-id), captures d'écran, identifiants de requête, extraits de payload. **Masquer toute donnée personnelle ou secret** (email, IBAN, token, mot de passe).

---

## Analyse

Selon l'origine du ticket, inclure **l'un** des sous-blocs suivants (jamais les deux) :

### Localisation dans la codebase *(si le bug est rédigé avec accès au code)*
- **Chemin d'exécution** : point d'entrée → étapes → point de défaillance, chaque étape ancrée `path/to/file.php:42` réellement lu
- **Cause probable** : l'endroit où l'état invalide est produit (pas seulement celui où il fait planter), taguée `[HYPOTHÈSE]` tant qu'elle n'est pas prouvée par une reproduction
- **Commit d'introduction** *(si identifié via `git log` / `git blame`)*
- **Occurrences sœurs** *(si applicable)* : autres endroits du code qui reproduisent le même défaut

### Sources analysées *(si le bug est rédigé à partir d'un signalement, sans accès au code)*
- Sources exploitées : ex. « mail du support du 2026-07-10 », « issue Sentry PROJ-123 », « capture fournie par le commercial »
- Éléments concrets retenus de chaque source
- Zones où les sources sont muettes → à reporter en « Questions ouvertes » plutôt qu'à deviner

> Ce ticket **décrit** le bug, il ne prescrit pas le correctif. Une piste de correction peut figurer ici en une ligne, marquée comme piste.

---

## Critères d'acceptance du correctif (Given/When/Then)

Format **Gherkin obligatoire**, avec des valeurs concrètes. Inclure **systématiquement** :
- Le scénario qui reproduit le bug, réécrit avec le résultat attendu
- Les scénarios voisins qui doivent continuer de fonctionner (non-régression)
- Le cas de bord qui a révélé le bug, et ses variantes proches (ex. espaces en tête, en fin, multiples)

```gherkin
Scénario : Création d'une société avec un SIRET saisi avec des espaces
  Étant donné un administrateur back-office connecté
  Quand il crée une société avec le SIRET "123 456 789 01234"
  Alors la société est créée avec le SIRET "12345678901234"
  Et la réponse a le code HTTP 201
```

Exigence implicite de tout correctif : un **test automatisé de non-régression** qui échoue avant le correctif et passe après.

---

## Périmètre du correctif

- **IN** : ce que le correctif doit traiter
- **OUT** : ce qui est explicitement exclu (refactoring opportuniste, autres défauts constatés en chemin → renvoyés à leurs propres tickets)
- **Reprise de données** *(si applicable)* : les données déjà corrompues doivent-elles être corrigées, et par qui (script, intervention manuelle) ?

---

## Estimation de complexité suggérée

Estimation en story points (1, 2, 3, 5, 8, 13) avec justification : localisation connue ou à investiguer, nombre de chemins touchés, reprise de données, risque de régression.

**Estimation : X points** — *Justification : …*

---

## Questions ouvertes *(si applicable)*

Toute hypothèse non confirmée apparaît ici, numérotée et classée par priorité. Chaque question propose des options avec leurs implications.

Toute hypothèse non confirmée est taguée `[HYPOTHÈSE]` directement dans le corps du ticket là où elle est utilisée.

---

## Anti-patterns à NE PAS reproduire

- ❌ « Ça ne marche pas » / « Erreur sur la page » → Quel symptôme exact, sur quelle action ?
- ❌ Titre qui nomme le correctif (« Ajouter un trim sur le SIRET ») au lieu du symptôme.
- ❌ Étapes de reproduction sans valeurs concrètes (« saisir un SIRET invalide »).
- ❌ Résultat attendu sans source (« il devrait marcher normalement »).
- ❌ Sévérité sans justification, ou `Bloquant` alors qu'un contournement simple existe.
- ❌ Cause présentée comme certaine sans reproduction ni lecture du code.
- ❌ Critères d'acceptance qui ne couvrent que le cas signalé, sans non-régression.
- ❌ Plusieurs bugs indépendants dans un seul ticket.
- ❌ Une évolution fonctionnelle déguisée en bug (le comportement « attendu » n'a jamais été spécifié).
- ❌ Données personnelles ou secrets en clair dans les preuves.
