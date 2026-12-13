# Database and data engineering

Schemas, migrations, queries, connection management, batch/stream pipelines and the lifecycle of stored data — where mistakes are often irreversible.

## When this applies

- Discovery signals `database` or `migrations` are **strong** (driver/ORM imported, schema files, migration directories), or `data_pipeline` (Airflow/Dagster/Prefect/dbt/Spark, `dags/`, `dbt_project.yml`).
- `postgres` signal sharpens locking/indexing advice; document stores (MongoDB) change schema-evolution advice but not data-integrity obligations.
- Does NOT apply on a `DATABASE_URL` env name or a compose service alone (weak) — confirm the app actually uses the store.

## Commonly overlooked — by task

### New table / model
- Invariants as constraints: NOT NULL, UNIQUE, FK, CHECK — not only app checks (concurrency defeats app checks). [DATA-SCHEMA-001]
- Money as integer minor units or NUMERIC. [DATA-SCHEMA-002]
- Indexes for FKs and the WHERE/ORDER BY of real queries; composite index column order matches filters. [DATA-IDX-001]
- Tenant/owner column present and indexed if data is scoped. [SEC-MT-001]
- Timestamps with time zone; created/updated; soft delete only if a retention/restore need exists.
- Personal data: purpose, retention, deletion path defined (ask). [DATA-RET-001, SEC-PRIV-001]

### Schema migration
- Will the currently deployed code break when this runs? Rename/drop/type change → expand–migrate–contract across releases. [DATA-MIG-001]
- NOT NULL on existing tables: add nullable → backfill → validate → set NOT NULL. [DATA-MIG-001]
- Index on a large existing table: `CREATE INDEX CONCURRENTLY` (outside a transaction); FK/check with `NOT VALID` then `VALIDATE`. [DATA-MIG-002]
- Is it reversible? If not (DROP), is there a backup and an explicit decision? [DATA-BACKUP-001, OPS-ROLLBACK-001]
- Lock timeout set so a blocked migration fails fast instead of queueing all writes.
- Versioned and applied by tooling, same path in every environment (no `db push` in prod). [DATA-MIG-003]
- Rehearsed on production-sized data when touching big/critical tables. [DATA-MIG-004]

### Backfill / data fix
- Batched (by id range), throttled, resumable, idempotent; not one giant UPDATE.
- Runs alongside live writes: handles rows created during the backfill.
- Dry-run count first; record what changed for audit/rollback.
- Not inside the schema migration transaction.

### New query / report endpoint
- Bounded (LIMIT, max page size); keyset pagination for large tables. [BE-PAGE-001]
- No per-row queries in loops; batch or join. [DATA-QUERY-001]
- Check the plan (`EXPLAIN ANALYZE`) on realistic volume for anything on a hot path.
- Parameterized. [SEC-INJ-001]
- Reporting on the primary? Consider a replica/warehouse and a statement timeout.

### Concurrency-sensitive update
- Choose isolation deliberately: default READ COMMITTED permits lost updates on read-modify-write. [BE-CONC-001]
- Atomic `UPDATE … WHERE condition`, row lock, optimistic version, or SERIALIZABLE with retry.
- Multi-statement invariants inside a transaction. [BE-TXN-001]

### Connection management
- One pool per process, bounded; serverless uses an external pooler (PgBouncer/RDS Proxy/Data API). [DATA-POOL-001]
- Pool size × instances ≤ DB max connections minus headroom.
- Statement and idle-in-transaction timeouts.

### Pipeline / ETL task
- Idempotent writes: partition overwrite or MERGE on keys; reruns don't duplicate. [DATA-PIPE-001]
- Late/duplicate source records deduplicated by key + event time.
- Data quality tests (schema, nulls, uniqueness, freshness, referential) that block or alert. [DATA-PIPE-002]
- Backfill path with bounded concurrency; source rate limits respected.
- Lineage: which upstream tables/files feed which outputs; owners known.
- Secrets for warehouses/buckets not in DAG code. [SEC-SECRETS-001]

### Deleting data
- Hard vs soft delete decided per entity; cascades understood; backups and replicas also hold the data. [DATA-RET-001]
- Bulk deletes batched; never `DELETE` without WHERE in a migration. [DATA-MIG-001]

## Standards

