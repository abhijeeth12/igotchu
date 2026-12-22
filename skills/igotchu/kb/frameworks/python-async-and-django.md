# Python Async, FastAPI, Django & Serialization Knowledge Pack

Applies when Python web frameworks (`fastapi`, `starlette`, `django`, `flask`, `aiohttp`) or Pydantic/dataclasses are present (`BE-*`, `DATA-*`, `SEC-*`, `OPS-LOG-002`).

## High-Signal Pitfalls
1. **Event-loop starvation in `async def`**: Calling `requests.*`, `time.sleep`, sync `boto3`, sync file I/O, or blocking DB drivers inside `async def` stalls the worker process across all concurrent requests. Use `httpx.AsyncClient(timeout=...)`, async DB drivers, or offload via `asyncio.to_thread`/`run_in_threadpool` (synchronous FastAPI `def` endpoints already run in AnyIO threadpool).
2. **Django / DRF Access Control & N+1**: Trace view authorization across centralized `DEFAULT_PERMISSION_CLASSES`, `BaseAPIView`, custom managers, and `get_queryset()` tenant scoping before flagging IDOR or missing auth. Watch DRF `SerializerMethodField`, template loops, and `@property` methods performing queries without `select_related`/`prefetch_related` or `annotate()`.
3. **Secret Serialization Leaks (`OPS-LOG-002`)**: Inspect `@dataclass`, `attrs`, `NamedTuple`, and Pydantic credential holders. `Field(repr=False)` leaves `model_dump()`/`asdict()` exposed; `Field(exclude=True)` leaves `__repr__`/`str()` exposed. Use `SecretStr` or both `repr=False` and `exclude=True`, and grep for whole-object logging (`%s`, `vars(obj)`, Sentry/OTel `set_attribute`).
4. **False-positive SSRF / Injection Guards**: Server-controlled settings (`settings.INTERNAL_URL`, env vars, constants) are NOT SSRF sources; Django `{{ val }}` auto-escapes unless `|safe`/`mark_safe` is used; ORM `.filter(col=user_input)` is parameterized unless `.raw()`/`.extra()`/`text(f"...")` interpolates input.
5. **Security Deserialization & Archives**: Never pass untrusted bytes/strings to `pickle.loads`, `yaml.load` (without `SafeLoader`), or Python < 3.12 `tarfile.extractall` (use `filter='data'` on 3.12+ or canonicalized path checks).
