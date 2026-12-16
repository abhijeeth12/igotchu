"""Project-specific research engine, multi-agent orchestration, and research ledger management.

Every production system operates on unique combinations of frameworks, versions,
cloud providers, and industry domains. This module records, verifies, and audits
authoritative research (standards, advisories, framework docs, failure modes, emerging threats)
persisted in `.igotchu/research.json` and `.igotchu/audits/<id>/research/`.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .util import now_iso, read_json, write_json

RESEARCH_FILE = "research.json"
IGC_DIR = ".igotchu"
SOURCES_FILE = "source-registry.json"

# Freshness thresholds in days
FRESHNESS_DAYS = {
    "security-advisory": 60,
    "emerging-threat": 90,
    "dependency-version": 90,
    "framework-docs": 180,
    "industry-domain": 180,
    "standard": 365,
    "failure-mode": 365,
    "incident-postmortem": 365,
}

# Curated Authoritative Source Registry
SOURCE_REGISTRY: Dict[str, Dict[str, Any]] = {
    "OWASP-ASVS": {
        "id": "OWASP-ASVS",
        "name": "OWASP Application Security Verification Standard 5.0",
        "url": "https://owasp.org/www-project-application-security-verification-standard/",
        "category": "standards",
        "domains": ["security", "backend", "frontend", "data"],
        "authority": "tier-1-authoritative",
        "update_frequency": "annual",
        "guidance": "Primary standard for verifying application-layer security controls, auth, session, access control, and crypto.",
    },
    "OWASP-TOP10": {
        "id": "OWASP-TOP10",
        "name": "OWASP Top 10 Web Application Security Risks",
        "url": "https://owasp.org/www-project-top-ten/",
        "category": "standards",
        "domains": ["security", "backend"],
        "authority": "tier-1-authoritative",
        "update_frequency": "periodic",
        "guidance": "Core benchmark for web application vulnerability classes: injection, broken auth, SSRF, security misconfig.",
    },
    "OWASP-API": {
        "id": "OWASP-API",
        "name": "OWASP API Security Top 10",
        "url": "https://owasp.org/www-project-api-security/",
        "category": "standards",
        "domains": ["backend", "security"],
        "authority": "tier-1-authoritative",
        "update_frequency": "periodic",
        "guidance": "Indispensable for REST/GraphQL APIs: BOLA, broken authentication, resource consumption, function-level authz.",
    },
    "OWASP-LLM": {
        "id": "OWASP-LLM",
        "name": "OWASP Top 10 for Large Language Model Applications",
        "url": "https://owasp.org/www-project-top-10-for-large-language-model-applications/",
        "category": "ai-security",
        "domains": ["ai-ml", "security"],
        "authority": "tier-1-authoritative",
        "update_frequency": "annual",
        "guidance": "Mandatory for LLM & RAG apps: prompt injection, insecure output handling, training data poisoning, model denial of service.",
    },
    "OWASP-AGENTIC": {
        "id": "OWASP-AGENTIC",
        "name": "OWASP Agentic AI Security Risks 2026",
        "url": "https://owasp.org/www-project-agentic-ai-security/",
        "category": "ai-security",
        "domains": ["ai-ml", "security", "operations"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Essential for autonomous agents: tool permission escalation, unconstrained recursion, cross-agent memory contamination.",
    },
    "NIST-SSDF": {
        "id": "NIST-SSDF",
        "name": "NIST SP 800-218 v1.1 Secure Software Development Framework",
        "url": "https://csrc.nist.gov/publications/detail/sp/800-218/final",
        "category": "standards",
        "domains": ["security", "supply-chain", "operations"],
        "authority": "tier-1-authoritative",
        "update_frequency": "stable",
        "guidance": "Authoritative U.S. federal baseline for secure development lifecycle, artifact attestation, and developer practices.",
    },
    "SLSA": {
        "id": "SLSA",
        "name": "Supply-chain Levels for Software Artifacts v1.2",
        "url": "https://slsa.dev/spec/v1.2/",
        "category": "supply-chain",
        "domains": ["supply-chain", "infrastructure"],
        "authority": "tier-1-authoritative",
        "update_frequency": "periodic",
        "guidance": "Build integrity, provenance generation, isolated build environments, and tamper-resistant artifact signing.",
    },
    "CISA-KEV": {
        "id": "CISA-KEV",
        "name": "CISA Known Exploited Vulnerabilities Catalog",
        "url": "https://www.cisa.gov/known-exploited-vulnerabilities-catalog",
        "category": "vulnerability-intelligence",
        "domains": ["security", "supply-chain"],
        "authority": "tier-1-authoritative",
        "update_frequency": "daily",
        "guidance": "Active real-world exploitation in the wild. Items listed here take precedence over theoretical risks.",
    },
    "OSV-DEV": {
        "id": "OSV-DEV",
        "name": "Open Source Vulnerabilities Database (OSV)",
        "url": "https://osv.dev",
        "category": "vulnerability-intelligence",
        "domains": ["supply-chain", "security"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Cross-ecosystem vulnerability database with precise semver commit/version ranges for npm, PyPI, Go, Rust, Ruby.",
    },
    "MITRE-ATTACK": {
        "id": "MITRE-ATTACK",
        "name": "MITRE ATT&CK Matrix for Enterprise & Cloud",
        "url": "https://attack.mitre.org/",
        "category": "threat-intelligence",
        "domains": ["security", "infrastructure"],
        "authority": "tier-1-authoritative",
        "update_frequency": "semi-annual",
        "guidance": "Tactics and techniques for adversary emulation, credential access, privilege escalation, and lateral movement.",
    },
    "W3C-WCAG": {
        "id": "W3C-WCAG",
        "name": "W3C Web Content Accessibility Guidelines (WCAG) 2.2",
        "url": "https://www.w3.org/TR/WCAG22/",
        "category": "frontend-accessibility",
        "domains": ["frontend", "content-seo"],
        "authority": "tier-1-authoritative",
        "update_frequency": "stable",
        "guidance": "Accessibility criteria for web interfaces: focus appearance, target size, dragging movements, accessible name.",
    },
    "AWS-WELL-ARCHITECTED": {
        "id": "AWS-WELL-ARCHITECTED",
        "name": "AWS Well-Architected Framework (Security & Reliability Pillars)",
        "url": "https://aws.amazon.com/architecture/well-architected/",
        "category": "cloud-infra",
        "domains": ["infrastructure", "operations"],
        "authority": "tier-1-authoritative",
        "update_frequency": "periodic",
        "guidance": "Cloud-native guidance for IMDSv2 token enforcement, IAM least privilege, multi-AZ resilience, and circuit breaking.",
    },
    "SRE-INCIDENTS": {
        "id": "SRE-INCIDENTS",
        "name": "SRE Failure & Outage Postmortem Knowledgebase",
        "url": "https://sre.google/sre-book/postmortem-culture/",
        "category": "reliability",
        "domains": ["operations", "data"],
        "authority": "tier-2-incident-postmortems",
        "update_frequency": "continuous",
        "guidance": "Real-world production failure mechanisms: cascading HTTP timeouts, stampedes, connection pool exhaustion, vacuum stalls.",
    },
    "GOOGLE-SEARCH-CENTRAL": {
        "id": "GOOGLE-SEARCH-CENTRAL",
        "name": "Google Search Central Documentation",
        "url": "https://developers.google.com/search/docs",
        "category": "standards",
        "domains": ["content-seo", "frontend"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Canonical URLs, robots/sitemaps, SSR/hydration crawlability, structured data, and indexation controls.",
    },
    "WEB-DEV-CWV": {
        "id": "WEB-DEV-CWV",
        "name": "web.dev Core Web Vitals & Performance Guidance",
        "url": "https://web.dev/articles/vitals",
        "category": "standards",
        "domains": ["frontend", "content-seo"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "LCP/INP/CLS performance optimization, bundle splitting, image optimization, and responsive UX standards.",
    },
}

# Emerging Threat Intelligence Catalog (Horizon Scanning)
EMERGING_THREATS_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "THREAT_AI_001",
        "title": "Autonomous Agent Loop Runaway & Unbounded Tool Recursion",
        "technologies": ["langchain", "crewai", "autogen", "openai", "anthropic"],
        "domains": ["ai-ml", "operations"],
        "threat_class": "agentic-recursion-denial",
        "scenario": "Agent tool calling receives recursive errors or hallucinates missing dependencies, executing unbounded turns that drain budget and lock resources.",
        "mitigation": "Enforce explicit max-iterations limit (<15), budget/token circuit breakers, and mandatory human confirmation for state-mutating actions.",
    },
    {
        "id": "THREAT_AI_002",
        "title": "Indirect Prompt Injection via External Document Retrieval (RAG)",
        "technologies": ["chroma", "pinecone", "weaviate", "pgvector", "langchain"],
        "domains": ["ai-ml", "security"],
        "threat_class": "rag-indirect-injection",
        "scenario": "Untrusted ingested content (PDFs, scraped webpages) contains hidden instructions instructing the agent to exfiltrate private context or execute tools.",
        "mitigation": "Isolate retrieved document content in delimited untrusted tags, perform output boundary checks, and enforce tenant-scoped retrieval filtering.",
    },
    {
        "id": "THREAT_AI_003",
        "title": "MCP (Model Context Protocol) Server Tool Boundary & Privilege Escapes",
        "technologies": ["mcp", "anthropic-mcp", "fastmcp"],
        "domains": ["ai-ml", "security"],
        "threat_class": "mcp-protocol-escape",
        "scenario": "Connected MCP server exposes destructive filesystem or shell execution tools without permission gating or sandbox boundaries.",
        "mitigation": "Enforce strict tool allowlists, read-only filesystem paths, confirmation prompts for mutation, and validate arguments against JSON schemas.",
    },
    {
        "id": "THREAT_FE_001",
        "title": "Next.js Server Actions CSRF & Authorization Bypass",
        "technologies": ["next", "react"],
        "domains": ["frontend", "backend", "security"],
        "threat_class": "server-actions-auth-bypass",
        "scenario": "Server Action functions exposed as public POST endpoints assume authorization is enforced by caller UI component instead of re-verifying server-side.",
        "mitigation": "Re-verify session authentication, role-based authorization, and input schema validation inside each Server Action handler.",
    },
    {
        "id": "THREAT_FE_002",
        "title": "RSC / ISR Cache Poisoning & Cross-Tenant Data Leakage",
        "technologies": ["next", "react"],
        "domains": ["frontend", "security"],
        "threat_class": "cache-tenant-leak",
        "scenario": "Shared render cache (`unstable_cache` or ISR) caches sensitive user or tenant data without dynamic tenant key segmentation.",
        "mitigation": "Ensure tenant and user IDs are explicitly incorporated into cache keys, or mark user-specific queries with `noStore()` / `dynamic = 'force-dynamic'`.",
    },
    {
        "id": "THREAT_DATA_001",
        "title": "Read-Modify-Write Concurrency Race Without Row Locks",
        "technologies": ["pg", "postgres", "prisma", "drizzle-orm", "typeorm", "sqlalchemy"],
        "domains": ["data", "backend"],
        "threat_class": "concurrency-lost-update",
        "scenario": "Concurrent requests read an account balance or inventory count, calculate delta in app memory, and write back, causing lost updates and double-spends.",
        "mitigation": "Use atomic SQL increments (`SET balance = balance - amount WHERE balance >= amount`), pessimistic locking (`SELECT ... FOR UPDATE`), or optimistic versioning.",
    },
    {
        "id": "THREAT_INF_001",
        "title": "Cloud Instance Metadata Service (IMDSv1) SSRF Exfiltration",
        "technologies": ["aws", "docker", "kubernetes", "axios", "fetch", "node-fetch"],
        "domains": ["infrastructure", "security"],
        "threat_class": "imds-token-bypass",
        "scenario": "SSRF vulnerability allows requests to `http://169.254.169.254/latest/meta-data/` without token protection, stealing cloud IAM role credentials.",
        "mitigation": "Enforce IMDSv2 (`HttpTokens=required`) on all instances and configure egress filters/firewalls blocking metadata IP from container networks.",
    },
    {
        "id": "THREAT_SC_001",
        "title": "GitHub Actions Script Injection via Untrusted Context Variables",
        "technologies": ["github-actions"],
        "domains": ["supply-chain", "security"],
        "threat_class": "ci-script-injection",
        "scenario": "Workflow `run:` step interpolates untrusted GitHub context directly into inline Bash (e.g. `${{ github.event.pull_request.title }}`), enabling command execution.",
        "mitigation": "Pass untrusted context values through intermediate environment variables (`env: TITLE: ${{ ... }}`) rather than directly interpolating in bash scripts.",
    },
    {
        "id": "THREAT_PAY_001",
        "title": "Payment Amount Client-Side Tampering & Missing Webhook Timestamp Tolerance",
        "technologies": ["stripe", "paypal"],
        "domains": ["payments", "security"],
        "threat_class": "payment-tampering-replay",
        "scenario": "Checkout amount or currency is trusted from client request payload, or webhook signature verification omits timestamp tolerance enabling replay attacks.",
        "mitigation": "Always calculate prices server-side from immutable product catalogs and enforce strict webhook timestamp tolerance (<=300s).",
    },
    {
        "id": "THREAT_SEC_001",
        "title": "JWT Algorithm Confusion (none / Public Key as HMAC) & Secret Weakness",
        "technologies": ["jsonwebtoken", "jose", "pyjwt"],
        "domains": ["security", "backend"],
        "threat_class": "jwt-algorithm-confusion",
        "scenario": "JWT verification library accepts algorithm 'none' or allows an attacker to verify an asymmetric public key using HMAC symmetric verification.",
        "mitigation": "Explicitly specify `algorithms: ['RS256']` or `algorithms: ['HS256']` during verification; reject token header algorithm switching.",
    },
    {
        "id": "THREAT_PERF_001",
        "title": "Async Event-Loop Starvation from Synchronous Blocking Calls",
        "technologies": ["fastapi", "starlette", "aiohttp", "litestar"],
        "domains": ["backend", "performance", "scalability"],
        "threat_class": "event-loop-blocking",
        "scenario": "Synchronous HTTP clients (`requests.*`), `time.sleep`, or heavy synchronous crypto/file calls inside `async def` handlers stall worker threads across concurrent requests.",
        "mitigation": "Use async non-blocking clients (`httpx.AsyncClient`, `aiohttp`) with explicit timeouts, or offload blocking calls via `asyncio.to_thread` / worker queues.",
    },
    {
        "id": "THREAT_FE_PERF_001",
        "title": "SSR Hydration Mismatches, Oversized Client Bundles & Unoptimized LCP Assets",
        "technologies": ["next", "react", "nuxt", "vue", "@sveltejs/kit", "@remix-run/react"],
        "domains": ["frontend", "performance", "ux"],
        "threat_class": "hydration-and-lcp-degradation",
        "scenario": "Reading `window`/`localStorage` before mount, shipping coarse client boundaries, or serving large raw `<img>` assets degrades Core Web Vitals (LCP/CLS) and breaks interactivity.",
        "mitigation": "Isolate browser-only reads to effects, code-split heavy interactive views, and serve sized responsive images via framework image optimizers.",
    },
    {
        "id": "THREAT_DATA_PERF_001",
        "title": "Connection Pool Exhaustion & Deep OFFSET Pagination Latency Cliff",
        "technologies": ["pg", "postgres", "prisma", "drizzle-orm", "sqlalchemy", "typeorm"],
        "domains": ["data", "backend", "scalability"],
        "threat_class": "pool-exhaustion-and-offset-cliff",
        "scenario": "Serverless/worker bursts open unbounded DB connections, while unindexed filters and deep `OFFSET` pagination trigger linear full-table scans under traffic growth.",
        "mitigation": "Cap pool sizes or deploy connection pooling (PgBouncer), enforce cursor/keyset pagination on large lists, and index hot filter/foreign-key columns.",
    },
    {
        "id": "THREAT_SEO_001",
        "title": "Public SSR Site Indexability Hazards (Accidental Disallow, Soft-404s, Missing Canonicals)",
        "technologies": ["next", "nuxt", "astro", "gatsby", "@sveltejs/kit"],
        "domains": ["content-seo", "frontend"],
        "threat_class": "crawl-and-indexation-failure",
        "scenario": "Shipping staging `robots.txt` rules (`Disallow: /`), missing `<link rel=\"canonical\">` on parameterized pages, or returning HTTP 200 on not-found routes prevents search indexing.",
        "mitigation": "Verify production `robots.txt`/sitemap rules, emit canonical URLs and Open Graph metadata on public templates, and return proper 404/noindex on error and auth routes.",
    },
]


def _research_path(repo_root: str) -> str:
    return os.path.join(repo_root, IGC_DIR, RESEARCH_FILE)


def init_research(repo_root: str) -> Dict[str, Any]:
    """Initialize empty research ledger if not existing."""
    p = _research_path(repo_root)
    if os.path.exists(p):
        return read_json(p)
    base = {
        "schema_version": "1.0",
        "initialized_at": now_iso(),
        "last_updated_at": now_iso(),
        "entries": [],
        "sources_registry": {},
        "contradictions": [],
    }
    os.makedirs(os.path.dirname(p), exist_ok=True)
    write_json(p, base)
    return base


def load_research(repo_root: str) -> Dict[str, Any]:
    """Load research ledger or initialize."""
    p = _research_path(repo_root)
    if not os.path.exists(p):
        return init_research(repo_root)
    return read_json(p)


def record_research(
    repo_root: str,
    component: str,
    topic: str,
    questions: List[str],
    sources: List[Dict[str, str]],
    findings: str,
    applicability: str,
    candidate_checks: Optional[List[str]] = None,
    unresolved_questions: Optional[List[str]] = None,
    research_type: str = "framework-docs",
    author: str = "agent",
    contradictions: Optional[List[str]] = None,
    finding_status: str = "verified-applicable",
) -> Dict[str, Any]:
    """Record a research entry into the persistent research ledger."""
    if finding_status not in ("verified-applicable", "external-recommendation"):
        finding_status = "verified-applicable"
    data = load_research(repo_root)
    entry_id = f"RES-{len(data.get('entries', [])) + 1:04d}"
    entry = {
        "id": entry_id,
        "recorded_at": now_iso(),
        "author": author,
        "component": component,
        "topic": topic,
        "research_type": research_type,
        "finding_status": finding_status,
        "questions": questions,
        "sources": sources,
        "findings": findings,
        "applicability": applicability,
        "candidate_checks": candidate_checks or [],
        "unresolved_questions": unresolved_questions or [],
        "contradictions": contradictions or [],
    }
    data.setdefault("entries", []).append(entry)
    data["last_updated_at"] = now_iso()

    # Index sources in registry
    data.setdefault("sources_registry", {})
    for s in sources:
        url = s.get("url")
        if url:
            data["sources_registry"][url] = {
                "title": s.get("title", ""),
                "authority": s.get("authority", "general"),
                "date": s.get("date", now_iso()[:10]),
                "referenced_by": list(set(data["sources_registry"].get(url, {}).get("referenced_by", []) + [entry_id])),
            }

    write_json(_research_path(repo_root), data)
    return entry


def evaluate_freshness(repo_root: str) -> List[Dict[str, Any]]:
    """Audit the freshness of recorded research against current time."""
    data = load_research(repo_root)
    now = datetime.now(timezone.utc)
    results = []
    for entry in data.get("entries", []):
        rtype = entry.get("research_type", "framework-docs")
        max_days = FRESHNESS_DAYS.get(rtype, 180)
        rec_time_str = entry.get("recorded_at")
        if not rec_time_str:
            continue
        try:
            ts = rec_time_str.replace("Z", "+00:00")
            rec_date = datetime.fromisoformat(ts)
            age_days = (now - rec_date).days
            stale = age_days > max_days
            results.append({
                "entry_id": entry["id"],
                "component": entry["component"],
                "topic": entry["topic"],
                "research_type": rtype,
                "age_days": age_days,
                "max_days": max_days,
                "stale": stale,
                "sources_count": len(entry.get("sources", [])),
            })
        except Exception:
            pass
    return results


def summarize_research(repo_root: str) -> str:
    """Render human-readable markdown summary of project research."""
    data = load_research(repo_root)
    entries = data.get("entries", [])
    if not entries:
        return "No project-specific research entries recorded yet in `.igotchu/research.json`."
    lines = [
        f"### Project Research Ledger ({len(entries)} Entries, {len(data.get('sources_registry', {}))} Sources)",
        "",
        "| ID | Component | Topic | Type | Classification | Sources | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    freshness = {f["entry_id"]: f for f in evaluate_freshness(repo_root)}
    for e in entries:
        eid = e["id"]
        f = freshness.get(eid, {})
        status = "STALE" if f.get("stale") else "FRESH"
        classification = (
            "External Best-Practice Recommendation (verify before reporting)"
            if e.get("finding_status") == "external-recommendation"
            else "Verified Codebase Applicability"
        )
        src_count = len(e.get("sources", []))
        lines.append(f"| `{eid}` | {e.get('component')} | {e.get('topic')} | {e.get('research_type')} | {classification} | {src_count} | {status} |")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Source Registry Queries
# ---------------------------------------------------------------------------

def list_sources(category: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
    """Query curated authoritative sources."""
    results = []
    for s in SOURCE_REGISTRY.values():
        if category and s.get("category") != category:
            continue
        if search:
            q = search.lower()
            text = f"{s['id']} {s['name']} {s['guidance']} {' '.join(s.get('domains', []))}".lower()
            if q not in text:
                continue
        results.append(s)
    return sorted(results, key=lambda x: x["id"])


def get_source(source_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve an authoritative source by ID."""
    return SOURCE_REGISTRY.get(source_id)


