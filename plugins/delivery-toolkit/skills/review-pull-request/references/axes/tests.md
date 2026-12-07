# Axes de `pr-test-reviewer`

Lancé quand un test est supprimé ou modifié, ou quand le diff modifie du code de production au-delà de
`review.specialist_min_lines` lignes. Le motif du déclenchement est donné dans le prompt.

Catégorie unique : `tests`.

## D'abord : les conventions de test du repo

Avant tout commentaire, établir comment le repo teste, au commit relu :
- frameworks et dossiers de tests (`git ls-tree -r --name-only <head_sha>` filtré sur les tests) ;
- règles de test des CLAUDE.md chargés ;
- forme des tests voisins du code modifié (unitaires, intégration, fonctionnels, fixtures, factories).

Une proposition de test suit **ces** conventions : même dossier, même style, mêmes outils. Ne jamais proposer
un framework ou un type de test que le repo n'utilise pas.

## Ce qu'on cherche

- **Comportement ajouté sans test** : nouvelle branche, nouveau cas d'erreur, nouvelle règle métier, nouvel
  endpoint, sans test qui l'exerce. Avant de l'affirmer, chercher les tests existants
  (`git grep -n "<nom de classe ou de méthode>" <head_sha> -- <dossiers de tests>`) et citer la recherche
  faite dans `justification`. Ancrer le commentaire sur la ligne du comportement non testé.
- **Test affaibli** : test supprimé sans remplaçant, assertion supprimée ou relâchée (`assertSame` devenu
  `assertNotNull`, valeur attendue recopiée depuis le résultat), test ignoré (`markTestSkipped`, `.skip`,
  `xit`, `@group` d'exclusion), cas retiré d'un data provider. Ancrer côté `LEFT` sur la ligne supprimée.
- **Test qui ne prouve rien** : aucune assertion, assertion toujours vraie, mock de la classe testée elle-même,
  test qui vérifie l'implémentation (ordre d'appels internes) au lieu du comportement observable.
- **Correctif sans test de non-régression** : si la PR corrige un bug (titre, branche ou US de type bug), le
  cas qui échouait doit être couvert.

## Ce qu'on ne demande pas

- Une couverture exhaustive : un comportement significatif = un test, pas un test par ligne.
- Des tests pour du code sans logique : getters, DTO, configuration, câblage de services, migrations
  générées.
- Un test que le repo n'a aucun moyen d'écrire aujourd'hui (pas d'infrastructure de test pour cette couche) :
  le signaler au plus en `question`.

## Sévérité

| Cas | Sévérité |
|---|---|
| Test supprimé ou affaibli sans justification, correctif sans test de non-régression, règle métier sans test | `important` |
| Cas limite non couvert, test qui ne prouve rien | `suggestion` |
| Intention incertaine (suppression volontaire ?) | `question` |

Jamais `bloquant` : un manque de test n'est pas un bug avéré.

## Proposition

La proposition donne le nom du test, le fichier où il va et le scénario (arrange / act / assert) ; un squelette
prêt à coller quand c'est court.

## Hors de cet axe
Bugs, sécurité, duplication, conformité à l'US : ne pas commenter.
