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
from .kb import retrieve_kb
from .research import horizon_scan, read_existing_research
from .util import TOOL_VERSION, Repo, evidence, load_config, now_iso, read_json, write_json

CONF_RANK = {"high": 0, "medium": 1, "low": 2}


def _worst_severity(check: Dict, findings: List[Dict]) -> str:
    sevs = [f.get("severity") or check["severity"] for f in findings] or [check["severity"]]
    return min(sevs, key=lambda s: SEVERITY_ORDER.index(s))


def _best_confidence(findings: List[Dict]) -> str:
    return min((f["confidence"] for f in findings), key=lambda c: CONF_RANK[c]) if findings else "low"


def _finding_evidence(repo: Repo, f: Dict, det: str) -> Dict:
    ref = f"{f['file']}:{f['line']}" if not f["file"].startswith("(") else None
    return evidence("detector", ref, note=f"[{f['confidence']}] {f['message']}", excerpt=f.get("excerpt"), source=f"detector:{det}",
                    file_hash=repo.file_hash(f["file"]) if ref else None,
                    finding_id=f.get("id"), fingerprint=f.get("fingerprint"))


def run_audit(root: str, focus: str = "all", depth: str = "standard", options: Optional[Dict] = None,
              out_dir: Optional[str] = None, discovery: Optional[Dict] = None) -> Dict:
    options = dict(options or {})
    options.setdefault("focus", focus)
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
            for f in entry["findings"][:30]:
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

    # Keep umbrella checks open for review when project research flagged an out-of-catalog risk or open question
    existing_research = read_existing_research(root)
    research_by_check: Dict[str, List[Dict]] = {}
    for re_entry in existing_research.get("entries", []):
        if re_entry.get("out_of_catalog") or re_entry.get("unresolved_questions"):
            mapped = list(re_entry.get("candidate_checks") or [])
            if re_entry.get("umbrella_check"):
                mapped.append(re_entry["umbrella_check"])
            for cid in mapped:
                research_by_check.setdefault(cid, []).append(re_entry)
    for entry in checks_out:
        linked = research_by_check.get(entry["id"])
        if linked and entry["provisional"]["state"] == "PASS":
            entry["needs_review"] = True
            ids = ", ".join(r["id"] for r in linked[:3])
            entry["review_hint"] = (
                f"Verify project-specific research discovery ({ids}) before retaining detector PASS. "
                + (entry["review_hint"] or _review_hint(next(c for c in catalog if c["id"] == entry["id"]), entry))
            )

    accepted = _load_accepted(root)
    kb_data = retrieve_kb(root, focus=focus, discovery=disc)
    res_entries = existing_research.get("entries", [])
    ledger = {
        "schema_version": "1",
        "audit": {"id": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"), "started_at": started, "finished_at": now_iso(),
                  "tool": "igotchu", "tool_version": TOOL_VERSION, "target": repo.root, "git": repo.git,
                  "focus": focus, "depth": depth, "online": bool(options.get("online")), "run_tests": bool(options.get("run_tests")),
                  "mode": "audit-only (no target files modified)",
                  "research_summary": {
                      "status": "recorded" if res_entries else "unresearched",
                      "entries_count": len(res_entries),
                      "kb_patterns": [p["id"] for p in kb_data.get("patterns") or []],
                  }},
        "discovery": {"units": [{k: u[k] for k in ("path", "name", "kind", "languages", "package_managers", "commands", "source_files", "test_files")}
                                | {"technologies": {cat: [t["label"] + ("" if t["strength"] == "strong" else " (declared only)") for t in ts]
                                                    for cat, ts in u["technologies"].items()}}
                                | ({"seo_profile": u["seo_profile"]} if "seo_profile" in u else {}) for u in disc["units"]],
                      "signals": {k: v["strength"] for k, v in disc["signals"].items()}, "monorepo": disc["monorepo"],
                      "public_shared_files": disc.get("public_shared_files", []),
                      "conventions": disc["conventions"], "ci": disc["ci"]},
        "detectors": {n: {"status": r.status, "coverage": r.coverage, "reason": r.reason} for n, r in ctx._results.items()},
        "artifacts": {k: v for r in ctx._results.values() for k, v in r.artifacts.items()},
        "accepted_risks": accepted,
        "checks": checks_out,
        "verification_log": [],
    }
    if out_dir:
        write_json(os.path.join(out_dir, "ledger.json"), ledger)
        rq_text = review_queue(ledger, depth)
        with open(os.path.join(out_dir, "review-queue.md"), "w", encoding="utf-8") as fh:
            fh.write(rq_text)
        write_sharded_queues(ledger, out_dir, depth)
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


