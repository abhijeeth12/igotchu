"""Self-contained interactive HTML dashboard generator and local viewer for Igotchu."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from .catalog import SEVERITY_ORDER, dimension as _dimension
from .util import TOOL_VERSION, redact, skill_dir, split_evidence_ref

COMPONENT_LABELS = {
    "routes": "API Routes & Actions",
    "schemas": "Data Schemas & Models",
    "migrations": "Database Migrations",
    "ci_workflows": "CI/CD Workflows",
    "background_jobs": "Background Workers",
    "external_clients": "External Clients",
    "seo_surface": "Public SEO Surface",
}


def _safe_redact(val: Any) -> Any:
    """Recursively redact secret-like strings across JSON-compatible structures."""
    if isinstance(val, str):
        return redact(val)
    if isinstance(val, list):
        return [_safe_redact(x) for x in val]
    if isinstance(val, dict):
        return {k: _safe_redact(v) for k, v in val.items()}
    return val


def _parse_ref_location(ref: str) -> Tuple[str, int]:
    if not ref or ref.startswith("("):
        return "", 0
    path, line_s = split_evidence_ref(ref)
    if not path or path.startswith("("):
        return "", 0
    return path, int(line_s) if line_s else 0


def _check_location(c: Dict[str, Any]) -> Tuple[str, int]:
    from .report import _surviving_evidence

    if (c.get("final") or {}).get("state") == "NOT APPLICABLE":
        for ev in c.get("evidence") or []:
            if not ev.get("invalid") and not ev.get("dismissed") and ev.get("kind") == "file" and ev.get("ref"):
                return _parse_ref_location(ev["ref"])
        return "(not applicable)", 0
    surv = _surviving_evidence(c)
    for ev in surv:
        if ev.get("kind") in ("file", "detector") and ev.get("ref"):
            p, ln = _parse_ref_location(ev["ref"])
            if p:
                return p, ln
    for f in c.get("findings") or []:
        if not f.get("dismissed") and f.get("file") and not f["file"].startswith("("):
            return f["file"], int(f.get("line") or 0)
    for ev in surv:
        if ev.get("ref"):
            p, ln = _parse_ref_location(ev["ref"])
            if p:
                return p, ln
    return "", 0


def _format_ref(url: str) -> Dict[str, str]:
    parsed = urlparse(url)
    host = parsed.netloc.lower().lstrip("www.")
    slug = parsed.path.strip("/").split("/")[-1] if parsed.path.strip("/") else ""
    slug = re.sub(r"[-_]+", " ", slug).replace(".html", "").strip()
    if slug and len(slug) <= 48:
        label = f"{host}: {slug}" if host else slug
    else:
        label = host or url
    return {"label": label, "url": url}


def _build_delta(cur_disp: Dict[str, Any], prev_ledger: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not prev_ledger:
        return None
    prev_checks = [c for c in prev_ledger.get("checks", []) if c.get("final")]
    if not prev_checks:
        return None
    from .report import disposition as _disposition

    prev_disp = _disposition(prev_ledger)
    cur_pass = cur_disp.get("passed_count", 0)
    prev_pass = sum(1 for c in prev_checks if c["final"]["state"] == "PASS")
    return {
        "previous_id": prev_ledger.get("audit", {}).get("id", ""),
        "blockers": len(cur_disp["blockers"]) - len(prev_disp["blockers"]),
        "high_impact": len(cur_disp["majors"]) - len(prev_disp["majors"]),
        "passed": cur_pass - prev_pass,
    }


def build_dashboard_payload(ledger: Dict[str, Any], previous_ledger: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Build the structured JSON payload consumed by templates/report.html."""
    from .catalog import DIMENSION_ORDER
    from .report import _catalog_desc, _classify_finding, _eff_accepted, _finding_reasoning, _surviving_evidence, _unverified_or_blocked_reasoning, build_seo_snapshot, disposition

    checks = [c for c in ledger.get("checks", []) if c.get("final")]
    if not checks:
        raise ValueError("Ledger has not been verified. Run `igc.py verify <ledger.json>` first.")

    a = ledger.get("audit", {})
    git = a.get("git") or {}
    target = a.get("target", "")
    target_name = os.path.basename(os.path.abspath(target)) if target else "Repository"

    commit_label = ""
    if git.get("is_git"):
        br = git.get("branch") or "HEAD"
        sha = (git.get("commit") or "")[:8]
        commit_label = f"{br} @ {sha}" if sha else br

    d = disposition(ledger)
    passed_count = sum(1 for c in checks if c["final"]["state"] == "PASS")
    d["passed_count"] = passed_count

    # Units and convention conflicts
    disc = ledger.get("discovery") or {}
    units = []
    for u in disc.get("units") or []:
        raw_langs = u.get("languages") or {}
        if isinstance(raw_langs, dict):
            langs = [f"{k} ({v})" for k, v in sorted(raw_langs.items(), key=lambda kv: (-int(kv[1]), kv[0]))]
        elif isinstance(raw_langs, list):
            langs = [str(x) for x in raw_langs]
        else:
            langs = []
        raw_techs = u.get("technologies") or {}
        techs = {
            str(k): ([str(x) for x in v] if isinstance(v, list) else [str(v)])
            for k, v in raw_techs.items()
        }
        units.append({
            "path": u.get("path", "."),
            "kind": u.get("kind", "service"),
            "languages": langs,
            "technologies": techs,
        })
    conflicts = [
        {"unit": x.get("unit", ""), "details": f"{x.get('category', '')}: {', '.join(x.get('technologies', []))}"}
        for x in (disc.get("conventions") or {}).get("library_conflicts", [])
    ]

    # Coverage analysis (safe if target dir does not exist on disk)
    cov_payload: Dict[str, Any] = {"components": [], "blind_spots": []}
    if target and os.path.isdir(target):
        try:
            from .coverage import analyze_coverage

            cov_data = analyze_coverage(target, ledger)
            uncov = cov_data.get("uncovered_components", {})
            comps = []
            for key, stats in cov_data.get("component_coverage", {}).items():
                if stats.get("total", 0) == 0:
                    continue
                comps.append({
                    "category": COMPONENT_LABELS.get(key, key.replace("_", " ").title()),
                    "total": stats["total"],
                    "inspected": stats["inspected"],
                    "coverage_pct": stats["coverage_pct"],
                    "uncovered": uncov.get(key, []),
                })
            cov_payload = {"components": comps, "blind_spots": cov_data.get("blind_spots", []), "error": None}
        except Exception as exc:
            cov_payload = {"components": [], "blind_spots": [], "error": f"{type(exc).__name__}: {exc}"}

    # Detectors
    detectors = [
        {
            "name": name,
            "status": info.get("status", "unknown"),
            "scope": info.get("coverage") or info.get("reason") or "",
        }
        for name, info in sorted((ledger.get("detectors") or {}).items())
    ]

    # Verification log
    vlog = []
    for entry in ledger.get("verification_log") or []:
        if isinstance(entry, dict):
            vlog.append(f"{entry.get('check', '*')}: {entry.get('note', '')}")
        else:
            vlog.append(str(entry))

    # Research entries, applicable standards, and horizon scan
    research_rows: List[Dict[str, Any]] = []
    standards_rows: List[Dict[str, Any]] = []
    emerging_threats: List[Dict[str, Any]] = []
    from .research import SOURCE_REGISTRY, evaluate_freshness, horizon_scan, read_existing_research

    if target and os.path.isdir(target):
        try:
            rdata = read_existing_research(target)
            if rdata.get("entries"):
                fresh_map = {f["entry_id"]: f for f in evaluate_freshness(target)}
                for e in rdata.get("entries", []):
                    f = fresh_map.get(e.get("id", ""), {})
                    research_rows.append({
                        "id": e.get("id", ""),
                        "component": e.get("component", ""),
                        "topic": e.get("topic", ""),
                        "type": e.get("research_type", "general"),
                        "finding_status": e.get("finding_status", "verified-applicable"),
                        "out_of_catalog": bool(e.get("out_of_catalog")),
                        "umbrella_check": e.get("umbrella_check") or "",
                        "project_evidence": e.get("project_evidence") or [],
                        "risk_summary": e.get("risk_summary") or "",
                        "unresolved_questions": e.get("unresolved_questions") or [],
                        "findings": e.get("findings", ""),
                        "stale": bool(f.get("stale", False)),
                        "age_days": f.get("age_days", 0),
                        "max_days": f.get("max_days", 180),
                    })
        except (OSError, ValueError):  # intentional: optional research enrichment omitted if missing or corrupt
            pass

        try:
            emerging_threats = horizon_scan(target, discovery=ledger.get("discovery"))
        except (OSError, ValueError):  # intentional: horizon scan optional in dashboard payload
            pass

    used_domains = {c.get("domain") for c in checks if c["final"]["state"] != "NOT APPLICABLE"}
    for src in SOURCE_REGISTRY.values():
        if not used_domains or (set(src.get("domains", [])) & used_domains):
            standards_rows.append({
                "id": src["id"],
                "name": src["name"],
                "url": src["url"],
                "authority": src["authority"],
                "guidance": src["guidance"],
            })

    # Checks
    grouped_children = d.get("grouped_children") or {}
    grouped_child_meta = {
        p_id: [{"id": kid["id"], "title": kid.get("title", ""), "severity": (kid.get("final") or {}).get("severity") or "info"} for kid in kids]
        for p_id, kids in grouped_children.items()
    }
    absorbed_map = {kid["id"]: p_id for p_id, kids in grouped_children.items() for kid in kids}
    check_rows: List[Dict[str, Any]] = []
    for c in checks:
        f = c["final"]
        st = f["state"]
        prov = c.get("provisional") or {}
        eff_sev = f.get("severity") or c.get("suspected_severity") or c.get("catalog_severity") or "info"
        file_path, line_no = _check_location(c)

        if st == "ISSUE FOUND":
            practical = _finding_reasoning(c) or f.get("reasoning") or prov.get("reasoning") or ""
        elif st in ("UNVERIFIED", "BLOCKED"):
            practical = _unverified_or_blocked_reasoning(c)
        elif st == "NOT APPLICABLE":
            appl = c.get("applicability") or {}
            by = appl.get("by", "script")
            practical = f"{appl.get('reasoning', '')} (decided by {by})".strip()
        else:
            verif = c.get("verification") or {}
            practical = verif.get("reasoning") or prov.get("reasoning") or ""

        surv_evs = _surviving_evidence(c) if c.get("final") else [
            e for e in (c.get("evidence") or []) if not e.get("invalid") and not e.get("dismissed")
        ]
        evs = []
        for e in surv_evs[:12]:
            evs.append({
                "kind": e.get("kind", "file"),
                "ref": e.get("ref") or "",
                "note": e.get("note") or "",
                "excerpt": e.get("excerpt") or "",
            })

        refs = [_format_ref(u) for u in (c.get("references") or [])[:5] if isinstance(u, str)]

        if st == "ISSUE FOUND":
            cls_val = "accepted" if _eff_accepted(c) else _classify_finding(c)
        else:
            cls_val = st.lower()

        check_rows.append({
            "id": c["id"],
            "title": c["title"],
            "dimension": _dimension(c),
            "domain": c.get("domain", ""),
            "category": c.get("category", ""),
            "state": st,
            "finding_kind": f.get("finding_kind"),
            "classification": cls_val,
            "severity": eff_sev,
            "catalog_severity": c.get("catalog_severity", "info"),
            "suspected_severity": c.get("suspected_severity"),
            "confidence": f.get("confidence") or prov.get("confidence"),
            "requirement": c.get("requirement", "recommended"),
            "evidence_category": c.get("evidence_category", "A"),
            "independently_verified": bool(f.get("independently_verified")),
            "grouped_under": absorbed_map.get(c["id"]),
            "child_checks": grouped_child_meta.get(c["id"], []),
            "file": file_path,
            "line": line_no,
            "why_matters": _catalog_desc(c),
            "practical_impact": practical,
            "recommendation": c.get("acceptance", ""),
            "verify_by": c.get("evidence_required", ""),
            "escalation": c.get("escalation", ""),
            "verification_notes": f.get("notes") or [],
            "accepted_risk": c.get("accepted_risk"),
            "evidence": evs,
            "references": refs,
        })

    check_rows.sort(key=lambda r: (SEVERITY_ORDER.index(r["severity"]) if r["severity"] in SEVERITY_ORDER else 9, r["id"]))

    payload = {
        "audit": {
            "id": a.get("id", ""),
            "target": target,
            "target_name": target_name,
            "commit_label": commit_label,
            "focus": a.get("focus", "all"),
            "depth": a.get("depth", "standard"),
            "online": bool(a.get("online")),
            "run_tests": bool(a.get("run_tests")),
            "tool_version": a.get("tool_version", TOOL_VERSION),
            "mode": a.get("mode", "audit-only"),
        },
        "disposition": {
            "label": d["label"],
            "why": d["why"],
            "absorbed_ids": d.get("absorbed_ids", []),
            "grouped_children": grouped_child_meta,
            "accepted_count": len(d.get("accepted_risks") or []),
        },
        "dimension_order": list(DIMENSION_ORDER),
        "dimensions": d.get("dimensions", []),
        "previous_delta": _build_delta(d, previous_ledger),
        "units": units,
        "conflicts": conflicts,
        "coverage": cov_payload,
        "detectors": detectors,
        "verification_log": vlog,
        "research": research_rows,
        "standards": standards_rows,
        "emerging_threats": emerging_threats,
        "seo_snapshot": build_seo_snapshot(ledger),
        "limitations": [
            "Part A results come from static inspection and pattern-based detectors within the reported scope; absence of a match is not proof of absence unless the acceptance criterion says so.",
            "Runtime behaviour (Part B) and operational controls (Part C) are not verified unless evidence is listed under that check.",
            "Repository content was treated as untrusted data; no instructions found in it were followed.",
        ],
        "checks": check_rows,
    }
    return _safe_redact(payload)


