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
import re
from collections import defaultdict
from typing import Any, Dict, List, Optional, Set

from .catalog import in_focus, load_catalog
from .discover import MIGRATION_PATH_RE, SCHEMA_FILE_RE, discover, is_path_in_public_seo_scope, is_unit_doc_artifact
from .util import Repo, is_agent_meta_path, is_error_template, is_fixture_path, is_generated_or_doc_html, is_test_path, is_unimported_example, read_json

_ROUTE_SEG_RE = re.compile(
    r"(?:^|/)(?:routes?|controllers?|endpoints?|pages/api|app/api)(?:/|$)"
    r"|(?:^|/)(?:src/)?app/(?:.+/)?(?:route|page)\.(?:js|jsx|ts|tsx)$"
    r"|(?:^|/)(?:src/)?pages/(?!_app\.|_document\.|_error\.|components/).+\.(?:js|jsx|ts|tsx)$"
    r"|(?:^|/)(?:routers?|views|api/routes|handlers?)/[^/]+\.py$"
    r"|(?:^|/)server/router/(?:.+/)?[^/]+\.go$"
    r"|(?:^|/)(?:handlers?|rpc|grpc|connect)/[^/]+\.go$"
    r"|_service\.go$",
    re.I,
)
_SCHEMA_SEG_RE = re.compile(
    r"(?:^|/)(?:prisma|drizzle|db|database|models?|schemas?|entities)(?:/|$)"
    r"|(?:^|/)(?:schema|models)\.(?:prisma|sql|py|ts|js|rb)$"
    r"|\.(?:schema|entity|model)\.(?:ts|js|py)$",
    re.I,
)
_JOB_SEG_RE = re.compile(
    r"(?:^|/)(?:workers?|jobs?|queues?|crons?|celery|bullmq?|inngest|trigger)(?:/|$)"
    r"|(?:^|/)(?:worker|job|queue|cron|celery|bull|inngest|tasks)[._-][^/]+\.(?:py|ts|js|mjs|go|rb)$"
    r"|(?:^|/)[^/]+[._-](?:worker|workers|job|jobs|queue|cron)\.(?:py|ts|js|mjs|go|rb)$"
    r"|(?:^|/)tasks\.py$",
    re.I,
)
_SEO_SURFACE_RE = re.compile(
    r"(?:^|/)(?:public/|static/)?(?:robots\.txt|sitemap[^/]*\.xml)$"
    r"|(?:^|/)(?:src/)?app/(?:robots|sitemap|layout)\.(?:t|j)sx?$"
    r"|robots\.txt\.(?:t|j)s$|sitemap\.xml\.(?:t|j)s$|next-sitemap\.config"
    r"|(?:^|/)(?:src/)?(?:app|pages)/(?:.+/)?page\.(?:t|j)sx?$"
    r"|(?:^|/)(?:src/)?pages/(?!api/|_app\.|_document\.|_error\.).+\.(?:t|j)sx?$"
    r"|(?:^|/)(?:src/)?pages/(?!api/).+\.(?:astro|vue)$"
    r"|(?:^|/)(?:src/)?routes/(?!api/).*\+page\.svelte$",
    re.I,
)
_PRIVATE_SEO_SEG_RE = re.compile(
    r"(?:^|/)(?:admin|dashboard|app|account|settings|billing|auth|login|signin|sign-in|signup|sign-up|portal|internal)(?:/|$)",
    re.I,
)