def _short(text: str, limit: int = 220) -> str:
    txt = " ".join((text or "").split())
    return txt if len(txt) <= limit else txt[: limit - 3].rstrip() + "..."


_THREAT_CHECK_MAP = {
    "THREAT_SEO_001": ("SEO-CRAWL-", "SEO-INDEX-", "SEO-CANON-", "SEO-OG-"),
    "THREAT_SEO_002": ("SEO-CRAWL-", "SEO-INDEX-", "SEO-RENDER-"),
    "THREAT_SEO_003": ("SEO-RENDER-", "SEO-META-", "SEO-SD-", "CONTENT-"),
    "THREAT_SEO_004": ("SEO-INDEX-", "SEO-META-", "SEO-RENDER-", "FE-HYDR-"),
    "THREAT_SEO_005": ("SEO-MEDIA-", "SEO-CWV-", "FE-PERF-", "SEO-RENDER-"),
    "THREAT_SEO_006": ("SEO-CANON-", "SEO-CRAWL-", "SEO-REDIR-"),
    "THREAT_SEO_007": ("SEO-SD-", "FE-XSS-", "CONTENT-"),
    "THREAT_FE_001": ("BE-ACT-", "FS-AUTH-", "FE-XSS-", "BE-AUTH-", "SEC-AUTH-"),
    "THREAT_FE_002": ("BE-CACHE-", "FE-CACHE-", "FS-AUTH-", "BE-AUTHZ-"),
    "THREAT_FE_003": ("FE-CACHE-", "BE-SCALE-", "FS-AUTH-"),
    "THREAT_FE_PERF_001": ("FE-HYDR-", "FE-PERF-", "SEO-RENDER-"),
    "THREAT_PERF_001": ("BE-ASYNC-", "BE-PERF-", "OPS-", "REL-"),
    "THREAT_DATA_001": ("DATA-RACE-", "BE-CONC-", "BE-TXN-", "PAY-INV-"),
    "THREAT_DATA_002": ("SEC-MT-001", "DATA-IDX-", "DATA-QUERY-", "DATA-SCHEMA-"),
    "THREAT_DATA_PERF_001": ("DATA-", "BE-PAGE-", "BE-TXN-", "BE-CONC-"),
    "THREAT_PAY_001": ("PAY-", "BE-WEBHOOK-"),
    "THREAT_PAY_002": ("PAY-STATE-", "BE-WEBHOOK-", "PAY-TIME-"),
    "THREAT_SEC_001": ("BE-AUTH-", "SEC-AUTH-", "SEC-JWT-"),
    "THREAT_SEC_002": ("OPS-LOG-002", "SEC-SECRETS-", "SEC-ERR-"),
    "THREAT_SEC_003": ("SEC-AUTH-", "BE-AUTHZ-", "SEC-MT-", "SEC-DESER-"),
    "THREAT_SEC_004": ("SEC-AUTH-", "SEC-SESS-", "SEC-JWT-", "BE-AUTH-"),
    "THREAT_SEC_005": ("SEC-MT-", "BE-AUTHZ-", "SEC-ERR-", "BE-INPUT-"),
    "THREAT_INF_001": ("INF-IMDS-", "INF-EGR-", "SEC-SSRF-"),
    "THREAT_INF_002": ("INF-K8S-", "INF-TF-", "INF-IMDS-", "INF-CTR-"),
    "THREAT_SC_001": ("SC-CI-", "SC-PROV-"),
    "THREAT_SC_002": ("SC-CI-", "SC-PROV-"),
    "THREAT_AI_001": ("AI-LOOP-", "AI-COST-"),
    "THREAT_AI_002": ("AI-RAG-", "AI-PI-"),
    "THREAT_AI_003": ("AI-TOOL-",),
    "THREAT_AI_004": ("SEC-DESER-", "AI-ML-"),
}