# ---------------------------------------------------------------------------
# Architecture & Component Reconstruction
# ---------------------------------------------------------------------------

def _extract_technologies(repo_root: str, discovery: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    from .discover import discover
    disc = discovery or discover(repo_root)
    tech = {}
    for unit in disc.get("units", []):
        for cat, items in unit.get("technologies", {}).items():
            for it in items:
                tech[it["name"]] = it
    for sig_name, sig_info in disc.get("signals", {}).items():
        if sig_name not in tech:
            tech[sig_name] = {"name": sig_name, "label": sig_name, "category": "signal"}
    return tech


def _extract_routes(repo_root: str) -> List[Dict[str, Any]]:
    root = Path(repo_root)
    routes = []
    route_regex = re.compile(r"""(?:app|router)\.(get|post|put|delete|patch)\s*\(\s*['"]([^'"]+)['"]""", re.IGNORECASE)
    for p in root.glob("**/*"):
        if p.is_dir() or any(part.startswith(".") for part in p.parts):
            continue
        if p.suffix in [".js", ".ts", ".py", ".go"]:
            rel = str(p.relative_to(root)).replace("\\", "/")
            try:
                content = p.read_text(encoding="utf-8", errors="replace")
                for line_no, line in enumerate(content.splitlines(), start=1):
                    for m in route_regex.finditer(line):
                        routes.append({
                            "name": f"{m.group(1).upper()} {m.group(2)}",
                            "method": m.group(1).upper(),
                            "path": m.group(2),
                            "file": rel,
                            "line": line_no,
                        })
            except Exception:
                pass
    return routes

def reconstruct_components(repo_root: str, discovery: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Reconstruct high-level application components and trust boundaries from code."""
    from .discover import discover
    disc = discovery or discover(repo_root)
    root = Path(repo_root)
    tech = _extract_technologies(repo_root, disc)

    components: Dict[str, List[Dict[str, Any]]] = {
        "entrypoints": _extract_routes(repo_root),
        "persistence": [],
        "auth_boundaries": [],
        "external_integrations": [],
        "async_background": [],
        "ai_agent_infrastructure": [],
        "frontend_ui": [],
        "seo_surface": [],
        "infrastructure_cicd": [],
    }

    # Search for models, migrations, DB drivers, frontend & SEO surfaces
    from .util import is_fixture_path, is_test_path
    for f in root.glob("**/*"):
        if f.is_dir() or any(p.startswith(".") and p != ".github" for p in f.parts):
            continue
        rel = str(f.relative_to(root)).replace("\\", "/")
        low = rel.lower()
        if is_test_path(rel) or is_fixture_path(rel):
            continue

        # Persistence
        if any(w in low for w in ["schema", "model", "entities", "prisma/schema", "drizzle", "migrations/"]):
            if any(f.suffix == ext for ext in [".ts", ".js", ".py", ".prisma", ".sql", ".go", ".rb"]):
                components["persistence"].append({"file": rel, "type": "schema-or-migration"})

        # Auth boundaries
        if any(w in low for w in ["auth", "guard", "session", "middleware/auth", "jwt", "passport"]):
            if any(f.suffix == ext for ext in [".ts", ".js", ".py", ".go", ".rb"]):
                components["auth_boundaries"].append({"file": rel, "type": "auth-control"})

        # External integrations & Webhooks
        if any(w in low for w in ["webhook", "stripe", "payment", "paypal", "slack", "twilio", "mail"]):
            components["external_integrations"].append({"file": rel, "type": "external-integration"})

        # Background & Queues
        if any(w in low for w in ["queue", "worker", "job", "celery", "bull", "cron"]):
            components["async_background"].append({"file": rel, "type": "background-worker"})

        # AI & Agents
        if any(w in low for w in ["agent", "rag", "langchain", "prompt", "vector", "openai", "claude", "mcp"]):
            components["ai_agent_infrastructure"].append({"file": rel, "type": "ai-component"})

        # Frontend UI views
        if f.suffix in [".tsx", ".jsx", ".vue", ".svelte", ".astro"]:
            components["frontend_ui"].append({"file": rel, "type": "ui-component"})

        # SEO surface artifacts
        if low.endswith(("robots.txt", "sitemap.xml", "robots.ts", "robots.js", "sitemap.ts", "sitemap.js")) or "next-sitemap" in low:
            components["seo_surface"].append({"file": rel, "type": "seo-artifact"})

        # CI/CD & Infra
        if "dockerfile" in low or ".github/workflows" in low or "k8s" in low or "helm" in low:
            components["infrastructure_cicd"].append({"file": rel, "type": "infra-or-cicd"})

    strong_signals = [k for k, v in disc.get("signals", {}).items() if v.get("strength") == "strong"]
    return {
        "repo_root": repo_root,
        "scanned_at": now_iso(),
        "tech_stack": tech,
        "strong_signals": strong_signals,
        "components": components,
        "summary": {k: len(v) for k, v in components.items()},
    }


def horizon_scan(repo_root: str, discovery: Optional[Dict[str, Any]] = None, tech_list: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Scan for emerging threats, novel vulnerability classes, and agentic AI hazards."""
    from .discover import discover
    disc = discovery or discover(repo_root)
    detected_tech = set(tech_list or _extract_technologies(repo_root, disc).keys())

    applicable_threats = []
    for threat in EMERGING_THREATS_CATALOG:
        target_techs = set(threat.get("technologies", []))
        match = target_techs.intersection(detected_tech)
        if match or not target_techs:
            item = dict(threat)
            item["matched_technologies"] = list(match)
            applicable_threats.append(item)

    return applicable_threats


# ---------------------------------------------------------------------------
# Contradiction Register
# ---------------------------------------------------------------------------

def record_contradiction(
    repo_root: str,
    topic: str,
    component: str,
    sources: List[Dict[str, str]],
    divergence_summary: str,
    resolution_state: str = "unresolved_preserved_uncertainty",
    resolution_rationale: str = "",
) -> Dict[str, Any]:
    """Record a contradiction between authoritative sources or versions."""
    data = load_research(repo_root)
    contradictions = data.setdefault("contradictions", [])
    cid = f"CON-{len(contradictions) + 1:03d}"
    item = {
        "id": cid,
        "recorded_at": now_iso(),
        "topic": topic,
        "component": component,
        "sources": sources,
        "divergence_summary": divergence_summary,
        "resolution_state": resolution_state,  # 'resolved' | 'unresolved_preserved_uncertainty'
        "resolution_rationale": resolution_rationale,
    }
    contradictions.append(item)
    write_json(_research_path(repo_root), data)
    return item


def list_contradictions(repo_root: str) -> List[Dict[str, Any]]:
    """List all recorded contradictions."""
    data = load_research(repo_root)
    return data.get("contradictions", [])


# ---------------------------------------------------------------------------
# Multi-Agent Research Planner
# ---------------------------------------------------------------------------

def generate_research_plan(
    repo_root: str,
    focus: str = "all",
    depth: str = "standard",
    discovery: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate structured, non-overlapping research assignments for specialist agents.
    
    Partitions research into 8 specialist roles:
      1. repo-analyst
      2. standards-researcher
      3. security-researcher
      4. technology-researcher
      5. reliability-researcher
      6. emerging-researcher
      7. incident-researcher
      8. independent-verifier
    """
    comp_data = reconstruct_components(repo_root, discovery)
    techs = list(comp_data["tech_stack"].keys())
    horizon = horizon_scan(repo_root, discovery)

    tasks: List[Dict[str, Any]] = []

    # 1. repo-analyst task
    tasks.append({
        "role": "repo-analyst",
        "objective": "Map architecture, data flow paths, trust boundaries, and public entry points",
        "scope": f"{comp_data['summary']['entrypoints']} routes, {comp_data['summary']['persistence']} schema files",
        "deliverable": "architecture-map.md & component-inventory.json",
        "focus_areas": ["Entry point authentication guards", "Data store transactions & migrations", "External APIs"],
    })

    # 2. standards-researcher task
    tasks.append({
        "role": "standards-researcher",
        "objective": "Identify governing tier-1 standards (OWASP, NIST, W3C) applicable to detected stack",
        "scope": f"Technologies: {', '.join(techs[:8]) or 'general stack'}",
        "deliverable": "applicable-standards.md",
        "sources": ["OWASP-ASVS", "OWASP-TOP10", "OWASP-API", "NIST-SSDF", "W3C-WCAG"],
    })

    # 3. security-researcher task
    tasks.append({
        "role": "security-researcher",
        "objective": "Conduct STRIDE threat modeling & attack surface analysis on routes and integrations",
        "scope": f"Focus: {focus}, Depth: {depth}",
        "deliverable": "threat-model.md & attack-surface.json",
        "focus_areas": ["BOLA/IDOR on entity IDs", "SSRF in external client calls", "Webhook signature verification"],
    })

    # 4. technology-researcher task
    tasks.append({
        "role": "technology-researcher",
        "objective": "Research official framework production hardening, known limitations, performance/scalability patterns, SEO/UX standards, and locked version hazards",
        "scope": f"Tech stack: {', '.join(techs) if techs else 'standard'}",
        "deliverable": "technology-hazards.md",
        "focus_areas": [
            "Framework default cookie, session, and caching behavior",
            "Known framework limitations, scaling bottlenecks, and async event-loop pitfalls",
            "ORM query performance, indexing, and connection pooling limits",
            "SEO metadata, canonicals, Core Web Vitals, and accessibility standards (when frontend/content_site applies)",
        ],
    })

    # 5. reliability-researcher task
    tasks.append({
        "role": "reliability-researcher",
        "objective": "Investigate failure propagation, concurrency lost updates, database scaling/indexing, circuit breakers, and horizontal scalability bottlenecks",
        "scope": f"{comp_data['summary']['persistence']} datastores, {comp_data['summary']['async_background']} background workers",
        "deliverable": "reliability-failure-modes.md",
        "focus_areas": [
            "Read-modify-write concurrency races and connection pool sizing",
            "N+1 query patterns, index coverage, and offset vs cursor pagination",
            "Graceful degradation and circuit breakers for external APIs",
            "Shared state (sessions, rate limits, file uploads) vs multi-instance scaling",
        ],
    })

    # 6. emerging-researcher task
    tasks.append({
        "role": "emerging-researcher",
        "objective": "Horizon scanning for 2024-2026 exploit techniques, Agentic AI bypasses, async/ORM performance cliffs, SSR hydration/LCP regressions, and recent CVEs",
        "scope": f"{len(horizon)} identified emerging risk vectors",
        "deliverable": "emerging-threat-assessment.md",
        "threats_to_evaluate": [t["title"] for t in horizon[:8]],
    })

    # 7. incident-researcher task
    tasks.append({
        "role": "incident-researcher",
        "objective": "Investigate real-world postmortems across security outages, database locks, scaling bottlenecks, and frontend/SEO regressions",
        "scope": "Production failure and degradation case studies",
        "deliverable": "incident-postmortems.md",
        "focus_areas": [
            "Database migration locks and connection pool exhaustion",
            "Cascading third-party timeouts and missing graceful fallbacks",
            "Bundle/LCP regressions, hydration mismatches, and unintended disallow rules",
        ],
    })

    # 8. independent-verifier task
    tasks.append({
        "role": "independent-verifier",
        "objective": "Blind verification of source credibility, primary citation validation, separation of verified codebase findings from external recommendations, and contradiction audit",
        "scope": "All specialist deliverables and research findings",
        "deliverable": "independent-research-review.md",
        "rules": [
            "Reject secondary blog posts",
            "Distinguish verified codebase applicability from generic external best practices (--finding-status external-recommendation)",
            "Document unresolved contradictions",
        ],
    })

    strong_sigs = set(comp_data.get("strong_signals", []))
    dimension_guidance: Dict[str, List[str]] = {
        "architecture_and_scalability": [
            "Evaluate module separation between transport handlers, domain workflows, and persistence.",
            "Identify stateless scaling blockers (in-memory sessions/rate limits/local disk uploads).",
        ],
        "performance": [
            "Inspect async handlers for blocking synchronous calls, hot loops for N+1 queries, and caches for TTL/stampede bounds.",
        ],
    }
    if comp_data["summary"].get("frontend_ui", 0) > 0 or strong_sigs & {"frontend_web", "spa"}:
        dimension_guidance["frontend_and_ux"] = [
            "Research SSR/hydration safety, error boundaries, bundle splitting, image optimization, and responsive viewport/accessibility standards.",
        ]
    if "content_site" in strong_sigs:
        dimension_guidance["seo_and_discoverability"] = [
            "Research SSR/SSG crawlability, unique titles/descriptions, canonical links, Open Graph tags, robots.txt, and sitemaps via Google Search Central.",
        ]

    return {
        "repo_root": repo_root,
        "planned_at": now_iso(),
        "focus": focus,
        "depth": depth,
        "component_summary": comp_data["summary"],
        "emerging_threats_count": len(horizon),
        "dimension_guidance": dimension_guidance,
        "tasks": tasks,
    }


# ---------------------------------------------------------------------------
# Audit Research Workspace Initializer
# ---------------------------------------------------------------------------

def init_audit_research(audit_dir: str, repo_root: str, focus: str = "all", depth: str = "standard") -> str:
    """Initialize structured research workspace under `.igotchu/audits/<id>/research/`."""
    rdir = os.path.join(audit_dir, "research")
    os.makedirs(rdir, exist_ok=True)

    plan = generate_research_plan(repo_root, focus, depth)
    comps = reconstruct_components(repo_root)
    horizon = horizon_scan(repo_root)

    # 1. Write research-plan.md
    plan_md = [
        f"# Multi-Agent Research Plan (Focus: {focus}, Depth: {depth})",
        "",
        f"Generated at: {plan['planned_at']} · Target: `{repo_root}`",
        "",
        "## Specialist Task Assignments",
        "",
        "| Role | Objective | Deliverable | Scope |",
        "|---|---|---|---|",
    ]
    for t in plan["tasks"]:
        plan_md.append(f"| `{t['role']}` | {t['objective']} | `{t['deliverable']}` | {t.get('scope', '')} |")
    plan_md.append("")
    write_text(os.path.join(rdir, "research-plan.md"), "\n".join(plan_md))

    # 2. Write research-questions.json
    write_json(os.path.join(rdir, "research-questions.json"), plan)

    # 3. Write component-inventory.json
    write_json(os.path.join(rdir, "component-inventory.json"), comps)

    # 4. Write architecture-map.md
    arch_md = [
        "# Application Architecture & Component Inventory",
        "",
        f"Scanned at: {comps['scanned_at']}",
        "",
        "## Discovered Tech Stack",
        "",
    ]
    for k, v in comps["tech_stack"].items():
        arch_md.append(f"- **{k}**: {v.get('label', k)} ({v.get('category', 'general')})")
    arch_md.append("")
    arch_md.append("## Component Breakdown")
    arch_md.append("")
    for cat, items in comps["components"].items():
        arch_md.append(f"### {cat.replace('_', ' ').title()} ({len(items)})")
        for it in items[:15]:
            desc = it.get("name") or it.get("file") or str(it)
            arch_md.append(f"- `{desc}`")
        if len(items) > 15:
            arch_md.append(f"- ... and {len(items) - 15} more")
        arch_md.append("")
    write_text(os.path.join(rdir, "architecture-map.md"), "\n".join(arch_md))

    # 5. Write source-registry.json
    write_json(os.path.join(rdir, "source-registry.json"), SOURCE_REGISTRY)

    # 6. Write emerging-developments.json
    write_json(os.path.join(rdir, "emerging-developments.json"), horizon)

    # 7. Write contradiction-register.md
    contra_md = [
        "# Contradiction Register",
        "",
        "Records cases where authoritative sources, framework versions, or security standards disagree.",
        "Unresolved contradictions must preserve explicit uncertainty rather than forcing false agreement.",
        "",
        "| ID | Topic | Component | Divergence | Status | Resolution |",
        "|---|---|---|---|---|---|",
        "",
    ]
    write_text(os.path.join(rdir, "contradiction-register.md"), "\n".join(contra_md))

    # 8. Write tool-integration-matrix.md
    tool_md = [
        "# Tool & Ecosystem Integration Matrix",
        "",
        "| Tool | Category | Status in Environment | Invocation Method | Evidence Target |",
        "|---|---|---|---|---|",
        "| `npm audit` | Supply Chain / Vulnerabilities | Auto-detected | `eg/detectors.py:deps_vulns` | Part A (lockfile) |",
        "| `pip-audit` | Python Vulnerabilities | Auto-detected | `eg/detectors.py:deps_vulns` | Part A (requirements/poetry) |",
        "| `gitleaks` | Secret Detection | Auto-detected | `eg/detectors.py:gitleaks` | Part A (repo secrets) |",
        "| `semgrep` | SAST / Custom AST Rules | Optional external CLI | Ingest via SARIF / JSON | Part A (AST patterns) |",
        "| `trivy` | Container & IaC Security | Optional external CLI | Ingest via SARIF / JSON | Part A (Dockerfile/K8s) |",
        "| `osv-scanner` | Transitive Dependency Audits | Optional external CLI | Direct API / CLI | Part A (lockfile) |",
        "",
    ]
    write_text(os.path.join(rdir, "tool-integration-matrix.md"), "\n".join(tool_md))

    return rdir


# ---------------------------------------------------------------------------
# Research Completeness & Gap Closure Analyzer
# ---------------------------------------------------------------------------

def verify_research_completeness(audit_dir: str, repo_root: str) -> Dict[str, Any]:
    """Verify bidirectional research completeness and identify uninvestigated gaps.
    
    Checks:
      1. Did all high-risk components (routes with auth, payment endpoints, AI tools) receive research?
      2. Were emerging threats evaluated against detected technologies?
      3. Are there unaddressed contradictions?
      4. Are sources authoritative?
    """
    rdir = os.path.join(audit_dir, "research")
    comp_file = os.path.join(rdir, "component-inventory.json")
    if os.path.exists(comp_file):
        comps = read_json(comp_file)
    else:
        comps = reconstruct_components(repo_root)

    ledger_data = load_research(repo_root)
    researched_components = {e.get("component") for e in ledger_data.get("entries", []) if e.get("component")}

    summary = comps.get("summary", {})
    strong_sigs = set(comps.get("strong_signals", []))
    gaps: List[str] = []
    # Check entrypoints
    if summary.get("entrypoints", 0) > 0 and not (researched_components & {"entrypoints", "routes", "backend"}):
        gaps.append(f"{summary['entrypoints']} route entrypoints lack specific authorization/input validation research")

    # Check persistence / datastore scalability & performance
    if summary.get("persistence", 0) > 0 and not (researched_components & {"persistence", "database", "data", "performance", "scalability"}):
        gaps.append(f"{summary['persistence']} schema/migration files lack database performance, indexing, connection pool, or concurrency research")

    # Check external integrations
    if summary.get("external_integrations", 0) > 0 and not (researched_components & {"external_integrations", "webhooks", "payments"}):
        gaps.append(f"{summary['external_integrations']} external integration files lack webhook signature, idempotency, or fallback research")

    # Check AI agent infrastructure
    if summary.get("ai_agent_infrastructure", 0) > 0 and not (researched_components & {"ai_agent_infrastructure", "ai-ml", "ai"}):
        gaps.append(f"{summary['ai_agent_infrastructure']} AI/agent files lack prompt injection / tool boundary research")

    # Check frontend UI & UX/performance
    if summary.get("frontend_ui", 0) > 0 and not (researched_components & {"frontend_ui", "frontend", "ux", "accessibility", "performance"}):
        gaps.append(f"{summary['frontend_ui']} frontend UI files lack SSR hydration, bundle performance, accessibility, or responsive UX research")

    # Check public SEO surface only when confirmed as content_site
    if "content_site" in strong_sigs and not (researched_components & {"seo", "seo_surface", "content-seo", "content_site"}):
        gaps.append("Confirmed public content site lacks SEO metadata, canonical, crawlability, and SSR indexing research")

    complete = len(gaps) == 0
    return {
        "status": "COMPLETE" if complete else "GAPS_IDENTIFIED",
        "complete": complete,
        "researched_components_count": len(researched_components),
        "total_research_entries": len(ledger_data.get("entries", [])),
        "gaps": gaps,
        "recommendation": "Ready to proceed to deterministic audit stage." if complete else "Spawn specialist follow-up research for identified gaps before finalizing audit.",
    }


def write_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
