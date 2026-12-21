# Template standardisé d'une task autonome

> Ce template est la **structure de référence figée** utilisée par le plugin `product-toolkit` pour les tickets de type **task** rédigés directement, hors découpage d'une US. Toute task autonome générée par le plugin DOIT respecter intégralement cette structure et l'ordre des sections.

Une task décrit un **livrable unique et vérifiable** qui n'apporte pas à lui seul une valeur métier visible par un persona : montée de version, configuration, script ponctuel, nettoyage technique, investigation bornée, tâche d'exploitation. Si le besoin apporte une valeur métier avec plusieurs scénarios, c'est une User Story (`us-template.md`) ; si c'est un écart à un comportement établi, c'est un bug (`bug-template.md`).

---

## Source de la structure : le bloc de task de `split-us-by-criteria`

Pour garder une seule définition de la task dans tout le plugin, une task autonome reprend **à l'identique** le « Bloc d'une task » défini dans :
`${CLAUDE_PLUGIN_ROOT}/skills/split-us-by-criteria/references/task-template.md`

Lire ce fichier, puis appliquer ses sections, leur ordre, leurs règles et ses anti-patterns, avec **uniquement** les adaptations ci-dessous. L'« En-tête du découpage » de ce fichier ne s'applique pas : une task autonome n'est pas un découpage.

---

## Adaptations pour une task autonome

| Élément du bloc de task | Adaptation |
|---|---|
| Titre `## [Task N] Titre` | `# [Domaine] Verbe court + Complément` — pas de numéro, la task est seule. |
| *(nouvelle section, juste après le titre)* | `### Contexte` — 2 à 5 lignes : pourquoi cette task existe, ce qui la déclenche, ce qui se passe si elle n'est pas faite. Puis **l'un** des sous-blocs suivants (jamais les deux) : « Comportement actuel observé dans la codebase » (fichiers lus `path/to/file.php:42`, état actuel, écart à combler) ou « Sources analysées » (sources exploitées, éléments retenus, zones muettes). Mêmes règles que les sous-blocs homonymes de `us-template.md`. |
| `### Description` | Inchangée. Le périmètre « ce qui n'est pas fait » renvoie à un autre ticket ou est déclaré hors périmètre. |
| `### Definition of Done` | Inchangée. Sans critères d'acceptance parents, c'est elle qui porte toute la vérification : chaque case doit être vérifiable par quelqu'un d'autre que l'auteur (commande, résultat attendu, écran, métrique). |
| `### Critères d'acceptance couverts` | Si la task est rattachée à une US existante : les scénarios de cette US qu'elle adresse. Sinon : « Aucun — task autonome (pas d'US parente) ». |
| `### Fichiers concernés` | Présente si la task est rédigée avec accès au code (fichiers réellement lus) ; absente sinon. |
| `### Dépendances` | Ajouter **Ticket parent** *(si applicable)* : US, epic ou bug de rattachement (ID ou titre). Les tasks prérequises sont désignées par ID ou titre, pas par numéro. |
| `### Estimation` | Inchangée (heures ou story points). |
| *(nouvelle section, en dernier)* | `### Questions ouvertes` *(si applicable)* — mêmes règles que dans `us-template.md` : hypothèses numérotées, classées par priorité, taguées `[HYPOTHÈSE]` dans le corps. |

Ordre final des sections : Titre · Contexte · Description · Definition of Done · Critères d'acceptance couverts · Fichiers concernés *(si applicable)* · Dépendances · Estimation · Questions ouvertes *(si applicable)*.

---

## Anti-patterns propres à la task autonome

En plus des anti-patterns du template de task de `split-us-by-criteria` :

- ❌ Une feature métier déguisée en task pour éviter d'écrire des critères d'acceptance → rédiger une US.
- ❌ Une task technique mono-couche qui n'est qu'un morceau d'une feature → découper la feature avec `/split-spec-by-layer`.
- ❌ Une investigation sans borne (« Regarder pourquoi c'est lent ») → fixer la question à trancher, le livrable (note, recommandation) et une durée maximale.
- ❌ Une Definition of Done qui répète la description (« la montée de version est faite ») au lieu de critères vérifiables (« `composer outdated symfony/*` ne liste plus aucun paquet en 6.4 », « la CI est verte »).
