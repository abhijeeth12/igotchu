"""SARIF 2.1.0 (Static Analysis Results Interchange Format) exporter.

Converts Igotchu audit ledgers into standard SARIF 2.1.0 output
for ingestion into GitHub Code Scanning, GitLab Security Dashboard, and IDEs.
"""
from __future__ import annotations

import hashlib
import os
from datetime import date
from typing import Any, Dict, List, Optional

from .catalog import catalog_index, load_catalog
from .report import _eff_accepted, _group_root_causes, _surviving_evidence
from .util import TOOL_VERSION, Repo, is_example_path, is_unimported_example, split_evidence_ref

SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
REPO_INFO_URI = "https://github.com/abhijeeth12/igotchu"

SEVERITY_TO_SARIF_LEVEL = {
    "blocker": "error",
    "major": "error",
    "minor": "warning",
    "info": "note",
}


def _result_fingerprint(rule_id: str, uri: str, message: str, snippet: str = "", occurrence: int = 0) -> str:
    norm_msg = " ".join(message.split())
    norm_snip = " ".join(snippet.split())
    parts = [rule_id, uri, norm_msg, norm_snip]
    if occurrence > 0:
        parts.append(str(occurrence))
    payload = "|".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]


def _effective_acceptance(check: Dict[str, Any], accepted_map: Dict[str, Dict[str, Any]], eff_sev: str) -> Optional[Dict[str, Any]]:
    acc = check.get("accepted_risk")
    if isinstance(acc, dict):
        if acc.get("effective"):
            return acc
        return None
    raw_acc = accepted_map.get(check["id"])
    if not isinstance(raw_acc, dict):
        return None
    expires = raw_acc.get("expires")
    if expires and str(expires) < date.today().isoformat():
        return None
    if eff_sev == "blocker" and not raw_acc.get("release_override"):
        return None
    return dict(raw_acc, effective=True)


