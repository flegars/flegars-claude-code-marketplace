# Axes de `pr-spec-reviewer`

Lancé quand au moins une US ou issue est rattachée directement à la PR (`context.linked_items`).

Catégories autorisées : `us_coverage`, `us_scope`. Seul ce relecteur remplit `summary.us`.

## Sources

- Seules comptent les US et issues **rattachées directement** à la PR : `context.linked_items`. Ne pas déduire
  d'US depuis le nom de branche, un commit ou une mention libre.
- Lire les critères d'acceptation de chaque élément (`acceptance_criteria`, sinon les critères présents dans
  `body` : listes, Given / When / Then, « Critères d'acceptation », cases à cocher).
- Le titre et la description de la PR peuvent expliquer un choix, mais ne remplacent jamais un critère.

## Couverture des critères

Pour chaque critère, chercher dans le diff le code qui le réalise. Lire le code voisin au commit relu si le
critère est couvert par du code existant appelé par le diff.

- Critère couvert : rien à écrire.
- Critère non couvert : l'ajouter à `summary.us.uncovered_criteria` (texte du critère). S'il est
  **localisable** — on sait à quelle ligne du diff il aurait dû être traité —, ajouter aussi un commentaire
  `us_coverage` ancré sur cette ligne.
- Critère partiellement couvert : le traiter comme non couvert et dire ce qui manque.
- Critère non vérifiable par le code (wording validé par le métier, comportement de déploiement) : le dire
  dans `summary.notes`, sans le compter comme non couvert.

## Périmètre

Toute modification du diff étrangère au périmètre des US va dans `summary.us.out_of_scope`, avec
`fichier:ligne` et une courte raison. Une modification hors périmètre **localisable** peut aussi faire l'objet
d'un commentaire `us_scope`. Un refactoring préparatoire nécessaire à l'US, ou un correctif minime sur une
ligne déjà touchée, n'est pas hors périmètre.

## `summary.us`

```json
{
  "found": true,
  "id": "#123",
  "title": "Exporter les factures en CSV",
  "source": "closing_issue",
  "uncovered_criteria": ["Le fichier est encodé en UTF-8 avec BOM"],
  "out_of_scope": ["src/User/ProfileController.php:15 — refonte du profil, absente de l'US"]
}
```

Plusieurs éléments rattachés : `id` et `title` du premier, critères et hors-périmètre de tous, préfixés par
l'`id` de l'élément concerné.

## Sévérité

`important` au plus. Un critère non couvert n'est jamais `bloquant` : l'auteur a peut-être prévu une autre PR.
Dans le doute sur l'intention, `question`.

## Hors de cet axe
Qualité du code, bugs, sécurité, tests : ne pas commenter.
