# Acquisition des sources

Récupérer la donnée la plus brute disponible, en essayant les accès dans l'ordre indiqué et en passant au suivant dès qu'un accès échoue (outil absent, non authentifié, droits insuffisants). Ne pas bloquer sur l'authentification : en dernier recours, demander à l'utilisateur de coller le contenu.

## Issue Sentry

Formes reconnues : `https://<org>.sentry.io/issues/<id>/`, `https://sentry.io/organizations/<org>/issues/<id>/`, short-id `PROJET-12A`, ou stacktrace collée.

Accès, dans l'ordre :

1. **MCP Sentry** (plugin `sentry` ou connecteur claude.ai) : outils de détail d'issue, du dernier événement et, si disponible, de la trace. S'il répond « non authentifié », proposer l'authentification une fois, puis passer à la suite si l'utilisateur décline.
2. **CLI / API** : `sentry-cli` ou `curl` sur l'API Sentry (`/api/0/organizations/<org>/issues/<id>/`, `/api/0/organizations/<org>/issues/<id>/events/latest/`) avec le token déjà configuré (`SENTRY_AUTH_TOKEN`, `~/.sentryclirc`). Ne jamais afficher le token.
3. **Copier-coller** : demander le titre, la stacktrace complète, les breadcrumbs, les tags (release, environment) et le contexte de requête.

À extraire :

| Donnée | Pourquoi |
|---|---|
| Type et message exact de l'exception, exceptions chaînées (`previous`) | La cause est souvent dans l'exception chaînée, pas dans la dernière |
| Frames applicatives (`in_app`), avec fichier, ligne, fonction, variables locales si présentes | Point d'entrée dans le code |
| Release / SHA, environnement | Lire le code qui tournait réellement |
| First seen, last seen, nombre d'événements, utilisateurs touchés | Régression datée ou bug latent ; fréquence ; impact |
| Breadcrumbs (requêtes SQL, HTTP, logs précédant l'erreur) | Ce qui s'est passé juste avant, souvent l'origine |
| Tags et contexte (route, transaction, message Messenger, commande console) | Point d'entrée du flux |
| Répartition des tags (un seul client ? un seul serveur ? une seule release ?) | Discrimine entre hypothèses |

Comparer plusieurs événements si l'issue en a beaucoup : un détail qui varie (ou ne varie jamais) entre événements est un indice.

## Issue GitHub

Formes reconnues : `https://github.com/<owner>/<repo>/issues/<n>`, `gh#<n>`, `#<n>` (repo du remote courant), `<owner>/<repo>#<n>`.

Accès :

```bash
gh issue view <n> --repo <owner>/<repo> --json title,body,comments,labels,url,state,createdAt
```

Si `gh` répond 404 ou « Could not resolve » sur un repo accessible par un autre compte, réessayer avec le token du bon compte (`GH_TOKEN=$(gh auth token --user <compte>) gh issue view …`), puis à défaut demander le contenu.

À exploiter :

- le corps **et les commentaires** : la reproduction, une stacktrace ou un lien Sentry y sont souvent ajoutés après coup ;
- les issues et PR liées citées (`#123`, liens) : une PR qui a déjà tenté une correction indique ce qui n'a pas marché ;
- la date de création, à rapprocher de l'historique git.

Les tickets métier contiennent surtout des hypothèses (« ça vient sûrement de… ») : les classer comme telles en phase 0.

## Description libre

Reformuler en une ligne **attendu vs observé**, puis vérifier qu'on dispose de :

- les étapes ou le contexte de reproduction (écran, endpoint, commande, données concernées) ;
- l'environnement (prod, recette, local) et la version si connue ;
- depuis quand, et à quelle fréquence (toujours, intermittent, un seul cas) ;
- le message d'erreur exact s'il y en a un.

Poser les questions manquantes en un seul bloc. Si l'utilisateur ne sait pas, avancer : le code permet souvent de combler le reste, et les manques iront en « Questions ouvertes » du rapport.
