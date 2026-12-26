#!/usr/bin/env python3
"""Igotchu deterministic toolkit (Python 3.9+, standard library only).

Commands
  discover  <repo>                 What is in this repository (stack, units, signals)
  init      <repo>                 Create .igotchu/ profile + baseline scaffolding
  context   <repo>                 Detect drift between the stored profile and the repository
  triage    <repo>                 Risk-classify current changes and scan changed files
  checks                           List/show catalog checks (optionally only applicable ones)
  scan      <repo>                 Detector-only quick scan (CI/pre-commit), exit code by severity
  audit     <repo>                 Full evidence-gated audit -> ledger.json + review-queue.md
  record    <ledger>               Add an agent/human/verifier judgement with evidence
  verify    <ledger>               Final verification rules -> final states + challenge.md
  report    <ledger>               Render the Markdown report
  probe     headers|auth|seo|browser   Safe Part B runtime probes (loopback by default)
  validate                         Validate the catalog and/or a ledger against schemas

Audit-only commands never modify files outside their output directory.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from igc import audit as audit_mod  # noqa: E402
from igc import catalog as catalog_mod  # noqa: E402
from igc import coverage as coverage_mod  # noqa: E402
from igc import dashboard as dashboard_mod  # noqa: E402
from igc import discover as discover_mod  # noqa: E402
from igc import export as export_mod  # noqa: E402
from igc import kb as kb_mod  # noqa: E402
from igc import ledger as ledger_mod  # noqa: E402
from igc import probe as probe_mod  # noqa: E402
from igc import profile as profile_mod  # noqa: E402
from igc import report as report_mod  # noqa: E402
from igc import research as research_mod  # noqa: E402
from igc import schema as schema_mod  # noqa: E402
from igc import triage as triage_mod  # noqa: E402
from igc import verify as verify_mod  # noqa: E402
from igc.util import now_iso, read_json, skill_dir  # noqa: E402


def _out(data, as_json: bool, text: str = "") -> None:
    if as_json:
        print(json.dumps(data, indent=2, default=str))
    else:
        print(text)


def cmd_discover(a):
    d = discover_mod.discover(a.repo)
    _out(d, a.json, discover_mod.summarize(d))


def cmd_init(a):
    r = profile_mod.init(a.repo, force=a.force)
    if a.json:
        r = {k: v for k, v in r.items() if k != "discovery"}
    print(json.dumps(r, indent=2) if a.json else
          f"Wrote {', '.join(r['written'])} in {r['dir']}" + (f"\nKept existing (use --force to overwrite): {', '.join(r['skipped_existing'])}" if r["skipped_existing"] else "")
          + "\n\n" + discover_mod.summarize(r["discovery"])
          + (f"\n\nExisting instruction files (not modified): {', '.join(r['existing_instruction_files'])}" if r["existing_instruction_files"] else "")
          + "\n\nSuggested snippet for CLAUDE.md/AGENTS.md (ask the developer before adding):\n" + r["instruction_snippet"])


def cmd_context(a):
    r = profile_mod.drift(a.repo, write=not a.dry_run)
    if a.json or "error" in r:
        print(json.dumps(r, indent=2))
        return
    if not r["baseline_review_needed"]:
        print("Profile is current: no new technologies or signals since the last profile.")
        return
    for k in ("signals_added", "signals_strengthened", "signals_removed", "technologies_added", "technologies_removed", "newly_applicable_checks"):
        if r[k]:
            print(f"{k.replace('_', ' ')}: " + "; ".join(r[k]))
    print("\nBaseline review needed: update PROFILE.md/BASELINE.md and record an ADR for significant changes.")


def cmd_triage(a):
    files = a.files.split(",") if a.files else None
    t = triage_mod.triage(a.repo, files=files, base=a.base, staged=a.staged, run_detectors=not a.no_scan)
    _out(t, a.json, triage_mod.summarize(t))


def cmd_checks(a):
    checks = catalog_mod.load_catalog()
    if a.id:
        c = next((x for x in checks if x["id"] == a.id), None)
        print(json.dumps({k: v for k, v in (c or {}).items() if not k.startswith("_")}, indent=2) if c else f"Unknown check {a.id}")
        return
    disc = discover_mod.discover(a.repo) if a.applicable else None
    rows = []
    for c in checks:
        if a.domain and c["domain"] != a.domain:
            continue
        if a.part and c["evidence_category"] != a.part:
            continue
        status = catalog_mod.evaluate_applicability(c, disc)["status"] if disc else ""
        if disc and status == "not_applicable":
            continue
        rows.append((c, status))
    if a.json:
        print(json.dumps([{"id": c["id"], "title": c["title"], "domain": c["domain"], "severity": c["severity"], "requirement": c["requirement"],
                           "part": c["evidence_category"], "status": c["status"], "applicability": s} for c, s in rows], indent=2))
        return
    for c, s in rows:
        print(f"{c['id']:<16} {c['severity']:<8} {c['requirement']:<12} {c['evidence_category']}  {c['title']}" + (f"  [{s}]" if s and s != "applies" else ""))
    print(f"\n{len(rows)} checks")


def cmd_scan(a):
    ledger = audit_mod.run_audit(a.repo, focus=a.focus, depth="standard", options={"online": a.online})
    order = ["info", "minor", "major", "blocker"]
    threshold = order.index(a.fail_on) if a.fail_on != "none" else 99
    worst, lines = -1, []
    for c in ledger["checks"]:
        p = c["provisional"]
        if p["state"] == "ISSUE FOUND" and p["confidence"] in ("high", "medium"):
            sev = order.index(p["severity"])
            worst = max(worst, sev)
            for f in [x for x in c["findings"] if x["confidence"] in ("high", "medium")][:5]:
                lines.append(f"{p['severity']:<8} {c['id']:<16} {f['file']}:{f['line']}  {f['message']}")
    lines.sort(key=lambda l: -order.index(l.split()[0]))
    if a.json:
        print(json.dumps([{"id": c["id"], "provisional": c["provisional"], "findings": c["findings"]} for c in ledger["checks"]
                          if c["provisional"]["state"] == "ISSUE FOUND"], indent=2))
    else:
        print("\n".join(lines) or "No medium/high-confidence detector findings.")
        print("\nNote: scan is detector-only. It is not an audit and produces no PASS claims; run `audit` for an evidence-gated assessment.")
    sys.exit(1 if worst >= threshold else 0)


def cmd_audit(a):
    root = os.path.abspath(a.repo)
    out = a.out or os.path.join(root, ".igotchu", "audits", "pending")
    opts = {"online": a.online, "run_tests": a.run_tests or False}
    ledger = audit_mod.run_audit(root, focus=a.focus, depth=a.depth, options=opts, out_dir=out)
    final_out = out if a.out else os.path.join(root, ".igotchu", "audits", ledger["audit"]["id"])
    if not a.out:
        os.replace(out, final_out)
    counts = {}
    for c in ledger["checks"]:
        counts[c["provisional"]["state"]] = counts.get(c["provisional"]["state"], 0) + 1
    queue = sum(
        1 for c in ledger["checks"]
        if c["needs_review"] and (a.depth == "hard" or c["requirement"] != "optional")
    )
    print(f"Ledger: {os.path.join(final_out, 'ledger.json')}\nReview queue: {os.path.join(final_out, 'review-queue.md')} ({queue} checks need judgement)")
    if os.path.isfile(os.path.join(final_out, "queues", "index.md")):
        print(f"Sharded queues: {os.path.join(final_out, 'queues', 'index.md')}")
    print("Provisional: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    if (ledger.get("audit") or {}).get("research_summary", {}).get("entries_count", 0) == 0:
        print("Note: 0 entries in .igotchu/research.json; run `research-plan`, external search, `research`, and `research-verify` before `verify`.")
    print("Next: work the review queue (or domain shards in `queues/`) with `record`, then `verify`, then `report`.")


def cmd_record(a):
    try:
        c = ledger_mod.record(a.ledger, a.check, state=a.state, reasoning=a.reasoning or "", evidence_specs=a.evidence,
                              evidence_kind=a.evidence_kind, severity=a.severity, confidence=a.confidence, by=a.by, verify=a.verify,
                              dismiss=a.dismiss, severity_rationale=a.severity_rationale or "",
                              counterevidence=getattr(a, "counterevidence", "") or "",
                              scope_searched=getattr(a, "scope_searched", None),
                              limitations=getattr(a, "limitations", "") or "",
                              finding_kind=getattr(a, "kind", None))
    except ledger_mod.RecordError as e:
        print(f"REJECTED: {e}", file=sys.stderr)
        sys.exit(2)
    blk = c["verification"] if a.verify else c["provisional"]
    print(f"{c['id']}: {'verification' if a.verify else 'provisional'} = {blk['state']} (evidence items: {len(c['evidence'])})")


def cmd_verify(a):
    ledger = verify_mod.verify(a.ledger)
    from collections import Counter
    cnt = Counter(c["final"]["state"] for c in ledger["checks"])
    comp = verify_mod.audit_completeness(ledger)
    print("Final: " + ", ".join(f"{k}={v}" for k, v in sorted(cnt.items())))
    print(
        f"Queue closure: {comp['queue_recorded']}/{comp['queue_total']} ({comp['queue_closure_pct']:.1f}%, {comp['queue_remaining']} remaining); "
        f"Blind challenge: {comp['challenge_verified']}/{comp['challenge_total']} verified ({comp['challenge_open']} open)"
    )
    print(f"Verification notes: {len(ledger['verification_log'])}; challenge list: {os.path.join(os.path.dirname(os.path.abspath(a.ledger)), 'challenge.md')}")
    d = report_mod.disposition(ledger)
    print(f"Disposition: {d['label']} — {d['why']}")


def _write_reports(ledger_path: str, ledger: dict, fmt: str = "both", out: str = None, html_out: str = None, print_md: bool = False):
    """Render Markdown report and/or interactive HTML dashboard from a ledger."""
    ledger_dir = os.path.dirname(os.path.abspath(ledger_path))
    verified = any(c.get("final") for c in ledger.get("checks", []))
    md_path, html_path, latest_path = None, None, None

    if fmt in ("both", "md"):
        md = report_mod.render(ledger)
        if out and (fmt == "md" or not out.lower().endswith(".html")):
            md_path = out
        else:
            md_path = os.path.join(ledger_dir, "report.md")
        with open(md_path, "w", encoding="utf-8") as fh:
            fh.write(md)
        print(f"Report: {md_path}")
        if print_md:
            print(md)

    if fmt in ("both", "html"):
        if not verified:
            print("Dashboard: skipped (ledger has not been verified yet; run `igc.py verify` first).")
        else:
            prev_path = dashboard_mod.find_previous_ledger(ledger_path)
            prev_ledger = read_json(prev_path) if prev_path else None
            html_doc = dashboard_mod.render_html(ledger, previous_ledger=prev_ledger)
            if html_out:
                html_path = html_out
            elif out and (fmt == "html" or out.lower().endswith(".html")):
                html_path = out
            elif out and fmt == "both":
                html_path = os.path.splitext(out)[0] + ".html"
            else:
                html_path = os.path.join(ledger_dir, "report.html")
            with open(html_path, "w", encoding="utf-8") as fh:
                fh.write(html_doc)
            print(f"Dashboard: {html_path}")
            if not out and not html_out:
                latest_path = dashboard_mod.sync_latest_dashboard(ledger_path, html_doc)
                if latest_path:
                    print(f"Latest dashboard: {latest_path}")
    return {"md": md_path, "html": html_path, "latest_html": latest_path}


def cmd_report(a):
    ledger = read_json(a.ledger)
    checks = ledger.get("checks", [])
    if any(c.get("final") for c in checks) and any(c.get("final") is None for c in checks):
        out_dir = None if (a.out or getattr(a, "html_out", None)) else os.path.dirname(os.path.abspath(a.ledger))
        ledger = verify_mod.verify(a.ledger, out_dir=out_dir)
    fmt = getattr(a, "format", "both") or "both"
    _write_reports(a.ledger, ledger, fmt=fmt, out=a.out, html_out=getattr(a, "html_out", None), print_md=a.print)


def cmd_dashboard(a):
    repo = os.path.abspath(a.repo or ".")
    ledger_path = a.ledger or dashboard_mod.find_latest_ledger(repo)
    if not ledger_path or not os.path.isfile(ledger_path):
        print(f"No audit ledger found under {os.path.join(repo, '.igotchu', 'audits')}. Run `/audit` or `igc.py audit {repo}` first.", file=sys.stderr)
        sys.exit(2)
    ledger = read_json(ledger_path)
    checks = ledger.get("checks", [])
    if not any(c.get("final") for c in checks):
        print(f"Ledger {ledger_path} is not verified yet. Run `igc.py verify {ledger_path}` first.", file=sys.stderr)
        sys.exit(2)
    if any(c.get("final") is None for c in checks):
        ledger = verify_mod.verify(ledger_path, out_dir=os.path.dirname(os.path.abspath(ledger_path)))
    res = _write_reports(ledger_path, ledger, fmt="both")
    target_html = res.get("latest_html") or res.get("html")
    if target_html:
        from pathlib import Path
        print(f"Open in browser: {Path(target_html).resolve().as_uri()}")
        if a.serve:
            dashboard_mod.serve_dashboard(target_html, port=a.port, open_browser=not a.no_open)
        elif a.open and not a.no_open:
            dashboard_mod.open_in_browser(target_html)


def cmd_probe(a):
    try:
        if a.kind == "headers":
            r = probe_mod.probe_headers(a.base_url, a.paths.split(","), a.allow_host)
            check = "SEC-HDR-002"
        elif a.kind == "seo":
            r = probe_mod.probe_seo(a.base_url, [x.strip() for x in a.paths.split(",") if x.strip()], a.allow_host, limit=a.limit)
            check = "SEO-B-001"
        elif a.kind == "browser":
            r = probe_mod.probe_browser(a.base_url, [x.strip() for x in a.paths.split(",") if x.strip()], a.allow_host)
            check = "SEO-B-002"
        else:
            if not a.ledger:
                print("probe auth needs --ledger (route inventory comes from the audit)", file=sys.stderr)
                sys.exit(2)
            routes = read_json(a.ledger).get("artifacts", {}).get("routes", [])
            r = probe_mod.probe_auth(a.base_url, routes, a.allow_host, limit=a.limit)
            check = "BE-AUTH-002"
    except probe_mod.ProbeRefused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        sys.exit(2)
    print(json.dumps(r, indent=2))
    if a.ledger:
        probe_mod.record_probe(a.ledger, check, r)
        print(f"Recorded as runtime evidence for {check} in {a.ledger}")


def cmd_validate(a):
    errors = []
    if a.catalog or not a.ledger:
        schema = schema_mod.load_schema("check.schema.json")
        for f in sorted(glob.glob(os.path.join(skill_dir(), "checks", "*.json"))):
            for c in read_json(f)["checks"]:
                errors += [f"{os.path.basename(f)} {c.get('id')}: {e}" for e in schema_mod.validate(c, schema)]
        errors += catalog_mod.validate_catalog(catalog_mod.load_catalog())
        from igc.detectors import REGISTRY
        for c in catalog_mod.load_catalog():
            if c.get("detector") and c["detector"] not in REGISTRY:
                errors.append(f"{c['id']}: detector '{c['detector']}' is not implemented")
    if a.ledger:
        errors += schema_mod.validate(read_json(a.ledger), schema_mod.load_schema("ledger.schema.json"))
    print("\n".join(errors) if errors else "valid")
    sys.exit(1 if errors else 0)


def cmd_research(a):
    repo = a.repo or "."
    if a.freshness:
        results = research_mod.evaluate_freshness(repo)
        if a.json:
            print(json.dumps(results, indent=2))
        else:
            stale = [r for r in results if r["stale"]]
            print(f"Research Freshness Audit: {len(results)} entries, {len(stale)} stale.")
            for r in results:
                st = "STALE" if r["stale"] else "FRESH"
                print(f"  [{st}] {r['entry_id']} ({r['component']}: {r['topic']}) - {r['age_days']} days old (max {r['max_days']})")
    elif a.component and a.topic and a.findings:
        sources = []
        raw_urls = a.source_url if isinstance(a.source_url, list) else ([a.source_url] if a.source_url else [])
        raw_titles = a.source_title if isinstance(a.source_title, list) else ([a.source_title] if a.source_title else [])
        ver_ts = getattr(a, "verified_at", None) or now_iso()
        for idx, url in enumerate(raw_urls):
            if not url:
                continue
            title = raw_titles[idx] if idx < len(raw_titles) and raw_titles[idx] else a.topic
            sources.append({
                "url": url,
                "title": title,
                "authority": a.source_authority or "general",
                "date": now_iso()[:10],
                "verified_at": ver_ts,
            })
        cand_checks = [x.strip() for x in a.checks.split(",") if x.strip()] if a.checks else []
        fstatus = getattr(a, "finding_status", "verified-applicable")
        is_ooc = bool(getattr(a, "out_of_catalog", False))
        if not cand_checks and not is_ooc and fstatus == "verified-applicable":
            req_focus = "all"
            r_glob = sorted(
                glob.glob(os.path.join(os.path.abspath(repo), ".igotchu", "audits", "*", "research", "research-questions.json")),
                key=os.path.getmtime,
            )
            if r_glob:
                try:
                    req_focus = read_json(r_glob[-1]).get("focus") or "all"
                except (OSError, ValueError):
                    pass
            cand_checks = research_mod.infer_candidate_checks(
                a.component,
                a.topic,
                a.findings,
                a.applicability or "",
                focus=req_focus,
            )
        entry = research_mod.record_research(
            repo,
            component=a.component,
            topic=a.topic,
            questions=[a.question] if a.question else [],
            sources=sources,
            findings=a.findings,
            applicability=a.applicability or "Applies to project stack",
            candidate_checks=cand_checks,
            unresolved_questions=[x.strip() for x in a.unresolved.split(",") if x.strip()] if a.unresolved else [],
            research_type=a.type or "framework-docs",
            author=a.author or "agent",
            finding_status=fstatus,
            out_of_catalog=is_ooc,
            umbrella_check=getattr(a, "umbrella_check", None),
            project_evidence=getattr(a, "project_evidence", None) or [],
            risk_summary=getattr(a, "risk_summary", None),
        )
        print(f"Recorded research entry {entry['id']} in {repo}/.igotchu/research.json")
    else:
        summary = research_mod.summarize_research(repo)
        print(summary)


def cmd_coverage(a):
    repo = a.repo or "."
    ledger_data = read_json(a.ledger) if a.ledger else None
    cov = coverage_mod.analyze_coverage(repo, ledger_data)
    if a.json:
        print(json.dumps(cov, indent=2))
    else:
        print(coverage_mod.render_coverage_summary(cov))


def cmd_export(a):
    ledger = read_json(a.ledger)
    fmt = (a.format or "sarif").lower()
    if fmt == "sarif":
        sarif_doc = export_mod.to_sarif(ledger)
        out_content = json.dumps(sarif_doc, indent=2)
        if a.out:
            with open(a.out, "w", encoding="utf-8") as fh:
                fh.write(out_content)
            print(f"Exported SARIF 2.1.0 to {a.out}")
        else:
            print(out_content)
    else:
        print(f"Unsupported format: {fmt}. Supported formats: sarif", file=sys.stderr)
        sys.exit(2)


def cmd_kb_retrieve(a):
    repo = a.repo or "."
    files = [f.strip() for f in (getattr(a, "files", "") or "").split(",") if f.strip()]
    data = kb_mod.retrieve_kb(repo, focus=a.focus, query=a.query or "", top_k=a.top_k, files=files or None)
    if a.json:
        print(json.dumps(data, indent=2))
    else:
        print(kb_mod.format_kb_markdown(data))


def cmd_research_plan(a):
    repo = a.repo or "."
    plan = research_mod.generate_research_plan(repo, focus=a.focus, depth=a.depth)
    if a.init_audit_dir:
        rdir = research_mod.init_audit_research(a.init_audit_dir, repo, focus=a.focus, depth=a.depth)
        print(f"Initialized audit research workspace: {rdir}")
    if a.json:
        print(json.dumps(plan, indent=2))
    else:
        print(f"### Multi-Agent Research Plan (Focus: {a.focus}, Depth: {a.depth})")
        print(f"Components: {plan['component_summary']['entrypoints']} routes, {plan['component_summary']['persistence']} schema files, {plan['component_summary']['infrastructure_cicd']} infra/CI files")
        print(f"Emerging Threat Vectors: {plan['emerging_threats_count']}")
        kb_pats = (plan.get("kb_summary") or {}).get("patterns") or []
        if kb_pats:
            print(f"Retrieved Local RAG Patterns ({len(kb_pats)}): {', '.join(kb_pats)}")
        print(f"\nSpecialist Assignments ({len(plan['tasks'])} tasks):")
        for t in plan["tasks"]:
            print(f"  - [{t['role']}]: {t['objective']} -> {t['deliverable']}")
        if plan.get("search_queries"):
            print(f"\nTargeted Search Queries ({len(plan['search_queries'])}):")
            for sq in plan["search_queries"]:
                print(f"  - {sq['query']} ({sq['purpose']})")


def cmd_horizon_scan(a):
    repo = a.repo or "."
    threats = research_mod.horizon_scan(repo)
    if a.json:
        print(json.dumps(threats, indent=2))
    else:
        print(f"### Emerging Threats & Horizon Scan ({len(threats)} Applicable Threat Classes)")
        print()
        for t in threats:
            matched = ", ".join(t.get("matched_technologies", [])) or "general architecture"
            print(f"[{t['id']}] {t['title']} (Domain: {', '.join(t['domains'])})")
            print(f"  Matched Tech: {matched}")
            print(f"  Scenario: {t['scenario']}")
            print(f"  Mitigation: {t['mitigation']}")
            print()


def cmd_sources(a):
    sources = research_mod.list_sources(category=a.category, search=a.search)
    if a.json:
        print(json.dumps(sources, indent=2))
    else:
        print(f"### Authoritative Source Registry ({len(sources)} Sources)")
        print()
        for s in sources:
            print(f"[{s['id']}] {s['name']} ({s['category']}) - {s['authority']}")
            print(f"  URL: {s['url']}")
            print(f"  Guidance: {s['guidance']}")
            print()


def cmd_research_verify(a):
    repo = a.repo or "."
    res = research_mod.verify_research_completeness(a.audit_dir, repo)
    refreshed = False
    if os.path.isfile(os.path.join(a.audit_dir, "ledger.json")):
        refreshed = audit_mod.refresh_audit_research(a.audit_dir, os.path.abspath(repo))
        if refreshed:
            res["ledger_refreshed"] = True
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        status = res["status"]
        print(f"Research Completeness Status: [{status}]")
        print(f"Researched Components: {res['researched_components_count']}, Total Entries: {res['total_research_entries']}")
        if res["gaps"]:
            print("\nIdentified Research Gaps (Must be closed before audit release):")
            for g in res["gaps"]:
                print(f"  - {g}")
        if refreshed:
            print("\nUpdated ledger.json and review-queue.md with latest research.")
        print(f"\nRecommendation: {res['recommendation']}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="igc.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def repo_cmd(name, fn, help_):
        s = sub.add_parser(name, help=help_)
        s.add_argument("repo", nargs="?", default=".")
        s.add_argument("--json", action="store_true")
        s.set_defaults(fn=fn)
        return s

    repo_cmd("discover", cmd_discover, "inspect the repository")
    s = repo_cmd("init", cmd_init, "create .igotchu scaffolding")
    s.add_argument("--force", action="store_true", help="overwrite existing generated files")
    s = repo_cmd("context", cmd_context, "detect profile drift")
    s.add_argument("--dry-run", action="store_true", help="do not update profile.json")
    s = repo_cmd("triage", cmd_triage, "risk-classify current changes")
    s.add_argument("--base", help="compare against this git ref (e.g. origin/main)")
    s.add_argument("--staged", action="store_true")
    s.add_argument("--files", help="comma-separated paths instead of git diff")
    s.add_argument("--no-scan", action="store_true", help="skip detectors on changed files")
    s = repo_cmd("checks", cmd_checks, "list catalog checks")
    s.add_argument("--applicable", action="store_true", help="only checks that apply to the repo")
    s.add_argument("--domain")
    s.add_argument("--part", choices=["A", "B", "C"])
    s.add_argument("--id")
    s = repo_cmd("scan", cmd_scan, "detector-only quick scan with exit code")
    s.add_argument("--fail-on", default="blocker", choices=["blocker", "major", "minor", "info", "none"])
    s.add_argument("--focus", default="all")
    s.add_argument("--online", action="store_true")
    s = repo_cmd("audit", cmd_audit, "evidence-gated audit")
    s.add_argument("--focus", default="all", help="all | security | release | seo | <domain>")
    s.add_argument("--depth", default="standard", choices=["standard", "hard"])
    s.add_argument("--out", help="output directory (default <repo>/.igotchu/audits/<id>)")
    s.add_argument("--online", action="store_true", help="allow advisory lookups (sends dependency names/versions to OSV/npm)")
    s.add_argument("--run-tests", nargs="?", const="auto", help="execute discovered test commands (or the given command)")

    s = sub.add_parser("record", help="record a judgement into a ledger")
    s.add_argument("ledger")
    s.add_argument("--check", required=True)
    s.add_argument("--state", help="PASS | ISSUE | NA | UNVERIFIED | BLOCKED")
    s.add_argument("--reasoning")
    s.add_argument("--evidence", action="append", help="'path:line::note' (repeatable)")
    s.add_argument("--evidence-kind", default="file", choices=["file", "command", "runtime", "user", "research"])
    s.add_argument("--severity", choices=["blocker", "major", "minor", "info"])
    s.add_argument("--severity-rationale")
    s.add_argument("--confidence", choices=["high", "medium", "low"])
    s.add_argument("--kind", choices=["issue", "improvement"], help="Classify ISSUE as a genuine bug/vulnerability ('issue') or production-readiness enhancement ('improvement')")
    s.add_argument("--counterevidence", help="counterevidence and alternative explanations considered")
    s.add_argument("--scope-searched", action="append", help="file paths searched during investigation (repeatable)")
    s.add_argument("--limitations", help="investigation limitations and remaining uncertainties")
    s.add_argument("--dismiss", action="append", help="'<finding id>::<reason>' (repeatable)")
    s.add_argument("--verify", action="store_true", help="record as independent verification")
    s.add_argument("--by", default="agent")
    s.set_defaults(fn=cmd_record)

    s = sub.add_parser("verify", help="apply final verification rules")
    s.add_argument("ledger")
    s.set_defaults(fn=cmd_verify)
    s = sub.add_parser("report", help="render report.md and interactive report.html")
    s.add_argument("ledger")
    s.add_argument("--format", default="both", choices=["both", "md", "html"], help="output format (default: both)")
    s.add_argument("--out", help="output file path for report.md (or report.html when --format html)")
    s.add_argument("--html-out", help="explicit output path for interactive HTML dashboard")
    s.add_argument("--print", action="store_true")
    s.set_defaults(fn=cmd_report)

    s = sub.add_parser("dashboard", help="refresh and open the interactive HTML audit dashboard")
    s.add_argument("repo", nargs="?", default=".")
    s.add_argument("--ledger", help="explicit path to a verified ledger.json")
    s.add_argument("--open", action="store_true", help="open the generated dashboard in the default browser")
    s.add_argument("--no-open", action="store_true", help="do not open a browser window")
    s.add_argument("--serve", action="store_true", help="serve dashboard over local read-only HTTP (127.0.0.1)")
    s.add_argument("--port", type=int, default=0, help="port for --serve (default: auto)")
    s.set_defaults(fn=cmd_dashboard)
    s = sub.add_parser("probe", help="safe runtime probes (Part B)")
    s.add_argument("kind", choices=["headers", "auth", "seo", "browser"])
    s.add_argument("--base-url", required=True)
    s.add_argument("--paths", default="/")
    s.add_argument("--ledger")
    s.add_argument("--allow-host", action="append", default=[])
    s.add_argument("--limit", type=int, default=50)
    s.set_defaults(fn=cmd_probe)
    s = sub.add_parser("validate", help="validate catalog and/or ledger")
    s.add_argument("--catalog", action="store_true")
    s.add_argument("--ledger")
    s.set_defaults(fn=cmd_validate)

    # New subcommands
    s = sub.add_parser("research", help="project research ledger recording and freshness check")
    s.add_argument("repo", nargs="?", default=".")
    s.add_argument("--component", help="component name (e.g. auth, payments, database)")
    s.add_argument("--topic", help="research topic (e.g. CSRF in Server Actions)")
    s.add_argument("--findings", help="research conclusions and findings")
    s.add_argument("--applicability", help="how this applies to the codebase")
    s.add_argument("--question", help="specific research question investigated")
    s.add_argument("--source-url", action="append", default=[], help="authoritative URL consulted (repeatable)")
    s.add_argument("--source-title", action="append", default=[], help="title of authoritative source (repeatable)")
    s.add_argument("--source-authority", help="authority level (official-docs, cve, owasp)")
    s.add_argument("--verified-at", dest="verified_at", help="optional ISO timestamp when source was verified (defaults to current UTC time)")
    s.add_argument("--type", choices=["framework-docs", "security-advisory", "emerging-threat", "seo-standards", "dependency-version", "standard", "industry-domain", "failure-mode"])
    s.add_argument("--checks", help="comma-separated candidate check IDs")
    s.add_argument("--unresolved", help="comma-separated open questions")
    s.add_argument("--author", default="agent")
    s.add_argument("--finding-status", dest="finding_status", default="verified-applicable",
                   choices=["verified-applicable", "external-recommendation"],
                   help="Distinguish verified codebase applicability from general external best-practice recommendations")
    s.add_argument("--out-of-catalog", dest="out_of_catalog", action="store_true",
                   help="Preserve project-specific risk discovery that has no exact predefined check ID")
    s.add_argument("--umbrella-check", dest="umbrella_check",
                   help="Closest catalog umbrella check ID to attach an out-of-catalog discovery to (e.g. SEO-CRAWL-001)")
    s.add_argument("--project-evidence", dest="project_evidence", action="append", default=[],
                   help="Repository evidence reference supporting this research discovery (repeatable)")
    s.add_argument("--risk-summary", dest="risk_summary",
                   help="Concise summary of project-specific risk discovered outside catalog checks")
    s.add_argument("--freshness", action="store_true", help="audit research freshness")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_research)

    s = sub.add_parser("coverage", help="bidirectional completeness and coverage analysis")
    s.add_argument("repo", nargs="?", default=".")
    s.add_argument("ledger", nargs="?", help="optional ledger.json to assess audit coverage against")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_coverage)

    s = sub.add_parser("export", help="export audit findings to external formats (SARIF 2.1.0)")
    s.add_argument("ledger")
    s.add_argument("--format", default="sarif", choices=["sarif"])
    s.add_argument("--out", help="output file path")
    s.set_defaults(fn=cmd_export)

    s = sub.add_parser("research-plan", help="generate multi-agent research plan and component inventory")
    s.add_argument("repo", nargs="?", default=".")
    s.add_argument("--focus", default="all", help="all | security | release | seo | <domain>")
    s.add_argument("--depth", default="standard", choices=["standard", "hard"])
    s.add_argument("--init-audit-dir", help="initialize full research workspace under specified directory")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_research_plan)

    s = sub.add_parser("horizon-scan", help="scan for emerging threats, novel exploit classes, and agentic AI hazards")
    s.add_argument("repo", nargs="?", default=".")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_horizon_scan)

    s = sub.add_parser("sources", help="query curated authoritative standards and threat intelligence sources")
    s.add_argument("--category", help="standards | seo | ai-security | vulnerability-intelligence | threat-intelligence | supply-chain | cloud-infra | reliability")
    s.add_argument("--search", help="keyword search across name, guidance, or domain")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_sources)

    s = sub.add_parser("kb-retrieve", help="retrieve applicable local RAG patterns, framework guides, and dated standards")
    s.add_argument("repo", nargs="?", default=".")
    s.add_argument("--focus", default="seo", help="all | security | release | seo | <domain>")
    s.add_argument("--query", default="", help="optional keyword query")
    s.add_argument("--files", default="", help="optional comma-separated changed file paths for targeted retrieval")
    s.add_argument("--top-k", dest="top_k", type=int, default=None)
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_kb_retrieve)

    s = sub.add_parser("research-verify", help="verify research completeness, coverage, and gap closure")
    s.add_argument("audit_dir", help="audit workspace directory containing research subfolder")
    s.add_argument("repo", nargs="?", default=".")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_research_verify)

    # Convenience scan aliases
    s = repo_cmd("full-scan", cmd_audit, "alias to full standard audit")
    s.add_argument("--focus", default="all")
    s.add_argument("--depth", default="standard")
    s.add_argument("--out")
    s.add_argument("--online", action="store_true")
    s.add_argument("--run-tests", nargs="?", const="auto")

    s = repo_cmd("full-hard-scan", cmd_audit, "alias to deep hard audit with exhaustive verification")
    s.add_argument("--focus", default="all")
    s.add_argument("--depth", default="hard")
    s.add_argument("--out")
    s.add_argument("--online", action="store_true")
    s.add_argument("--run-tests", nargs="?", const="auto")

    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
