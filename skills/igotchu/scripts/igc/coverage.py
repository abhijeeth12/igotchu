"""Bidirectional completeness analyzer.

Verifies:
1. Requirement-to-Component coverage: Every applicable production requirement
   maps to concrete implementation files, configurations, or tests.
2. Component-to-Requirement coverage: Every discovered repository component
   (routes, schemas, background workers, third-party integrations, CI workflows)
   has been evaluated against applicable production standards.
"""
from __future__ import annotations

import os
from collections import defaultdict
from typing import Any, Dict, List, Optional, Set

from .catalog import in_focus, load_catalog
from .discover import discover
from .util import Repo, is_fixture_path, is_test_path, read_json


def analyze_coverage(repo_root: str, ledger: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Perform bidirectional coverage analysis between catalog requirements and codebase components."""
    disc = ledger["discovery"] if (ledger and isinstance(ledger.get("discovery"), dict) and ledger["discovery"].get("units") is not None) else discover(repo_root)
    repo = Repo(repo_root)
    catalog = load_catalog()

    # Discover concrete components in the codebase
    components: Dict[str, List[Dict[str, Any]]] = {
        "routes": [],
        "schemas": [],
        "migrations": [],
        "ci_workflows": [],
        "background_jobs": [],
        "external_clients": [],
    }

    units = disc.get("units", [])

    def _unit_for(path: str) -> str:
        best_prefix = ""
        best_name = units[0]["name"] if units else "repo"
        for u in units:
            up = (u.get("path") or ".").strip("./")
            if up and (path == up or path.startswith(up + "/")) and len(up) > len(best_prefix):
                best_prefix = up
                best_name = u["name"]
            elif not up and not best_prefix:
                best_name = u["name"]
        return best_name

    # Single-pass component discovery attributed to the narrowest owning unit
    for f in repo.files:
        if is_fixture_path(f):
            continue
        unit_name = _unit_for(f)
        low = f.lower()
        # Express / Koa / Fastify / Next.js / FastAPI / Flask routes
        if not is_test_path(f) and any(part in low for part in ("route", "routes", "api", "controller", "endpoints")):
            if f.endswith((".js", ".ts", ".py", ".go")):
                components["routes"].append({"file": f, "unit": unit_name})
        # Database schemas & models
        if not is_test_path(f) and (any(part in low for part in ("model", "models", "schema", "entity", "entities")) or f.endswith(".prisma")):
            if f.endswith((".prisma", ".sql", ".py", ".ts", ".js")):
                components["schemas"].append({"file": f, "unit": unit_name})
        # Migrations
        if "migration" in low or "alembic" in low:
            components["migrations"].append({"file": f, "unit": unit_name})
        # CI workflows
        if f.startswith(".github/workflows/") and f.endswith((".yml", ".yaml")):
            components["ci_workflows"].append({"file": f, "unit": unit_name})
        # Background jobs
        if not is_test_path(f) and any(part in low for part in ("worker", "job", "queue", "celery", "task")):
            if f.endswith((".py", ".ts", ".js", ".go")):
                components["background_jobs"].append({"file": f, "unit": unit_name})

    # If ledger is given, map evidence to checks and components
    inspected_files: Set[str] = set()
    requirement_coverage: Dict[str, Dict[str, Any]] = {}
    check_status: Dict[str, str] = {}

    if ledger:
        for c in ledger.get("checks", []):
            cid = c["id"]
            final_st = (c.get("final") or {}).get("state") or (c.get("provisional") or {}).get("state") or "UNVERIFIED"
            check_status[cid] = final_st
            ev_files = []
            for ev in c.get("evidence", []):
                ref = ev.get("ref", "")
                if ref and not ref.startswith("("):
                    p = ref.split(":")[0]
                    inspected_files.add(p)
                    ev_files.append(p)
            for f in c.get("findings", []):
                file_p = f.get("file", "")
                if file_p and not file_p.startswith("("):
                    inspected_files.add(file_p)
                    ev_files.append(file_p)

            requirement_coverage[cid] = {
                "title": c["title"],
                "domain": c.get("domain", ""),
                "state": final_st,
                "inspected_files": list(set(ev_files)),
                "covered": bool(ev_files) or final_st in ("PASS", "NOT APPLICABLE"),
            }

    # Evaluate component coverage
    component_coverage: Dict[str, Any] = {}
    uncovered_components: Dict[str, List[str]] = defaultdict(list)

    for kind, items in components.items():
        total = len(items)
        covered_count = 0
        for item in items:
            f = item["file"]
            if f in inspected_files:
                covered_count += 1
            else:
                uncovered_components[kind].append(f)
        component_coverage[kind] = {
            "total": total,
            "inspected": covered_count,
            "coverage_pct": (covered_count / total * 100) if total > 0 else 100.0,
        }

    # Identify unknown-unknown risk areas
    blind_spots: List[str] = []
    if components["routes"] and component_coverage["routes"]["coverage_pct"] < 50.0:
        blind_spots.append(f"{len(uncovered_components['routes'])} routes have not been directly inspected for authorization, rate-limiting, or input validation.")
    if components["schemas"] and component_coverage["schemas"]["coverage_pct"] < 50.0:
        blind_spots.append(f"{len(uncovered_components['schemas'])} data models have not been evaluated for integrity constraints, PII classification, or indexing.")
    if components["ci_workflows"] and component_coverage["ci_workflows"]["coverage_pct"] == 0:
        blind_spots.append("No CI/CD workflows have been evaluated for secret leaking or third-party action pinning.")

    return {
        "repository_components": {k: len(v) for k, v in components.items()},
        "component_coverage": component_coverage,
        "uncovered_components": dict(uncovered_components),
        "requirement_coverage_summary": {
            "total_checks": len(requirement_coverage),
            "covered_checks": sum(1 for r in requirement_coverage.values() if r["covered"]),
        } if ledger else None,
        "blind_spots": blind_spots,
    }


def render_coverage_summary(coverage_data: Dict[str, Any]) -> str:
    """Render markdown summary of bidirectional coverage analysis."""
    lines = [
        "### Bidirectional Coverage Analysis",
        "",
        "| Component Category | Total Discovered | Inspected in Audit | Coverage % |",
        "|---|---|---|---|",
    ]
    for cat, stats in coverage_data["component_coverage"].items():
        pct = stats["coverage_pct"]
        bar = "[HIGH]" if pct >= 80 else ("[MED]" if pct >= 40 else "[LOW]")
        lines.append(f"| {cat.replace('_', ' ').capitalize()} | {stats['total']} | {stats['inspected']} | {bar} {pct:.1f}% |")

    if coverage_data.get("blind_spots"):
        lines.extend(["", "#### Potential Coverage Blind Spots", ""])
        for spot in coverage_data["blind_spots"]:
            lines.append(f"- (!) {spot}")

    return "\n".join(lines)
