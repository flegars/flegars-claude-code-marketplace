# Format interne neutre d'une review

Ce format est le **seul contrat** entre les agents (relecteurs et vérificateur) et le reste du plugin. Il ne
contient aucune notion propre à une plateforme d'hébergement : la traduction vers un modèle natif est l'affaire
des adaptateurs.

Enchaînement des fichiers dans le dossier de travail :

```
agent-review.<relecteur>.json   (un par relecteur : core, security, tests, spec, history, migration)
        │  review.py merge
        ▼
candidates.json                 (fusion + dédoublonnage, un id par candidat)
        │  agent pr-finding-verifier
        ▼
verdicts.json                   (keep / downgrade / drop par candidat)
        │  review.py apply-verdicts
        ▼
agent-review.json               (review vérifiée)
        │  review.py publish
        ▼
review.json                     (format final, publié)
```

## Ce que produit un relecteur : `agent-review.<relecteur>.json`

```json
{
  "comments": [
    {
      "path": "src/Billing/InvoiceService.php",
      "line_start": 40,
      "line_end": 42,
      "side": "RIGHT",
      "severity": "important",
      "category": "reuse",
      "body": {
        "problem": "Le calcul d'arrondi est réimplémenté à la main.",
        "justification": "`src/Shared/Money/Rounding.php:12` fournit déjà `Rounding::bankers()`, utilisé par 6 services.",
        "proposal": "Remplacer les lignes 40-42 par `Rounding::bankers($amount, 2)`."
      },
      "rule_ref": null,
      "evidence": ["src/Shared/Money/Rounding.php:12"]
    }
  ],
  "summary": {
    "us": {
      "found": true,
      "id": "#123",
      "title": "Exporter les factures en CSV",
      "source": "closing_issue",
      "uncovered_criteria": ["Le fichier est encodé en UTF-8 avec BOM"],
      "out_of_scope": ["src/User/ProfileController.php:15 — refonte du profil, absente de l'US"]
    },
    "claude_md_loaded": ["CLAUDE.md", "src/Billing/CLAUDE.md"],
    "notes": []
  }
}
```

### Champs d'un commentaire

| Champ | Valeurs | Règle |
|---|---|---|
| `path` | chemin relatif à la racine du repo | Tel qu'il apparaît dans le diff (côté nouvelle version, sauf fichier supprimé). |
| `line_start`, `line_end` | entiers ≥ 1 | Numéros de ligne **de la version visée par `side`**. `line_start = line_end` pour une seule ligne. Une plage doit rester dans **un seul hunk**. |
| `side` | `RIGHT` \| `LEFT` | `RIGHT` = nouvelle version (cas normal). `LEFT` = ligne supprimée, numérotée dans l'ancienne version. |
| `severity` | `bloquant` \| `important` \| `suggestion` \| `question` | Voir l'échelle ci-dessous. |
| `category` | `rule` \| `duplication` \| `reuse` \| `interface` \| `security` \| `tests` \| `history` \| `migration` \| `us_coverage` \| `us_scope` \| `generic` | Limitée à celles de l'axe du relecteur (`axes/<relecteur>.md`). `regression` est réservé au script de détection : ne pas l'utiliser. Un commentaire `history` cite au moins un SHA de commit dans `evidence`. |
| `body.problem` | texte | Le problème, en une ou deux phrases. |
| `body.justification` | texte | Règle CLAUDE.md, fichier existant ou commit cité. Jamais « bonne pratique » sans source. |
| `body.proposal` | texte | Proposition concrète, idéalement un snippet prêt à coller. |
| `rule_ref` | `null` ou `{ "file": "…/CLAUDE.md", "rule": "citation exacte" }` | **Obligatoire** dès que le commentaire découle d'une règle d'un CLAUDE.md (et alors `category: rule`). |
| `evidence` | liste de chaînes | Chemins `fichier:ligne` ou SHA de commit qui étayent le commentaire. |
| `reviewer` | nom d'agent | **Ajouté par le plugin** à la fusion (`pr-reviewer`, `pr-security-reviewer`…). Un relecteur ne le remplit pas. |

### Champs du résumé

`summary.us` n'est rempli que par `pr-spec-reviewer` (forme détaillée dans `axes/spec.md`) ; les autres
relecteurs écrivent `{ "found": false }`. `claude_md_loaded` et `notes` sont remplis par chaque relecteur et
réunis à la fusion.

### Échelle de sévérité

| Sévérité | Quand l'utiliser |
|---|---|
| `bloquant` | Bug avéré, faille de sécurité, perte de données, violation explicite d'une règle CLAUDE.md marquée obligatoire. |
| `important` | Problème réel qui devrait être corrigé avant merge : duplication avérée, réutilisation manquée, critère d'US non couvert. |
| `suggestion` | Amélioration utile mais facultative. |
| `question` | Doute que seul l'auteur peut lever. Toujours formulée comme une question. |

Le verdict est calculé, jamais choisi : `blocking` s'il existe au moins un commentaire `bloquant`, sinon
`non_blocking`.

## Fusion : `candidates.json`

