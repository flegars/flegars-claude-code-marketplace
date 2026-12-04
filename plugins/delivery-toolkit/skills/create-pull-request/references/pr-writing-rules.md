# Règles de rédaction d'une PR

Ordre de priorité, du plus fort au plus faible :

1. règles explicites des `CLAUDE.md` / `CONTRIBUTING.md` / `AGENTS.md` du repo ;
2. template de PR du repo ;
3. conventions observées (titres des PR récentes, style des commits, config commitlint) ;
4. les règles par défaut ci-dessous.

## Langue

Celle des titres de PR récents et des commits de la base. Repo neuf ou mixte : la langue de la conversation.

## Titre

- **Convention observée d'abord** : si `recent_pull_request_titles` ou `base_commit_style`
  (`conventional_ratio` ≥ 0,8) montrent Conventional Commits, le titre suit `type(scope): description`, avec
  un scope si `scoped_ratio` ≥ 0,5 ou si une règle du repo l'exige. Reprendre le type et le scope dominants
  des commits de la branche.
- **Sans convention** : une phrase courte à l'impératif qui dit ce que la PR change pour l'utilisateur ou le
  système (« Ajouter l'export CSV des dossiers »).
- 72 caractères au plus, pas de point final, pas de numéro de ticket sauf si la convention du repo l'exige.
- Jamais le nom de la branche ni « WIP » (le mode draft sert à ça).

## Description avec template

- Conserver **tous** les titres de section du template, dans l'ordre. Remplir chacune ; une section sans
  objet reçoit « Non concerné » plutôt que d'être supprimée.
- Retirer les commentaires HTML d'aide du template (`<!-- … -->`).
- Cases à cocher : ne cocher que ce qui est vérifié (tests effectivement lancés, doc effectivement mise à
  jour). Laisser les autres décochées.
- Les issues vont dans la section prévue par le template ; à défaut, ajouter une section « Issues liées » à la
  fin.

## Description sans template

```markdown
## Résumé
<2 à 4 phrases : le problème ou le besoin, puis ce que la PR y répond. Le « pourquoi » avant le « comment ».>

## Changements
- <changement significatif, formulé par effet et non par fichier>
- …

## Issues liées
- Closes #12 — <titre de l'issue>
- Refs FS-4567

## Points d'attention
<migration, flag, rupture de compatibilité, config à ajouter, ordre de déploiement… — omettre la section si rien>

## Plan de test
- [x] <ce qui a été vérifié, et comment>
- [ ] <ce que le reviewer devrait vérifier>
```

Titres de section traduits dans la langue de la PR.

## Contenu

- Écrire pour un reviewer qui n'a pas suivi le développement : contexte, intention, impacts.
- Résumer, ne pas recopier la liste des commits ni le diff.
- Taille : ne lister les fichiers que pour signaler un point d'attention (migration, config, contrat d'API).
- Rien d'inventé : une case « tests » n'est cochée que si les tests ont été lancés dans la session ou si un
  check CI le prouve.

## Issues mentionnées

Toute issue, US, work item ou ticket évoqué pendant le développement **doit** apparaître dans la description,
même si elle n'est que liée.

| Cas | Écriture |
|---|---|
| La PR résout l'issue (commit `closing: true`, ou la conversation l'établit) **et** cible la branche par défaut | `Closes #12` (GitHub) · `Closes #12` (GitLab) · `AB#42` + `--work-item 42` (Azure DevOps, la clôture se fait à la complétion de la PR) |
| La PR résout l'issue mais cible une autre branche | `Refs #12` + préciser « résolue au merge dans <branche par défaut> » (GitHub ne ferme pas sur une branche secondaire) |
| Issue seulement liée | `Refs #12` (ou `Refs FS-4567`, `Refs AB#42`) |
| C'est une PR (`is_pull_request`) | `Voir aussi #13 (PR)` |
| Ticket d'un autre outil (FreeScout, Jira…) | sa clé telle quelle, avec le lien s'il a été donné dans la conversation |

Ajouter le titre de l'issue quand `details.title` est connu. Ne jamais mettre de mot-clé de clôture sur une
issue d'un autre dépôt sans que la conversation le confirme.