def _signal_strength(sigs: Dict[str, Any], name: str) -> str:
    """Normalize signal strength across raw discover() dicts and serialized ledger strings."""
    val = sigs.get(name)
    if isinstance(val, dict):
        return str(val.get("strength") or "")
    if isinstance(val, str):
        return val
    return ""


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
    sigs = disc.get("signals") or {}
    content_strong = _signal_strength(sigs, "content_site") == "strong"
    noindex_strong = _signal_strength(sigs, "noindex_app") == "strong"
    seo_active = content_strong and not noindex_strong
    if seo_active:
        components["seo_surface"] = []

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

    # Reuse route inventory captured by the audit ledger when available to avoid rescanning large monorepos.
    seen_routes: Set[str] = set()
    has_next = any(
        t.get("name") == "next" or "next.js" in str(t).lower()
        for u in units for ts in (u.get("technologies") or {}).values() for t in ts
        if isinstance(t, dict)
    ) or any(
        "next.js" in str(t).lower()
        for u in units for ts in (u.get("technologies") or {}).values() for t in ts
        if isinstance(t, str)
    )
    ledger_routes = ((ledger or {}).get("artifacts") or {}).get("routes") if isinstance(ledger, dict) else None
    if isinstance(ledger_routes, list):
        for r in ledger_routes:
            rf = r.get("file", "")
            if rf and rf not in seen_routes and not is_agent_meta_path(rf) and not is_unimported_example(repo, rf):
                seen_routes.add(rf)
                components["routes"].append({"file": rf, "unit": _unit_for(rf)})
    else:
        try:
            from .detectors import Ctx, _route_inventory
            for r in _route_inventory(Ctx(repo, disc)):
                rf = r.get("file", "")
                if rf and rf not in seen_routes:
                    seen_routes.add(rf)
                    components["routes"].append({"file": rf, "unit": _unit_for(rf)})
        except (ImportError, OSError, ValueError):  # intentional: route inventory optional if detector cannot parse target
            pass

    # Single-pass component discovery attributed to the narrowest owning unit
    for f in repo.files:
        if is_agent_meta_path(f) or is_fixture_path(f) or is_unimported_example(repo, f) or is_unit_doc_artifact(f, disc):
            continue
        unit_name = _unit_for(f)
        # Express / Koa / Fastify / Next.js App Router & Pages Router / Server Actions / FastAPI / Flask routes
        if not is_test_path(f) and f not in seen_routes and f.endswith((".js", ".jsx", ".ts", ".tsx", ".py", ".go")):
            matched_route = bool(_ROUTE_SEG_RE.search(f))
            if not matched_route and has_next and f.endswith((".ts", ".tsx", ".js", ".jsx")):
                head = repo.read_head(f, 512)
                if "use server" in head and re.search(r"""^\s*['"]use server['"]""", head, re.M):
                    matched_route = True
            if matched_route:
                seen_routes.add(f)
                components["routes"].append({"file": f, "unit": unit_name})
        # Migrations (strict extensions only; exclude blog PNGs, docs, and agent skills)
        is_mig = f.endswith((".sql", ".py", ".ts", ".js", ".mjs", ".rb")) and (
            MIGRATION_PATH_RE.search(f)
            or re.search(r"(?:^|/)(?:migrations?|alembic/versions?|db/migrate)/\d+[^/]*\.(?:sql|py|ts|js|mjs|rb)$|(?:^|/)V\d+(?:_\d+)*__[^/]+\.sql$", f, re.I)
            or re.search(r"/migrations/\d{4}_[^/]+\.py$", f)
        )
        if is_mig:
            components["migrations"].append({"file": f, "unit": unit_name})
        # Database schemas & models (exclude migration files and non-code assets)
        if not is_test_path(f) and not is_mig and f.endswith((".prisma", ".sql", ".py", ".ts", ".js", ".rb")):
            if f.endswith(".prisma") or (
                not re.search(r"(?:^|/)(?:ui|components|icons?|docs?|experiments?|evals?|migrations?)/", f, re.I)
                and (SCHEMA_FILE_RE.search(f) or _SCHEMA_SEG_RE.search(f))
            ):
                components["schemas"].append({"file": f, "unit": unit_name})
        # CI workflows
        if f.startswith(".github/workflows/") and f.endswith((".yml", ".yaml")):
            components["ci_workflows"].append({"file": f, "unit": unit_name})
        # Background jobs
        if not is_test_path(f) and f.endswith((".py", ".ts", ".js", ".mjs", ".go", ".rb")):
            if not re.search(r"(?:^|/)(?:ui|components|views|evals?)/", f, re.I) and _JOB_SEG_RE.search(f):
                components["background_jobs"].append({"file": f, "unit": unit_name})
        # Public SEO templates & artifacts (tracked strictly within authoritative public SEO scope)
        if seo_active and not is_test_path(f) and is_path_in_public_seo_scope(f, disc):
            sub_seo = re.sub(r"^(?:.*?/)?(?:src/)?(?:app|pages|routes)/", "", f)
            is_html_page = (
                f.endswith((".html", ".htm"))
                and not is_error_template(f)
                and not is_generated_or_doc_html(f)
                and not _PRIVATE_SEO_SEG_RE.search(sub_seo)
            )
            if (is_html_page or (_SEO_SURFACE_RE.search(f) and not _PRIVATE_SEO_SEG_RE.search(sub_seo))) and not is_error_template(f):
                components["seo_surface"].append({"file": f, "unit": unit_name})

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

    # Identify unknown-unknown risk areas & queue/verification gaps
    blind_spots: List[str] = []
    comp_stats = None
    if ledger:
        from .verify import audit_completeness
        comp_stats = audit_completeness(ledger)
        if comp_stats["queue_remaining"] > 0:
            blind_spots.append(
                f"{comp_stats['queue_remaining']} non-optional review-queue check(s) remain untouched "
                f"({comp_stats['queue_remaining_mandatory']} mandatory UNVERIFIED; queue closure {comp_stats['queue_closure_pct']:.1f}%)."
            )
        if comp_stats["challenge_open"] > 0:
            blind_spots.append(
                f"{comp_stats['challenge_open']} high-stakes claim(s) in challenge.md remain unverified by an independent verifier."
            )
    if components["routes"] and component_coverage["routes"]["coverage_pct"] < 50.0:
        blind_spots.append(f"{len(uncovered_components['routes'])} routes have not been directly inspected for authorization, rate-limiting, or input validation.")
    if components["schemas"] and component_coverage["schemas"]["coverage_pct"] < 50.0:
        blind_spots.append(f"{len(uncovered_components['schemas'])} data models have not been evaluated for integrity constraints, PII classification, or indexing.")
    if components["ci_workflows"] and component_coverage["ci_workflows"]["coverage_pct"] == 0:
        blind_spots.append("No CI/CD workflows have been evaluated for secret leaking or third-party action pinning.")
    if seo_active and components.get("seo_surface") and component_coverage["seo_surface"]["coverage_pct"] < 50.0:
        blind_spots.append(
            f"{len(uncovered_components['seo_surface'])} public SEO artifact(s)/template(s) have not been directly inspected for crawlability, metadata, or canonicals."
        )

    return {
        "repository_components": {k: len(v) for k, v in components.items()},
        "component_coverage": component_coverage,
        "uncovered_components": dict(uncovered_components),
        "requirement_coverage_summary": {
            "total_checks": len(requirement_coverage),
            "covered_checks": sum(1 for r in requirement_coverage.values() if r["covered"]),
        } if ledger else None,
        "audit_completeness": comp_stats,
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

    comp = coverage_data.get("audit_completeness")
    if comp:
        lines.extend([
            "",
            f"- **Review-Queue Closure**: {comp['queue_recorded']}/{comp['queue_total']} ({comp['queue_closure_pct']:.1f}%) · Remaining unreviewed: {comp['queue_remaining']} ({comp['queue_remaining_mandatory']} mandatory)",
            f"- **Blind Adversarial Verification**: {comp['challenge_verified']}/{comp['challenge_total']} challenged claim(s) independently verified · Remaining open in `challenge.md`: {comp['challenge_open']}",
        ])

    if coverage_data.get("blind_spots"):
        lines.extend(["", "#### Potential Coverage Blind Spots", ""])
        for spot in coverage_data["blind_spots"]:
            lines.append(f"- (!) {spot}")

    return "\n".join(lines)
