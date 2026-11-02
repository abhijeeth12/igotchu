# Libraries, SDKs and CLI tools engineering

Covers code other people install and call: published packages, SDKs, internal shared packages in monorepos, and command-line tools. The public API is a contract with users you cannot see or update. Every exported symbol, flag, exit code and output format is load-bearing.

## When this applies

- Signal `library` (package exports without an app framework), a `bin` entry / console script, `packages/*` consumed by other units, or a publish workflow (`npm publish`, `twine`/`uv publish`, `cargo publish`, `goreleaser`).
- Internal monorepo packages get the compatibility rules scaled down: consumers are visible, so a coordinated change is possible. Check every consumer in the same PR.
- The catalog has no library-specific checks. Use the universal, supply-chain and testing checks below, and record library-specific standards in BASELINE.md.

## Commonly overlooked — by task

### Changing a public function, type, option or endpoint
- Is it a breaking change? Removed or renamed exports, changed defaults, narrower accepted input, wider returned types, new required params, changed error types, or changed behaviour that callers relied on. [BE-API-001, FS-COMPAT-001]
- Breaking means a major version (semver) or a deprecation cycle: keep the old name working, emit a deprecation warning, document the removal version.
- Types are part of the API (TypeScript `.d.ts`, Python type hints, Go signatures). Tightening a type can break compile-time users. [UNI-TYPE-001]
- Update the CHANGELOG with migration notes in the same change. [UNI-DOC-001]

### Adding a dependency
- Every runtime dependency becomes your users' dependency: size, license, transitive vulnerabilities and version conflicts. Prefer the standard library or a small vendored helper. [SC-DEP-002, SC-DEP-003]
- Use broad compatible ranges for libraries (not exact pins, which cause conflicts for consumers), but commit a lockfile for your own CI reproducibility. [SC-DEP-001]
- Peer dependencies for frameworks/plugins (React, ORM) must not be bundled twice.
- Optional heavy features go behind extras or optional peers, not core install.

### Handling input and errors in library code
- Validate arguments at the public boundary with clear error types and messages; internal functions can trust typed input. [UNI-VAL-001]
- Never `process.exit`, `sys.exit`, print to stdout or mutate globals from library code; raise or return errors and let the application decide. [UNI-ERR-001]
- Library code doesn't log at INFO by default. Use the host's logger or a namespaced logger that is silent by default. [OPS-LOG-001]
- No hidden network calls, telemetry or file writes. If unavoidable: documented, opt-in, timeout-bounded. [BE-TIMEOUT-001]
- Async APIs: no floating promises, cancellation/timeout support, no unbounded concurrency. [UNI-ASYNC-001]

### Writing a CLI
- Exit codes: 0 success, non-zero failure, documented distinct codes for distinguishable failures (usage error vs runtime error vs "findings present").
- stdout carries the result (machine-parseable with `--json`); stderr carries diagnostics and progress. Never mix them.
- Non-interactive mode for CI: no prompts when stdin is not a TTY; `--yes` for destructive confirmation; respect `NO_COLOR`.
- Destructive commands have `--dry-run`, confirmation, and refuse ambiguous targets.
- Treat arguments, file paths and env as untrusted. Do not build shell strings from them. [SEC-INJ-002, SEC-PATH-001]
- Config precedence is documented (flags > env > config file > defaults); secrets come from env or a credential store, never from flags (they leak to shell history and `ps`). [SEC-SECRETS-001]

### Packaging and releasing
- The published artifact contains only intended files (`files`/`MANIFEST.in`/`.npmignore`): no tests with secrets, `.env` or source maps you didn't intend. Inspect with `npm pack --dry-run` / build the wheel and list it. [SEC-SECRETS-001]
- Releases come from CI with trusted publishing (OIDC) and provenance/attestations where the registry supports it, not from a laptop with a long-lived token. [SC-BUILD-001, SC-CI-003]
- Support matrix (runtime versions, OS) is declared (`engines`, `requires-python`) and tested in CI. [OPS-CI-001]
- Tags and versions are immutable; never re-publish the same version with different contents.

### Documentation
- README: install, minimal example, API reference or link, supported versions, error semantics, and a changelog link. [UNI-DOC-001]
- Examples are tested (doctests or example tests) so they don't rot. [TEST-001]

