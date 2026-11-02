"""Part B runtime probes. Safe by construction:
- only GET/HEAD requests, no credentials, no request bodies
- only loopback hosts unless the operator passes --allow-host explicitly
- bounded number of requests, sequential, with a small delay
Results are recorded as `runtime` evidence in a ledger when one is given.
"""
from __future__ import annotations

import re
import time
import urllib.error
import urllib.request
from typing import Dict, List, Optional
from urllib.parse import urljoin, urlparse

from .util import evidence, now_iso, read_json, write_json

LOOPBACK = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}
WANTED_HEADERS = {
    "content-security-policy": "Content-Security-Policy",
    "x-content-type-options": "X-Content-Type-Options",
    "referrer-policy": "Referrer-Policy",
}


class ProbeRefused(ValueError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _guard(base_url: str, allow_hosts: List[str]) -> None:
    host = urlparse(base_url).hostname or ""
    if host not in LOOPBACK and host not in (allow_hosts or []):
        raise ProbeRefused(f"Refusing to probe non-loopback host '{host}'. Pass --allow-host {host} only for an environment you are authorized to test.")


def _get(url: str, timeout: float = 5.0):
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": "engineering-guardian-probe/0.1"})
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}


def probe_headers(base_url: str, paths: List[str], allow_hosts: Optional[List[str]] = None) -> Dict:
    _guard(base_url, allow_hosts or [])
    results = []
    for p in paths[:10]:
        status, headers = _get(urljoin(base_url, p))
        missing = [v for k, v in WANTED_HEADERS.items() if k not in headers]
        if "x-frame-options" not in headers and "frame-ancestors" not in headers.get("content-security-policy", ""):
            missing.append("X-Frame-Options / CSP frame-ancestors")
        if base_url.startswith("https") and "strict-transport-security" not in headers:
            missing.append("Strict-Transport-Security")
        results.append({"path": p, "status": status, "missing": missing})
        time.sleep(0.1)
    ok = all(not r["missing"] for r in results)
    return {"probe": "headers", "base_url": base_url, "at": now_iso(), "results": results, "state": "PASS" if ok else "ISSUE FOUND"}


def probe_auth(base_url: str, routes: List[Dict], allow_hosts: Optional[List[str]] = None, limit: int = 50) -> Dict:
    """Unauthenticated GET against routes believed to be protected. 2xx = exposed."""
    _guard(base_url, allow_hosts or [])
    results = []
    candidates = [r for r in routes if r["method"] in ("GET", "ANY", "ALL") and not r.get("public_hint")
                  and not re.search(r"[:{<\[]", r["path"])][:limit]
    for r in candidates:
        try:
            status, headers = _get(urljoin(base_url, r["path"]))
        except OSError as exc:
            results.append({"route": r["path"], "status": None, "verdict": "unreachable", "error": type(exc).__name__})
            continue
        loc = headers.get("location", "")
        if status in (401, 403) or (300 <= status < 400 and re.search(r"(?i)login|signin|auth", loc)):
            verdict = "protected"
        elif 200 <= status < 300:
            verdict = "EXPOSED"
        else:
            verdict = "inconclusive"
        results.append({"route": r["path"], "file": r.get("file"), "line": r.get("line"), "status": status, "verdict": verdict})
        time.sleep(0.05)
    exposed = [x for x in results if x["verdict"] == "EXPOSED"]
    conclusive = [x for x in results if x["verdict"] in ("protected", "EXPOSED")]
    state = "ISSUE FOUND" if exposed else ("PASS" if conclusive and len(conclusive) == len(results) else "UNVERIFIED")
    return {"probe": "auth", "base_url": base_url, "at": now_iso(), "tested": len(results), "results": results, "state": state,
            "note": "Only parameter-free GET routes are probed; routes with path params and mutating methods need tests."}


def record_probe(ledger_path: str, check_id: str, result: Dict) -> None:
    ledger = read_json(ledger_path)
    c = next((x for x in ledger["checks"] if x["id"] == check_id), None)
    if not c:
        raise ValueError(f"{check_id} not in ledger")
    summary = "; ".join(f"{r.get('route') or r.get('path')}: {r.get('verdict') or r.get('status')}" + (f" missing {', '.join(r['missing'])}" if r.get("missing") else "")
                        for r in result["results"][:20])
    c["evidence"].append(evidence("runtime", result["base_url"], note=f"probe {result['probe']} — {summary}", source="probe"))
    sev = c["catalog_severity"] if result["state"] == "ISSUE FOUND" else None
    c["provisional"] = {"state": result["state"], "severity": sev, "confidence": "high" if result["state"] != "UNVERIFIED" else None,
                        "reasoning": f"Runtime probe against {result['base_url']} at {result['at']}. {result.get('note', '')}", "by": "probe"}
    c["history"].append({"at": now_iso(), "by": "probe", "action": "record", "state": result["state"], "evidence_added": 1, "dismissed": []})
    write_json(ledger_path, ledger)
