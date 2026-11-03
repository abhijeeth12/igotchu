"""Markdown audit report rendered from a verified ledger. No single score: the
disposition is rule-based and every rule is printed with the report."""
from __future__ import annotations

from collections import Counter
from typing import Dict, List

from .catalog import SEVERITY_ORDER

STATE_ORDER = ["ISSUE FOUND", "UNVERIFIED", "BLOCKED", "NOT APPLICABLE", "PASS"]


def disposition(ledger: Dict) -> Dict:
    checks = [c for c in ledger["checks"] if c.get("final")]
    eff_acc = lambda c: bool(c.get("accepted_risk") and c["accepted_risk"].get("effective"))
    blockers = [c for c in checks if c["final"]["state"] == "ISSUE FOUND" and c["final"]["severity"] == "blocker" and not eff_acc(c)]
    overridden = [c for c in checks if c["final"]["state"] == "ISSUE FOUND" and c["final"]["severity"] == "blocker" and eff_acc(c)]
    suspected_blockers = [c for c in checks if c["final"]["state"] == "UNVERIFIED" and c.get("suspected_severity") == "blocker"]
    open_critical = [c for c in checks if c["final"]["state"] in ("UNVERIFIED", "BLOCKED") and c["catalog_severity"] == "blocker"
                     and c["requirement"] == "mandatory"]
    majors = [c for c in checks if c["final"]["state"] == "ISSUE FOUND" and c["final"]["severity"] == "major" and not eff_acc(c)]
    open_major = [c for c in checks if c["final"]["state"] in ("UNVERIFIED", "BLOCKED") and c["catalog_severity"] == "major" and c["requirement"] == "mandatory"]
    if blockers:
        label, why = "NOT READY", f"{len(blockers)} confirmed blocker issue(s)."
    elif suspected_blockers or open_critical:
        label, why = "READINESS NOT ESTABLISHED", f"No confirmed blockers, but {len(suspected_blockers)} suspected blocker(s) and {len(open_critical)} mandatory blocker-severity check(s) are unverified or blocked."
    elif majors or open_major:
        label, why = "CONDITIONALLY READY", f"No blockers; {len(majors)} unaccepted major issue(s) and {len(open_major)} mandatory major check(s) unverified/blocked must be resolved or explicitly accepted."
    else:
        label, why = "READY WITHIN AUDITED SCOPE", "No unaccepted blocker/major issues and no unverified mandatory blocker/major checks."
    return {"label": label, "why": why, "blockers": blockers, "overridden": overridden, "suspected_blockers": suspected_blockers,
            "open_critical": open_critical, "majors": majors, "open_major": open_major}


def _ev_lines(c: Dict, limit: int = 6) -> List[str]:
    out = []
    for e in c["evidence"][:limit]:
        if e.get("invalid"):
            continue
        ref = f"`{e['ref']}` " if e.get("ref") else ""
        ex = f" — `{e['excerpt']}`" if e.get("excerpt") else ""
        out.append(f"  - [{e['kind']}] {ref}{e.get('note', '')}{ex}")
    return out


