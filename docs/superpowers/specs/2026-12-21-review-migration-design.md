# Design — relecteur de migrations dans `/review-pull-request` (delivery-toolkit)

## Intention

Les migrations de schéma sont l'endroit où un merge casse le plus souvent la prod : verrou sur une grosse
table, colonne supprimée alors que l'ancienne version du code tourne encore, `down()` absent, données
tronquées. Aucun relecteur actuel de `/review-pull-request` ne s'y spécialise : `pr-security-reviewer` regarde
l'injection, `pr-reviewer` les bugs généraux.

On ajoute un relecteur spécialisé, **`pr-migration-reviewer`**, qui juge le **SQL réellement exécuté** et
comprend le contexte dans lequel il s'exécute. Le framework (Doctrine, Propel, Eloquent, Flyway, Liquibase,
`.sql` brut…) sert à retrouver ce qui tournera — SQL généré, ordre, transaction englobante ou non, `down()` —
pas à juger. Une migration Propel ou Eloquent n'est pas un cas à part.

## Objectifs

- Relever, ancrés sur les lignes du diff, les problèmes de migration qui menacent la prod ou la réversibilité :
  verrous, expand/contract, perte de données, réversibilité, cohérence avec le modèle.
- Rester agnostique de la stack, comme le reste de delivery-toolkit.
- Adapter le jugement au **moteur et à sa version** quand ils sont trouvables dans le repo.
- Réutiliser intégralement le pipeline existant : fusion, `pr-finding-verifier`, publication inline, mode
  local, `--dry-run`.

## Non-objectifs

- Pas de skill autonome `/review-migration` (approche A retenue ; le mode local de `/review-pull-request`
  couvre la vérification avant PR). Il pourra s'ajouter plus tard sans rien casser.
- Pas d'accès à une base : analyse statique uniquement, aucune exécution de migration, aucun `EXPLAIN`.
- Pas de jugement de la justesse métier d'une migration de données (le bon `UPDATE` pour la règle métier).
- Pas de sécurité (injection dans une migration) : reste à `pr-security-reviewer`.

## Anti-objectifs

- Un relecteur qui affirme « verrou bloquant » sur une table dont il ignore la taille et le moteur : c'est du
  bruit qui décrédibilise la review. D'où le plafond de sévérité ci-dessous.
- Un relecteur spécifique à Doctrine, ou qui pénalise un framework parce qu'il n'est pas Doctrine.

## Approches envisagées

| | Approche | Compromis |
|---|---|---|
| **A (retenue)** | Relecteur conditionnel dans `/review-pull-request` | Réutilise fusion, vérificateur, publication. Le cas « avant la PR » passe par `--platform local` / `--dry-run`. |
| B | A + skill autonome `/review-migration` | Pratique pendant l'écriture, mais second chemin d'orchestration et format à maintenir. |
| C | Skill autonome seul | Perd le vérificateur et la publication inline, doublon avec la review. Écarté. |

Florian a choisi **A**.

## Ce qui a été décidé

### Taille des tables : configuration + heuristique (option 3, choisie par Florian)

- La **configuration fait foi** : tables déclarées grosses dans `.claude/delivery-toolkit.json`.
- Sinon, **heuristique sur le code** : nom et rôle de la table (logs, événements, historique, mouvements,
  audit…), nombre de références dans le code, ancienneté.
- Un problème de verrou fondé sur l'heuristique seule est **plafonné à `question`**. Un problème de verrou sur
  une table déclarée peut aller jusqu'à `bloquant`. *(Appel de Claude, validé.)*

### Moteur et version

Le relecteur détecte le moteur et sa version (`review.migration.database` en config, sinon
`docker-compose*.yml`, `DATABASE_URL` / `.env`, `doctrine.yaml` `server_version`, `config/database.php`,
`schema.prisma`, etc.). Introuvable : il le dit dans sa restitution, et tout problème de verrou dépendant du
moteur est plafonné à `question`. *(Appel de Claude.)*

## Intégration technique

Point d'intégration existant, sous `plugins/delivery-toolkit/` :

