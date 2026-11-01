# Data model and migrations

Detail for `planning-phase` step 4.

## Entities

From the requirements identify: primary entities, relationship tables (many-to-many) and lookup/enum tables. Per entity list the fields, nullability, uniqueness, foreign keys, indexes and expected cardinality.

```mermaid
erDiagram
    STUDENT ||--o{ ENROLLMENT : has
    COURSE ||--o{ ENROLLMENT : contains
    STUDENT { bigint id PK
              string email UK
              string name }
    COURSE { bigint id PK
             string title }
    ENROLLMENT { bigint student_id FK
                 bigint course_id FK
                 date enrolled_at }
```

## Does the feature need a schema change?

Judge it from the requirement, with the project's data documents at hand. Signals that suggest a change:

- Verbs of persistence: store, save, record, track, keep a history, remember, log.
- A new noun with its own attributes ("study plan", "preferences") or a relationship ("each plan has many sessions", "belongs to").
- New attributes of existing entities (a status, a timestamp, a flag, a JSON blob, an enum).

No signal (loading spinner, error message wording) means no migration. **Ambiguous requirement** ("users see recently viewed items"): it could be client-side storage or a new table; do not guess, ask the user or decide explicitly and record the decision.

Questions to answer for the plan:

1. New tables? Which columns and relationships?
2. Changes to existing tables? Classify each (table below).
3. Any breaking change (drop, rename, narrowing, NOT NULL without default)?
4. Which indexes does the expected query pattern need?
5. How is it rolled back, and what happens to existing rows (backfill)?

## Classifying changes

| Change | Breaking | Safe alternative (expand/contract) |
|--------|----------|------------------------------------|
| DROP COLUMN | Yes | Stop reading/writing it, deploy, drop in a later release |
| RENAME COLUMN | Yes | Add new column, dual-write, backfill, switch reads, drop old |
| Narrow a column type | Yes | New column, migrate data, switch, drop old |
| DROP TABLE | Yes | Archive or soft-delete first, drop in a later release |
| ADD NOT NULL without default | Yes | Add nullable/with default, backfill, then constrain |
| REMOVE NULLABLE | Maybe | Backfill first, then constrain |
| ADD COLUMN (nullable or default) | No | On large tables check whether the default rewrites the table |
| ADD TABLE / nullable FK | No | |
| ADD INDEX | No | May lock the table; use the online/concurrent variant if available |

## Migration tool

Detect it and follow its naming and location: `alembic/` (Alembic), `prisma/migrations/` (Prisma), `src/main/resources/db/migration/` or `db/changelog/` (Flyway/Liquibase), `knexfile.*` + `migrations/` (Knex), `manage.py` + `*/migrations/` (Django), `db/migrate/` (Rails). Plan one migration per logical change, and include the rollback or the reason it is irreversible.
