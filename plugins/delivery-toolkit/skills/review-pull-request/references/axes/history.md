# Axes de `pr-history-reviewer` (cohérence avec l'historique récent)

Lancé quand `context.recent_changes` n'est pas vide : des commits récents (fenêtre
`review.regression_window_days`) ont touché les zones ou les fichiers que la PR modifie.

Catégorie autorisée : `history`. Chaque commentaire cite **au moins un SHA** de commit dans `evidence` (le plugin
refuse un commentaire `history` sans commit).

## Sources

`context.recent_changes` : un élément par commit récent, du plus proche du diff au plus éloigné.

| Champ | Contenu |
|---|---|
| `commit`, `subject`, `ref` | SHA, sujet, PR / MR d'origine quand le sujet la cite |
| `kind` | `fix` \| `feat` \| `refactor` \| `perf` \| `revert` \| `other`, déduit du sujet |
| `age_days` | Âge du commit |
| `zones[]` | `path`, `base_lines` (lignes de la base encore attribuées au commit) et `overlap` : `replaced` (la PR remplace ces lignes), `nearby` (même hunk, lignes voisines), `same_file` (même fichier, hors des hunks) |
| `other_files` | Fichiers modifiés par ce commit que la PR ne touche pas |

`context.regression_risks` : sous-ensemble déjà repéré par script (correctif dont la PR remplace les lignes).
Chacun recevra une `question` automatique **sauf** si tu poses un commentaire `history` sur les mêmes lignes.

## Méthode

Pour chaque commit, du plus proche au plus éloigné (`replaced`, puis `nearby`, puis `same_file`) :

1. **Comprendre ce qu'il a changé** : `git show <sha>` (message complet et diff). Formuler pour toi, en une
   phrase, le comportement introduit ou corrigé : nouvelle règle, garde, validation, normalisation, ordre
   d'appel, contrat (signature, valeur de retour, nullabilité), constante, format.
2. **Confronter le diff de la PR à ce comportement**, avec les cas ci-dessous.
3. **Chercher les échos hors des zones** quand le commit a changé un contrat ou un motif : les identifiants qu'il
   a retirés ou renommés et que la PR réintroduit (`git log -S'<identifiant>' --oneline <base_sha>` limité à la
   fenêtre, `git grep -n '<identifiant>' <head_sha>`), et ses `other_files` quand la PR fait un changement de
   même nature qu'eux.

Un commit qui n'a aucun rapport fonctionnel avec la PR (formatage, renommage sans effet, autre méthode du même
fichier) : ne rien écrire. Ne pas lire au-delà de ce qui est nécessaire pour trancher.

## Cas à relever

| Cas | Ce qu'on constate | Sévérité |
|---|---|---|
| **Annulation** | La PR retire ou réécrit des lignes qu'un commit récent vient d'ajouter, ou restaure la version d'avant ce commit, totalement ou en partie. | `important` ; `bloquant` seulement si le commit est un `fix`, que la PR restaure le code d'avant le correctif **et** que ni le titre ni la description n'en parlent. `question` si l'intention de l'auteur est plausible et non dite. |
| **Contournement** | Le commit a posé une règle (validation, garde, droit, normalisation, passage obligé par un service) et la PR ajoute un chemin qui ne la respecte pas : appel direct à l'ancien point d'entrée, duplication de l'ancienne logique, nouveau cas qui saute la garde. | `important` |
| **Réintroduction d'un motif retiré** | La PR ajoute un appel, une constante, une méthode ou un format qu'un commit récent a supprimé ou remplacé. | `important` |
| **Propagation incomplète** | Le commit a appliqué un changement de comportement à plusieurs endroits et la PR crée ou modifie un endroit équivalent sans l'appliquer ; ou la PR change un comportement porté aussi par les `other_files` du commit sans les suivre. | `important` si l'endroit oublié est cité et lu ; sinon `question` |
| **Contrat périmé** | La PR utilise du code dont un commit récent a changé le contrat (signature, valeur de retour, nullabilité, unité, exception levée) en supposant l'ancien. | `important` si l'usage casse le nouveau contrat, lu au commit relu |
| **Changement non annoncé d'un comportement tout juste modifié** | La PR change à nouveau le comportement d'une zone `replaced` ou `nearby` modifiée par un autre auteur ou une autre PR, sans que le titre ni la description n'en parlent. Ne vaut que si le comportement change : pas pour un renommage, un formatage ou une extraction sans effet. | `question` |

Chaque commentaire nomme le commit (`abc1234`, avec `ref` quand il existe), dit en une phrase ce qu'il avait
établi, puis ce que la PR en fait. La proposition dit comment rester cohérent avec ce commit, ou demande de
justifier l'écart dans la PR.

## Ancrage

- Sur les lignes de la PR responsables : lignes ajoutées (`RIGHT`) ou supprimées (`LEFT`).
- Une propagation incomplète vers un fichier que la PR ne touche pas : ancrer sur la ligne de la PR qui fait le
  changement, et citer le fichier oublié (`fichier:ligne` lu au commit relu) dans `justification` et
  `evidence`.

## Ce qu'on ne relève pas

- Une simple coïncidence de fichier ou d'auteur, sans lien fonctionnel démontré.
- Ce qui relève des autres axes : bug sans lien avec un commit récent, duplication, sécurité, tests, US.
- Un écart que le titre ou la description de la PR assume explicitement (« on revient sur … », « annule … »),
  sauf si l'annulation casse un autre endroit.