def _match_research_for_check(c: Dict, research_entries: List[Dict]) -> List[Dict]:
    """Select up to 2 research entries relevant to a specific check without dumping the entire ledger."""
    cid = c["id"]
    exact: List[Dict] = []
    related: List[Dict] = []
    c_tokens = {
        w for w in (f"{c.get('domain', '')} {c.get('category', '')} {c.get('title', '')}".lower().replace("-", " ").split())
        if len(w) >= 4
    }
    domain_hint_map = {
        "SEC-SECRETS": ("secret", "credential", "dotenv", "env", "token"),
        "SEC-INJ": ("sql", "command", "injection", "rawunsafe", "subprocess", "eval"),
        "SEC-DESER": ("pickle", "yaml", "torch.load", "weights_only", "xxe", "deserializ", "xmldom", "fast-xml-parser"),
        "SEC-JWT": ("jwt", "alg=none", "algorithm confusion", "rs256", "hs256"),
        "SEC-TIME": ("timingsafeequal", "compare_digest", "timing", "constant-time"),
        "SEC-PROTO": ("prototype pollution", "__proto__", "deep merge", "object.assign"),
        "SEC-SSRF": ("ssrf", "dns rebinding", "169.254.169.254", "imds", "metadata ip", "disablelocalhostprotection"),
        "SEC-PATH": ("path traversal", "zip-slip", "extractall", "realpath"),
        "SEC-UPLOAD": ("upload", "magic byte", "multipart", "svg", "image/svg+xml"),
        "SEC-MT": ("tenant", "rls", "security definer", "isolation", "row-level security", "scim", "saml", "teamid", "undefined filter"),
        "SEC-AUTH": ("jwt", "auth", "token", "session", "oauth", "saml", "scim", "password", "allowdangerousemailaccountlinking", "next-auth", "connectrpc"),
        "SEC-SESS": ("cookie", "httponly", "samesite", "session", "__secure-", "csrf", "signout"),
        "SEC-ERR": ("error", "stack trace", "fail-open", "catch", "missing return", "exif", "internal ip"),
        "SEC-CORS": ("cors", "allow-origin", "origin"),
        "SEC-RATE": ("rate limit", "limiter", "throttle", "slowapi"),
        "SC-DEP": ("lockfile", "dependency", "osv", "cve", "advisory", "typosquat", "npm ci"),
        "SC-CI": ("github actions", "pull_request_target", "expression injection", "env intermediary", "commit sha", "permissions", "workflow"),
        "SC-PROV": ("provenance", "slsa", "attestation", "id-token"),
        "BE-ACT": ("server action", "use server", "rpc", "csrf"),
        "BE-AUTHZ": ("idor", "bola", "ownership", "tenant", "permission", "manager", "get_queryset", "spread", "req.body", "undefined"),
        "BE-AUTH": ("middleware", "route", "auth", "guard", "decorator", "depends"),
        "BE-ASYNC": ("async", "event loop", "blocking", "requests", "to_thread", "threadpool"),
        "BE-TIMEOUT": ("timeout", "abortsignal", "httpx", "requests"),
        "BE-WEBHOOK": ("webhook", "constructevent", "raw body", "svix", "hmac", "event.id"),
        "BE-SCALE": ("horizontal", "memorystore", "in-memory", "stateless", "module state"),
        "BE-SHUT": ("sigterm", "graceful shutdown", "drain"),
        "DATA-MIG": ("migration", "concurrently", "not valid", "lock_timeout", "alembic", "prisma", "alter table"),
        "DATA-RACE": ("read-modify-write", "lost update", "for update", "atomic", "concurrency"),
        "DATA-VAC": ("pool", "pgbouncer", "statement_timeout", "connection limit"),
        "DATA-POOL": ("pool", "pgbouncer", "statement_timeout", "connection_limit"),
        "DATA-IDX": ("foreign key", "index", "rls", "select auth.uid"),
        "DATA-QUERY": ("n+1", "select_related", "prefetch_related", "rls", "auth.uid", "pagination", "offset"),
        "DATA-SCHEMA": ("constraint", "nulls not distinct", "security definer", "money", "numeric"),
        "PAY-IDEMP": ("idempotency", "retry", "uuid", "stripe"),
        "PAY-TIME": ("timestamp", "tolerance", "replay", "constructevent", "webhook"),
        "PAY-STATE": ("async_payment_succeeded", "checkout.session", "payment_status", "state machine"),
        "PAY-PREC": ("minor unit", "cents", "decimal", "float", "parsefloat"),
        "PAY-AMOUNT": ("amount", "price", "catalog", "tamper"),
        "PAY-SEC": ("stripeclient", "api_key", "rk_", "card"),
        "AI-TOOL": ("mcp", "tool", "excessive agency", "confirmation", "sandbox", "path"),
        "AI-RAG": ("rag", "vector", "pgvector", "chroma", "pinecone", "tenant", "indirect prompt"),
        "AI-LOOP": ("recursion_limit", "maxsteps", "max_iterations", "loop", "circuit breaker"),
        "AI-OUT": ("output handling", "eval", "sql", "dangerouslysetinnerhtml"),
        "AI-COST": ("max_tokens", "max_output_tokens", "quota", "unbounded"),
        "AI-EVAL": ("eval", "promptfoo", "ragas", "deepeval", "regression"),
        "INF-IMDS": ("imds", "imdsv2", "http_tokens", "metadata_options", "169.254.169.254"),
        "INF-EGR": ("networkpolicy", "egress", "firewall"),
        "INF-K8S": ("kubernetes", "runasnonroot", "allowprivilegeescalation", "securitycontext", "readinessprobe", "failurepolicy", "webhook", "rbac", "system:masters"),
        "INF-CTR": ("dockerfile", "dockerignore", "non-root", "docker.sock", "privileged", "image"),
        "INF-TF": ("terraform", "tfstate", "0.0.0.0/0", "iam", "public access", "encrypted", "eks", "irsa", "stringlike", "bootstrap_cluster_creator"),
        "MOB-": ("mobile", "asyncstorage", "securestore", "keychain", "cleartext", "deep link", "expo"),
        "OPS-LOG": ("secret serialization", "repr=false", "exclude=true", "secretstr", "telemetry", "span", "pii", "redact"),
        "OPS-BRK": ("circuit breaker", "retry", "graceful degradation", "fallback"),
        "OPS-LEAK": ("listener", "interval", "cleanup", "stream", "memory leak"),
        "TEST-": ("mock", "negative test", "failure path", "integration"),
        "SEO-CRAWL-": ("robots", "sitemap", "crawl"),
        "SEO-INDEX-": ("noindex", "index", "soft-404", "404", "meta robots"),
        "SEO-META-": ("metadata", "title", "description", "favicon"),
        "SEO-CANON-": ("canonical", "metadatabase", "trailing", "duplicate", "syndicated"),
        "SEO-URL-": ("trailing", "slash", "apex", "www", "url", "canonical"),
        "SEO-NAV-": ("navigation", "onclick", "anchor", "link", "href", "pager", "pagination", "disabled", "card href"),
        "SEO-ONPAGE-": ("h1", "heading", "main", "semantic", "landmark", "h3", "heading skip"),
        "SEO-LINK-": ("anchor", "internal link", "nofollow", "ugc", "sponsored"),
        "SEO-ARCH-": ("orphan", "sitemap", "pagination", "architecture", "breadcrumb", "broken link", "pager", "sidebar", "docs"),
        "SEO-RENDER-": ("render", "ssr", "csr", "hydration", "javascript", "streaming", "suspense"),
        "SEO-SD-": ("schema", "json-ld", "structured data", "rich result", "aggregateoffer", "offercount", "lowprice", "maxvariantprice", "product", "blogposting", "article"),
        "SEO-OG-": ("open graph", "opengraph", "og:", "opengraph-image", "og.jpg", "og.png", "twitter:"),
        "SEO-REDIR-": ("redirect", "301", "308", "trailing"),
        "SEO-MEDIA-": ("lazy", "hero", "lcp", "image", "alt", "video", "poster"),
        "SEO-I18N-": ("hreflang", "locale", "i18n", "x-default", "language"),
        "SEO-LOCAL-": ("localbusiness", "nap", "postaladdress", "store", "location"),
        "SEO-CONTENT-": ("thin content", "thin", "empty", "doorway", "programmatic", "intent", "search", "pagination", "duplicate", "lorem ipsum", "lorem", "mdx", "corpus", "placeholder", "syndicated", "copy-paste"),
        "SEO-EEAT-": ("author", "editorial", "e-e-a-t", "trust", "byline", "privacy", "terms"),
        "SEO-MOB-": ("viewport", "mobile", "hidden", "ismobile", "responsive", "drawer"),
        "SEO-CWV-": ("cwv", "core web vitals", "lcp", "cls", "inp", "font", "display=swap", "blocking", "woff2", "dangerouslyallowsvg", "api/20", "api version", "shopify"),
        "SEO-AI-": ("ai", "gptbot", "claudebot", "oai-searchbot", "perplexitybot", "nosnippet", "llms", "detectbot"),
        "SEO-SEC-": ("http://", "https", "mixed content", "ssl", "tls"),
        "SEO-B-": ("probe seo", "probe browser", "runtime", "lighthouse", "playwright"),
        "CONTENT-": ("draft", "preview", "unpublished", "cms"),
        "FE-CACHE-": ("unstable_cache", "cache", "tenant", "revalidate", "rsc"),
        "FE-PERF-": ("lcp", "cls", "cwv", "core web vitals", "image", "bundle", "waterfall", "barrel"),
        "FE-A11Y-001": ("alt", "alttext", "placeholder", "filename", "image"),
        "FE-A11Y-003": ("aria-label", "aria-expanded", "keyboard", "input", "label", "button", "onclick", "drawer", "a11y", "accessibility"),
        "FE-A11Y-002": ("html lang", "lang attribute", "wcag"),
        "FE-HYDR-": ("hydration", "use client", "ssr", "mismatch"),
        "FE-ERR-": ("error boundary", "global-error", "error.tsx", "404", "not-found"),
        "FE-UX-": ("viewport", "mobile", "responsive", "drawer", "touch"),
    }
    for e in research_entries:
        explicit_ids = set(e.get("candidate_checks") or [])
        if e.get("umbrella_check"):
            explicit_ids.add(e["umbrella_check"])
        if cid in explicit_ids:
            exact.append(e)
            continue
        if explicit_ids:
            continue  # Entry explicitly targets different check IDs
        blob = f"{e.get('component', '')} {e.get('topic', '')} {e.get('findings', '')}".lower()
        kws = next((v for pfx, v in domain_hint_map.items() if cid.startswith(pfx)), ())
        if kws and any(k in blob for k in kws):
            related.append(e)
            continue
        comp_words = set(e.get("component", "").lower().replace("-", " ").replace("_", " ").split())
        if (comp_words & c_tokens) or (c.get("domain") == "payments" and "payment" in blob) or (c.get("domain") == "ai-ml" and "agent" in blob):
            related.append(e)
    return (exact + related)[:2]


