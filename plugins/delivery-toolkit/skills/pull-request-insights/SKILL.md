---
name: pull-request-insights
description: "Fiche d'état d'une Pull Request GitHub, en lecture seule : identité et état de merge, labels / milestone / assignees / reviewers demandés, conventions (branche, titre et commits Conventional Commits), US liées, taille, tags qui contiennent déjà le merge, checks CI (échecs, en cours, checks requis manquants), dernier état de review par reviewer, threads non résolus, protection de la branche cible — puis un verdict argumenté « faut-il redemander une review ? » (non nécessaire / optionnelle / recommandée / requise) calculé sur le delta réel depuis chaque approbation, rebase et merge de la base exclus. Déclencher quand l'utilisateur dit : /pull-request-insights, 'où en est ma PR', 'état de la PR', 'métadonnées de la PR', 'faut-il redemander une review', 'dois-je re-demander une review', 'mon approbation est-elle encore valable', 'la PR est-elle prête à merger', ou fournit une URL de PR GitHub en demandant son état."
user_invocable: true
argument-hint: "[url|numéro]"
---

# PR insights

Fiche d'état d'une PR et verdict sur la nécessité d'une nouvelle review. **Lecture seule** : rien n'est posté,
aucun label ni reviewer n'est modifié.

```
INSIGHTS="${CLAUDE_PLUGIN_ROOT}/scripts/insights.py"
```

## Arguments

```
/pull-request-insights [url|numéro]
```

Omis : PR ouverte de la branche courante. Configuration (section `insights`) :
`${CLAUDE_PLUGIN_ROOT}/references/config.md`.

## Phase 1 — Collecte

Depuis la racine du clone du repo :

```bash
python3 "$INSIGHTS" collect [--ref <url|numéro>]
```

- `ok: false` → afficher `error` (et `auth_command` s'il est présent) puis s'arrêter. Plateforme autre que
  GitHub : le dire tel quel, le skill ne couvre que GitHub pour l'instant.
- Afficher chaque entrée de `messages`.

## Phase 2 — Restitution

Lire `${CLAUDE_PLUGIN_ROOT}/skills/pull-request-insights/references/re-review-rules.md` pour interpréter `re_review`, puis
restituer en français, dans cet ordre, sans recopier le JSON :

1. **En-tête** — `#numéro titre` (lien), auteur, `base ← head`, état (draft, ouverte, mergée), âge et jours
   sans activité, état de merge (`merge_state`, conflits), décision de review GitHub.
2. **Faut-il redemander une review ?** — en premier après l'en-tête, c'est la question que se pose l'utilisateur :
   - le verdict global (`re_review.level`) en gras, avec son libellé : *non nécessaire*, *optionnelle*,
     *recommandée*, *requise*, ou *première review à demander* (`premiere_review`) ;
   - un tableau par reviewer : état, commit relu (12 caractères), verdict, raisons ;
   - pour chaque verdict ≥ recommandée, les fichiers du delta (`delta`) avec leur nombre de lignes ;
   - quand le verdict est *recommandée* ou *requise*, la commande prête à copier :
     `gh pr edit <numéro> --add-reviewer <login>` (ne **jamais** l'exécuter soi-même).
3. **Checks CI** — compte par catégorie ; nommer les échecs, les checks en cours et les checks requis
   manquants (`missing_required`).
4. **Reviews et discussions** — dernier état par reviewer, reviewers demandés qui n'ont pas répondu, threads non
   résolus (fichier:ligne, auteur, extrait ; signaler `outdated`).
5. **Métadonnées** — labels, milestone, assignees, US / issues liées (absence signalée, jamais bloquante),
   taille, tags qui contiennent déjà le merge (`released_in_tags`).
6. **Conventions** — branche (`follows_convention`, avec le motif attendu), titre et commits non conformes
   Conventional Commits, commits sans scope.
7. **Protection de la branche cible** — approbations requises, `dismiss_stale_reviews`,
   `require_last_push_approval`, checks requis ; ou « illisible » si `readable` est faux.

Terminer par **une ligne d'action** : ce qui bloque le merge, ou « rien ne bloque » si checks verts, reviews
suffisantes, aucun thread ouvert et verdict ≤ optionnelle.

## Règles transverses

- **Langue** : tout en français.
- **Lecture seule** : aucune écriture sur GitHub, même si l'utilisateur semble l'attendre ; proposer la commande.
- **Pas d'extrapolation** : ne commenter que ce que contient le JSON. Un champ vide se dit « non renseigné ».
- **Une PR par invocation.**