Produit par `review.py merge` à partir des fichiers des relecteurs lancés (`context.reviewers`) :

- valide chaque fichier ; les erreurs sont préfixées par le relecteur (`[security] comments[0]…`) ;
- **fusionne** deux commentaires de même catégorie dont les plages se recouvrent sur le même fichier et le même
  côté : garde le plus sévère, réunit les `evidence`, note l'autre relecteur dans `also_reported_by` ;
- numérote les candidats (`id` : `c1`, `c2`…) et liste dans `overlaps` les candidats d'**autres** catégories
  qui visent des lignes communes, pour que le vérificateur juge s'il s'agit du même problème ;
- prend `summary.us` chez `pr-spec-reviewer`. S'il n'a pas été lancé alors qu'une US est rattachée,
  `us.analyzed` vaut `false` et la synthèse l'indique ;
- ajoute `summary.reviewers` : `[{ "agent": "pr-reviewer", "comments": 3 }, …]`.

## Vérification : `verdicts.json`

Produit par l'agent `pr-finding-verifier` (règles : `verification.md`). Un verdict par candidat **hors
`question`**, ni plus ni moins :

```json
{
  "verdicts": [
    { "id": "c1", "decision": "keep" },
    { "id": "c2", "decision": "downgrade", "severity": "suggestion", "reason": "src/X.php:42 borne déjà le montant ; reste une lisibilité." },
    { "id": "c3", "decision": "drop", "reason": "Doublon de c1." }
  ]
}
```

| Champ | Règle |
|---|---|
| `id` | Un candidat de `candidates.json` dont la sévérité n'est pas `question`. |
| `decision` | `keep` \| `downgrade` \| `drop`. |
| `severity` | Obligatoire pour `downgrade`, strictement moins grave que la sévérité d'origine. |
| `reason` | Obligatoire pour `downgrade` et `drop`. |

`review.py apply-verdicts` applique les décisions et écrit `agent-review.json` (même forme que ci-dessus), avec
`summary.verification` : `checked`, `kept`, `downgraded[]` et `dropped[]` (commentaire d'origine + motif).
Sans `verdicts.json` (aucun candidat à vérifier), tout est gardé.

## Ce que produit le plugin : `review.json`

Le script `review.py publish` complète la review de l'agent et produit le format final :

- ajoute les commentaires `question` de détection de régression, sauf ceux qui recouvrent un commentaire
  `history` ;
- calcule une empreinte (`fingerprint`) par commentaire : chemin + lignes + côté + catégorie ;
- envoie dans la synthèse (`summary.not_postable_inline`) tout commentaire hors des hunks du diff
  (`reason: out_of_diff`) ou au-delà du plafond (`reason: over_cap`), en gardant les plus sévères en inline ;
- écarte les commentaires dont l'empreinte a déjà été postée (`summary.already_posted`) ;
- calcule `summary.counts` et `verdict`.

```json
{
  "schema": "delivery-toolkit/review@3",
  "verdict": "blocking | non_blocking",
  "comments": [{ "...": "champs ci-dessus", "fingerprint": "3f2a9c1d0b7e" }],
  "summary": {
    "us": { "...": "..." },
    "claude_md_loaded": ["..."],
    "notes": ["..."],
    "reviewers": [{ "agent": "pr-reviewer", "comments": 3 }],
    "verification": { "checked": 3, "kept": 2, "downgraded": [], "dropped": [{ "comment": { "...": "..." }, "reason": "…" }] },
    "counts": { "bloquant": 0, "important": 1, "suggestion": 0, "question": 1 },
    "already_posted": 0,
    "regression_risks": [{ "path": "…", "line": 10, "side": "RIGHT", "commit": "…", "subject": "…", "ref": "PR #456", "age_days": 2 }],
    "recent_changes": [{ "commit": "…", "subject": "…", "ref": "PR #451", "kind": "feat", "age_days": 4, "zones": [{ "path": "…", "base_lines": [12, 18], "overlap": "replaced | nearby | same_file" }], "other_files": ["…"] }],
    "not_postable_inline": [{ "reason": "out_of_diff | over_cap", "comment": { "...": "..." } }]
  }
}
```

## Rendu d'un commentaire inline

```
**🟠 Important**

**Problème** — …

**Justification** — …

> Règle `CLAUDE.md` : citation exacte (si rule_ref)

Références : `src/Shared/Money/Rounding.php:12`

**Proposition** — …
```

## Commentaire de synthèse

Un seul par PR, mis à jour à chaque exécution. Il contient : l'US détectée (ou son absence) avec les critères
non couverts et les modifications hors périmètre, les CLAUDE.md chargés (ou leur absence), les relecteurs lancés
avec le bilan de la vérification, le nombre de problèmes par sévérité et le verdict, les risques de régression,
les changements récents examinés,
les remarques non postables en inline (avec `fichier:ligne`) et les notes.

Les commentaires abaissés ou écartés à la vérification ne sont **pas** publiés sur la PR : ils figurent dans la
section « Vérification » du rapport local (mode `local` et `--dry-run`).
