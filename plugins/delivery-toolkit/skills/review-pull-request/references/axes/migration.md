# Axes de `pr-migration-reviewer` (migrations de schéma)

Lancé quand le diff modifie un fichier de migration (`migrations/`, `database/migrations/`, `db/migrate/`,
`resources/db/`, `*.sql`, changelog Liquibase), ajoute du SQL de schéma dans du code (`CREATE` / `ALTER` /
`DROP TABLE`, `CREATE INDEX`, `RENAME COLUMN`, `Schema::…`, classe de migration), ou modifie un mapping de
modèle sans qu'aucune migration ne soit modifiée. Le motif du déclenchement est donné dans le prompt :
commencer par là, sans s'y limiter.

Catégorie unique : `migration`.

On juge le **SQL réellement exécuté**. Le framework (Doctrine, Propel, Eloquent, Flyway, Liquibase, Rails,
SQL brut…) sert à le reconstituer, jamais de critère en soi.

## Contexte d'exécution

### Moteur et version

Dans cet ordre, au commit relu ; garder la première source trouvée et la citer :
1. `config.review.migration.database` (`context.json`) ;
2. image du service de base dans `docker-compose*.yml` / `compose*.yaml` (`postgres:15`, `mysql:8.0`,
   `mariadb:10.11`) ;
3. `DATABASE_URL` dans `.env*` (le schéma d'URL et `serverVersion=`) ;
4. `server_version` dans la configuration de l'ORM (`doctrine.yaml`, `config/packages/*/doctrine.yaml`) ;
5. `config/database.php`, `schema.prisma` (`provider`), `application*.yml` / `.properties`.

Introuvable : le dire dans la restitution ; tout problème de verrou dont la réalité dépend du moteur est alors
plafonné à `question`, même sur une table déclarée grosse.

### Taille des tables

- **La configuration fait foi** : une table de `config.review.migration.large_tables` est grosse ; `rows`
  donne un volume indicatif.
- **Sinon, heuristique** : nom et rôle de la table (logs, événements, historique, mouvements, opérations,
  audit, notifications…), nombre de références dans le code, ancienneté de la table. Tout problème de verrou
  fondé sur l'heuristique seule est plafonné à `question`, et le commentaire dit d'où vient l'estimation.

### Transaction

- PostgreSQL : DDL transactionnel ; une erreur en cours annule toute la migration, mais une instruction qui
  ne peut pas tourner en transaction (`CREATE INDEX CONCURRENTLY`) la fait échouer si le framework l'englobe.
- MySQL / MariaDB : chaque DDL fait un commit implicite ; une migration qui échoue à mi-chemin laisse le schéma
  dans un état intermédiaire.
- Lire l'option du framework : `isTransactional()` (Doctrine Migrations), `$withinTransaction` (Laravel),
  `disable_ddl_transaction!` (Rails), `runInTransaction` (Liquibase), etc.

## Méthode

Pour chaque migration du diff :
1. **Reconstituer le SQL exécuté et son ordre** : `up` / `down`, `addSql`, builder de schéma, changeset.
2. **Établir le contexte** : moteur et version, transaction, taille des tables touchées.
3. **Lire qui utilise ce qui change** au commit relu : entité ou modèle, requêtes sur la table, code de la
   version précédente encore déployé pendant la migration.
4. **Ne commenter que ce que ce contexte rend réel.**

## Ce qu'on cherche

- **Verrous** : `ALTER` qui réécrit la table ou la verrouille en écriture (changement de type, ajout de
  colonne avec défaut volatile, `NOT NULL` posé avec vérification complète), index créé sans
  `CONCURRENTLY` (PostgreSQL) ou sans `ALGORITHM=INPLACE` / `INSTANT, LOCK=NONE` quand le moteur et la
  version le permettent (MySQL 5.6+ / 8.0+, MariaDB), clé étrangère validée immédiatement sur une grosse table
  (PostgreSQL : `NOT VALID` puis `VALIDATE CONSTRAINT`), `UPDATE` / `DELETE` de masse sans découpage par lots.
- **Expand/contract** : colonne ou table supprimée ou renommée alors que le code encore déployé l'utilise ;
  `NOT NULL` ajouté avant que tout le code écrive la colonne ; renommage fait en une seule étape au lieu
  d'ajouter, recopier, basculer, puis supprimer.
- **Perte de données** : `DROP` sans recopie préalable des données, réduction de type ou de longueur
  (troncature), changement de charset ou de collation, `down()` qui supprime des données créées depuis le
  `up()`.
- **Réversibilité** : `down()` absent, vide ou incohérent avec `up()` ; migration irréversible non déclarée
  comme telle (`IrreversibleMigration`, exception explicite, commentaire du framework).
- **Cohérence avec le modèle** : nom, type, longueur, nullabilité, défaut, index ou contrainte différents
  entre la migration et le mapping ; mapping modifié sans migration correspondante au commit relu ; migration
  sans mapping correspondant quand le projet mappe ses tables.
- **Index et contraintes** : clé étrangère sans index en PostgreSQL (MySQL / InnoDB l'indexe), index en double,
  contrainte d'unicité posée sur des données qui peuvent déjà contenir des doublons.

## Sévérité

| Cas | Sévérité |
|---|---|
| Perte de données certaine, colonne supprimée encore lue par le code déployé, verrou long démontré sur une table déclarée grosse avec moteur établi | `bloquant` |
| `down()` faux ou absent, incohérence migration / mapping | `important` |
| Amélioration de robustesse sans risque démontré (découpage, `CONCURRENTLY` sur petite table…) | `suggestion` |
| Verrou sur table jugée grosse par heuristique seule, ou dépendant d'un moteur introuvable (même sur table déclarée), intention de l'auteur à lever | `question` |

`evidence` cite la source du moteur et de la taille (config ou `fichier:ligne`) pour tout commentaire de
verrou.

## Hors de cet axe

Sécurité (injection dans une migration comprise), style, duplication, tests, conformité à l'US : ne pas
commenter.
