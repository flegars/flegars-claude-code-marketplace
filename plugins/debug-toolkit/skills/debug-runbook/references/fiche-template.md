# Template du runbook et des fiches incident

## En-tête du runbook (création uniquement)

```markdown
# Runbook de débug <projet / services>

Recensement des incidents récurrents et de leur résolution manuelle actuelle, en vue d'un outil d'intervention qui évite la connexion directe à la base.

Chaque fiche suit la même structure : symptôme, cause, diagnostic, résolution manuelle, puis ce que l'outil d'intervention devrait proposer.

---
```

## Fiche incident

Toutes les sections sont présentes, dans cet ordre. Une section sans contenu connu porte `*à préciser*` plutôt que de disparaître : un trou visible est une question qu'on finira par poser, un trou absent est oublié.

```markdown
## BUG-NN — <Symptôme vu par l'utilisateur, en une ligne>

| | |
|---|---|
| **Services** | <service (table / composant touché)>, … — suffixer `*(à confirmer)*` en cas de doute |
| **Déclencheur** | <action ou flux qui provoque l'incident> |
| **Fréquence** | <rythme observé ou *à préciser*> |
| **Lien** | <fiches liées et nature du lien — ligne omise s'il n'y en a pas> |

### Symptôme

<Ce qui est observé, par qui, par quel canal (Sentry, utilisateur métier, outil externe). Message d'erreur exact si connu.>

### Flux

<Optionnel : chemin de la donnée entre systèmes quand il éclaire la cause. Liste numérotée.>

### Cause identifiée

<Mécanisme, en étapes si c'est une chaîne. « **Inconnue à ce jour.** » + corrélations observées + hypothèses à instruire si non identifiée.>

### Diagnostic

<Étapes numérotées. Requêtes SQL paramétrées (`:param`) en lecture seule.>

### Résolution (manuelle aujourd'hui)

<Étapes numérotées, en préfixant le système en gras (**Legacy** :, **refprod** :). Requêtes d'écriture paramétrées, ciblant un uuid.>

### Outillage existant

<Optionnel : commande console, script ou endpoint qui couvre déjà une partie du besoin, avec ce qu'il fait et ne fait pas.>

### Points d'attention

- <Contraintes d'unicité, events non publiés par un SQL direct, champs readonly côté applicatif, effets sur d'autres systèmes, ordre des opérations.>

### Ce que l'outil d'intervention devrait proposer

- **<Détection>** : <comment repérer l'anomalie sans attendre qu'on la signale>
- **<Action « … »>** : <l'opération en un geste, via la couche applicative (events publiés), avec journalisation avant/après>
- **<Garde-fous>** : <ce que l'outil doit refuser ou vérifier avant d'écrire>

### Questions ouvertes

- <Chaque *à préciser* de la fiche, formulé comme une question.>

---
```

## Règles de rédaction

- Identifiants toujours en paramètres (`:societe_uuid`), jamais de valeurs de prod réelles.
- Noms de tables, colonnes et valeurs de discriminant vérifiés dans le code quand c'est possible ; sinon suffixés `*(à vérifier)*`.
- Une écriture SQL directe contourne en général la couche applicative : le dire en point d'attention dès que la table est gérée par un manager / service qui publie des events.