def _match_threats_for_check(c: Dict, threats: List[Dict]) -> List[Dict]:
    """Select up to 2 applicable horizon-scan threats matching this check's domain and risk class."""
    cid = c["id"]
    matched: List[Dict] = []
    for t in threats:
        tid = t.get("id", "")
        pfx_tuple = _THREAT_CHECK_MAP.get(tid)
        if pfx_tuple:
            if any(cid.startswith(p) for p in pfx_tuple):
                matched.append(t)
        elif c.get("domain") in t.get("domains", []) or c.get("category") in t.get("domains", []):
            matched.append(t)
        if len(matched) >= 2:
            break
    return matched


def _queue_items(ledger: Dict, depth: str = "standard", check_ids: Optional[set] = None) -> List[Dict]:
    items = [c for c in ledger["checks"] if c["needs_review"]]
    if depth != "hard":
        items = [c for c in items if c["requirement"] != "optional"]
    if check_ids is not None:
        items = [c for c in items if c["id"] in check_ids]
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
    return [c for t in (0, 1, 2) for c in _interleave_tier(by_tier[t], _within_tier_key)]


def _render_queue_text(
    ledger: Dict,
    items: List[Dict],
    depth: str = "standard",
    heading: Optional[str] = None,
    extra_notice: Optional[str] = None,
) -> str:
    """Render a check worklist enriched with matched project research, threats, and local RAG cards."""
    req_rank = {"mandatory": 0, "conditional": 1, "recommended": 2, "optional": 3}

    def _tier(c: Dict) -> int:
        sev = c["catalog_severity"]
        dim = _dimension(c)
        if sev == "blocker" or (sev == "major" and c["requirement"] == "mandatory"):
            return 0
        if sev == "major" or dim in ("Architecture, Scalability & Performance", "Frontend & UX", "SEO & Discoverability", "AI & ML"):
            return 1
        return 2

    _ = req_rank
    target = (ledger.get("audit") or {}).get("target")
    audit_focus = (ledger.get("audit") or {}).get("focus") or "all"
    research_entries: List[Dict] = []
    threats: List[Dict] = []
    kb_patterns: List[Dict] = []
    kb_guides: List[Dict] = []
    kb_timeline: List[Dict] = []
    research_warning = ""
    if target and os.path.isdir(target):
        try:
            research_entries = read_existing_research(target).get("entries", [])
            threats = horizon_scan(target, discovery=ledger.get("discovery"))
            kb_res = retrieve_kb(
                target,
                focus=audit_focus,
                discovery=ledger.get("discovery"),
            ) or {}
            kb_patterns = kb_res.get("patterns") or []
            kb_guides = kb_res.get("guides") or []
            kb_timeline = kb_res.get("timeline_rules") or []
        except OSError:  # intentional: research ledger is optional during audit review queue generation
            pass
        except ValueError as exc:
            research_warning = f"Warning: could not parse existing research ledger ({exc})."

    dim_counts: Dict[str, int] = {}
    for c in items:
        d = _dimension(c)
        dim_counts[d] = dim_counts.get(d, 0) + 1

    out = [heading or f"# Review queue — {len(items)} checks need judgement", ""]
    if extra_notice:
        out += [extra_notice, ""]
    if research_warning:
        out += [f"> {research_warning}", ""]
    if not research_entries and target and os.path.isdir(target):
        out += ["> Warning: No project research entries found in `.igotchu/research.json`. Run `igc.py research-plan` + `search_web` + `igc.py research` + `igc.py research-verify` for full research-backed coverage.", ""]
    out += ["Cover all applicable dimensions below, not only security blockers. Read the cited code (do not trust detector text alone), then record each result:",
           "", "| Dimension | Checks in queue |", "|---|---|"]
    for d, cnt in sorted(dim_counts.items()):
        out.append(f"| {d} | {cnt} |")
    if kb_guides or kb_timeline:
        out.append("")
        if kb_guides:
            out.append("Active Local RAG Guides: " + ", ".join(f"`{g['path']}`" for g in kb_guides[:5]))
        if kb_timeline:
            out.append("Active Standards Guardrails: " + ", ".join(f"`{r['id']}` ({r['effective_date']})" for r in kb_timeline[:5]))
    out += ["", "```", "python3 <SKILL_DIR>/scripts/igc.py record <ledger.json> --check <ID> --state PASS|ISSUE|NA|UNVERIFIED \\",
            "  --reasoning '<Classify as Genuine Issue or Meaningful Improvement; state practical impact and why it matters>' \\",
            "  --evidence 'path/to/file.ts:42::what this line shows' [--evidence ...] [--severity major --confidence high --kind issue|improvement]", "```", "",
            "Rules: PASS needs evidence that meets the acceptance criterion; NA needs evidence that the condition is absent; "
            "exclude low-value style nitpicks and intentional configurable defaults; if you cannot tell, leave it UNVERIFIED.", ""]

    matched_entry_ids: set = set()
    per_check_research: Dict[str, List[Dict]] = {}
    for c in items:
        m = _match_research_for_check(c, research_entries)
        per_check_research[c["id"]] = m
        matched_entry_ids.update(e["id"] for e in m)

    custom_or_unmatched = [
        e for e in research_entries
        if e.get("out_of_catalog") or e["id"] not in matched_entry_ids
    ]
    if custom_or_unmatched:
        out.append("## Project-Specific Research & Out-of-Catalog Discoveries")
        out.append("")
        out.append("Investigate these project-specific findings alongside the review queue; record confirmed code impacts under the mapped umbrella check or retain them in the research ledger.")
        out.append("")
        for e in custom_or_unmatched:
            umb = e.get("umbrella_check") or (", ".join(e.get("candidate_checks") or []) or "standalone project risk")
            tag = "Out-of-catalog risk" if e.get("out_of_catalog") else "Unmatched research entry"
            st = "External recommendation (verify locally)" if e.get("finding_status") == "external-recommendation" else "Verified applicability"
            out.append(f"- **{e['id']} ({e.get('component')}): {e.get('topic')}** [{tag}, {st}, mapped: `{umb}`]")
            out.append(f"  - Risk/Findings: {_short(e.get('risk_summary') or e.get('findings') or '')}")
            if e.get("applicability"):
                out.append(f"  - Applicability: {_short(e['applicability'], 180)}")
            if e.get("project_evidence"):
                out.append(f"  - Code evidence: {'; '.join(e['project_evidence'][:4])}")
            src_urls = [s.get("url") or s.get("title") for s in (e.get("sources") or []) if s.get("url") or s.get("title")]
            if src_urls:
                out.append(f"  - Sources: {', '.join(src_urls[:3])}")
        out.append("")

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
        for e in per_check_research.get(c["id"], []):
            st = "External best practice (verify in code)" if e.get("finding_status") == "external-recommendation" else "Verified project research"
            umb_note = " (out-of-catalog risk mapped to this umbrella check)" if e.get("out_of_catalog") else ""
            topic_lbl = f" {e.get('topic')}" if e.get("topic") else ""
            out.append(f"  - Research context [{e['id']}] ({st}{umb_note}){topic_lbl}: {_short(e.get('risk_summary') or e.get('findings') or '')} | Applicability: {_short(e.get('applicability', ''), 140)}")
            if e.get("project_evidence"):
                out.append(f"    - Project evidence: {'; '.join(e['project_evidence'][:3])}")
            src_urls = [s.get("url") or s.get("title") for s in (e.get("sources") or []) if s.get("url") or s.get("title")]
            if src_urls:
                out.append(f"    - Sources: {', '.join(src_urls[:2])}")
            if e.get("unresolved_questions"):
                out.append(f"    - Unresolved to investigate: {'; '.join(e['unresolved_questions'][:2])}")
        for th in _match_threats_for_check(c, threats):
            out.append(f"  - Emerging hazard [{th['id']}]: {th['title']}. Verify: {_short(th['mitigation'], 180)}")
        for kp in [p for p in kb_patterns if c["id"] in (p.get("checks") or [])][:2]:
            steps_txt = "; ".join(kp.get("probe_steps") or [])
            out.append(f"  - Local RAG pattern [{kp['id']}]: {_short(kp.get('symptom', ''), 180)}" + (f" | Verify: {_short(steps_txt, 160)}" if steps_txt else ""))
            if kp.get("false_positive_guard"):
                out.append(f"    - Guard: {_short(kp['false_positive_guard'], 140)}")
        if c["id"] == "BE-AUTHZ-001":
            idr = [r for r in ledger["artifacts"].get("routes", []) if r.get("has_id_param")]
            for r in idr[:20]:
                out.append(f"  - route {r['method']} {r['path']} at {r['file']}:{r['line']} (auth: {r['auth']})")
        out.append("")
    return "\n".join(out)


