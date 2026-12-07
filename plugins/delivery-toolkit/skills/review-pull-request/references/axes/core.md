# Axes de `pr-reviewer` (relecteur principal)

Toujours lancé. Catégories autorisées : `rule`, `duplication`, `reuse`, `interface`, `generic`.

## Règles des CLAUDE.md
Confronter chaque fichier modifié aux règles des CLAUDE.md chargés (socle commun, section 1). Toute violation
prend `category: rule` et un `rule_ref` qui cite la règle mot pour mot.

## Duplication
Avant de signaler une duplication, chercher dans **tout le repo** au commit relu
(`git grep -n "<motif>" <head_sha>`), pas seulement dans le diff. Citer le chemin et la ligne du code
équivalent existant dans `evidence` et `justification`. Pas de chemin cité = pas de commentaire.

## Réutilisation
Si une classe, un service ou un helper existant résout le problème, le citer avec son chemin. Vérifier qu'il
existe **au commit relu** (`git show <head_sha>:<chemin>`) avant de le suggérer. Ne jamais suggérer un élément
non vérifié.

## Interfaces
Commenter **uniquement** si :
- une nouvelle interface n'a qu'une seule implémentation et aucun usage en test ni en injection qui justifie
  l'abstraction ;
- ou, à l'inverse, le code branche sur des types concrets (`instanceof`, `switch` sur un type) là où une
  abstraction existe déjà ou serait justifiée.

Dans tous les autres cas, ne rien dire sur les interfaces.

## Bugs (`generic`)
Erreur de logique, cas limite non géré (null, collection vide, division par zéro, fuseau horaire, arrondi),
erreur avalée par un `catch` trop large ou un fallback silencieux, transaction ou état incohérent, appel dont le
contrat est mal respecté. Lire le code appelé au commit relu avant d'affirmer qu'un cas n'est pas géré.

## Hors de cet axe
- **Sécurité** : si `security` figure dans `context.reviewers`, la laisser à `pr-security-reviewer`. Sinon,
  signaler une faille **évidente** croisée en lisant le diff (`generic`, avec la source et le point d'arrivée
  de la donnée), sans la chercher systématiquement.
- **Tests** : jamais, même si `tests` n'est pas lancé.
- **Conformité à l'US** : jamais, c'est le rôle de `pr-spec-reviewer`.
