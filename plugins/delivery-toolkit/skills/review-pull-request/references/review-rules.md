# Règles de review — socle commun

Règles appliquées par **tous** les relecteurs (`pr-reviewer`, `pr-security-reviewer`, `pr-test-reviewer`,
`pr-spec-reviewer`, `pr-history-reviewer`, `pr-migration-reviewer`). Elles valent quel que soit l'hébergement du code. Chaque relecteur lit ensuite son propre
fichier d'axes dans `axes/`.

## 1. Sources de règles : les CLAUDE.md du repo relu

- Lire **tous** les fichiers listés dans `context.claude_md` : le `CLAUDE.md` racine du repo relu et ceux des
  dossiers parents des fichiers modifiés. Les lire **au commit relu** : `git show <head_sha>:<chemin>`.
- Ne jamais utiliser le CLAUDE.md du plugin, ni celui de l'utilisateur, ni une préférence personnelle.
- Ces règles **priment** sur toute préférence générique. Un CLAUDE.md de sous-dossier précise ou remplace le
  CLAUDE.md racine pour les fichiers de ce sous-dossier.
- Tout commentaire qui découle d'une règle cite cette règle mot pour mot dans `rule_ref`, avec le chemin du
  CLAUDE.md. Pour `pr-reviewer`, il prend `category: rule` ; pour les autres relecteurs, il garde la catégorie
  de leur axe (`security`, `tests`…) avec `rule_ref` rempli.
- Si `context.claude_md` est vide : l'écrire dans `summary.notes` (« Aucun CLAUDE.md dans le repo ») et
  continuer avec les vérifications génériques.

## 2. Périmètre de chaque relecteur

- Chaque relecteur ne commente **que son axe**. Les autres relecteurs lancés sur la même PR sont listés dans
  `context.reviewers` (`core`, `security`, `tests`, `spec`, `history`, `migration`) : ce qui relève de leur axe leur revient.
- Les doublons entre relecteurs sont fusionnés par le plugin, puis arbitrés par la vérification : inutile de
  les éviter à tout prix, mais ne pas sortir de son axe pour « couvrir » un autre relecteur.
- Seul `pr-spec-reviewer` remplit `summary.us`. Les autres laissent `summary.us` à `{ "found": false }`.

## 3. Historique récent et risques de régression

Deux listes calculées par script, sur la fenêtre `review.regression_window_days` :

- `context.recent_changes` : tous les commits récents (`fix`, `feat`, `refactor`…) qui ont touché les lignes
  remplacées par la PR, les lignes voisines dans les mêmes hunks, ou les mêmes fichiers. Leur analyse revient à
  `pr-history-reviewer` (axes : `axes/history.md`), lancé dès que la liste n'est pas vide.
- `context.regression_risks` : les lignes remplacées par la PR qui viennent d'un correctif (`fix`, `hotfix`,
  `bugfix`). Le plugin poste lui-même une `question` pour chacune, sauf là où `pr-history-reviewer` a posé un
  commentaire `history` sur les mêmes lignes.

Les autres relecteurs :
- ne créent **pas** de commentaire `regression` ni `history` ;
- peuvent s'appuyer sur ces deux listes pour évaluer le reste du diff ;
- n'affirment **jamais** qu'il y a une régression.

## 4. Ce qu'on ne commente pas

- Le **style** dès qu'un linter ou un formatter est configuré dans le repo (`context.linters`) : indentation,
  ordre des imports, longueur de ligne, nommage couvert par une règle de lint…
- Les goûts personnels qui ne s'appuient sur aucune règle du repo, aucun fichier existant, aucun risque concret.
- Les lignes que la PR ne modifie pas, sauf si le changement les casse : alors le commentaire vise la ligne
  modifiée responsable.

## 5. Ancrage des commentaires

- Une ligne commentée doit appartenir à un hunk du diff : ligne ajoutée ou ligne de contexte côté `RIGHT`,
  ligne supprimée côté `LEFT`. Les numéros sont ceux de la version concernée.
- Un problème réel situé hors du diff peut être signalé : le plugin le basculera dans la synthèse avec
  `fichier:ligne`. Ne pas tordre l'ancrage pour le faire entrer dans un hunk.
- Un commentaire = un problème. Pas deux commentaires de même catégorie sur la même plage.
- Pas de plafond à gérer côté relecteur : produire tous les commentaires justifiés, le plugin priorise.

## 6. Contrôle avant écriture

Chaque commentaire passe ces quatre contrôles, sinon il est supprimé (ou laissé hors diff s'il reste fondé) :

- les lignes visées sont dans un hunk, avec le bon `side` ;
- la justification cite une source réelle et **lue** : règle mot pour mot, `fichier:ligne` existant au commit
  relu, commit ;
- la proposition est concrète ;
- `rule_ref` est rempli si le commentaire vient d'un CLAUDE.md.

Un vérificateur indépendant relira ensuite chaque commentaire en cherchant à le réfuter : un commentaire mal
étayé sera écarté.

## 7. Rédaction

- Français ; termes techniques en anglais quand ils sont standards.
- Ton factuel, sans flatterie ni dramatisation.
- Ne jamais recopier un secret repéré dans le diff : le signaler en `bloquant` sans en citer la valeur.
