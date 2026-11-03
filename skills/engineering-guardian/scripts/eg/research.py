"""Project-specific research engine and research ledger management.

Every production system operates on unique combinations of frameworks, versions,
cloud providers, and industry domains. This module records, verifies, and audits
authoritative research (standards, advisories, framework docs, failure modes)
persisted in `.engineering-guardian/research.json`.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .util import now_iso, read_json, write_json

RESEARCH_FILE = "research.json"
EG_DIR = ".engineering-guardian"

# Freshness thresholds in days
FRESHNESS_DAYS = {
    "security-advisory": 60,
    "framework-docs": 180,
    "dependency-version": 90,
    "standard": 365,
    "industry-domain": 180,
    "failure-mode": 365,
}


def _research_path(repo_root: str) -> str:
    return os.path.join(repo_root, EG_DIR, RESEARCH_FILE)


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
    author: str = "agent"
) -> Dict[str, Any]:
    """Record a research entry into the persistent research ledger.
    
    sources: list of dicts with keys: url, title, authority (e.g. 'official-docs', 'cve', 'owasp'), date
    """
    data = load_research(repo_root)
    entry_id = f"RES-{len(data['entries']) + 1:04d}"
    entry = {
        "id": entry_id,
        "recorded_at": now_iso(),
        "author": author,
        "component": component,
        "topic": topic,
        "research_type": research_type,
        "questions": questions,
        "sources": sources,
        "findings": findings,
        "applicability": applicability,
        "candidate_checks": candidate_checks or [],
        "unresolved_questions": unresolved_questions or [],
    }
    data["entries"].append(entry)
    data["last_updated_at"] = now_iso()

    # Index sources in registry
    for s in sources:
        url = s.get("url")
        if url:
            data["sources_registry"][url] = {
                "title": s.get("title", ""),
                "authority": s.get("authority", "general"),
                "date": s.get("date", now_iso()[:10]),
                "referenced_by": list(set(data["sources_registry"].get(url, {}).get("referenced_by", []) + [entry_id]))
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
            # Handle ISO formats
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
            pass  # intentional: entry without valid timestamp skipped
    return results


def summarize_research(repo_root: str) -> str:
    """Render human-readable markdown summary of project research."""
    data = load_research(repo_root)
    entries = data.get("entries", [])
    if not entries:
        return "No project-specific research entries recorded yet in `.engineering-guardian/research.json`."
    lines = [
        f"### Project Research Ledger ({len(entries)} Entries, {len(data.get('sources_registry', {}))} Sources)",
        "",
        "| ID | Component | Topic | Type | Sources | Status |",
        "|---|---|---|---|---|---|",
    ]
    freshness = {f["entry_id"]: f for f in evaluate_freshness(repo_root)}
    for e in entries:
        eid = e["id"]
        f = freshness.get(eid, {})
        status = "STALE" if f.get("stale") else "FRESH"
        src_count = len(e.get("sources", []))
        lines.append(f"| `{eid}` | {e.get('component')} | {e.get('topic')} | {e.get('research_type')} | {src_count} | {status} |")
    return "\n".join(lines)
