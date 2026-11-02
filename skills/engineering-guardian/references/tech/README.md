# Technology-specific references

Domain files say *what* must be considered. Tech files say *how it goes wrong in this specific stack* and which commands verify it. Load a tech file only when discovery (`eg.py discover`) shows the technology in use and the current task touches it.

| File | Load when | Covers |
|---|---|---|
| [node-typescript.md](node-typescript.md) | Node/Bun/Deno server code, workers, CLIs; any `.ts`/`.js` running on the server | async/event-loop pitfalls, timeouts, child_process, JWT, validation vs TS types, lockfiles, pg/Prisma |
| [python.md](python.md) | `pyproject.toml`/`requirements*.txt`; FastAPI, Django, Flask, Celery, SQLAlchemy, data/ML code | requests timeouts, unsafe deserialization, asyncio blocking, framework debug modes, SQLAlchemy sessions, Alembic |
| [nextjs-react.md](nextjs-react.md) | React SPAs, Next.js (App/Pages Router), Remix-style full-stack React | server actions as public endpoints, server/client data exposure, caching, XSS sinks, hydration, a11y, metadata |
| [postgres.md](postgres.md) | Postgres drivers/providers, migrations, SQL changes | lock-safe migrations, constraints, isolation and races, pagination, pooling, backups, roles/RLS |

## Rules for using these files

1. Detect the installed version first (lockfile, `engines`, `requires-python`, image tags). Advice marked "verify in current docs" must be checked against the docs for that version before you act on it.
2. Follow the repository's existing idioms (see each file's "Project conventions to detect") before introducing a new library or pattern.
3. Each footgun links to catalog check IDs. Use `eg.py checks --id <ID>` for acceptance criteria, and cite the check in findings.

## A technology without a file

Use the research protocol in [../core/research-protocol.md](../core/research-protocol.md):

- Research only what the current task needs: the official docs for the installed version, security advisories that affect that version range, and the framework's production/deployment checklist.
- Validate each finding against the repo: actual version, configuration and use of the affected feature.
- Record durable findings (source URL, date, version, applicability) in `.engineering-guardian/research.md` so later sessions reuse them instead of searching again.
- If network access is unavailable, say so. Continue from local evidence and established knowledge, and list what still needs verification. Never claim an advisory or standard was checked when it wasn't.

When a technology recurs across projects, add a file here with the same headings (`Use when`, `Footguns`, `Project conventions to detect`, `Verification commands`, `References`). Link footguns to existing check IDs, or propose a new check in `checks/*.json` (see `docs/extending.md`).
