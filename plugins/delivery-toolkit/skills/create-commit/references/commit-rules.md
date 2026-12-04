# Règles de branche, de découpage et de rédaction des commits

Ordre de priorité, du plus fort au plus faible :

1. demande explicite de l'utilisateur dans la conversation (`--branch`, `--single`, « un seul commit »…) ;
2. règles explicites des `CLAUDE.md` / `CONTRIBUTING.md` / `AGENTS.md` du repo (`conventions.guides` — n'en
   retenir que ce qui concerne les branches et les commits) ;
3. configuration du repo (`branch_pattern` si `branch_pattern_configured`, fichiers `conventions.commitlint`) ;
4. conventions observées (`branch_examples`, `conventions.commit_style`) ;
5. les règles par défaut ci-dessous.

## Nom de branche

- **Convention écrite ou configurée** : la suivre à la lettre. Un `branch_pattern` configuré est une regex :
  le nom proposé doit la valider.
- **Convention observée** : si la majorité de `branch_examples` partage une forme (`feature/<x>`,
  `feat/<auteur>/<x>`, `US1234-<x>`…), la reprendre — préfixes, séparateurs, casse, présence d'un ticket.
  Une poignée d'exemples hétérogènes ne fait pas une convention.
- **Repli** : `{type}/{description}` — `type` parmi `feature`, `fix`, `refactor`, `chore`, `docs`, `test`.
- `{type}` reflète l'intention dominante du diff (une correction → `fix`, même si elle touche dix fichiers).
- Segment auteur exigé par la convention → `git_user` en kebab-case ASCII (« Florian Legars » → `florian-legars`,
  ou la forme que montrent les exemples existants, ex. `florian`).
- Ticket (US, issue, work item, FS-…) mentionné dans la conversation : l'inclure si la convention le prévoit,
  sous la forme qu'elle montre. Ne jamais en inventer un.
- Description : 2 à 5 mots, kebab-case ASCII, sans accents, dans la langue des branches existantes.

## Un ou plusieurs commits

Deux questions, dans cet ordre :

1. **Le diff porte-t-il plusieurs intentions ?** Feature + refactoring sans lien, correctif glissé au passage,
   mise à jour de dépendances, reformatage massif, doc indépendante, config CI… Chaque intention qui pourrait
   être relue, revertée ou cherry-pickée seule mérite son commit — même dans un petit diff.
2. **Sinon, est-il gros ?** (`split_suggested` : au-delà de `thresholds.lines` lignes ou `thresholds.files`
   fichiers.) Un gros changement **homogène** peut rester en un commit. Ne le découper que s'il a des étapes
   naturelles qui tiennent seules (ex. : introduire un port + son adaptateur, puis brancher le cas d'usage
   dessus ; ajouter une colonne, puis l'exposer dans l'API).

Petit et d'une seule intention → **un seul commit**. Ne jamais découper pour découper : trois commits qui
n'ont de sens qu'ensemble sont pires qu'un seul.

### Ce qui reste ensemble

Chaque commit doit se suffire à lui-même : le code compile et les tests passent à chaque étape.

- le code et **ses tests** ;
- un manifest et **son lockfile** (`composer.json` / `composer.lock`, `package.json` / lockfile) ;
- une entité / un schéma et **sa migration** ;
- une interface et ses implémentations quand la signature change ;
- un renommage et la mise à jour de ses usages ;
- la config ou la traduction qu'un code nouveau consomme.

### Ordre

Fondations d'abord : refactoring préparatoire, dépendances, schéma — puis la fonctionnalité qui s'appuie
dessus — puis la doc. Un commit ne doit jamais dépendre d'un commit placé après lui.

## Message de commit

### Format

- **Conventional Commits** si `commit_style.conventional_ratio` ≥ 0,5, si un fichier commitlint existe ou si
  un guide l'exige : `type(scope): description`. Scope présent si `scoped_ratio` ≥ 0,5 ou si exigé ; le
  choisir parmi les scopes visibles dans `commit_style.examples` (module, plugin, bounded context) plutôt
  que d'en inventer un nouveau.
- **Sinon** : imiter `commit_style.examples` (casse, temps, préfixe de ticket…). Repo sans historique :
  phrase à l'impératif.
- Types : `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `build`, `ci`, `chore`, `style`, `revert` — ou la
  liste imposée par la config commitlint, qu'il faut alors lire.

### Sujet

- 72 caractères au plus, sans point final, à l'impératif (ou l'infinitif en français : « ajouter », « corriger »),
  dans la **langue des commits existants** (repo neuf : langue de la conversation).
- Dit **ce que le changement fait**, pas quels fichiers il touche : « corriger le calcul du TRI sur les
  durées < 1 an », pas « modifier TriCalculator.php ».
- Référence de ticket seulement si la convention l'impose, à l'endroit qu'elle impose.

### Corps

- Seulement quand le « pourquoi » ne se lit pas dans le sujet et le diff : contrainte métier, bug corrigé et sa
  cause, choix non évident, rupture de compatibilité (`BREAKING CHANGE:` en Conventional Commits).
- Séparé du sujet par une ligne vide, lignes de 72 caractères environ, pas de liste exhaustive des fichiers.
- Lignes de fin (`Refs`, `Closes`, `Co-Authored-By`…) : selon la convention du repo et les consignes
  d'attribution de la session ou du `CLAUDE.md` de l'utilisateur.
