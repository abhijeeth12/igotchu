# Python

Python services, workers, data/ML code and CLIs (FastAPI, Django, Flask, Celery, SQLAlchemy, pandas).

## Use when

- The repo has `pyproject.toml`, `requirements*.txt`, `Pipfile` or `setup.py`, or the change touches `.py` files.
- First read: the dependency manager and lock (`uv.lock`, `poetry.lock`, `Pipfile.lock`, pinned requirements), `requires-python`, the lint/type config (`[tool.ruff]`, `[tool.mypy]`, `pyrightconfig.json`) and the test config (`pytest.ini`, `[tool.pytest.ini_options]`, `conftest.py`).

## Footguns

### HTTP and I/O
- `requests` has no default timeout, so a call can hang a worker forever. Always pass `timeout=(connect, read)`. `httpx` defaults to 5 s; verify the configured value suits the caller. [BE-TIMEOUT-001]
- `verify=False` disables TLS verification; there is no safe production use. Fix the CA bundle instead. [SEC-TLS-001]
- `subprocess` with `shell=True` or `os.system` with formatted strings is command injection. Use argument lists. [SEC-INJ-002]
- `pickle`, `yaml.load` (without SafeLoader), `torch.load` of untrusted files and `marshal` execute code. Use `yaml.safe_load`, `json`, `safetensors`, and `torch.load(weights_only=True)` (verify the default for your torch version). [SEC-DESER-001]
- `eval`/`exec` on input: never. `ast.literal_eval` only for literals. [SEC-INJ-003]
- Path traversal: `os.path.join(base, user)` accepts `..` and absolute paths. Resolve (`Path.resolve()`) and check `is_relative_to(base)` (3.9+). [SEC-PATH-001]

### Async (asyncio / FastAPI / Starlette)
- Blocking calls (`requests`, sync DB drivers, `time.sleep`, CPU work) inside `async def` stall the event loop for all requests. Use async clients, `def` endpoints (run in a threadpool) or `run_in_executor`.
- Tasks created with `asyncio.create_task` and not referenced can be garbage-collected, and their exceptions are lost. Keep references; use `TaskGroup` (3.11+). [UNI-ASYNC-001]
- FastAPI: auth via dependencies (`Depends(get_current_user)`) must be on every router or route. Router-level `dependencies=[...]` is the safest default. [BE-AUTH-001]
- Pydantic models are the validation boundary. Do not unpack request dicts into ORM models (`Model(**request.json)`); map allowed fields explicitly. Pydantic v1 vs v2 APIs differ, so check the installed major version before writing code. [BE-VAL-001]

### Frameworks
- Django: `DEBUG=True` in production leaks settings and stack traces; `ALLOWED_HOSTS`, `SECURE_*` settings and `CSRF_TRUSTED_ORIGINS` must be configured per environment. Run `python manage.py check --deploy`. [SEC-CFG-001, SEC-HDR-001]
- Django: `.raw()`/`.extra()`/`RawSQL` with f-strings is injection. `mark_safe`/`|safe` bypasses autoescape. [SEC-INJ-001, FE-XSS-001]
- Flask: `app.run(debug=True)` exposes the Werkzeug debugger (remote code execution). Never in deployed code. [SEC-CFG-001]
- Celery: tasks are at-least-once with `acks_late`; make them idempotent, set `max_retries`, and set time limits. Pass ids rather than ORM objects. [BE-JOB-001, BE-RETRY-001]

### Data access (SQLAlchemy / psycopg)
- Use bound parameters only: `text("… :id").bindparams(id=…)`, `cursor.execute(sql, params)`. Never use f-string SQL. [SEC-INJ-001]
- Sessions: one per request/unit of work, closed reliably (context manager or dependency with `yield`). Long-lived sessions leak connections and stale state. [DATA-POOL-001]
- `.all()` on unbounded queries in request paths; use `.limit()` and pagination. N+1 via lazy relationships: use `selectinload`/`joinedload`. [BE-PAGE-001, DATA-QUERY-001]
- Alembic autogenerate misses renames (it emits drop + add, which loses data) and server defaults. Review every generated migration. [DATA-MIG-001]
- Money: `Decimal` and `Numeric(precision, scale)`, never `float`. [DATA-SCHEMA-002, PAY-MONEY-001]

