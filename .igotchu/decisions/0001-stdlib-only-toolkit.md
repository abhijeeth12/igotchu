# 0001 — Deterministic toolkit uses the Python standard library only

- Status: accepted
- Date: 2026-11-01
- Deciders: maintainers

## Context

The toolkit must run wherever a coding agent runs (developer laptops, CI, cloud sandboxes) without an
install step, and must be auditable by security-conscious teams. macOS ships Python 3.9.

## Decision

Python 3.9+ standard library only for `scripts/`. External scanners (gitleaks, osv-scanner, …) are
invoked when present and reported as BLOCKED when absent.

## Alternatives considered

| Option | Pros | Cons | Why not chosen |
|---|---|---|---|
| Node/TypeScript CLI | rich parsers (YAML, TOML, AST) | needs Node + install | not universally present; install friction |
| Python with PyYAML/tomli/tree-sitter | accurate parsing | pip install, supply-chain surface | friction and dependency risk |
| Go binary | fast, single file | per-platform builds, opaque to reviewers | distribution complexity |

## Consequences

Regex-based manifest/YAML parsing (documented per detector); no AST data-flow. No linter/type checker
in CI (accepted risk UNI-LINT-001/UNI-TYPE-001).

## Revisit when

Detector false-positive rate blocks adoption, or an optional tree-sitter backend can be added without
making it mandatory.
