"""Final verification: deterministic rules that challenge provisional conclusions.

Nothing becomes PASS here that was not already supported; this stage only confirms,
downgrades or flags. It also emits a challenge list for an independent reviewer
(a separate subagent or a fresh session) to re-derive the riskiest conclusions.
"""
from __future__ import annotations

import json
import os
import re
from datetime import date
from typing import Dict, List, Tuple

from .catalog import catalog_index, load_catalog, requires_na_confirmation
from .report import is_evidence_dismissed
from .util import Repo, contains_secret, git_info, is_unimported_example, now_iso, redact, split_evidence_ref, write_json

PASS_KINDS = {"A": {"file", "detector", "command"}, "B": {"runtime", "command"}, "C": {"user"}}
CORROBORATING_ISSUE_KINDS = {"file", "detector", "command", "runtime", "user"}


def _parse_evidence_ref(ref: str) -> Tuple[str, str]:
    """Split an evidence reference into (path, optional_line_str) safely.

    Preserves colons in paths and Windows drive letters, and handles
    references that omit a trailing ':line'.
    """
    return split_evidence_ref(ref)


def _check_evidence(repo: Repo, ev: Dict) -> Tuple[bool, str]:
    kind = ev.get("kind")
    ref = ev.get("ref")
    if kind == "file" and (ref is None or not str(ref).strip()):
        return False, "empty file evidence path"
    if kind in ("file", "detector") and ref:
        path, line = _parse_evidence_ref(str(ref))
        is_virtual = path in (".", "./", "(repository root)") or (path.startswith("(") and path.endswith(")"))
        if kind == "detector" and is_virtual:
            return True, ""
        if not path or is_virtual:
            return False, f"invalid file evidence path: {ref}"
        rel, err = repo.resolve_evidence_path(path)
        if err:
            return False, err
        if not repo.exists(rel):
            return False, f"referenced file no longer exists: {rel}"
        if line and int(line) < 1:
            return False, f"{ref}: line number must be >= 1"
        text = repo.read(rel)
        if text is None:
            if line and int(line) > 1:
                return False, f"{ref}: cannot verify line {line} on binary or oversized file"
            return True, ""
        lines = text.splitlines()
        if line and int(line) > len(lines):
            return False, f"{ref}: line beyond end of file ({len(lines)} lines)"
        if ev.get("file_hash") and repo.file_hash(rel) != ev["file_hash"]:
            if ev.get("excerpt") and line:
                n = int(line)
                window = "\n".join(lines[max(0, n - 4):n + 3])
                if ev["excerpt"].rstrip("…").strip()[:60] not in redact(window):
                    return False, f"{ref}: file changed since evidence was collected and the excerpt is no longer there (stale)"
            return True, "file changed since collection but excerpt still present"
    return True, ""


