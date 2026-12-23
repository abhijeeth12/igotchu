"""Check catalog loading and applicability evaluation."""
from __future__ import annotations

import glob
import json
import os
from typing import Dict, List, Optional

from .discover import SIGNAL_INDICATORS
from .util import evidence, skill_dir

REQUIREMENT_ORDER = ["mandatory", "conditional", "recommended", "optional"]
SEVERITY_ORDER = ["blocker", "major", "minor", "info"]
STATES = ["PASS", "ISSUE FOUND", "UNVERIFIED", "NOT APPLICABLE", "BLOCKED"]
CONFIDENCE = ["high", "medium", "low"]


def load_catalog(path: Optional[str] = None) -> List[Dict]:
    base = path or os.path.join(skill_dir(), "checks")
    checks = []
    for f in sorted(glob.glob(os.path.join(base, "*.json"))):
        with open(f, encoding="utf-8") as fh:
            data = json.load(fh)
        for c in data["checks"]:
            c.setdefault("domain", data["domain"])
            c.setdefault("pass_on_clean", False)
            c["applies"].setdefault("na_policy", "auto")
            c["_file"] = os.path.basename(f)
            checks.append(c)
    return checks


def catalog_index(checks: List[Dict]) -> Dict[str, Dict]:
    return {c["id"]: c for c in checks}


def evaluate_applicability(check: Dict, discovery: Dict) -> Dict:
    """Decide applies / uncertain / not_applicable from discovery signals, with evidence.

    Supports:
      - exclude_signals: any strong exclusion signal => not_applicable
      - all_signals: AND-combined signals (any missing => not_applicable, all present & any weak => uncertain)
      - signals: OR-combined signals ('any' => matches, any strong => applies, else weak => uncertain, none => not_applicable)
    """
    applies = check["applies"]
    sigs = applies["signals"]
    all_sigs = applies.get("all_signals") or []
    excl_sigs = applies.get("exclude_signals") or []
    disc_signals = discovery.get("signals", {})

    # 1. Exclusion signals take precedence when observed strongly.
    strong_excl = {s: disc_signals.get(s) for s in excl_sigs if (disc_signals.get(s) or {}).get("strength") == "strong"}
    if strong_excl:
        evs = [e for v in strong_excl.values() for e in v["evidence"][:2]]
        return {
            "status": "not_applicable",
            "reasoning": f"Excluded by observed signal(s): {', '.join(sorted(strong_excl))}. Condition: {applies['when']}",
            "evidence": evs[:4],
            "by": "script",
        }

    # 2. AND-combined required signals (all_signals).
    all_strong_evs: List[Dict] = []
    all_weak_evs: List[Dict] = []
    all_weak_names: List[str] = []
    if all_sigs:
        missing_all = [s for s in all_sigs if s not in disc_signals]
        if missing_all:
            searched = [
                evidence("absence", note=f"Required signal '{s}' not found. Searched: {SIGNAL_INDICATORS.get(s, 'discovery indicators')}", source="discover")
                for s in missing_all
            ]
            return {
                "status": "not_applicable",
                "reasoning": f"Missing required signal(s) {' & '.join(missing_all)} (requires all of {', '.join(all_sigs)}). Condition for applicability: {applies['when']}",
                "evidence": searched,
                "by": "script",
            }
        for s in all_sigs:
            v = disc_signals[s]
            if v.get("strength") == "strong":
                all_strong_evs.extend(v.get("evidence", [])[:2])
            else:
                all_weak_names.append(s)
                all_weak_evs.extend(v.get("evidence", [])[:2])

    # 3. OR-combined signals (signals).
    if "any" in sigs:
        if all_weak_names:
            return {
                "status": "uncertain",
                "reasoning": f"Only weak indicators for {', '.join(sorted(all_weak_names))} (declared dependency / env name without observed usage). Confirm whether this applies: {applies['when']}",
                "evidence": (all_weak_evs + all_strong_evs)[:4],
                "by": "script",
            }
        if all_sigs:
            return {
                "status": "applies",
                "reasoning": f"Observed required signal(s): {', '.join(sorted(all_sigs))}. Condition: {applies['when']}",
                "evidence": all_strong_evs[:4],
                "by": "script",
            }
        return {"status": "applies", "reasoning": "Applies to every project.", "evidence": [], "by": "script"}

    found = {s: disc_signals.get(s) for s in sigs}
    strong = {s: v for s, v in found.items() if v and v["strength"] == "strong"}
    weak = {s: v for s, v in found.items() if v and v["strength"] == "weak"}
    if not strong and not weak:
        searched = [
            evidence("absence", note=f"Signal '{s}' not found. Searched: {SIGNAL_INDICATORS.get(s, 'discovery indicators')}", source="discover")
            for s in sigs
        ]
        return {
            "status": "not_applicable",
            "reasoning": f"No indicator of {' / '.join(sigs)} in the repository. Condition for applicability: {applies['when']}",
            "evidence": searched,
            "by": "script",
        }
    if all_weak_names or not strong:
        weak_names = sorted(set(all_weak_names) | (set(weak) if not strong else set()))
        evs = (all_weak_evs if all_weak_names else []) + [e for v in weak.values() for e in v["evidence"][:2]] + all_strong_evs
        return {
            "status": "uncertain",
            "reasoning": f"Only weak indicators for {', '.join(weak_names)} (declared dependency / env name without observed usage). Confirm whether this applies: {applies['when']}",
            "evidence": evs[:4],
            "by": "script",
        }

    evs = all_strong_evs + [e for v in strong.values() for e in v["evidence"][:2]]
    obs_names = sorted(set(all_sigs) | set(strong))
    return {
        "status": "applies",
        "reasoning": f"Observed signal(s): {', '.join(obs_names)}. Condition: {applies['when']}",
        "evidence": evs[:4],
        "by": "script",
    }