_SHARD_SPECS = [
    ("security", "Security & Supply Chain", ("security", "supply-chain"), "references/topics/security.md"),
    ("seo-frontend", "SEO & Frontend UX", ("content-seo", "frontend"), "references/domains/content-seo.md, references/domains/frontend.md"),
    ("data-payments", "Data Integrity & Payments", ("data", "payments"), "references/domains/data.md, references/domains/payments-commerce.md"),
    ("backend-ops", "Backend, Architecture, Operations, Infra & AI", ("backend", "operations", "infrastructure", "mobile", "ai-ml", "universal"), "references/domains/backend.md, references/topics/operations.md, references/domains/ai-ml.md"),
]


def _shard_for_check(c: Dict) -> str:
    dom = (c.get("domain") or "").lower()
    for slug, _, doms, _ in _SHARD_SPECS:
        if dom in doms:
            return slug
    return "backend-ops"


def review_queue(ledger: Dict, depth: str = "standard") -> str:
    """Markdown worklist of checks needing agent judgement, enriched with matched project research."""
    items = _queue_items(ledger, depth=depth)
    text = _render_queue_text(ledger, items, depth=depth)
    if len(text.encode("utf-8")) > 38000:
        notice = (
            f"> Large Queue Notice ({len(text.encode('utf-8'))} bytes): This combined queue exceeds 38 KB and may be truncated by file-read limits. "
            "Read `queues/index.md` and work through the compact domain shards under `queues/*.md` (each kept under 36 KB) so zero checks are skipped."
        )
        text = _render_queue_text(ledger, items, depth=depth, extra_notice=notice)
    return text