**Mandatory**
- Versioned migrations applied by tooling. [DATA-MIG-003]
- No destructive/incompatible migration without expand–contract and a recovery plan. [DATA-MIG-001]
- Exact types for money. [DATA-SCHEMA-002]
- Parameterized queries; bounded request-path queries. [SEC-INJ-001, BE-PAGE-001]
- Atomic multi-write operations. [BE-TXN-001]
- Backups with a tested restore for production data (Part C evidence). [DATA-BACKUP-001]

**Conditionally mandatory**
- Idempotent pipeline tasks — when pipelines exist. [DATA-PIPE-001]
- Retention/deletion implementation — when personal or regulated data is stored. [DATA-RET-001]
- Non-locking index/constraint changes — on large existing PostgreSQL tables. [DATA-MIG-002]
- Tenant scoping on every query — multi-tenant data. [SEC-MT-001]

**Strongly recommended**
- DB constraints for business invariants. [DATA-SCHEMA-001]
- FK and filter indexes. [DATA-IDX-001]
- Pool sizing and serverless pooling. [DATA-POOL-001]
- Data quality tests. [DATA-PIPE-002]
- Statement/lock timeouts.

**Optional / later**
- Migration rehearsal on production-size copies. [DATA-MIG-004]
- Partitioning, read replicas, CDC.

## Decisions and trade-offs

- **Relational vs document.** Default: relational (PostgreSQL) for transactional data with relationships and invariants. Document store when data is naturally aggregate-shaped, schema varies per record, and cross-document transactions are rare. Cost of document: invariants move to app code.
- **Isolation level.** Default READ COMMITTED + explicit locking/conditional updates where needed. SERIALIZABLE for complex invariants, at the cost of retry logic on serialization failures.
- **Soft vs hard delete.** Default: hard delete plus audit log; soft delete when undo/restore or legal hold is a requirement. Soft delete costs every query a filter and complicates uniqueness and erasure obligations.
- **UUID vs bigint keys.** Default: follow repo convention. UUID (v7 for index locality) for client-generated or externally exposed ids; bigint for internal high-volume tables.
- **ORM vs SQL.** Default: the repo's ORM; drop to parameterized SQL for complex reports. Never string-built SQL.
- **Batch vs streaming.** Default: batch with partitioned idempotent writes. Streaming when latency requirements are minutes or less; costs exactly-once/ordering complexity.

## Don't overengineer

- No sharding or partitioning until a table's size or write rate demonstrably exceeds a single node's capacity or retention needs partition drops.
- No read replica until reads measurably load the primary; replicas introduce lag-read bugs.
- No event sourcing for CRUD domains.
- No separate analytics warehouse for a handful of internal reports — a replica or materialized view first.
- No custom migration framework — use the ecosystem tool (Prisma Migrate, Alembic, Flyway, Rails, Django).

## How to verify

- Run migrations against a copy with production-like volume; measure duration and locks (`pg_locks`); run the previous app version against the new schema.
- Constraint tests: inserting duplicates / orphans fails at the DB.
- Concurrency tests: parallel read-modify-write produce correct totals.
- `EXPLAIN ANALYZE` for new hot queries; check for sequential scans on large tables.
- Pipeline: run the same partition twice → identical output row counts; inject duplicates/late data.
- Restore drill: restore latest backup to a scratch instance and verify row counts/app smoke test — record as Part C evidence with `igc.py record --evidence-kind user`.
- `igc.py audit --focus data`, `igc.py triage` (destructive migrations escalate to critical).

## References

- https://www.postgresql.org/docs/current/ddl-constraints.html
- https://www.postgresql.org/docs/current/sql-createindex.html#SQL-CREATEINDEX-CONCURRENTLY
- https://www.postgresql.org/docs/current/explicit-locking.html
- https://www.postgresql.org/docs/current/tutorial-transactions.html
- https://github.com/ankane/strong_migrations
- https://squawkhq.com/
- https://martinfowler.com/bliki/ParallelChange.html
- https://www.prisma.io/docs/orm/prisma-client/queries/pagination
- https://www.prisma.io/docs/orm/prisma-client/setup-and-configuration/databases-connections
- https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html
- https://docs.getdbt.com/docs/build/data-tests
- https://sre.google/sre-book/data-integrity/
- https://cheatsheetseries.owasp.org/cheatsheets/User_Privacy_Protection_Cheat_Sheet.html