| Fichier | Changement |
|---|---|
| `scripts/dtk/review/routing.py` | `AGENTS["migration"] = "pr-migration-reviewer"`, ajout à `SPECIALISTS`, `_migration_reason()` appelée dans `select()` si `"migration"` est activé. |
| `scripts/dtk/config.py` | `"migration"` ajouté à `DEFAULTS["review"]["reviewers"]` (activé par défaut) ; nouvelle sous-section `review.migration` validée. |
| `scripts/dtk/review/review.py` | Catégorie `migration` ajoutée à `CATEGORIES`. |
| `agents/pr-migration-reviewer.md` | Nouvel agent, calqué sur `pr-security-reviewer.md` (mêmes entrées, même processus, `model: sonnet`). |
| `skills/review-pull-request/references/axes/migration.md` | Nouvelle référence d'axe (contenu ci-dessous). |
| `skills/review-pull-request/references/verification.md` | Contrôle propre à la catégorie `migration` (vérifier moteur, taille, plafond). |
| `skills/review-pull-request/SKILL.md` | Ligne dans le tableau des agents, `migration` dans `--reviewers` et `argument-hint`. |
| `references/config.md` | Exemple et tableau `review.migration`, `reviewers` par défaut mis à jour. |
| `tests/test_review.py` | Tests de routage et de config (voir plus bas). |

`context.json` contient déjà `config` (`review.py`, `context["config"] = config`) : l'agent y lit
`review.migration` sans changement du collecteur.

### Déclenchement (`_migration_reason`)

Lancé si au moins un fichier modifié est une migration ou du SQL de schéma :

- **par chemin** : segment `migrations/`, `migration/`, `database/migrations/`, `db/migrate/`,
  `src/Migrations/`, `resources/db/`, fichier `*.sql`, changelog Liquibase (`changelog*.xml|yaml|json`),
  `V<n>__*.sql` Flyway ;
- **par contenu** (lignes ajoutées seulement, comme `_SECURITY_CODE`), sur les fichiers de code **et** les
  `.sql`, ancré sur un contexte de schéma pour limiter les faux déclenchements : DDL SQL
  (`CREATE|ALTER|DROP TABLE`, `CREATE [UNIQUE] INDEX`, `DROP INDEX`, `RENAME COLUMN`), `->addSql(` avec du
  DDL, `Schema::(create|table|drop|rename)`, `extends AbstractMigration` / `extends Migration`. Pas de
  `$table->` seul (trop large). Les XML/YAML ne sont couverts que par le chemin (changelogs Liquibase).
  *(Appel de Claude.)*

