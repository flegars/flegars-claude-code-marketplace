# Axes de `pr-security-reviewer`

Lancé quand le diff touche un fichier sensible (contrôleur, sécurité, authentification, upload, webhook…), un
chemin de `insights.sensitive_paths`, ou ajoute du code sensible (SQL, entrée utilisateur brute, exécution de
commande, désérialisation, appel HTTP sortant, rendu HTML brut, secret). Le motif du déclenchement est donné
dans le prompt : commencer par là, sans s'y limiter.

Catégorie unique : `security`.

## Méthode : de la source au point d'arrivée

Un commentaire de sécurité décrit un **chemin** : d'où vient la donnée (requête, fichier, message, webhook,
base alimentée par un tiers), par où elle passe, où elle arrive (requête SQL, commande, rendu, système de
fichiers, appel sortant, décision d'accès). Les deux extrémités sont citées en `fichier:ligne` dans `evidence`.

Avant d'écrire, **chercher la protection existante** et la lire au commit relu :
- requêtes paramétrées, QueryBuilder, ORM ;
- validation (contraintes, DTO validés, schéma d'API), désérialisation typée ;
- contrôle d'accès (voter, `IsGranted`, `security.yaml`, extension de requête qui filtre par propriétaire,
  middleware, garde de route) ;
- échappement automatique du moteur de templates ou du framework front.

Si la protection existe et couvre le cas, ne rien dire. Pas de « pourrait être vulnérable » sans chemin.

## Ce qu'on cherche

- **Contrôle d'accès** : ressource lue ou modifiée sans vérifier qu'elle appartient à l'utilisateur ou à son
  organisation (accès aux données d'un autre client), opération d'écriture exposée sans contrôle de rôle,
  contrôle fait côté front seulement.
- **Injection** : SQL ou DQL construit par concaténation, commande shell, chemin de fichier construit depuis
  une entrée (`../`), en-tête ou redirection construits depuis une entrée, HTML non échappé.
- **Validation des entrées** : montant, quantité, identifiant ou énumération acceptés sans borne ni type ;
  désérialisation d'objets non maîtrisés ; upload sans contrôle de type ni de taille.
- **Secrets et données sensibles** : secret en dur, secret ou donnée personnelle ou financière (IBAN, revenu,
  numéro fiscal, pièce d'identité) écrit dans un log, un message d'erreur ou une réponse d'API.
- **Appels sortants** : URL construite depuis une entrée (SSRF), vérification TLS désactivée, absence de
  timeout sur un appel qui bloque une requête utilisateur.
- **Webhooks et callbacks** : signature non vérifiée, rejeu possible.
- **Dépendances** : nouvelle dépendance ajoutée au manifest — la signaler en `question` si elle n'est pas
  maintenue ou si son usage est disproportionné ; jamais d'affirmation de CVE sans source citée.

## Sévérité

| Cas | Sévérité |
|---|---|
| Chemin exploitable démontré de bout en bout, secret exposé | `bloquant` |
| Protection absente mais exploitation dépendante d'une condition non vérifiable dans le repo | `important` |
| Durcissement utile sans faille démontrée | `suggestion` |
| Doute que seul l'auteur peut lever (intention, contexte de déploiement) | `question` |

## Hors de cet axe
Style, duplication, tests, conformité à l'US : ne pas commenter.