### Supporting multiple runtime versions and platforms
- Declare the supported range (`engines`, `requires-python`, `rust-version`, `go` directive) and test the oldest and newest in CI; dropping a runtime version is a breaking change. [OPS-CI-001]
- Avoid platform-specific path handling (`/` vs `\\`), line endings and shell assumptions in CLIs. Test on each OS you claim to support.
- Native extensions or binaries need prebuilt artifacts per platform, or a documented build toolchain.

### Security of the library itself
- Parsers, deserializers and template engines in libraries are high-value targets. Fuzz them (property-based tests at minimum) and bound input sizes. [SEC-DESER-001]
- Provide a SECURITY.md with a private reporting channel and supported-versions policy; consumers need to know what gets patched.
- Secure defaults: TLS verification on, safe parsing modes, no `eval` of config. Unsafe options are explicit and loudly named (`dangerouslyAllowX`). [SEC-TLS-001, SEC-INJ-003]

### Monorepo internal packages
- Changing a shared package means running every consumer's tests in the same PR (affected-graph CI: turbo/nx). [OPS-CI-001]
- Clear export boundaries (`exports` map, `__all__`); consumers import only the public entry, never deep internal paths.

## Standards

**Mandatory**
- Semver (or a documented equivalent): breaking changes only in majors, with a changelog and migration notes. [BE-API-001]
- Library code never exits the process, writes to stdout or makes hidden network calls. [UNI-ERR-001]
- Published artifacts are free of secrets and unintended files. [SEC-SECRETS-001]
- Tests cover the public API surface and run in CI across the declared support matrix. [TEST-001, OPS-CI-001]

**Conditionally mandatory**
- CLI tools: documented exit codes, stdout/stderr separation, non-interactive operation, `--dry-run` for destructive commands.
- Publicly distributed packages: releases from CI with trusted publishing; provenance when the registry supports it. [SC-BUILD-001]

**Strongly recommended**
- Minimal runtime dependencies with compatible ranges; automated dependency updates. [SC-DEP-003, SC-DEP-004]
- Strict types and published type information. [UNI-TYPE-001]
- API-surface snapshot (e.g. API Extractor, `griffe check`, `cargo-semver-checks`) to catch accidental breaks.

**Optional / later**
- Mutation testing on core algorithms, benchmarks with regression gates, SBOM publication.

## Decisions and trade-offs

- **Deprecate vs break now.** Default: deprecate for at least one minor release. Break immediately only for security fixes, or pre-1.0 with a clear notice.
- **Pin vs range in a library.** Libraries use ranges; applications pin. Commit a lockfile for your own CI, but don't force exact pins on consumers.
- **Bundle vs depend.** Bundle (vendor) tiny, stable helpers to avoid dependency churn. Depend on anything security-sensitive (crypto, parsing) so fixes flow.
- **Sync vs async API.** Follow the ecosystem norm; offering both doubles the surface and test burden.

## Don't overengineer

- No plugin system until a second real extension exists.
- No configuration options without a user asking. Every option is permanent API.
- No multiple output formats in a CLI beyond human + `--json` until requested.
- No 1.0 until the API has been used by at least one real consumer.

## How to verify

- `npm pack --dry-run` / `python -m build && unzip -l dist/*.whl` and review the file list.
- API diff against the last release (API Extractor, `griffe check`, `cargo-semver-checks`, `gorelease`).
- Install the built artifact into a clean environment and run the README example (smoke test of packaging, not source).
- CI matrix over the declared runtime versions.
- CLI: test exit codes, `--json` schema, behaviour with no TTY, `NO_COLOR`, and `--dry-run` leaving no side effects.
- Failure modes: an accidentally exported internal becoming API, a default change shipped in a patch, `postinstall` scripts with network access, a CLI printing secrets in `--verbose`.

## References

- Semantic Versioning — https://semver.org/
- npm package-lock / publishing docs — https://docs.npmjs.com/cli/configuring-npm/package-lock-json
- SLSA v1.2 — https://slsa.dev/spec/v1.2/
- OpenSSF Scorecard — https://github.com/ossf/scorecard
- Command Line Interface Guidelines — https://clig.dev/
- TypeScript strict mode — https://www.typescriptlang.org/tsconfig/#strict
