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
    """Decide applies / uncertain / not_applicable from discovery signals, with evidence."""
    sigs = check["applies"]["signals"]
    if "any" in sigs:
        return {"status": "applies", "reasoning": "Applies to every project.", "evidence": [], "by": "script"}
    found = {s: discovery["signals"].get(s) for s in sigs}
    strong = {s: v for s, v in found.items() if v and v["strength"] == "strong"}
    weak = {s: v for s, v in found.items() if v and v["strength"] == "weak"}
    if strong:
        evs = [e for v in strong.values() for e in v["evidence"][:2]]
        return {"status": "applies", "reasoning": f"Observed signal(s): {', '.join(sorted(strong))}. Condition: {check['applies']['when']}",
                "evidence": evs[:4], "by": "script"}
    if weak:
        evs = [e for v in weak.values() for e in v["evidence"][:2]]
        return {"status": "uncertain",
                "reasoning": f"Only weak indicators for {', '.join(sorted(weak))} (declared dependency / env name without observed usage). "
                             f"Confirm whether this applies: {check['applies']['when']}",
                "evidence": evs[:4], "by": "script"}
    searched = [evidence("absence", note=f"Signal '{s}' not found. Searched: {SIGNAL_INDICATORS.get(s, 'discovery indicators')}", source="discover")
                for s in sigs]
    return {"status": "not_applicable",
            "reasoning": f"No indicator of {' / '.join(sigs)} in the repository. Condition for applicability: {check['applies']['when']}",
            "evidence": searched, "by": "script"}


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


def in_focus(check: Dict, focus: str) -> bool:
    if focus == "all":
        return True
    if focus == "security":
        return check["category"] in ("security", "supply-chain", "compliance", "ai-safety") or check["domain"] in ("security", "supply-chain")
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
        unknown = [s for s in c.get("applies", {}).get("signals", []) if s not in SIGNAL_INDICATORS and s not in ("any", "code", "postgres")]
        if unknown:
            errors.append(f"{c.get('id')}: unknown signals {unknown}")
    return errors