def verify(ledger_path: str, out_dir: str = None) -> Dict:
    with open(ledger_path, encoding="utf-8") as fh:
        ledger = json.load(fh)
    target = ledger["audit"]["target"]
    repo = Repo(target)
    depth = ledger["audit"]["depth"]
    cat = catalog_index(load_catalog())
    log: List[Dict] = []
    head = git_info(target)
    if head.get("commit") and ledger["audit"]["git"].get("commit") and head["commit"] != ledger["audit"]["git"]["commit"]:
        log.append({"check": "*", "rule": "stale-commit", "note": f"Repository HEAD moved from {ledger['audit']['git']['commit'][:10]} to {head['commit'][:10]} since the audit; evidence may be stale."})
    accepted = {a["check_id"]: a for a in ledger.get("accepted_risks", []) if a.get("check_id")}

    for c in ledger["checks"]:
        cdef = cat.get(c["id"], {})
        src = c["verification"] or c["provisional"]
        state, sev, conf = src["state"], src.get("severity"), src.get("confidence")
        notes = []
        valid_evs = []
        for ev in c["evidence"]:
            if is_evidence_dismissed(ev, c):
                continue
            ok, why = _check_evidence(repo, ev)
            if ok:
                valid_evs.append(ev)
            else:
                ev["invalid"] = why
                notes.append(f"evidence rejected: {why}")
        open_findings = [f for f in c["findings"] if not f.get("dismissed")]
        if state == "ISSUE FOUND":
            kept_evs = []
            for ev in valid_evs:
                ref = ev.get("ref") or ""
                path, _ = split_evidence_ref(str(ref))
                if ev["kind"] in ("file", "detector") and path and not path.startswith("(") and is_unimported_example(repo, path):
                    ev["invalid"] = "unimported example/demo/template file not wired into production"
                    notes.append(f"example file excluded from issue evidence: {path}")
                else:
                    kept_evs.append(ev)
            valid_evs = kept_evs
            for f in open_findings:
                if is_unimported_example(repo, f["file"]):
                    f["suppressed"] = "unimported_example"
            open_findings = [f for f in open_findings if not is_unimported_example(repo, f["file"])]
        # Legacy or manually edited findings lacking confidence default conservatively to "low"
        # so unverified findings still block PASS without crashing.
        strong_open = [f for f in open_findings if str(f.get("confidence") or "low").lower() in ("high", "medium")]
        by_agent = src.get("by") not in ("script",)

        if state == "PASS":
            kinds = {e["kind"] for e in valid_evs}
            need = PASS_KINDS[c["evidence_category"]]
            if not kinds & need:
                state, notes = "UNVERIFIED", notes + [f"PASS rejected: Part {c['evidence_category']} requires evidence of kind {sorted(need)}; have {sorted(kinds) or 'none'}"]
            elif strong_open:
                state, sev, conf = "ISSUE FOUND", c["catalog_severity"], strong_open[0]["confidence"]
                notes.append(f"PASS contradicted by {len(strong_open)} undismissed detector finding(s) (e.g. {strong_open[0]['file']}:{strong_open[0]['line']}); dismiss each with a reason or fix")
            elif open_findings:
                state = "UNVERIFIED"
                notes.append(f"PASS blocked by {len(open_findings)} low-confidence finding(s) that were neither dismissed nor addressed")
            elif by_agent and not c["verification"] and c["catalog_severity"] in ("blocker", "major") and c["requirement"] == "mandatory":
                if depth == "hard":
                    state = "UNVERIFIED"
                    notes.append("hard audit: agent PASS on a mandatory blocker/major check awaits independent verification")
                else:
                    notes.append("PASS not independently verified (listed in challenge.md)")
            elif not by_agent and c.get("domain") == "content-seo" and c.get("evidence_category") == "A":
                env_caveat = any("confirm" in (e.get("note") or "").lower() for e in valid_evs)
                if env_caveat:
                    notes.append("Part A static config check passed conditionally; runtime HTTP behavior still requires igc.py probe seo verification")
        elif state == "NOT APPLICABLE":
            appl = c["applicability"]
            if not appl.get("reasoning") or not (valid_evs or appl.get("evidence")):
                state = "UNVERIFIED"
                notes.append("N/A rejected: no recorded investigation/evidence")
            elif appl.get("by", "script") in ("script",) or str(appl.get("by", "")).startswith("detector:"):
                if requires_na_confirmation(cdef) if cdef else False:
                    state = "UNVERIFIED"
                    notes.append("N/A from signal search needs confirmation for this mandatory high-impact check (record NA with evidence after investigating alternatives)")
        elif state == "ISSUE FOUND":
            corroborating_evs = [
                e for e in valid_evs
                if e.get("kind") in CORROBORATING_ISSUE_KINDS
                and not e.get("dismissed")
                and not (e.get("kind") == "detector" and str(e.get("source", "")).startswith("detector:"))
            ]
            if not (corroborating_evs or open_findings):
                state = "UNVERIFIED"
                c["suspected_severity"] = sev or c["catalog_severity"]
                non_det_evs = [
                    e for e in valid_evs
                    if not e.get("dismissed")
                    and not (e.get("kind") == "detector" and str(e.get("source", "")).startswith("detector:"))
                ]
                if non_det_evs and all(e.get("kind") in ("research", "absence", "discovery") for e in non_det_evs):
                    notes.append("ISSUE rejected: research-only evidence cannot establish a confirmed defect without corroborating code, runtime, or operational evidence")
                else:
                    notes.append("ISSUE rejected: no surviving evidence")
            elif not sev or not conf:
                sev = sev or c["catalog_severity"]
                conf = conf or "low"
            if state == "ISSUE FOUND" and conf == "low" and not by_agent and not c["verification"]:
                state = "UNVERIFIED"
                notes.append(f"suspected issue (low-confidence detector match, {sev} if real) — confirm or dismiss")
                c["suspected_severity"] = sev
            if state == "ISSUE FOUND" and not open_findings and not by_agent:
                state = "UNVERIFIED"
                notes.append("all detector findings were dismissed; re-evaluate the check")
            from .catalog import SEVERITY_ORDER
            prov_entry = c.get("provisional") or {}
            has_rationale = bool(
                src.get("severity_rationale")
                or (c["verification"] and prov_entry.get("severity") == sev and prov_entry.get("severity_rationale"))
            )
            if state == "ISSUE FOUND" and sev and SEVERITY_ORDER.index(sev) > SEVERITY_ORDER.index(c["catalog_severity"]) and c["catalog_severity"] == "blocker" \
                    and not has_rationale:
                notes.append(f"severity lowered from catalog '{c['catalog_severity']}' to '{sev}' without --severity-rationale")
        elif state == "BLOCKED" and not src.get("reasoning"):
            notes.append("BLOCKED without a reason")
        if c["verification"] and c["provisional"] and c["verification"]["state"] != c["provisional"]["state"]:
            notes.append(f"independent verification changed {c['provisional']['state']} -> {c['verification']['state']}")

        acc = accepted.get(c["id"])
        if acc and state == "ISSUE FOUND":
            expired = acc.get("expires") and acc["expires"] < date.today().isoformat()
            if expired:
                notes.append(f"accepted risk expired on {acc['expires']}")
            elif sev == "blocker" and not acc.get("release_override"):
                notes.append("blocker cannot be accepted without release_override: true (and remains listed as a blocker)")
                c["accepted_risk"] = dict(acc, effective=False)
            else:
                c["accepted_risk"] = dict(acc, effective=True)
        fkind = src.get("finding_kind") if state == "ISSUE FOUND" else None
        if state == "ISSUE FOUND":
            if sev == "blocker":
                fkind = "issue"
            elif not fkind:
                fkind = "improvement" if sev in ("minor", "info") else "issue"
        c["final"] = {"state": state, "severity": sev if state == "ISSUE FOUND" else None,
                      "finding_kind": fkind if state == "ISSUE FOUND" else None,
                      "confidence": conf if state in ("ISSUE FOUND", "PASS", "NOT APPLICABLE") else None,
                      "independently_verified": bool(c["verification"]),
                      "verified_by": (c["verification"] or {}).get("by"),
                      "notes": notes, "at": now_iso()}
        for n in notes:
            log.append({"check": c["id"], "rule": "verify", "note": n})

    redacted = [0]

    def scrub(o):
        if isinstance(o, str):
            if contains_secret(o):
                redacted[0] += 1
                return redact(o)
            return o
        if isinstance(o, list):
            return [scrub(x) for x in o]
        if isinstance(o, dict):
            return {k: scrub(v) for k, v in o.items()}
        return o

    ledger = scrub(ledger)  # per string, so line-anchored patterns see the value's real boundaries
    if redacted[0]:
        log.append({"check": "*", "rule": "redaction", "note": f"{redacted[0]} secret-like string(s) found in the ledger and redacted"})
    ledger["verification_log"] = log
    ledger["verified_at"] = now_iso()
    write_json(ledger_path, ledger)
    out_dir = out_dir or os.path.dirname(os.path.abspath(ledger_path))
    with open(os.path.join(out_dir, "challenge.md"), "w", encoding="utf-8") as fh:
        fh.write(challenge_list(ledger))
    return ledger