def to_sarif(ledger: Dict[str, Any], tool_version: Optional[str] = None) -> Dict[str, Any]:
    """Convert an Igotchu ledger to SARIF 2.1.0 JSON format."""
    catalog = catalog_index(load_catalog())
    audit_meta = ledger.get("audit") or {}
    sem_ver = str(tool_version or audit_meta.get("tool_version") or TOOL_VERSION)
    target_root = str(audit_meta.get("target") or "")

    checks = ledger.get("checks", [])
    # Reuse report.py root-cause grouping across verified/effective ISSUE FOUND checks
    group_candidates: List[Dict[str, Any]] = []
    for c in checks:
        fin = c.get("final") or {}
        prov = c.get("provisional") or {}
        eff_st = (fin.get("state") or prov.get("state") or "").upper()
        if eff_st == "ISSUE FOUND":
            c_copy = dict(c)
            if not fin:
                c_copy["final"] = {
                    "state": "ISSUE FOUND",
                    "severity": prov.get("severity") or c.get("catalog_severity") or "info",
                    "finding_kind": prov.get("finding_kind"),
                }
            group_candidates.append(c_copy)
    _primaries, grouped_children, absorbed_ids = _group_root_causes(group_candidates, repo_root=target_root)

    accepted_map = {
        a["check_id"]: a
        for a in (ledger.get("accepted_risks") or [])
        if isinstance(a, dict) and a.get("check_id")
    }

    # Lazily instantiate Repo only when an example-shaped path appears under ISSUE FOUND
    repo_obj: Optional[Repo] = None
    if target_root and os.path.isdir(target_root):
        needs_repo = any(
            is_example_path(str(f.get("file") or ""))
            for c in group_candidates
            for f in (c.get("findings") or [])
        ) or any(
            is_example_path(str(ev.get("ref") or "").rpartition(":")[0] if ":" in str(ev.get("ref") or "") else str(ev.get("ref") or ""))
            for c in group_candidates
            for ev in (c.get("evidence") or [])
        )
        if needs_repo:
            repo_obj = Repo(target_root)

    rules: List[Dict[str, Any]] = []
    results: List[Dict[str, Any]] = []
    seen_rules = set()

    for c in checks:
        cid = c["id"]
        cdef = catalog.get(cid, {})
        sev = c.get("catalog_severity") or cdef.get("severity", "info")
        level = SEVERITY_TO_SARIF_LEVEL.get(sev, "note")

        if cid not in seen_rules:
            seen_rules.add(cid)
            rules.append({
                "id": cid,
                "name": c.get("title", cid),
                "shortDescription": {"text": c.get("title", cid)},
                "fullDescription": {"text": cdef.get("description", c.get("title", cid))},
                "defaultConfiguration": {"level": level},
                "help": {
                    "text": f"Acceptance Criterion: {c.get('acceptance', '')}\nReferences: {', '.join(c.get('references', []))}"
                },
                "properties": {
                    "domain": c.get("domain", ""),
                    "category": c.get("category", ""),
                    "severity": sev,
                },
            })

        if cid in absorbed_ids:
            continue

        findings = c.get("findings", [])
        final_block = c.get("final") or {}
        prov_block = c.get("provisional") or {}
        verif_block = c.get("verification") or {}
        effective_state = (final_block.get("state") or prov_block.get("state") or "").upper()
        if effective_state != "ISSUE FOUND":
            continue

        eff_check_sev = (
            final_block.get("severity")
            or (prov_block.get("severity") if not final_block else None)
            or sev
        )
        sev_overridden = bool(
            final_block.get("severity")
            and final_block.get("severity") != (prov_block.get("severity") or sev)
        ) or bool(
            final_block.get("severity")
            and final_block.get("severity") != sev
        )
        eff_acc = (
            c["accepted_risk"] if _eff_accepted(c)
            else _effective_acceptance(c, accepted_map, eff_check_sev)
        )
        child_ids = [kid["id"] for kid in (grouped_children.get(cid) or [])]

        fp_counts: Dict[str, int] = {}

        def _make_result(uri: str, line_no: int, res_msg: str, snippet_text: str, finding_sev: str, props: Dict[str, Any]) -> Dict[str, Any]:
            base_fp = _result_fingerprint(cid, uri, res_msg, snippet_text, 0)
            occ = fp_counts.get(base_fp, 0)
            fp_counts[base_fp] = occ + 1
            fp = base_fp if occ == 0 else _result_fingerprint(cid, uri, res_msg, snippet_text, occ)
            if child_ids:
                props["absorbed_checks"] = child_ids
            if eff_acc:
                props["accepted_risk"] = True
                acc_reason = str(eff_acc.get("reason") or "Accepted risk")
                acc_by = str(eff_acc.get("accepted_by") or "team")
                acc_exp = str(eff_acc.get("expires") or "never")
                entry: Dict[str, Any] = {
                    "ruleId": cid,
                    "kind": "informational",
                    "message": {"text": res_msg},
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {"uri": uri},
                                "region": {
                                    "startLine": max(1, line_no),
                                    "snippet": {"text": snippet_text},
                                },
                            }
                        }
                    ],
                    "partialFingerprints": {"primaryLocationLineHash": fp},
                    "fingerprints": {"igotchu/v1": fp},
                    "suppressions": [
                        {
                            "kind": "external",
                            "status": "accepted",
                            "justification": f"{acc_reason} (by {acc_by}, expires {acc_exp})",
                        }
                    ],
                    "properties": props,
                }
            else:
                entry = {
                    "ruleId": cid,
                    "level": SEVERITY_TO_SARIF_LEVEL.get(finding_sev, "error"),
                    "message": {"text": res_msg},
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {"uri": uri},
                                "region": {
                                    "startLine": max(1, line_no),
                                    "snippet": {"text": snippet_text},
                                },
                            }
                        }
                    ],
                    "partialFingerprints": {"primaryLocationLineHash": fp},
                    "fingerprints": {"igotchu/v1": fp},
                    "properties": props,
                }
            return entry

        emitted_for_check = False
        for f in findings:
            if f.get("dismissed") or f.get("suppressed"):
                continue
            raw_file = str(f.get("file", "") or "")
            is_repo_root = raw_file.startswith("(") or not raw_file
            if not is_repo_root and repo_obj is not None and is_unimported_example(repo_obj, raw_file):
                continue
            uri = "." if is_repo_root else (raw_file.replace("\\", "/").lstrip("./") or ".")
            line_no = max(1, int(f.get("line") or 1))
            finding_sev = eff_check_sev if sev_overridden else (f.get("severity") or eff_check_sev)
            props: Dict[str, Any] = {
                "confidence": f.get("confidence") or final_block.get("confidence") or "medium",
                "effective_severity": finding_sev,
            }
            if is_repo_root:
                props["scope"] = "repository-root"
            msg_text = str(f.get("message") or f"Issue identified under {cid}: {c.get('title')}")
            results.append(_make_result(uri, line_no, msg_text, str(f.get("excerpt") or ""), finding_sev, props))
            emitted_for_check = True

        # Evidence-only issues (only when no active findings exist and NOT when all structured findings/evidence were dismissed/suppressed)
        if not emitted_for_check:
            raw_surv_evs = _surviving_evidence(c)
            surv_evs = []
            for ev in raw_surv_evs:
                ref = (ev.get("ref") or "").strip()
                is_url_or_meta = not ref or ref.startswith("(") or "://" in ref
                if not is_url_or_meta and repo_obj is not None:
                    p_part, _ = split_evidence_ref(ref)
                    if is_unimported_example(repo_obj, p_part):
                        continue
                surv_evs.append(ev)
            if (findings or raw_surv_evs) and not surv_evs:
                continue
            issue_conf = final_block.get("confidence") or prov_block.get("confidence") or "medium"
            msg_text = (verif_block.get("reasoning") or prov_block.get("reasoning") or f"Issue identified under {cid}: {c.get('title')}").strip()
            seen_locs = set()
            ev_iter = surv_evs if surv_evs else ([{}] if not findings else [])
            for ev in ev_iter:
                ref = (ev.get("ref") or "").strip()
                is_url_or_meta = not ref or ref.startswith("(") or "://" in ref
                if is_url_or_meta:
                    uri = "."
                    line_no = 1
                    loc_key = (".", 1)
                else:
                    p_part, ln_s = split_evidence_ref(ref)
                    line_no = max(1, int(ln_s)) if ln_s else 1
                    uri = p_part.replace("\\", "/").lstrip("./") or "."
                    loc_key = (uri, line_no)
                if loc_key in seen_locs:
                    continue
                seen_locs.add(loc_key)

                props = {
                    "confidence": issue_conf,
                    "effective_severity": eff_check_sev,
                    "evidence_kind": ev.get("kind", "file"),
                }
                if uri == ".":
                    props["scope"] = "repository-root"
                if ref and is_url_or_meta and not ref.startswith("("):
                    props["evidence_ref"] = ref
                ev_note = (ev.get("note") or "").strip()
                res_msg = f"{msg_text} ({ev_note})" if ev_note and ev_note not in msg_text else msg_text
                results.append(_make_result(uri, line_no, res_msg, str(ev.get("excerpt") or ""), eff_check_sev, props))

    return {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Igotchu",
                        "semanticVersion": sem_ver,
                        "informationUri": REPO_INFO_URI,
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }

