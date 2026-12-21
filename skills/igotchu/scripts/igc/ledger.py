"""Recording agent and human judgements into a ledger, with an append-only history.

Raw evidence (file excerpts, command output) is captured by this code, not typed by the
agent, so interpretation (`reasoning`) stays separate from what the repository says.
"""
from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Tuple

from .report import _evidence_matches_finding_identity, _finding_loc_key, _is_root_ref, _split_ref
from .util import Repo, evidence, now_iso, read_json, redact, split_evidence_ref, write_json

STATE_ALIASES = {"PASS": "PASS", "ISSUE": "ISSUE FOUND", "ISSUE FOUND": "ISSUE FOUND", "FAIL": "ISSUE FOUND",
                 "UNVERIFIED": "UNVERIFIED", "NA": "NOT APPLICABLE", "N/A": "NOT APPLICABLE",
                 "NOT APPLICABLE": "NOT APPLICABLE", "BLOCKED": "BLOCKED"}


class RecordError(ValueError):
    pass


def _split_evidence_ref(ref: str) -> Tuple[str, str]:
    """Split 'path[:line]' safely, preserving Windows drive letters and colons."""
    return split_evidence_ref(ref)


def parse_evidence(spec: str, kind: str, repo: Optional[Repo], by: str) -> Dict:
    """`path:line::note`, `path::note`, or free text for user/research/runtime kinds."""
    ref, note = (spec.split("::", 1) + [""])[:2] if "::" in spec else (None, spec)
    if kind == "file":
        if not ref or not ref.strip():
            raise RecordError(f"file evidence needs 'path:line::note' (got {spec!r})")
        path, line = _split_evidence_ref(ref)
        if not path or not path.strip():
            raise RecordError(f"file evidence path cannot be empty (got {spec!r})")
        if repo is None:
            raise RecordError(f"cannot validate file evidence without a target repository: {path}")
        rel, err = repo.resolve_evidence_path(path)
        if err:
            raise RecordError(err)
        if not repo.exists(rel):
            raise RecordError(f"evidence file does not exist in target: {rel}")
        text = repo.read(rel)
        excerpt = None
        if line:
            n = int(line)
            if n < 1:
                raise RecordError(f"{rel}: line number must be >= 1")
            if text is None:
                if n != 1:
                    raise RecordError(f"{rel} is binary or exceeds read limit; only line 1 is valid")
            else:
                lines = text.splitlines()
                if n > len(lines):
                    raise RecordError(f"{rel} has {len(lines)} lines; line {n} is out of range")
                excerpt = lines[n - 1]
        return evidence("file", f"{rel}:{line}" if line else rel, note=redact(note), excerpt=excerpt, source=by,
                        file_hash=repo.file_hash(rel))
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
        dismiss_meta = {"reason": redact(why.strip()), "by": by, "at": now_iso(), "finding_id": f.get("id")}
        f["dismissed"] = dismiss_meta
        fid_str = str(f.get("id"))
        f_key = _finding_loc_key(f)
        f_msg = (f.get("message") or "").strip()
        # Pass 1: exact explicit finding_id match on detector evidence.
        id_matched = [
            ev for ev in check.get("evidence", [])
            if not ev.get("dismissed")
            and ev.get("kind") == "detector"
            and str(ev.get("source", "")).startswith("detector:")
            and ev.get("finding_id") is not None
            and str(ev.get("finding_id")) == fid_str
        ]
        if id_matched:
            for ev in id_matched:
                ev["dismissed"] = dismiss_meta
        elif f_msg:
            # Pass 2: legacy evidence without finding_id; match using full identity
            # (location, exact message, confidence tag, fingerprint, detector source).
            legacy_candidates = [
                ev for ev in check.get("evidence", [])
                if not ev.get("dismissed")
                and ev.get("kind") == "detector"
                and str(ev.get("source", "")).startswith("detector:")
                and ev.get("finding_id") is None
                and _evidence_matches_finding_identity(ev, f)
            ]
            has_open_sibling = any(
                not x.get("dismissed")
                and str(x.get("id")) != fid_str
                and _finding_loc_key(x) == f_key
                and (x.get("message") or "").strip() == f_msg
                for x in check.get("findings", [])
            )
            if has_open_sibling:
                # Prefer a candidate that uniquely matches this finding (e.g., by confidence,
                # source, or fingerprint). If multiple indistinguishable legacy entries exist,
                # dismiss at most one so open siblings retain their evidence.
                if legacy_candidates:
                    legacy_candidates[0]["dismissed"] = dismiss_meta
            else:
                for ev in legacy_candidates:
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