ADVERSARIAL_QUESTIONS = {
    "security": [
        "Could another route, HTTP method, or unauthenticated handler bypass this control?",
        "Is this security control active in production or disabled/mocked in test/dev modes? (Local-only dev guards tied strictly to NODE_ENV === 'development' are intentional convenience, whereas platform checks like VERCEL !== '1' leave self-hosted production unprotected.)",
        "Does the implementation rely on client-supplied identifiers without tenancy verification?",
    ],
    "backend": [
        "Does this endpoint validate input types, array bounds, and maximum payload size?",
        "Are error responses sanitized or do they leak stack traces and database internal structures?",
        "Can concurrent requests execute out-of-order and violate idempotency?",
        "Do async handlers avoid blocking the event loop, and do list endpoints bound pagination and avoid N+1 queries?",
    ],
    "frontend": [
        "Does SSR/RSC caching avoid leaking authenticated or user-specific state across requests?",
        "Can untrusted user or API content reach dangerouslySetInnerHTML/innerHTML without sanitization?",
        "Do mutating actions prevent double-submission, handle narrow mobile viewports cleanly, and surface recoverable errors?",
        "Do large client bundles or unoptimized raw images degrade LCP and initial page load?",
    ],
    "content-seo": [
        "Is this route genuinely public and intended for organic search, or an internal/authenticated route shielded by auth or X-Robots-Tag: noindex in middleware, next.config, or _headers?",
        "Check parent layout files, wrapper components (<SEO>, <Head>), and child components (e.g. <Hero> rendering <h1>): is metadata or heading logic inherited or duplicated cleanly rather than absent site-wide?",
        "Is the flagged behavior intentional or environment-specific (e.g. VERCEL_ENV preview guard in robots.ts, Vercel/Netlify default preview noindex, deliberate GPTBot opt-out, or XML namespace http://schema.org / sitemaps.org URI)?",
        "Are runtime claims (redirect chains, HTTP 404 vs soft-200 status, post-JS rendered DOM, Core Web Vitals) backed by recorded Part B probe evidence (probe seo / probe browser), keeping missing browser tools BLOCKED rather than PASS?",
        "Trace dynamic [slug] routes with loading.tsx/Suspense (generateMetadata vs page body notFound()) and cross-check robots, sitemap, canonical hints, and trailingSlash/redirect rules for conflicts.",
        "Is the claimed SEO impact technically accurate rather than hype (canonicals are hints not strict directives, E-E-A-T is not an isolated ranking score, LocalBusiness schema does not govern Map Pack ranking, and missing llms.txt or retired HowTo/SearchAction schema is not a penalty or defect)?",
    ],
    "universal": [
        "Are non-trivial business rules decoupled from HTTP/UI handlers cleanly enough to test without a server?",
        "Does error handling preserve structured codes and context without swallowing exceptions or leaking stack traces?",
    ],
    "data": [
        "Can concurrent transactions read stale state and overwrite each other (lost updates)?",
        "Does this migration lock high-traffic tables or cause downtime on large datasets?",
        "Are foreign key cascades and deletion constraints explicitly handled?",
    ],
    "ai-ml": [
        "Can untrusted user content break out of prompt delimiters and instruct the model?",
        "Are autonomous agent tools bounded by strict turn limits and human confirmation for destructive actions?",
        "Are retrieved RAG documents filtered by the user's tenant permissions before inclusion?",
    ],
    "payments": [
        "Can client tampering alter the price, quantity, or currency submitted to the payment gateway?",
        "Does webhook signature verification enforce timestamp tolerances against replay attacks?",
        "Are decimal arithmetic calculations performed with exact minor units/integers rather than IEEE 754 floats?",
    ],
    "infrastructure": [
        "Can an SSRF reach cloud metadata service (169.254.169.254) without IMDSv2 token enforcement?",
        "Do containers run as unprivileged non-root users with read-only root filesystems?",
    ],
    "operations": [
        "Does this service implement circuit breakers or timeouts for third-party outbound HTTP calls?",
        "Are unhandled promise rejections, panics, and uncaught exceptions captured and logged cleanly?",
    ],
    "supply-chain": [
        "Are third-party GitHub Actions pinned to full commit SHAs rather than mutable branch/tags?",
        "Are all dependencies pinned in lockfiles and scanned for known advisories?",
    ],
}