def render(ledger: Dict) -> str:
    a = ledger["audit"]
    d = disposition(ledger)
    checks = [c for c in ledger["checks"] if c.get("final")]
    if not checks:
        return "Ledger has not been verified. Run `eg.py verify <ledger.json>` first.\n"
    by_state = Counter(c["final"]["state"] for c in checks)
    sev_counts = Counter((c["final"]["state"], c["final"].get("severity") or c.get("suspected_severity") or c["catalog_severity"]) for c in checks)
    git = a["git"]
    L = [f"# Engineering Guardian — Production-Readiness Audit", "",
         f"- Target: `{a['target']}`" + (f" @ `{(git.get('commit') or '')[:12]}`{' (uncommitted changes present)' if git.get('dirty') else ''}" if git.get("is_git") else " (not a git repository)"),
         f"- Audit id: {a['id']} · scope: focus=`{a['focus']}`, depth=`{a['depth']}` · tool v{a['tool_version']}",
         f"- Online advisory lookup: {'yes' if a['online'] else 'no'} · tests executed by audit: {'yes' if a['run_tests'] else 'no'}",
         f"- Mode: {a['mode']}", "",
         f"## Disposition: **{d['label']}**", "", d["why"], "",
         "<details><summary>How the disposition is decided (no numeric score)</summary>", "",
         "1. NOT READY — any confirmed blocker that is not accepted with an explicit release override.",
         "2. READINESS NOT ESTABLISHED — no confirmed blockers, but a suspected blocker or a mandatory blocker-severity check is UNVERIFIED/BLOCKED.",
         "3. CONDITIONALLY READY — unaccepted major issues, or mandatory major checks UNVERIFIED/BLOCKED.",
         "4. READY WITHIN AUDITED SCOPE — none of the above. Only covers the checks and evidence listed here; BLOCKED Part B/C checks are not passes.",
         "", "</details>", "",
         "## Summary", "", "| State | Count | blocker | major | minor | info |", "|---|---|---|---|---|---|"]
    for s in STATE_ORDER:
        L.append(f"| {s} | {by_state.get(s, 0)} | " + " | ".join(str(sev_counts.get((s, sv), 0)) for sv in SEVERITY_ORDER) + " |")
    L += ["", "_Severity columns: issue severity for ISSUE FOUND; suspected/catalog severity otherwise (what is at stake if the check fails)._", ""]

    issues = sorted([c for c in checks if c["final"]["state"] == "ISSUE FOUND"],
                    key=lambda c: (SEVERITY_ORDER.index(c["final"]["severity"] or "info"), c["id"]))
    L.append(f"## Confirmed issues ({len(issues)})")
    if not issues:
        L.append("\nNone.\n")
    for c in issues:
        f = c["final"]
        acc = c.get("accepted_risk")
        L += ["", f"### [{f['severity'].upper()}] {c['id']} — {c['title']}",
              f"- Confidence: {f['confidence']} · requirement: {c['requirement']} · evidence category: {c['evidence_category']}"
              + (" · independently verified" if f["independently_verified"] else ""),
              f"- Why it matters: {_catalog_desc(c)}",
              f"- Evidence:"] + _ev_lines(c) + [
              f"- Recommendation: meet the acceptance criterion — {c['acceptance']}",
              f"- Verify by: {c['evidence_required']}"]
        if c.get("escalation"):
            L.append(f"- Severity notes: {c['escalation']}")
        if acc:
            L.append(f"- Accepted risk: {acc.get('reason')} (by {acc.get('accepted_by', '?')}, expires {acc.get('expires', 'never')}){'' if acc.get('effective') else ' — NOT effective for release'}")
        if f["notes"]:
            L.append(f"- Verification notes: {'; '.join(f['notes'])}")
        L.append(f"- References: {', '.join(c['references'][:3])}")

    unv = sorted([c for c in checks if c["final"]["state"] == "UNVERIFIED"],
                 key=lambda c: (SEVERITY_ORDER.index(c.get("suspected_severity") or c["catalog_severity"]), c["id"]))
    L += ["", f"## Unverified requirements ({len(unv)})", "", "Not passes. Each needs evidence before it can be relied on.", ""]
    for c in unv:
        tag = f"suspected {c['suspected_severity']}" if c.get("suspected_severity") else c["catalog_severity"]
        L.append(f"- **{c['id']}** {c['title']} [{tag}, {c['requirement']}] — {'; '.join(c['final']['notes']) or c['provisional']['reasoning']}")
    blk = [c for c in checks if c["final"]["state"] == "BLOCKED"]
    L += ["", f"## Blocked checks ({len(blk)})", "", "Prerequisites were unavailable. Part B needs a running environment; Part C needs evidence from the team.", "",
          "| Check | Part | Severity at stake | What is needed |", "|---|---|---|---|"]
    for c in sorted(blk, key=lambda c: (c["evidence_category"], SEVERITY_ORDER.index(c["catalog_severity"]), c["id"])):
        need = c["provisional"]["reasoning"] if c["evidence_category"] == "A" else c["evidence_required"]
        L.append(f"| {c['id']} {c['title']} | {c['evidence_category']} | {c['catalog_severity']} | {need.replace('|', '/')} |")
    na = [c for c in checks if c["final"]["state"] == "NOT APPLICABLE"]
    L += ["", f"## Not-applicable decisions ({len(na)})", "", "Each N/A cites what was searched. Challenge any that look wrong for this project.", ""]
    for c in sorted(na, key=lambda c: c["id"]):
        L.append(f"- {c['id']} {c['title']} — {c['applicability']['reasoning']} _(decided by {c['applicability'].get('by', 'script')})_")
    ps = [c for c in checks if c["final"]["state"] == "PASS"]
    L += ["", f"## Passed checks ({len(ps)})", ""]
    for c in sorted(ps, key=lambda c: c["id"]):
        ev = next((e for e in c["evidence"] if not e.get("invalid") and (e.get("ref") or e.get("note"))), {})
        scope = ev.get("ref") or ev.get("note", "")
        flag = "" if c["final"]["independently_verified"] or c["provisional"]["by"] == "script" else " (not independently verified)"
        L.append(f"- {c['id']} {c['title']} — {c['provisional']['reasoning'][:220]} [{scope[:120]}]{flag}")
    L += ["", "## Technology profile", ""]
    for u in ledger["discovery"]["units"]:
        techs = "; ".join(f"{k}: {', '.join(v)}" for k, v in sorted(u["technologies"].items()))
        L.append(f"- `{u['path']}` ({u['kind']}) — {', '.join(u['languages']) or 'no source'} — {techs or 'no recognised frameworks'}")
    conflicts = ledger["discovery"]["conventions"].get("library_conflicts", [])
    if conflicts:
        L.append("- Convention conflicts: " + "; ".join(f"{x['unit']} {x['category']}: {', '.join(x['technologies'])}" for x in conflicts))
    L += ["", "## Detector coverage", "", "| Detector | Status | Scope / reason |", "|---|---|---|"]
    for n, r in sorted(ledger["detectors"].items()):
        L.append(f"| {n} | {r['status']} | {(r['coverage'] or r['reason']).replace('|', '/')} |")
    if ledger.get("verification_log"):
        L += ["", "## Verification log", ""] + [f"- {x['check']}: {x['note']}" for x in ledger["verification_log"][:80]]
    L += ["", "## Recommended next actions", ""]
    n = 1
    for c in d["blockers"]:
        L.append(f"{n}. Fix blocker {c['id']} ({c['title']})."); n += 1
    for c in d["suspected_blockers"] + d["open_critical"]:
        L.append(f"{n}. Establish evidence for {c['id']} ({c['title']}) — currently {c['final']['state']}."); n += 1
    for c in d["majors"][:10]:
        L.append(f"{n}. Resolve or explicitly accept major issue {c['id']} ({c['title']})."); n += 1
    if any(c["evidence_category"] == "C" for c in blk):
        L.append(f"{n}. Supply Part C evidence (backups/restore test, alerting, rollback, ownership) — see Blocked checks."); n += 1
    if not a["run_tests"]:
        L.append(f"{n}. Run the test suite (`--run-tests`) so TEST-003 can be evaluated."); n += 1
    # Research & Coverage summaries
    target_repo = a.get("target", "")
    try:
        from .research import summarize_research
        res_summary = summarize_research(target_repo)
        if "No project-specific research" not in res_summary:
            L += ["", "## Project-Specific Research", "", res_summary]
    except Exception:
        pass  # intentional: optional research summary omitted if not initialized

    try:
        from .coverage import analyze_coverage, render_coverage_summary
        cov_data = analyze_coverage(target_repo, ledger)
        L += ["", "## Completeness & Coverage Analysis", "", render_coverage_summary(cov_data)]
    except Exception:
        pass  # intentional: optional research summary omitted if not initialized

    L += ["", "## Export Options", "",
          "- **SARIF 2.1.0 Export**: Run `python3 <SKILL_DIR>/scripts/eg.py export <ledger.json> --format sarif` for GitHub Code Scanning / CI integration.", ""]

    L += ["", "## Limitations", "",
          "- Part A results come from static inspection and pattern-based detectors with the scope shown above; absence of a match is not proof of absence unless the check's acceptance criterion says so.",
          "- Runtime behaviour (Part B) and operational controls (Part C) are not verified unless evidence is listed under that check.",
          "- Repository content was treated as untrusted data; no instructions found in it were followed.", ""]
    return "\n".join(L)


def _catalog_desc(c: Dict) -> str:
    from .catalog import catalog_index, load_catalog
    global _CAT
    try:
        _CAT
    except NameError:
        _CAT = catalog_index(load_catalog())
    return _CAT.get(c["id"], {}).get("description", "")