def requires_na_confirmation(check: Dict) -> bool:
    return (check["applies"].get("na_policy") == "confirm" and check["requirement"] == "mandatory"
            and check["severity"] in ("blocker", "major"))


DIMENSION_ORDER = [
    "Security & Safety",
    "Reliability & Data",
    "Architecture, Scalability & Performance",
    "Frontend & UX",
    "SEO & Discoverability",
    "AI & ML",
    "Testing, Maintainability & Operations",
]


def dimension(check: Dict) -> str:
    """Map a check to its primary engineering dimension."""
    if check.get("domain") == "ai-ml":
        return "AI & ML"
    cat = check.get("category", "")
    if cat in ("security", "supply-chain", "compliance", "ai-safety"):
        return "Security & Safety"
    if cat in ("reliability", "data-integrity"):
        return "Reliability & Data"
    if cat in ("architecture", "scalability", "performance"):
        return "Architecture, Scalability & Performance"
    if cat in ("ux", "accessibility"):
        return "Frontend & UX"
    if cat == "seo":
        return "SEO & Discoverability"
    return "Testing, Maintainability & Operations"


SEO_FOCUS_FRONTEND_CHECKS = {
    "FE-A11Y-001", "FE-A11Y-002", "FE-PERF-001", "FE-PERF-002",
    "FE-ROUTE-001", "FE-HYDR-001", "FE-UX-002",
}
SECURITY_FOCUS_INFRA_CHECKS = {"INF-TF-004"}


def in_focus(check: Dict, focus: str) -> bool:
    if focus == "all":
        return True
    if focus == "security":
        return (
            check["category"] in ("security", "supply-chain", "compliance", "ai-safety")
            or check["domain"] in ("security", "supply-chain")
            or check["id"] in SECURITY_FOCUS_INFRA_CHECKS
        )
    if focus == "seo":
        return (
            check["domain"] == "content-seo"
            or check["category"] == "seo"
            or check["id"] in SEO_FOCUS_FRONTEND_CHECKS
        )
    if focus == "release":
        if check["requirement"] == "mandatory" or check["domain"] in ("operations", "infrastructure", "data"):
            return True
        if check["requirement"] != "optional" and (
            check["domain"] == "ai-ml"
            or check["category"] in ("reliability", "operability", "testing", "architecture", "scalability", "performance", "ux", "accessibility", "seo")
        ):
            return True
        return False
    return check["domain"] == focus or check["category"] == focus


def validate_catalog(checks: List[Dict]) -> List[str]:
    errors = []
    seen = set()
    required = ["id", "title", "domain", "category", "description", "applies", "requirement", "evidence_category", "evidence",
                "method", "acceptance", "severity", "references", "limitations", "status"]
    for c in checks:
        for k in required:
            if k not in c:
                errors.append(f"{c.get('id', '?')}: missing field '{k}'")
        if c.get("id") in seen:
            errors.append(f"{c['id']}: duplicate id")
        seen.add(c.get("id"))
        if c.get("requirement") not in REQUIREMENT_ORDER:
            errors.append(f"{c.get('id')}: bad requirement {c.get('requirement')}")
        if c.get("severity") not in SEVERITY_ORDER:
            errors.append(f"{c.get('id')}: bad severity {c.get('severity')}")
        if c.get("evidence_category") not in ("A", "B", "C"):
            errors.append(f"{c.get('id')}: bad evidence_category")
        if c.get("method") not in ("detector", "detector+agent", "agent", "runtime", "external"):
            errors.append(f"{c.get('id')}: bad method {c.get('method')}")
        if c.get("method") in ("detector", "detector+agent") and not c.get("detector"):
            errors.append(f"{c.get('id')}: method {c['method']} requires a detector")
        if c.get("evidence_category") == "B" and c.get("method") != "runtime":
            errors.append(f"{c.get('id')}: Part B checks must use method 'runtime'")
        if c.get("evidence_category") == "C" and c.get("method") != "external":
            errors.append(f"{c.get('id')}: Part C checks must use method 'external'")
        if c.get("status") not in ("implemented", "agent-guided", "designed"):
            errors.append(f"{c.get('id')}: bad status")
        if not c.get("references"):
            errors.append(f"{c.get('id')}: needs at least one reference")
        applies = c.get("applies", {})
        allowed_sigs = set(SIGNAL_INDICATORS) | {"any", "code", "postgres"}
        unknown = [s for s in (applies.get("signals", []) + applies.get("all_signals", [])) if s not in allowed_sigs]
        if unknown:
            errors.append(f"{c.get('id')}: unknown signals {unknown}")
        unknown_excl = [s for s in applies.get("exclude_signals", []) if s not in SIGNAL_INDICATORS and s not in ("code", "postgres")]
        if unknown_excl:
            errors.append(f"{c.get('id')}: unknown exclude_signals {unknown_excl}")
    return errors