def challenge_reasons(ledger: Dict) -> List[Tuple[Dict, str, List[str]]]:
    """Return all claims requiring independent blind re-derivation with reasons and refs."""
    items = []
    for c in ledger["checks"]:
        f = c.get("final")
        if not f:
            continue
        prov = c.get("provisional") or {}
        pending_hard_pass = (
            f["state"] == "UNVERIFIED"
            and prov.get("state") == "PASS"
            and prov.get("by") not in ("script", None)
            and any("awaits independent verification" in n for n in (f.get("notes") or []))
        )
        reason = None
        if (
            (f["state"] == "PASS" and prov.get("by") != "script")
            or pending_hard_pass
        ) and not f.get("independently_verified") and c.get("requirement") == "mandatory":
            reason = "agent PASS on a mandatory check"
        elif f["state"] == "ISSUE FOUND" and f.get("severity") in ("blocker", "major") and not f.get("independently_verified"):
            reason = f"{f['severity']} issue — confirm it is real and the severity is right"
        elif f["state"] == "NOT APPLICABLE" and c.get("requirement") == "mandatory" and (c.get("applicability") or {}).get("by") not in ("script",) and not f.get("independently_verified"):
            reason = "agent N/A on a mandatory check"
        elif c.get("suspected_severity") in ("blocker", "major"):
            reason = f"suspected {c['suspected_severity']} issue awaiting confirmation"
        elif f["state"] == "PASS" and not f.get("independently_verified") and c.get("domain") == "content-seo" and any(
            "confirm" in (e.get("note") or "").lower() for e in c.get("evidence", [])
        ):
            reason = "conditional static SEO PASS - confirm production branch and runtime behavior"
        if reason:
            open_f = [x for x in c.get("findings", []) if not x.get("dismissed")]
            refs = [
                e.get("ref")
                for e in c.get("evidence", [])
                if e.get("ref") and not e.get("invalid") and not is_evidence_dismissed(e, c)
            ][:6] + [f"{x.get('file', '')}:{x.get('line', 1)}" for x in open_f[:4]]
            items.append((c, reason, refs))
    return items


