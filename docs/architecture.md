# Architecture

## Goals that shaped the design

1. One engineering methodology usable from any coding agent → a **portable Agent Skills core**
   (`skills/engineering-guardian/`), host-specific features only in thin adapters.
2. Comprehensive knowledge, small context → **progressive disclosure** in four levels.
3. Facts established mechanically, judgement by the model → **deterministic toolkit** + **agent
   workflows** connected by an **evidence ledger** whose rules are enforced in code.
4. Honest automation → nothing claims to run automatically unless the host guarantees it; hooks are
   opt-in; audits are read-only.

## Progressive disclosure

| Level | Content | Loaded |
|---|---|---|
| 1 Discovery | `name` + `description` (trigger words first, ≤1024 chars) | always, by the host |
| 2 Core | SKILL.md (~150 lines, ~2k tokens): non-negotiables, operating loop, mode + knowledge routing | when the skill activates |
| 3 Knowledge | `references/` workflows, core policies, principles, domains, topics, tech | only the files the task needs |
| 4 Tools | `scripts/eg.py` (discover, triage, checks, init/context, audit/record/verify/report, scan, probe, validate) and `checks/*.json` | executed, not read; `checks --id` prints one definition |

Critical rules are at the top of SKILL.md because some hosts keep only the first ~5k tokens of an
invoked skill after context compaction.

## Components and data flow

```
                   ┌──────────── discover ────────────┐
repo ──▶ eg.py ──▶ │ units · technologies · signals   │──▶ .engineering-guardian/profile.json, PROFILE.md, BASELINE.md (init)
                   │ (strong/weak + search evidence)  │──▶ context drift (new tech → newly applicable checks)
                   └──────────────┬───────────────────┘
                                  │ signals
checks/*.json ──▶ applicability ──┤──▶ triage (changed files → risk tier, references, checks, quick findings)
                                  │
                       detectors (Part A, deterministic) ──▶ ledger.json: per check {applicability, evidence,
                                                                findings, provisional} + review-queue.md
agent (workflows/audit.md) ──record──▶ ledger (evidence captured from files by code, reasoning separate)
probe (Part B, loopback GET only) ──▶ ledger (runtime evidence)
team (Part C) ──record --evidence-kind user──▶ ledger
verify (deterministic rules) ──▶ final states + verification_log + challenge.md
eg-verifier subagent / fresh session ──record --verify──▶ ledger ──▶ verify ──▶ report.md
```

## Key decisions

| Decision | Why | Trade-off |
|---|---|---|
| Python 3.9 stdlib only | runs everywhere a coding agent runs, nothing to install, auditable | hand-rolled TOML/YAML parsing is heuristic (documented per detector) |
| JSON catalog with schema + `validate` | machine-readable for tools and agents; one source for audit, baseline, docs (`docs/checklist.md` generated) | verbose to edit by hand |
| Signals with strength + recorded search scope | makes N/A decisions evidence-based and lets weak indicators become "uncertain" instead of PASS/N/A | discovery patterns must be maintained |
| Separate provisional / verification / final dispositions | implements the required lifecycle; final is computed by rules, not narrated | more steps than a single-pass review |
| Evidence excerpts captured by `record`, not typed by the agent | separates raw evidence from interpretation; enables staleness detection via file hash | evidence must point to real lines |
| Detector "pass_on_clean" only for sink-complete or presence checks | clean scans PASS only when the acceptance criterion is fully decidable within scope; everything else is UNVERIFIED | larger review queue |
| Uncertain applicability → UNVERIFIED | spec: never PASS/N/A when applicability is not established | some noise on repos with unused dependencies |
| Challenge list omits original reasoning | reduces confirmation bias in independent verification | verifier spends more effort |
| Claude Code commands as `disable-model-invocation` wrappers that `@include` the core + one workflow | one implementation, twelve entry points; core remains auto-invocable | wrappers are Claude-Code-specific (other hosts invoke the core skill with the mode in words) |
| Hook ships in the plugin but is silent unless `.engineering-guardian/config.json` opts in | no intrusive behaviour by default; one switch per project | users must discover and enable it |
| No reimplementation of mature scanners | gitleaks/osv-scanner/semgrep/trivy are better at their jobs; we orchestrate and validate | BLOCKED when tools are absent |

## Safety boundaries in code

- `audit`, `verify`, `report`, `scan`, `triage`, `discover`, `checks` never write inside the target except
  `.engineering-guardian/audits/<id>/` (or `--out`). A test hashes the fixture tree before/after.
- `init` writes only `.engineering-guardian/` and never overwrites existing files without `--force`.
- `probe` refuses non-loopback hosts unless `--allow-host` is given; GET/HEAD only; bounded requests.
- Online advisory lookups only with `--online`. Tests are only executed with `--run-tests`.
- Redaction: detectors store redacted excerpts; `verify` redacts any secret-shaped string in the ledger.
