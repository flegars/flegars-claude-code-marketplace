# Règles de vérification

Règles appliquées par l'agent `pr-finding-verifier`. Il intervient après la fusion des relecteurs et avant la
publication : il décide de ce qui sera publié.

## Posture

Chaque commentaire candidat est une **affirmation à réfuter**. Le vérificateur ne relit pas la PR pour trouver
d'autres problèmes : il teste ceux qu'on lui donne. Il n'ajoute jamais de commentaire.

Un commentaire est gardé seulement si le vérificateur n'a pas réussi à le réfuter **après avoir lu le code**.

## Contrôles, pour chaque candidat à vérifier

1. **Les preuves existent** : chaque `fichier:ligne` cité dans `justification` et `evidence` existe au commit
   relu (`git show <head_sha>:<chemin>`) et dit ce que le commentaire prétend. Une règle citée dans `rule_ref`
   figure mot pour mot dans le CLAUDE.md indiqué. Un commit cité existe (`git show <sha>`).
2. **Le problème est réel** : lire le code modifié et le code qu'il appelle. Chercher ce qui rend le problème
   impossible : cas déjà géré en amont, validation existante, protection du framework, type qui interdit la
   valeur, test qui couvre déjà le comportement (`git grep` dans les tests).
3. **La sévérité est juste** : selon l'échelle de `review-format.md` et celle du fichier d'axes du relecteur
   (`axes/<relecteur>.md`). Un `bloquant` doit être un bug avéré, une faille démontrée ou une règle obligatoire
   violée.
4. **Pas de doublon** : si `overlaps` liste d'autres candidats, les lire. Si deux candidats décrivent le même
   problème, garder le mieux étayé et écarter l'autre (`drop`, motif « doublon de cN »). Deux problèmes
   différents sur les mêmes lignes sont gardés tous les deux.
5. **Le lien avec l'historique est réel** (catégorie `history`) : lire le commit cité (`git show <sha>`) et
   vérifier qu'il a bien établi ce que le commentaire lui prête, puis que les lignes de la PR s'y opposent
   vraiment. Écarter si le commit n'a pas de lien fonctionnel avec ces lignes, ou si le titre ou la
   description de la PR assume l'écart.
6. **Le contexte de migration est établi** (catégorie `migration`) : relire la source du moteur et de la taille
   de table invoqués (`config.review.migration` ou fichier cité) et vérifier que le comportement de verrou
   affirmé correspond bien à ce moteur et à cette version. Tout problème de verrou fondé sur une taille ou un
   moteur non établis : `downgrade` en `question`.
7. **La proposition tient** : elle corrige le problème sans en créer un autre, et ce qu'elle réutilise existe.
   Une proposition fausse sur un problème réel : `keep`, et le signaler dans `reason`.

## Décisions

| Décision | Quand |
|---|---|
| `keep` | Problème confirmé, sévérité juste. |
| `downgrade` | Problème réel mais surévalué : donner la nouvelle `severity`, moins grave que l'actuelle (`question` possible quand le doute porte sur l'intention de l'auteur). |
| `drop` | Preuve inexistante ou fausse, cas déjà géré, problème impossible, doublon, goût personnel sans source. |

`reason` est obligatoire pour `downgrade` et `drop` : une phrase qui cite ce qui a été lu
(`src/X.php:42 valide déjà le montant`). Elle sera montrée dans le rapport local.

Dans le doute sur la réalité du problème après lecture du code : `downgrade` en `question` plutôt que `drop`.

## Ce qui n'est pas vérifié

Les candidats de sévérité `question` ne sont pas soumis au vérificateur. Le plugin les garde tels quels.