*(Validé par Florian)* : il est aussi lancé quand le diff modifie un **mapping de
modèle** et qu'**aucun fichier de migration n'est modifié dans la PR**, pour relever le « mapping changé,
migration oubliée ». Signaux, dans les lignes ajoutées ou supprimées : attributs/annotations de colonne, table,
relation ou index (`#[ORM\(Column|Table|Index|UniqueConstraint|JoinColumn|ManyTo…|OneTo…)`, même forme en
`@ORM\…` — jamais `@ORM\` seul), mappings Doctrine `*.orm.xml` / `*.orm.yml`, Propel `schema.xml`,
`schema.prisma`, JPA `@Column` / `@Table` / `@JoinColumn`. Eloquent n'a pas de mapping déclaratif : non
concerné. Motif : `mapping modifié sans migration : <fichier>`.

Motifs renvoyés (`reason`) : `migration modifiée : <fichier>` ou `SQL de schéma ajouté dans <fichier>`.

`--reviewers migration` force le lancement. Comme pour les autres spécialistes, retirer `migration` de
`review.reviewers` le désactive en automatique.

### Configuration `review.migration`

```json
"review": {
  "reviewers": ["security", "tests", "spec", "history", "migration"],
  "migration": {
    "database": "postgresql 15",
    "large_tables": [
      "audit_log",
      { "table": "operation", "rows": "40M" }
    ]
  }
}
```

| Clé | Défaut | Rôle |
|---|---|---|
| `database` | détecté | Moteur et version, prioritaire sur la détection. Chaîne libre (`mysql 8.0`, `mariadb 10.11`, `postgresql 15`). |
| `large_tables` | `[]` | Tables à traiter comme grosses : nom seul ou `{ table, rows }` (volume indicatif, chaîne libre). |

Un repo dont la config liste déjà explicitement `reviewers` sans `migration` ne le reçoit pas : c'est le
comportement actuel pour tout spécialiste, à signaler dans le README.

## Contenu de l'axe (`axes/migration.md`)

Catégorie unique : `migration`.

**Méthode.** Pour chaque migration du diff :
1. Reconstituer le SQL exécuté et son ordre, depuis le framework (méthode `up`/`down`, `addSql`, builder de
   schéma, changeset).
2. Établir le contexte d'exécution : moteur et version, transaction (DDL transactionnel en PostgreSQL ;
   commit implicite en MySQL/MariaDB ; `isTransactional()` Doctrine, `withinTransaction` Laravel…).
3. Lire le modèle et le code appelant au commit relu (entité, modèle, requêtes sur la table) pour savoir qui
   utilise ce qui change.
4. Évaluer la taille des tables touchées (config, sinon heuristique).

**Ce qu'on cherche.**
- **Verrous** : `ALTER` réécrivant la table, ajout de colonne `NOT NULL` avec défaut sur un moteur qui
  réécrit, changement de type, index créé sans `CONCURRENTLY` (PostgreSQL) ou sans `ALGORITHM=INPLACE/INSTANT,
  LOCK=NONE` quand c'est possible (MySQL), clé étrangère ajoutée avec validation immédiate sur grosse table,
  `UPDATE`/`DELETE` de masse sans découpage.
- **Expand/contract** : colonne ou table supprimée ou renommée alors que le code encore déployé (version
  précédente) l'utilise ; `NOT NULL` ajouté avant que tout le code écrive la colonne ; renommage fait en une
  seule étape.
- **Perte de données** : `DROP` sans sauvegarde ni migration préalable des données, réduction de type ou de
  longueur, changement de charset/collation, `down()` qui supprime des données créées entre-temps.
- **Réversibilité** : `down()` absent, vide, ou incohérent avec `up()` ; migration irréversible non déclarée
  comme telle (`IrreversibleMigration`, exception explicite).
- **Cohérence avec le modèle** : colonne, nullabilité, type, longueur, index ou contrainte différents entre la
  migration et le mapping ; mapping modifié sans migration ; migration sans mapping correspondant.
- **Index et contraintes** : clé étrangère sans index en PostgreSQL (MySQL l'indexe automatiquement), index
  dupliqué, contrainte d'unicité ajoutée sur des données potentiellement en doublon.

**Sévérité.**

| Cas | Sévérité |
|---|---|
| Perte de données certaine, colonne supprimée encore lue par le code, verrou long démontré sur table déclarée grosse | `bloquant` |
| `down()` faux ou absent, incohérence migration/mapping | `important` |
| Amélioration de robustesse (découpage, `CONCURRENTLY` sur petite table…) | `suggestion` |
| Verrou sur table jugée grosse par heuristique seule, ou dont le comportement dépend d'un moteur introuvable (même sur table déclarée), intention de l'auteur à lever | `question` |

**Hors de cet axe** : sécurité, style, tests, conformité à l'US.

## Vérification (`verification.md`)

Contrôle ajouté pour la catégorie `migration` : le vérificateur relit le moteur et la taille invoqués
(config ou fichier cité), vérifie que le comportement de verrou affirmé correspond bien à ce moteur et cette
version, et rétrograde en `question` tout problème de verrou fondé sur une taille ou un moteur non établis.

## Tests (`tests/test_review.py`)

- Routage : lancé sur `migrations/Version2026….php`, `database/migrations/…_create_x.php`,
  `db/V3__add.sql` ; lancé sur un `->addSql('ALTER TABLE …')` ajouté hors dossier migrations ; lancé sur un
  `#[ORM\Column` modifié sans migration ; non lancé sur un diff sans aucun de ces signaux ; non lancé si
  `migration` absent de `review.reviewers` ; forcé par `--reviewers migration`.
- Config : `review.migration` accepté avec `database` et `large_tables` (chaînes et objets), refusé si mal
  typé ; `migration` accepté dans `reviewers`.
- `review.py` : un commentaire de catégorie `migration` est valide.

## Livraison

- Bump **minor** : delivery-toolkit `4.2.0 → 4.3.0` dans `plugin.json` et `marketplace.json`.
- `README.md` : section delivery-toolkit (nouveau relecteur, config `review.migration`, note sur les configs
  qui listent `reviewers` explicitement) ; descriptions de `plugin.json` / `marketplace.json` /
  `metadata.json` du skill si elles énumèrent les relecteurs.
- Description du skill `review-pull-request` : mentionner les migrations parmi les relecteurs conditionnels.

## Laissé au builder

- Formulation exacte des regex de déclenchement et du prompt de l'agent, dans le style des fichiers voisins.
- Couleur de l'agent.
- Détail des règles de verrou par moteur dans `axes/migration.md`, tant qu'elles restent conditionnées au
  moteur et à la version détectés.
