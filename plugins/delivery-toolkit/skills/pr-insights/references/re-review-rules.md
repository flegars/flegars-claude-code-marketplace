# Règles du verdict « faut-il redemander une review ? »

Calcul déterministe fait par `scripts/dtk/insights/re_review.py`. Le skill restitue, il ne recalcule pas.

## Ce qui est comparé

Pour chaque reviewer dont la **dernière** review est `APPROVED`, `DISMISSED` ou `CHANGES_REQUESTED` (un simple
commentaire ultérieur ne remplace pas une approbation), on compare :

- le **contenu de la PR au commit relu** : `diff merge-base(base, commit relu)..commit relu` ;
- le **contenu de la PR au head actuel** : `diff merge-base(base, head)..head`.

Seules les lignes ajoutées / supprimées par la PR sont comparées, fichier par fichier. Un rebase sur une base plus
récente ou un merge de `main` dans la branche ne change pas le contenu de la PR : **delta vide**.

## Niveaux

Du plus faible au plus fort ; le verdict global est le plus fort des verdicts par reviewer.

| Niveau | Quand |
|---|---|
| `non_necessaire` | Review faite sur le head actuel, ou delta vide (rebase / merge de la base uniquement). |
| `optionnelle` | Delta limité aux tests et à la doc, ou code modifié sous le seuil (`re_review_threshold_lines`, 30 par défaut), sans chemin sensible ni nouveau fichier de code. |
| `recommandee` | Chemin sensible touché (`sensitive_paths`), nouveau fichier de code dans la PR, code modifié au-delà du seuil, commit relu introuvable (force-push), ou commits poussés après une demande de changements. |
| `requise` | Approbation révoquée (`DISMISSED`, typiquement par `dismiss_stale_reviews`), ou protection `require_last_push_approval` active alors que le head a bougé. |
| `premiere_review` | Aucune approbation ni demande de changements : la PR attend sa première review. |

## Classement des fichiers

- **sensible** : préfixe ou motif glob de `insights.sensitive_paths` (prioritaire) ;
- **test** : `tests/`, `test/`, `__tests__/`, `spec/`, `*Test.php`, `*.test.ts(x)`, `*.spec.js(x)`, `*_test.py|go` ;
- **doc** : `docs/`, `doc/`, `*.md`, `*.rst`, `*.txt`, `*.adoc`, `README*`, `CHANGELOG*`, `LICENSE*` ;
- **code** : tout le reste.

## Protection de branche

Lue via `branches/{base}/protection` (protection classique) et `rules/branches/{base}` (rulesets). La première
exige souvent les droits admin : si aucune des deux n'est lisible, le verdict l'ignore et un message le signale.
