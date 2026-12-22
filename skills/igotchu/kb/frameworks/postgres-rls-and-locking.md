# PostgreSQL, RLS, Migrations & ORM Knowledge Pack

Applies when PostgreSQL, Supabase, Prisma, Drizzle, SQLAlchemy, or Django ORM is detected (`DATA-*`, `SEC-MT-001`).

## High-Signal Pitfalls
1. **RLS `(select auth.uid())` & `SECURITY DEFINER`**: Direct `auth.uid()` / `current_setting(...)` inside `CREATE POLICY` re-evaluates per row on large tables; wrap in `(select auth.uid())` and index policy columns. `SECURITY DEFINER` helpers must declare `SET search_path = ''`, verify user identity inside the function, and revoke `EXECUTE` from `PUBLIC`/`anon`.
2. **Missing FK indexes & nullable UNIQUE**: PostgreSQL does not auto-index referencing foreign-key columns, causing full scans on joins and parent deletes. Standard `UNIQUE` permits duplicate NULL rows unless `UNIQUE NULLS NOT DISTINCT` (PG15+) is specified; use `LOWER(col)` expression indexes for case-insensitive email uniqueness.
3. **Zero-downtime lock-safe migrations**: Creating indexes on existing tables without `CONCURRENTLY`, adding foreign keys without `NOT VALID` + `VALIDATE CONSTRAINT`, `ALTER COLUMN TYPE`, or `SET NOT NULL` acquires `AccessExclusiveLock` blocking reads/writes; bind `SET lock_timeout` and use expand-and-contract renames.
4. **Connection pooling & statement timeouts**: Serverless bursts exhaust DB connections without PgBouncer/Supavisor caps (`connection_limit`, pool `max`). Under transaction pooling (port 6543), disable auto prepared statements (`prepare: false` / `?pgbouncer=true`). Set `statement_timeout` and avoid deep `OFFSET` scans in favor of keyset pagination.
5. **Read-modify-write & N+1**: Balance/inventory updates must use atomic conditional `UPDATE` (`WHERE balance >= $1`) or `SELECT FOR UPDATE` inside transactions, and serializers/loops must eager-load relations (`select_related`, `prefetch_related`, `include`).
