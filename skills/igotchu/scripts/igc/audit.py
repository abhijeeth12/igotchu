"""Audit orchestration: discovery -> applicability -> detectors -> provisional dispositions.

The audit writes ONLY to its output directory. It never edits the target repository.
Agent judgements are added later with `igc.py record`; `igc.py verify` produces final states.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .catalog import DIMENSION_ORDER, SEVERITY_ORDER, dimension, evaluate_applicability, in_focus, load_catalog, requires_na_confirmation
from .detectors import Ctx
from .discover import discover
from .util import TOOL_VERSION, Repo, evidence, load_config, now_iso, write_json

CONF_RANK = {"high": 0, "medium": 1, "low": 2}


def _worst_severity(check: Dict, findings: List[Dict]) -> str:
    sevs = [f.get("severity") or check["severity"] for f in findings] or [check["severity"]]
    return min(sevs, key=lambda s: SEVERITY_ORDER.index(s))


def _best_confidence(findings: List[Dict]) -> str:
    return min((f["confidence"] for f in findings), key=lambda c: CONF_RANK[c]) if findings else "low"


def _finding_evidence(repo: Repo, f: Dict, det: str) -> Dict:
    ref = f"{f['file']}:{f['line']}" if not f["file"].startswith("(") else None
    return evidence("detector", ref, note=f"[{f['confidence']}] {f['message']}", excerpt=f.get("excerpt"), source=f"detector:{det}",
                    file_hash=repo.file_hash(f["file"]) if ref else None)


def run_audit(root: str, focus: str = "all", depth: str = "standard", options: Optional[Dict] = None,
              out_dir: Optional[str] = None, discovery: Optional[Dict] = None) -> Dict:
    options = options or {}
    started = now_iso()
    repo = Repo(root)
    disc = discovery or discover(root, repo=repo)
    ctx = Ctx(repo, disc, options)
    catalog = load_catalog(options.get("catalog"))
    checks_out = []
    for c in catalog:
        if not in_focus(c, focus):
            continue
        entry = {
            "id": c["id"], "title": c["title"], "domain": c["domain"], "category": c["category"],
            "requirement": c["requirement"], "evidence_category": c["evidence_category"], "method": c["method"],
            "catalog_severity": c["severity"], "acceptance": c["acceptance"], "evidence_required": c["evidence"],
            "references": c["references"], "limitations": c.get("limitations", ""), "escalation": c.get("escalation", ""),
            "applicability": evaluate_applicability(c, disc), "evidence": [], "findings": [], "provisional": None,
            "verification": None, "final": None, "accepted_risk": None, "needs_review": False, "review_hint": "", "history": [],
        }
        appl = entry["applicability"]
        if appl["status"] == "not_applicable":
            entry["provisional"] = {"state": "NOT APPLICABLE", "severity": None, "confidence": "medium",
                                    "reasoning": appl["reasoning"], "by": "script"}
            entry["evidence"] = appl["evidence"]
            if requires_na_confirmation(c):
                entry["needs_review"] = True
                entry["review_hint"] = ("Confirm N/A: search for alternative implementations (other names, external services, "
                                        f"gateway-level controls) before recording NA with evidence. Condition: {c['applies']['when']}")
            checks_out.append(entry)
            continue
        det_name = c.get("detector")
        state, conf, reasoning, sev = "UNVERIFIED", None, "", None
        if c["evidence_category"] == "B":
            state, reasoning = "BLOCKED", "Part B: requires a running application or test environment. Collect with `igc.py probe` (where supported) or record runtime evidence (test output, request logs) with `igc.py record --evidence-kind runtime`."
        elif c["evidence_category"] == "C":
            state, reasoning = "BLOCKED", "Part C: requires operational evidence the repository cannot provide (exports, records, screenshots). Ask the team and record it with `igc.py record --evidence-kind user`."
        elif det_name:
            res = ctx.result(det_name)
            entry["detector"] = {"name": det_name, "status": res.status, "coverage": res.coverage, "reason": res.reason}
            mine = [f for f in res.findings if f["check"] == c["id"]]
            obs = [o for o in res.observations if o["check"] == c["id"]]
            entry["findings"] = [dict(f, id=i + 1) for i, f in enumerate(mine)]
            for o in obs:
                ref = f"{o['file']}:{o.get('line', 1)}" if o.get("file") and not o["file"].startswith("(") else None
                entry["evidence"].append(evidence("detector", ref, note=o["note"], excerpt=o.get("excerpt"), source=f"detector:{det_name}",
                                                  file_hash=repo.file_hash(o["file"]) if ref else None, satisfies=o.get("satisfies") or None))
            for f in mine[:30]:
                entry["evidence"].append(_finding_evidence(repo, f, det_name))
            if c["id"] in res.na:
                entry["applicability"] = {"status": "not_applicable", "reasoning": res.na[c["id"]], "by": f"detector:{det_name}",
                                          "evidence": [evidence("absence", note=f"{res.na[c['id']]} Scope: {res.coverage or 'repository'}", source=f"detector:{det_name}")]}
                entry["evidence"] = entry["applicability"]["evidence"]
                state, conf, reasoning = "NOT APPLICABLE", "medium", res.na[c["id"]]
            elif c["id"] in res.inconclusive and not mine:
                reasoning = f"Detector scope incomplete: {res.inconclusive[c['id']]}"
            elif res.status in ("blocked", "error"):
                state, reasoning = "BLOCKED", f"Detector '{det_name}' {res.status}: {res.reason}"
            elif mine:
                state, conf, sev = "ISSUE FOUND", _best_confidence(mine), _worst_severity(c, mine)
                reasoning = _synthesize_detector_reasoning(c, mine, res)
            elif c["method"] == "detector" and (c.get("pass_on_clean") or any(o.get("satisfies") for o in obs)):
                satisfied = any(o.get("satisfies") for o in obs)
                state, conf = "PASS", "high" if satisfied else "medium"
                reasoning = (f"Acceptance met by observed evidence. " if satisfied else "No matches within detector scope. ") + f"Scope: {res.coverage}."
                entry["evidence"].append(evidence("detector", note=f"Scope: {res.coverage}", source=f"detector:{det_name}"))
            else:
                reasoning = f"Detector found no problems in scope ({res.coverage}) but this check needs judgement."
        if state == "UNVERIFIED" and not reasoning:
            reasoning = "Agent-guided check: no deterministic detector can decide it; read the code against the acceptance criterion."
        if state == "UNVERIFIED" or (state == "ISSUE FOUND" and conf == "low"):
            entry["needs_review"] = True
            entry["review_hint"] = _review_hint(c, entry)
        if appl["status"] == "uncertain" and state in ("PASS", "ISSUE FOUND"):
            if state == "ISSUE FOUND":
                entry["suspected_severity"] = sev
            reasoning = f"Applicability unconfirmed, so no {state} is claimed yet. Detector result if it applies: {state}. {reasoning}"
            state, conf, sev = "UNVERIFIED", None, None
        if appl["status"] == "uncertain" and state not in ("NOT APPLICABLE",):
            entry["needs_review"] = True
            entry["review_hint"] = "Confirm applicability first. " + (entry["review_hint"] or _review_hint(c, entry))
        entry["provisional"] = {"state": state, "severity": sev if state == "ISSUE FOUND" else None,
                                "confidence": conf, "reasoning": reasoning, "by": "script"}
        checks_out.append(entry)

    accepted = _load_accepted(root)
    ledger = {
        "schema_version": "1",
        "audit": {"id": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"), "started_at": started, "finished_at": now_iso(),
                  "tool": "igotchu", "tool_version": TOOL_VERSION, "target": repo.root, "git": repo.git,
                  "focus": focus, "depth": depth, "online": bool(options.get("online")), "run_tests": bool(options.get("run_tests")),
                  "mode": "audit-only (no target files modified)"},
        "discovery": {"units": [{k: u[k] for k in ("path", "name", "kind", "languages", "package_managers", "commands", "source_files", "test_files")}
                                | {"technologies": {cat: [t["label"] + ("" if t["strength"] == "strong" else " (declared only)") for t in ts]
                                                    for cat, ts in u["technologies"].items()}} for u in disc["units"]],
                      "signals": {k: v["strength"] for k, v in disc["signals"].items()}, "monorepo": disc["monorepo"],
                      "conventions": disc["conventions"], "ci": disc["ci"]},
        "detectors": {n: {"status": r.status, "coverage": r.coverage, "reason": r.reason} for n, r in ctx._results.items()},
        "artifacts": {k: v for r in ctx._results.values() for k, v in r.artifacts.items()},
        "accepted_risks": accepted,
        "checks": checks_out,
        "verification_log": [],
    }
    if out_dir:
        write_json(os.path.join(out_dir, "ledger.json"), ledger)
        with open(os.path.join(out_dir, "review-queue.md"), "w", encoding="utf-8") as fh:
            fh.write(review_queue(ledger, depth))
    return ledger


def _review_hint(c: Dict, entry: Dict) -> str:
    where = ""
    if entry["findings"]:
        where = " Start at: " + ", ".join(f"{f['file']}:{f['line']}" for f in entry["findings"][:5]) + "."
    elif any(e.get("ref") for e in entry["evidence"]):
        where = " Start at: " + ", ".join(e["ref"] for e in entry["evidence"] if e.get("ref"))[:300] + "."
    return f"Collect: {c['evidence']} Accept when: {c['acceptance']}{where}"


def _load_accepted(root: str) -> List[Dict]:
    path = os.path.join(root, ".igotchu", "accepted-risks.json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, list) else data.get("accepted", [])
    except (OSError, ValueError):
        return []


_dimension = dimension


def _synthesize_detector_reasoning(c: Dict, mine: List[Dict], res) -> str:
    """Build a codebase-specific summary for detector-flagged findings rather than a count placeholder."""
    msgs: List[str] = []
    for f in mine:
        m = (f.get("message") or "").strip()
        if m and m not in msgs:
            msgs.append(m)
    locs: List[str] = []
    for f in mine:
        if f.get("file") and not f["file"].startswith("("):
            ref = f"{f['file']}:{f.get('line', 1)}"
            if ref not in locs:
                locs.append(ref)
    desc = (c.get("description") or "").strip()
    cov = f"Inspected: {res.coverage}." if getattr(res, "coverage", "") else ""
    if len(mine) == 1 and not locs:
        return " ".join(p for p in [f"{msgs[0]}.", desc, cov] if p)
    unique_files = {f["file"] for f in mine if f.get("file") and not f["file"].startswith("(")}
    msg_str = "; ".join(msgs[:2]) + (f" (+{len(msgs) - 2} more)" if len(msgs) > 2 else "")
    loc_str = ", ".join(locs[:3]) + (f" (+{len(locs) - 3} more)" if len(locs) > 3 else "")
    if len(mine) == 1 and loc_str:
        return " ".join(p for p in [f"{msg_str} at {loc_str}.", desc, cov] if p)
    scope = f"{len(mine)} occurrences across {len(unique_files) or 1} file(s)"
    return " ".join(p for p in [f"{scope}: {msg_str}" + (f" (e.g. {loc_str})." if loc_str else "."), desc, cov] if p)


def _interleave_tier(tier_items: List[Dict], sort_key) -> List[Dict]:
    """Round-robin interleave checks across dimensions within severity bands inside a tier."""
    # Group by severity priority first (blocker before major, etc.) so critical urgency stays intact,
    # then round-robin across dimensions within each severity band.
    by_sev: Dict[str, List[Dict]] = {}
    for c in tier_items:
        by_sev.setdefault(c["catalog_severity"], []).append(c)
    out: List[Dict] = []
    for sev in SEVERITY_ORDER:
        sev_items = by_sev.get(sev)
        if not sev_items:
            continue
        buckets: Dict[str, List[Dict]] = {}
        for c in sev_items:
            buckets.setdefault(_dimension(c), []).append(c)
        for b in buckets.values():
            b.sort(key=sort_key)
        ordered_dims = [d for d in DIMENSION_ORDER if d in buckets] + [d for d in buckets if d not in DIMENSION_ORDER]
        idx = 0
        while True:
            added = False
            for d in ordered_dims:
                if idx < len(buckets[d]):
                    out.append(buckets[d][idx])
                    added = True
            if not added:
                break
            idx += 1
    return out


def review_queue(ledger: Dict, depth: str = "standard") -> str:
    """Markdown worklist of checks needing agent judgement, balanced across production dimensions."""
    items = [c for c in ledger["checks"] if c["needs_review"]]
    if depth != "hard":
        items = [c for c in items if c["requirement"] != "optional"]
    req_rank = {"mandatory": 0, "conditional": 1, "recommended": 2, "optional": 3}

    def _tier(c: Dict) -> int:
        sev = c["catalog_severity"]
        dim = _dimension(c)
        if sev == "blocker" or (sev == "major" and c["requirement"] == "mandatory"):
            return 0
        if sev == "major" or dim in ("Architecture, Scalability & Performance", "Frontend & UX", "SEO & Discoverability", "AI & ML"):
            return 1
        return 2

    def _within_tier_key(c: Dict):
        return (SEVERITY_ORDER.index(c["catalog_severity"]), req_rank[c["requirement"]], c["id"])

    by_tier: Dict[int, List[Dict]] = {0: [], 1: [], 2: []}
    for c in items:
        by_tier[_tier(c)].append(c)
    items = [c for t in (0, 1, 2) for c in _interleave_tier(by_tier[t], _within_tier_key)]

    dim_counts: Dict[str, int] = {}
    for c in items:
        d = _dimension(c)
        dim_counts[d] = dim_counts.get(d, 0) + 1

    out = [f"# Review queue — {len(items)} checks need judgement", "",
           "Cover all applicable dimensions below, not only security blockers. Read the cited code (do not trust detector text alone), then record each result:",
           "", "| Dimension | Checks in queue |", "|---|---|"]
    for d, cnt in sorted(dim_counts.items()):
        out.append(f"| {d} | {cnt} |")
    out += ["", "```", "python3 <SKILL_DIR>/scripts/igc.py record <ledger.json> --check <ID> --state PASS|ISSUE|NA|UNVERIFIED \\",
            "  --reasoning '<Classify as Genuine Issue or Meaningful Improvement; state practical impact and why it matters>' \\",
            "  --evidence 'path/to/file.ts:42::what this line shows' [--evidence ...] [--severity major --confidence high --kind issue|improvement]", "```", "",
            "Rules: PASS needs evidence that meets the acceptance criterion; NA needs evidence that the condition is absent; "
            "exclude low-value style nitpicks and intentional configurable defaults; if you cannot tell, leave it UNVERIFIED.", ""]

    tier_titles = {
        0: "## Tier 1: Critical Risks (Blockers & Mandatory High-Stakes Checks)",
        1: "## Tier 2: High-Impact Production Readiness (Performance, Scalability, Architecture, UX, SEO & Reliability)",
        2: "## Tier 3: Additional Refinements & Maintainability",
    }
    current_tier = None
    for c in items:
        t = _tier(c)
        if t != current_tier:
            current_tier = t
            out.append(tier_titles[t])
            out.append("")
        p = c["provisional"]
        out.append(f"### {c['id']} — {c['title']}  [{c['catalog_severity']}, {c['requirement']}, {_dimension(c)}]")
        out.append(f"- Provisional: {p['state']}" + (f" (confidence {p['confidence']})" if p.get("confidence") else "") + f" — {p['reasoning']}")
        if c["applicability"]["status"] == "uncertain":
            out.append(f"- Applicability uncertain: {c['applicability']['reasoning']}")
        out.append(f"- {c['review_hint']}")
        for f in c["findings"][:8]:
            out.append(f"  - finding #{f['id']} {f['file']}:{f['line']} [{f['confidence']}] {f['message']}")
        if c["id"] == "BE-AUTHZ-001":
            idr = [r for r in ledger["artifacts"].get("routes", []) if r.get("has_id_param")]
            for r in idr[:20]:
                out.append(f"  - route {r['method']} {r['path']} at {r['file']}:{r['line']} (auth: {r['auth']})")
        out.append("")
    return "\n".join(out)
