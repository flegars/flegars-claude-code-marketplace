# Relecteur de migrations (`pr-migration-reviewer`) — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ajouter à `/review-pull-request` un relecteur conditionnel qui juge le SQL de schéma réellement exécuté (verrous, expand/contract, perte de données, réversibilité, cohérence avec le modèle), quel que soit le framework de migration.

**Architecture:** Nouveau spécialiste `migration` dans le routage existant (`routing.py`), activé par défaut, configurable sous `review.migration`. Un agent Markdown `pr-migration-reviewer` et une référence d'axe `axes/migration.md` ; le reste du pipeline (fusion, vérificateur, publication) est réutilisé tel quel.

**Tech Stack:** Python 3 bibliothèque standard (`unittest`), agents/skills Markdown en français.

**Spec:** `docs/superpowers/specs/2026-12-21-review-migration-design.md`

## Global Constraints

- Tout se passe sous `plugins/delivery-toolkit/` sauf `README.md` et `.claude-plugin/marketplace.json` à la racine.
- Textes (agents, références, messages, motifs) en **français**, style des fichiers voisins.
- Aucune référence de plateforme (GitHub, Azure, GitLab, gh, az, glab) dans l'agent et l'axe : `CoreIsPlatformAgnosticTest` (`tests/test_review.py:243`) le vérifie.
- Nom du spécialiste : `migration` ; agent : `pr-migration-reviewer` ; catégorie : `migration`.
- Config : `review.migration = { "database": str | null, "large_tables": [str | {"table": str, "rows": str}] }`, défauts `null` et `[]`.
- `migration` ajouté à la fin de `DEFAULTS["review"]["reviewers"]` : `["security", "tests", "spec", "history", "migration"]`.
- Plafonds de sévérité : verrou fondé sur l'heuristique seule → `question` ; verrou dépendant d'un moteur introuvable → `question`, même sur table déclarée.
- Version : delivery-toolkit `4.2.0 → 4.3.0` (`plugin.json` et `marketplace.json`) ; skill `review-pull-request` `3.2.0 → 3.3.0` (`metadata.json`).
- Commits : Conventional Commits en français, scope `delivery-toolkit`, terminés par `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Tests : `python3 -m unittest discover -s plugins/delivery-toolkit/tests` depuis la racine du repo.

## Review Focus

1. **`review.migration` partiel** (`{"database": "mysql 8.0"}` seul) : `large_tables` doit garder son défaut `[]` — `config["review"].update()` est superficiel et écraserait le sous-objet. Test dans la tâche 1.
2. **Repo dont la config liste `reviewers` sans `migration`** : le relecteur n'est pas lancé automatiquement, mais `--reviewers migration` le force. Test dans la tâche 2.
3. **Variable PHP `$table->` hors migration** : ne déclenche pas. Test dans la tâche 2.
4. **Mapping modifié alors que la PR contient aussi une migration** : motif `migration modifiée`, pas `mapping modifié sans migration`. Test dans la tâche 2.
5. **Ligne de mapping supprimée** (colonne retirée de l'entité) : déclenche aussi, pas seulement les ajouts. Test dans la tâche 2.

---

### Task 1: Configuration `review.migration`

**Files:**
- Modify: `plugins/delivery-toolkit/scripts/dtk/config.py`
- Test: `plugins/delivery-toolkit/tests/test_insights.py` (classe `ConfigTest`, l.177)

**Interfaces:**
- Produces: `config["review"]["reviewers"]` contient `"migration"` par défaut ; `config["review"]["migration"] == {"database": None, "large_tables": []}` par défaut, toujours complet après chargement.

- [ ] **Step 1: Écrire les tests qui échouent**

Dans `ConfigTest` :
- adapter `test_defaults_are_merged_per_section` : `reviewers` attendu `["security", "tests", "spec", "history", "migration"]` et `"migration": {"database": None, "large_tables": []}` dans `config["review"]`.
- `test_migration_section_is_merged_with_defaults` :
  ```python
  config = self._load({"review": {"migration": {"database": "mysql 8.0"}}})
  self.assertEqual(config["review"]["migration"], {"database": "mysql 8.0", "large_tables": []})
  config = self._load({"review": {"migration": {"large_tables": ["audit_log", {"table": "operation", "rows": "40M"}]}}})
  self.assertEqual(config["review"]["migration"]["large_tables"][1], {"table": "operation", "rows": "40M"})
  self.assertEqual(DEFAULTS["review"]["migration"], {"database": None, "large_tables": []})
  ```
- `test_invalid_values` : ajouter `{"review": {"migration": []}}`, `{"review": {"migration": {"engine": "x"}}}`, `{"review": {"migration": {"database": 8}}}`, `{"review": {"migration": {"large_tables": "audit_log"}}}`, `{"review": {"migration": {"large_tables": [{"rows": "1M"}]}}}`, `{"review": {"migration": {"large_tables": [{"table": "t", "size": 1}]}}}`.
- Vérifier aussi que `{"review": {"reviewers": ["migration"]}}` est accepté.

- [ ] **Step 2: Lancer, constater l'échec**

Run: `python3 -m unittest plugins/delivery-toolkit/tests/test_insights.py -v`
Expected: FAIL sur les tests ci-dessus.

- [ ] **Step 3: Implémenter dans `config.py`**

- `DEFAULTS["review"]` : `"reviewers"` complété par `"migration"`, nouvelle clé `"migration": {"database": None, "large_tables": []}`.
- Constantes `MIGRATION_KEYS = {"database", "large_tables"}` et `LARGE_TABLE_KEYS = {"table", "rows"}`.
- `_check_migration(review: dict) -> None` : objet ; clés connues (`_check_keys`) ; `database` chaîne ou `null` ; `large_tables` liste de chaînes non vides ou d'objets avec `table` chaîne obligatoire, `rows` chaîne optionnelle, clés connues. Messages `ConfigError` au format des voisins (`review.migration.large_tables doit …`).
- Appel dans `load_config` après `_check_reviewers(review)`.
- Fusion profonde : après `config["review"].update(review)`, `config["review"]["migration"] = {**DEFAULTS["review"]["migration"], **review.get("migration", {})}` (copie, jamais de mutation de `DEFAULTS`).

- [ ] **Step 4: Lancer, constater le succès**

Run: `python3 -m unittest discover -s plugins/delivery-toolkit/tests`
Expected: OK (tous les tests, y compris `test_review.py` dont `routed()` lit `DEFAULTS["review"]`).

- [ ] **Step 5: Commit**

```bash
git add plugins/delivery-toolkit/scripts/dtk/config.py plugins/delivery-toolkit/tests/test_insights.py
git commit -m "feat(delivery-toolkit): configurer le relecteur de migrations"
```

---

### Task 2: Routage du spécialiste `migration` et catégorie

**Files:**
- Modify: `plugins/delivery-toolkit/scripts/dtk/review/routing.py`
- Modify: `plugins/delivery-toolkit/scripts/dtk/review/review.py:8` (`CATEGORIES`)
- Test: `plugins/delivery-toolkit/tests/test_review.py` (classes `RoutingTest` l.269, `ReviewTest` l.108)

**Interfaces:**
- Consumes: `config["review"]["reviewers"]` (tâche 1).
- Produces: `routing.AGENTS["migration"] == "pr-migration-reviewer"` ; `"migration"` dernier de `SPECIALISTS` ; `select()` renvoie `{"name": "migration", "agent": "pr-migration-reviewer", "reason": <motif>}` ; motifs exacts : `migration modifiée : <chemin>`, `SQL de schéma ajouté dans <chemin>`, `mapping modifié sans migration : <chemin>`, `demandé explicitement`. `"migration"` ∈ `review.CATEGORIES`.

- [ ] **Step 1: Écrire les tests qui échouent**

Dans `RoutingTest`, `test_migration_on_path_content_or_orphan_mapping` :
```python
for path in ("migrations/Version20261221.php", "database/migrations/2026_12_21_create_x.php",
             "db/migrate/20261221_add.rb", "src/Migrations/Version1.php", "db/V3__add_index.sql",
             "resources/db/changelog-master.xml", "sql/schema.sql"):
    self.assertEqual(routed(file_diff(path, ["x"]))["migration"]["reason"], f"migration modifiée : {path}")