def audit_completeness(ledger: Dict) -> Dict:
    """Measure review-queue closure and blind adversarial verification completeness."""
    depth = ((ledger.get("audit") or {}).get("depth") or "standard").lower()
    checks = ledger.get("checks") or []
    in_scope_q = [c for c in checks if depth == "hard" or c.get("requirement") != "optional"]
    touched = sum(1 for c in in_scope_q if c.get("history"))
    remaining_items = [c for c in in_scope_q if c.get("needs_review")]
    remaining = len(remaining_items)
    remaining_mandatory = sum(1 for c in remaining_items if c.get("requirement") == "mandatory")
    q_total = touched + remaining
    q_pct = (touched / q_total * 100.0) if q_total > 0 else 100.0
    open_challenges = len(challenge_reasons(ledger))
    verified_challenges = sum(1 for c in checks if (c.get("final") or {}).get("independently_verified"))
    total_challenges = open_challenges + verified_challenges
    return {
        "queue_total": q_total,
        "queue_recorded": touched,
        "queue_remaining": remaining,
        "queue_remaining_mandatory": remaining_mandatory,
        "queue_closure_pct": round(q_pct, 1),
        "challenge_open": open_challenges,
        "challenge_verified": verified_challenges,
        "challenge_total": total_challenges,
    }


def challenge_list(ledger: Dict) -> str:
    """Claims an independent reviewer must re-derive from source (reasoning deliberately omitted)."""
    items = challenge_reasons(ledger)
    out = [f"# Independent verification — {len(items)} claims to challenge", "",
           "You are verifying, not confirming. For each claim: read the acceptance criterion, then read the code yourself starting from the refs",
           "(and searching beyond them — the original reviewer may have looked in the wrong place). Do not read the original reasoning first.",
           "Record your independently derived result with:", "",
           "```", "python3 <SKILL_DIR>/scripts/igc.py record <ledger.json> --verify --by verifier --check <ID> --state <PASS|ISSUE|NA|UNVERIFIED> \\",
           "  --reasoning '...' --evidence 'path:line::note' [--severity ... --confidence ...]", "```", "",
           "Then re-run `igc.py verify` and `igc.py report`.", ""]
    for c, reason, refs in items:
        dom = c.get("domain", "")
        adv_questions = ADVERSARIAL_QUESTIONS.get(dom, [
            "Are there any alternative routes or configurations that bypass this control?",
            "Is the cited implementation actually invoked in the production request path?",
        ])
        prov_state = (c.get("provisional") or {}).get("state")
        claim_label = (
            f"{prov_state} (provisional; {c['final']['state']} awaiting independent verification)"
            if c["final"]["state"] == "UNVERIFIED" and prov_state == "PASS"
            else c["final"]["state"]
        )
        out += [
            f"## {c['id']} — {c['title']}",
            f"- Claim: **{claim_label}**" + (f" ({c['final']['severity']})" if c['final'].get('severity') else ""),
            f"- Why challenged: {reason}",
            f"- Acceptance criterion: {c['acceptance']}",
            f"- Evidence refs: {', '.join(r for r in refs if r) or 'none'}",
            "- **Adversarial Challenge Questions** (attempt to refute the claim):",
        ]
        for q in adv_questions:
            out.append(f"  * {q}")
        out.append("")
    return "\n".join(out)