def write_sharded_queues(ledger: Dict, out_dir: str, depth: str = "standard", max_bytes: int = 34000) -> Dict[str, List[str]]:
    """Write domain-sharded worklists under <out_dir>/queues/, splitting oversized shards cleanly."""
    qdir = os.path.join(out_dir, "queues")
    os.makedirs(qdir, exist_ok=True)
    # Clean stale shard files before re-writing
    for old_fn in os.listdir(qdir):
        if old_fn.endswith(".md"):
            try:
                os.remove(os.path.join(qdir, old_fn))
            except OSError:
                pass

    items = _queue_items(ledger, depth=depth)
    by_shard: Dict[str, List[Dict]] = {slug: [] for slug, _, _, _ in _SHARD_SPECS}
    for c in items:
        by_shard[_shard_for_check(c)].append(c)

    written: Dict[str, List[str]] = {}
    index_lines = [
        f"# Domain-Sharded Review Queues ({len(items)} checks total)",
        "",
        "Each shard below is sized under 36 KB so agents can read every check without hitting file-read truncation limits.",
        "",
        "| Shard File | Domain Scope | Checks | Bytes | Lines | Load References | Check IDs |",
        "|---|---|---|---|---|---|---|",
    ]
    for slug, title, _, refs in _SHARD_SPECS:
        shard_items = by_shard.get(slug) or []
        if not shard_items:
            continue
        written[slug] = []
        # Partition into chunks <= max_bytes so no single shard hits read truncation
        chunks: List[List[Dict]] = []
        cur: List[Dict] = []
        for it in shard_items:
            trial = cur + [it]
            trial_txt = _render_queue_text(ledger, trial, depth=depth, heading=f"# {title} Queue ({len(trial)} checks)")
            if cur and len(trial_txt.encode("utf-8")) > max_bytes:
                chunks.append(cur)
                cur = [it]
            else:
                cur = trial
        if cur:
            chunks.append(cur)

        multi = len(chunks) > 1
        for idx, chunk in enumerate(chunks, 1):
            fname = f"{slug}-part{idx}.md" if multi else f"{slug}.md"
            part_lbl = f" (Part {idx}/{len(chunks)})" if multi else ""
            body = _render_queue_text(ledger, chunk, depth=depth, heading=f"# {title}{part_lbl} ({len(chunk)} checks)")
            fpath = os.path.join(qdir, fname)
            with open(fpath, "w", encoding="utf-8") as fh:
                fh.write(body)
            written[slug].append(fpath)
            cids_str = ", ".join(x["id"] for x in chunk)
            index_lines.append(
                f"| `queues/{fname}` | {title}{part_lbl} | {len(chunk)} | {len(body.encode('utf-8'))} | {len(body.splitlines())} | `{refs}` | {cids_str} |"
            )

    with open(os.path.join(qdir, "index.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(index_lines) + "\n")
    return written


def refresh_audit_research(audit_dir: str, repo_root: str) -> bool:
    """Sync ledger research_summary, open checks, and review-queue.md after external research completes."""
    ledger_path = os.path.join(audit_dir, "ledger.json")
    if not os.path.isfile(ledger_path):
        return False
    try:
        ledger = read_json(ledger_path)
    except (OSError, ValueError):
        return False

    existing_research = read_existing_research(repo_root)
    res_entries = existing_research.get("entries", [])
    audit_meta = ledger.setdefault("audit", {})
    focus = audit_meta.get("focus") or "all"
    depth = audit_meta.get("depth") or "standard"
    kb_data = retrieve_kb(
        repo_root,
        focus=focus,
        discovery=ledger.get("discovery"),
    ) or {}
    audit_meta["research_summary"] = {
        "status": "recorded" if res_entries else "unresearched",
        "entries_count": len(res_entries),
        "kb_patterns": [p["id"] for p in kb_data.get("patterns") or []],
    }

    research_by_check: Dict[str, List[Dict]] = {}
    for re_entry in res_entries:
        if re_entry.get("out_of_catalog") or re_entry.get("unresolved_questions") or re_entry.get("risk_summary"):
            mapped = list(re_entry.get("candidate_checks") or [])
            if re_entry.get("umbrella_check"):
                mapped.append(re_entry["umbrella_check"])
            for cid in mapped:
                research_by_check.setdefault(cid, []).append(re_entry)

    for entry in ledger.get("checks", []):
        linked = research_by_check.get(entry.get("id"))
        prov_state = (entry.get("provisional") or {}).get("state")
        if linked and prov_state == "PASS" and not entry.get("final"):
            entry["needs_review"] = True
            ids = ", ".join(r["id"] for r in linked[:3])
            hint = entry.get("review_hint") or ""
            if "Verify project-specific research discovery" not in hint:
                entry["review_hint"] = f"Verify project-specific research discovery ({ids}) before retaining detector PASS. {hint}".strip()

    write_json(ledger_path, ledger)
    with open(os.path.join(audit_dir, "review-queue.md"), "w", encoding="utf-8") as fh:
        fh.write(review_queue(ledger, depth))
    write_sharded_queues(ledger, audit_dir, depth)
    return True
