"""Recording agent and human judgements into a ledger, with an append-only history.

Raw evidence (file excerpts, command output) is captured by this code, not typed by the
agent, so interpretation (`reasoning`) stays separate from what the repository says.
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional

from .util import Repo, evidence, now_iso, read_json, redact, write_json

STATE_ALIASES = {"PASS": "PASS", "ISSUE": "ISSUE FOUND", "ISSUE FOUND": "ISSUE FOUND", "FAIL": "ISSUE FOUND",
                 "UNVERIFIED": "UNVERIFIED", "NA": "NOT APPLICABLE", "N/A": "NOT APPLICABLE",
                 "NOT APPLICABLE": "NOT APPLICABLE", "BLOCKED": "BLOCKED"}


class RecordError(ValueError):
    pass


def parse_evidence(spec: str, kind: str, repo: Optional[Repo], by: str) -> Dict:
    """`path:line::note`, `path::note`, or free text for user/research/runtime kinds."""
    ref, note = (spec.split("::", 1) + [""])[:2] if "::" in spec else (None, spec)
    if kind == "file":
        if not ref:
            raise RecordError(f"file evidence needs 'path:line::note' (got {spec!r})")
        path, _, line = ref.rpartition(":") if ref.rsplit(":", 1)[-1].isdigit() else (ref, "", "")
        if repo is None or not repo.exists(path):
            raise RecordError(f"evidence file does not exist in target: {path}")
        text = repo.read(path)
        excerpt = None
        if line:
            n = int(line)
            if text is None:
                if n != 1:
                    raise RecordError(f"{path} is binary or exceeds read limit; only line 1 is valid")
            else:
                lines = text.splitlines()
                if n < 1 or n > len(lines):
                    raise RecordError(f"{path} has {len(lines)} lines; line {n} is out of range")
                excerpt = lines[n - 1]
        return evidence("file", f"{path}:{line}" if line else path, note=redact(note), excerpt=excerpt, source=by,
                        file_hash=repo.file_hash(path))
    if kind in ("user", "research") and not note.strip():
        raise RecordError(f"{kind} evidence needs a description of the artifact/source")
    return evidence(kind, ref, note=redact(note), source=by)


def record(ledger_path: str, check_id: str, state: Optional[str] = None, reasoning: str = "", evidence_specs: Optional[List[str]] = None,
           evidence_kind: str = "file", severity: Optional[str] = None, confidence: Optional[str] = None, by: str = "agent",
           verify: bool = False, dismiss: Optional[List[str]] = None, severity_rationale: str = "",
           counterevidence: str = "", scope_searched: Optional[List[str]] = None, limitations: str = "",
           finding_kind: Optional[str] = None) -> Dict:
    ledger = read_json(ledger_path)
    check = next((c for c in ledger["checks"] if c["id"] == check_id), None)
    if check is None:
        raise RecordError(f"check {check_id} is not in this ledger (out of focus or unknown)")
    repo = Repo(ledger["audit"]["target"]) if os.path.isdir(ledger["audit"]["target"]) else None
    new_state = STATE_ALIASES.get((state or "").upper()) if state else None
    if state and not new_state:
        raise RecordError(f"unknown state {state}")
    clean_reasoning = reasoning.strip()
    if not clean_reasoning:
        raise RecordError("--reasoning is required: explain how the evidence meets or violates the acceptance criterion")
    evs = [parse_evidence(s, evidence_kind, repo, by) for s in (evidence_specs or [])]
    for spec in dismiss or []:
        fid, _, why = spec.partition("::")
        f = next((x for x in check["findings"] if str(x.get("id")) == fid.strip()), None)
        if f is None or not why.strip():
            raise RecordError(f"--dismiss needs '<finding id>::<reason>' for an existing finding (got {spec!r})")
        dismiss_meta = {"reason": redact(why.strip()), "by": by, "at": now_iso()}
        f["dismissed"] = dismiss_meta
        target_ref = f"{f['file']}:{f.get('line', 1)}"
        for ev in check.get("evidence", []):
            if ev.get("kind") == "detector" and str(ev.get("source", "")).startswith("detector:") and ev.get("ref") == target_ref and f["message"] in ev.get("note", ""):
                ev["dismissed"] = dismiss_meta
    if new_state == "ISSUE FOUND" and not (severity and confidence):
        raise RecordError("ISSUE requires --severity and --confidence")
    if finding_kind is not None:
        if finding_kind not in ("issue", "improvement"):
            raise RecordError(f"unknown --kind '{finding_kind}'; expected 'issue' or 'improvement'")
        if new_state and new_state != "ISSUE FOUND":
            raise RecordError("--kind is only valid when recording --state ISSUE")
    if new_state in ("PASS", "NOT APPLICABLE", "ISSUE FOUND") and not (evs or check["evidence"] or check["findings"]):
        raise RecordError(f"{new_state} requires at least one --evidence item")
    if clean_reasoning.lower() in ("looks good", "looks fine", "seems fine", "is secure", "checked", "ok", "fine"):
        raise RecordError(f"--reasoning '{reasoning}' is too vague. State concrete observations, files, and controls inspected.")
    entry = {"state": new_state, "severity": severity, "confidence": confidence, "reasoning": redact(reasoning), "by": by, "at": now_iso()}
    if finding_kind:
        entry["finding_kind"] = finding_kind
    if severity_rationale:
        entry["severity_rationale"] = redact(severity_rationale)
    if counterevidence:
        entry["counterevidence"] = redact(counterevidence)
    if scope_searched:
        entry["scope_searched"] = [redact(s) for s in scope_searched]
    if limitations:
        entry["limitations"] = redact(limitations)
    check["evidence"].extend(evs)
    if new_state == "NOT APPLICABLE":
        check["applicability"] = {"status": "not_applicable", "reasoning": redact(reasoning), "by": by, "evidence": evs or check["applicability"].get("evidence", [])}
    elif new_state and check["applicability"]["status"] != "applies":
        check["applicability"] = {"status": "applies", "reasoning": f"Confirmed by {by}: {redact(reasoning)}", "by": by,
                                  "evidence": evs or check["applicability"].get("evidence", [])}
    if verify:
        if not new_state:
            raise RecordError("--verify requires --state (the independently re-derived result)")
        entry["method"] = "independent re-derivation" if by != (check["provisional"] or {}).get("by") else "same-actor review"
        check["verification"] = entry
    elif new_state:
        check["provisional"] = entry
        check["needs_review"] = False
    check["history"].append({"at": now_iso(), "by": by, "action": "verify" if verify else "record", "state": new_state,
                             "evidence_added": len(evs), "dismissed": dismiss or []})
    write_json(ledger_path, ledger)
    return check