### Security and secrets
- Tokens come from the `secrets` module, not `random`. [SEC-CRYPTO-001]
- Passwords: `argon2-cffi`/`bcrypt` via a maintained wrapper, never `hashlib`. [SEC-PWD-001]
- JWT (PyJWT): `jwt.decode(token, key, algorithms=["RS256"])`, with the algorithm list always explicit and verification never disabled. [SEC-AUTH-001]
- `os.getenv("SECRET", "default")` for secrets: no defaults. Validate with `pydantic-settings` at startup. [SEC-SECRETS-001, OPS-ENV-002]

### Packaging and environment
- An unpinned `requirements.txt` without a lock gives non-reproducible builds; prefer `uv`/`poetry` locks or `pip-compile` output with hashes. [SC-DEP-001]
- Mutable default arguments (`def f(x=[])`) and module-level state shared across requests or workers.
- `except Exception: pass` hides failures; bare `except:` also catches `KeyboardInterrupt`/`SystemExit`. [UNI-ERR-001]

### Testing
- Use pytest fixtures with explicit scope. Session-scoped DB fixtures need transaction rollback per test for isolation.
- Use FastAPI `TestClient`/`httpx.AsyncClient` with dependency overrides for auth, and test both the overridden (authorized) and the real dependency rejecting missing tokens. [TEST-004]
- `unittest.mock.patch` targets where a name is *looked up*, not where it is defined. Wrong targets give tests that pass vacuously.
- Hypothesis property tests for parsers and money/date logic catch edge cases example tests miss.

### Observability
- Configure logging once (dictConfig or structlog) at startup; libraries use `logging.getLogger(__name__)` and never `basicConfig`. [OPS-LOG-001]
- Sentry's default `send_default_pii=False` keeps request bodies and cookies out of events. Do not enable it without a data review. [OPS-LOG-002, OPS-OBS-001]
- Gunicorn/Uvicorn worker timeouts must exceed downstream timeouts, or workers are killed mid-request. [BE-TIMEOUT-001]

## Project conventions to detect

- Package manager (uv/poetry/pip-tools/pipenv) and how commands run (`uv run`, `poetry run`, `make`).
- Web framework idioms: FastAPI dependencies and routers, Django apps/settings split, Flask blueprints.
- Validation (Pydantic v1/v2, marshmallow, DRF serializers); settings (pydantic-settings, django-environ).
- ORM and migration tool (SQLAlchemy+Alembic, Django migrations); session lifecycle pattern.
- Logging (stdlib logging config, structlog, loguru), test layout (pytest fixtures, factory_boy, testcontainers), type checker strictness.

## Verification commands

- Sync env: `uv sync --frozen` | `poetry install --sync` | `pip install -r requirements.txt` (pinned)
- Lint/format: `ruff check .` and `ruff format --check .` (or the repo's flake8/black)
- Types: `mypy .` or `pyright` per repo config
- Tests: `pytest -q` (or `uv run pytest`, `poetry run pytest`); Django: `python manage.py test`
- Django deploy checks: `python manage.py check --deploy`
- Vulnerabilities (network, with consent): `pip-audit -r requirements.txt -f json` or `osv-scanner scan source -r .`
- Security lint (optional): `bandit -r src -f json`

## References

- Python docs — https://docs.python.org/3/
- requests timeouts — https://requests.readthedocs.io/en/latest/user/advanced/#timeouts
- FastAPI security — https://fastapi.tiangolo.com/tutorial/security/
- Django deployment checklist — https://docs.djangoproject.com/en/stable/howto/deployment/checklist/
- SQLAlchemy docs — https://docs.sqlalchemy.org/en/20/
- OWASP Deserialization Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html
- OWASP Password Storage Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