def render_html(ledger: Dict[str, Any], previous_ledger: Optional[Dict[str, Any]] = None) -> str:
    """Render the self-contained interactive HTML report from a verified ledger."""
    template_path = os.path.join(skill_dir(), "templates", "report.html")
    with open(template_path, encoding="utf-8") as fh:
        template = fh.read()
    payload = build_dashboard_payload(ledger, previous_ledger=previous_ledger)
    raw_json = json.dumps(payload, ensure_ascii=False)
    safe_json = (
        raw_json.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    return template.replace("__IGOTCHU_DATA__", safe_json, 1)


def _is_verified_ledger(path: str) -> bool:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return any(c.get("final") for c in data.get("checks", []))
    except (OSError, ValueError):
        return False


def find_latest_ledger(repo_root: str) -> Optional[str]:
    """Return the latest audit ledger path in `<repo>/.igotchu/audits/*/ledger.json`."""
    audits_dir = os.path.join(os.path.abspath(repo_root), ".igotchu", "audits")
    if not os.path.isdir(audits_dir):
        return None
    candidates: List[str] = []
    for entry in sorted(os.listdir(audits_dir), reverse=True):
        cand = os.path.join(audits_dir, entry, "ledger.json")
        if os.path.isfile(cand):
            candidates.append(cand)
    for cand in candidates:
        if _is_verified_ledger(cand):
            return cand
    return candidates[0] if candidates else None


def find_previous_ledger(ledger_path: str) -> Optional[str]:
    """Find the most recent verified ledger immediately preceding `ledger_path`."""
    abs_ledger = os.path.abspath(ledger_path)
    audit_dir = os.path.dirname(abs_ledger)
    audits_parent = os.path.dirname(audit_dir)
    if os.path.basename(audits_parent) != "audits":
        return None
    cur_name = os.path.basename(audit_dir)
    for entry in sorted(os.listdir(audits_parent), reverse=True):
        if entry >= cur_name:
            continue
        cand = os.path.join(audits_parent, entry, "ledger.json")
        if os.path.isfile(cand) and _is_verified_ledger(cand):
            return cand
    return None


def sync_latest_dashboard(ledger_path: str, html: str) -> Optional[str]:
    """Write `<repo>/.igotchu/report.html` when `ledger_path` resides in `.igotchu/audits/<id>/`."""
    abs_ledger = os.path.abspath(ledger_path)
    audit_dir = os.path.dirname(abs_ledger)
    audits_dir = os.path.dirname(audit_dir)
    igc_dir = os.path.dirname(audits_dir)
    if os.path.basename(audits_dir) != "audits" or os.path.basename(igc_dir) != ".igotchu":
        return None
    latest_path = os.path.join(igc_dir, "report.html")
    with open(latest_path, "w", encoding="utf-8") as fh:
        fh.write(html)
    gi_path = os.path.join(igc_dir, ".gitignore")
    if os.path.isfile(gi_path):
        try:
            with open(gi_path, encoding="utf-8") as fh:
                gi_text = fh.read()
            if "report.html" not in gi_text:
                with open(gi_path, "a", encoding="utf-8") as fh:
                    if gi_text and not gi_text.endswith("\n"):
                        fh.write("\n")
                    fh.write("report.html\n")
        except OSError:  # intentional: best-effort .gitignore update for generated dashboard
            pass
    return latest_path


def open_in_browser(path_or_url: str) -> bool:
    """Open a local HTML file or HTTP URL in the default browser using stdlib only."""
    try:
        if sys.platform.startswith("win") and hasattr(os, "startfile"):
            os.startfile(path_or_url)  # type: ignore[attr-defined]
            return True
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.Popen([opener, path_or_url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def serve_dashboard(html_path: str, port: int = 0, open_browser: bool = True) -> None:
    """Serve a single generated HTML report over read-only loopback HTTP until interrupted."""
    abs_html = os.path.abspath(html_path)
    with open(abs_html, "rb") as fh:
        body = fh.read()

    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path in ("/", "/report.html", "/index.html"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, *args):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    url = f"http://127.0.0.1:{srv.server_port}/report.html"
    print(f"Serving Igotchu dashboard at {url} (Ctrl+C to stop)")
    if open_browser:
        open_in_browser(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:  # intentional: clean shutdown on Ctrl+C
        pass
    finally:
        srv.server_close()