self.assertEqual(routed(file_diff("src/Repo/Setup.php", ["$this->addSql('ALTER TABLE invoice ADD total INT');"]))
                 ["migration"]["reason"], "SQL de schéma ajouté dans src/Repo/Setup.php")
self.assertIn("migration", routed(file_diff("app/Install.php", ["Schema::table('users', function ($t) {"])))
self.assertNotIn("migration", routed(file_diff("src/Grid.php", ["$table->render();"])))
self.assertNotIn("migration", routed(file_diff("src/Money.php", ["return $a + $b;"])))
self.assertNotIn("migration", routed(file_diff("docs/guide.md", ["ALTER TABLE x ADD y INT;"])))
```
`test_migration_on_mapping_without_migration` :
```python
column = "#[ORM\\Column(type: 'string', length: 64)]"
self.assertEqual(routed(file_diff("src/Entity/Invoice.php", [column]))["migration"]["reason"],
                 "mapping modifié sans migration : src/Entity/Invoice.php")
self.assertIn("migration", routed(file_diff("src/Entity/Invoice.php", [], deleted=[column])))
self.assertIn("migration", routed(file_diff("config/doctrine/Invoice.orm.xml", ["x"])))
self.assertIn("migration", routed(file_diff("prisma/schema.prisma", ["x"])))
self.assertIn("migration", routed(file_diff("src/main/java/Invoice.java", ["@Column(name = \"total\")"])))
self.assertNotIn("migration", routed(file_diff("src/Entity/Invoice.php", [" * @ORM\\"])))
both = file_diff("src/Entity/Invoice.php", [column]) + file_diff("migrations/Version2.php", ["x"])
self.assertEqual(routed(both)["migration"]["reason"], "migration modifiée : migrations/Version2.php")
```
`test_migration_disabled_or_forced` :
```python
diff = file_diff("migrations/V1.php", ["x"])
self.assertNotIn("migration", routed(diff, review={"reviewers": ["security", "tests", "spec", "history"]}))
self.assertEqual(list(routed(file_diff("a.md", ["x"]), forced=["migration"])), ["core", "migration"])
```
Dans `ReviewTest` : un commentaire `category: "migration"` passe `build_review` sans erreur (calquer un test existant de la classe).

- [ ] **Step 2: Lancer, constater l'échec**

Run: `python3 -m unittest plugins/delivery-toolkit/tests/test_review.py -v`
Expected: FAIL (`KeyError: 'migration'` / assertions).

- [ ] **Step 3: Implémenter**

Dans `routing.py`, au style de `_SECURITY_PATH` / `_SECURITY_CODE` :
- `_MIGRATION_PATH` : segments `migrations?/`, `database/migrations/`, `db/migrate/`, `src/Migrations/`, `resources/db/`, suffixe `.sql`, `V\d+__.*\.sql`, `changelog[^/]*\.(xml|ya?ml|json)` (insensible à la casse).
- `_SCHEMA_CODE` : DDL `(CREATE|ALTER|DROP)\s+TABLE`, `CREATE\s+(UNIQUE\s+)?INDEX`, `DROP\s+INDEX`, `RENAME\s+COLUMN`, `Schema::(create|table|drop|rename)`, `extends\s+(AbstractMigration|Migration)\b`. Évalué sur les lignes **ajoutées** des fichiers `is_code()` ou `.sql`.
- `_MAPPING_PATH` : `\.orm\.(xml|ya?ml)$`, `(^|/)schema\.(xml|prisma)$`.
- `_MAPPING_CODE` : `[#@]\[?ORM\\(Column|Table|Index|UniqueConstraint|JoinColumn|JoinTable|Id|ManyToOne|OneToMany|ManyToMany|OneToOne|Embedded)`, `@(Column|Table|JoinColumn)\s*\(`. Évalué sur les lignes **ajoutées et supprimées** des fichiers `is_code()`.
- `_touched_lines(diff_text: str) -> dict[str, list[str]]` : comme `_added_lines`, mais lignes `+` et `-` (hors `+++` / `---`).
- `_migration_reason(files: dict[str, FileDiff], diff_text: str) -> str | None` : ordre de priorité chemin de migration → SQL de schéma → mapping sans migration (ce dernier seulement si aucun fichier ne correspond à `_MIGRATION_PATH`). Parcourir `sorted(files)` comme `_security_reason`.
- `AGENTS["migration"]`, `SPECIALISTS` complété, appel dans `select()` sous `if "migration" in enabled:` après `history`.

Dans `review.py`, ajouter `"migration"` à `CATEGORIES`.

- [ ] **Step 4: Lancer, constater le succès**

Run: `python3 -m unittest discover -s plugins/delivery-toolkit/tests`
Expected: OK. En particulier `test_security_on_path_code_or_configured_path` et `LocalEndToEndTest` inchangés.

- [ ] **Step 5: Commit**

```bash
git add plugins/delivery-toolkit/scripts/dtk/review/routing.py plugins/delivery-toolkit/scripts/dtk/review/review.py plugins/delivery-toolkit/tests/test_review.py
git commit -m "feat(delivery-toolkit): lancer un relecteur de migrations selon le diff"
```

---

### Task 3: Agent, axe, vérification et skill

**Files:**
- Create: `plugins/delivery-toolkit/agents/pr-migration-reviewer.md`
- Create: `plugins/delivery-toolkit/skills/review-pull-request/references/axes/migration.md`
- Modify: `plugins/delivery-toolkit/skills/review-pull-request/references/verification.md`
- Modify: `plugins/delivery-toolkit/skills/review-pull-request/SKILL.md` (tableau l.18-25, `argument-hint` l.5, bloc Arguments l.34, ligne `--reviewers`, `description`)
- Modify: `plugins/delivery-toolkit/skills/review-pull-request/metadata.json`

**Interfaces:**
- Consumes: catégorie `migration`, motifs de lancement, `context.json` → `config.review.migration` (tâches 1-2).

- [ ] **Step 1: Écrire `agents/pr-migration-reviewer.md`**

Calqué sur `agents/pr-security-reviewer.md` (même structure Entrées / Processus / Restitution / Interdits, `model: sonnet`, outils identiques, couleur au choix). Frontmatter `description` en une phrase : relecteur migrations lancé quand le diff touche une migration, du SQL de schéma ou un mapping sans migration ; juge le SQL réellement exécuté quel que soit le framework ; écrit `agent-review.migration.json`. Processus : lire `review-rules.md`, `axes/migration.md`, `review-format.md` ; lire `context.json` (dont `config.review.migration`) ; charger les CLAUDE.md ; partir du motif ; appliquer la méthode de l'axe ; écrire `category: migration`, `summary.us = { "found": false }`, valider avec `python3 -m json.tool`. Restitution : moteur et version retenus et leur source (ou « introuvable »), tables jugées grosses et pourquoi (config / heuristique), nombre de commentaires par sévérité. Interdits : affirmer un verrou sans moteur ni taille établis au-delà de `question` ; inventer un volume ; commenter hors de l'axe (sécurité comprise) ; pénaliser un framework parce qu'il n'est pas Doctrine.

- [ ] **Step 2: Écrire `axes/migration.md`**

Reprendre la section « Contenu de l'axe » du spec mot pour mot sur le fond : déclenchement, catégorie unique `migration`, méthode en 4 étapes, « Ce qu'on cherche » (verrous, expand/contract, perte de données, réversibilité, cohérence avec le modèle, index et contraintes), tableau de sévérité, hors de l'axe. Ajouter les deux sous-sections : **Moteur** (ordre de détection : `config.review.migration.database`, `docker-compose*.yml`, `DATABASE_URL` / `.env*`, `server_version` de `doctrine.yaml`, `config/database.php`, `schema.prisma`) et **Taille des tables** (config fait foi ; heuristique : nom et rôle — logs, événements, historique, mouvements, audit —, nombre de références dans le code, ancienneté ; plafond `question`). Règles de verrou détaillées par moteur conditionnées à la version détectée.

- [ ] **Step 3: Compléter `verification.md`**

Nouveau contrôle numéroté après le 5 (« lien avec l'historique ») : **Le contexte de migration est établi** (catégorie `migration`) — relire le moteur et la taille invoqués (config ou fichier cité), vérifier que le verrou affirmé correspond à ce moteur et cette version, `downgrade` en `question` tout problème de verrou fondé sur une taille ou un moteur non établis. Renuméroter le contrôle suivant.

- [ ] **Step 4: Mettre à jour `SKILL.md` et `metadata.json`**

- Tableau : ligne `pr-migration-reviewer` | Verrous, expand/contract, perte de données, réversibilité, cohérence migration / modèle | migration, SQL de schéma, ou mapping modifié sans migration dans le diff.
- `core,security,tests,spec,history` → `core,security,tests,spec,history,migration` partout (frontmatter, bloc Arguments).
- `description` : ajouter les migrations aux relecteurs conditionnels (« sécurité, tests, migrations et conformité à l'US quand le diff le justifie »).
- `metadata.json` : description (liste des relecteurs), tag `database-migrations`, `version` `3.3.0`, `updatedAt` `2026-12-21`.

- [ ] **Step 5: Vérifier**

Run: `python3 -m unittest discover -s plugins/delivery-toolkit/tests`
Expected: OK (dont `CoreIsPlatformAgnosticTest` qui scanne agents et références).

- [ ] **Step 6: Commit**

```bash
git add plugins/delivery-toolkit/agents/pr-migration-reviewer.md plugins/delivery-toolkit/skills/review-pull-request
git commit -m "feat(delivery-toolkit): relire les migrations de schéma en review"
```

---

### Task 4: Documentation et version

**Files:**
- Modify: `plugins/delivery-toolkit/references/config.md` (exemple JSON + tableau `review`)
- Modify: `plugins/delivery-toolkit/CHANGELOG.md`
- Modify: `plugins/delivery-toolkit/.claude-plugin/plugin.json`
- Modify: `.claude-plugin/marketplace.json`
- Modify: `README.md` (section delivery-toolkit l.83-195, Structure l.379-425)

- [ ] **Step 1: `config.md`**

Exemple : `"reviewers": [..., "migration"]` et bloc `"migration": { "database": "postgresql 15", "large_tables": ["audit_log", { "table": "operation", "rows": "40M" }] }`. Tableau : défaut de `reviewers` mis à jour, lignes `migration.database` et `migration.large_tables` (rôles du spec), note : un repo qui liste `reviewers` explicitement sans `migration` ne le reçoit pas automatiquement.

- [ ] **Step 2: Versions et descriptions**

`plugin.json` et entrée delivery-toolkit de `marketplace.json` : `version` `4.3.0` ; dans la `description`, « équipe de relecteurs spécialisés » complétée pour mentionner les migrations de schéma ; mot-clé `database-migrations`.

- [ ] **Step 3: `CHANGELOG.md`**

Entrée `4.3.0` au format des entrées existantes : nouveau relecteur `pr-migration-reviewer`, config `review.migration`, `migration` activé par défaut, note sur les configs à `reviewers` explicite.

- [ ] **Step 4: `README.md`**

- Ligne `--reviewers` de l'en-tête `/review-pull-request` (l.112) complétée par `migration`.
- Tableau **Relecteurs** : ligne `pr-migration-reviewer` (sonnet) | rôle | déclenchement, au format de la ligne `pr-history-reviewer`.
- Bloc configuration (l.174) : mention de `review.migration` et de la note `reviewers` explicite.
- Structure : `pr-migration-reviewer.md # relecteur migrations de schéma` sous `agents/`, `migration.md` ajouté à la liste de `axes/`.

- [ ] **Step 5: Vérifier**

Run: `python3 -m json.tool .claude-plugin/marketplace.json >/dev/null && python3 -m json.tool plugins/delivery-toolkit/.claude-plugin/plugin.json >/dev/null && python3 -m unittest discover -s plugins/delivery-toolkit/tests && grep -c "4.3.0" .claude-plugin/marketplace.json plugins/delivery-toolkit/.claude-plugin/plugin.json`
Expected: OK, et `1` pour chaque fichier.

- [ ] **Step 6: Commit**

```bash
git add README.md .claude-plugin/marketplace.json plugins/delivery-toolkit/.claude-plugin/plugin.json plugins/delivery-toolkit/references/config.md plugins/delivery-toolkit/CHANGELOG.md
git commit -m "docs(delivery-toolkit): documenter le relecteur de migrations (4.3.0)"
```
