"""Markdown audit report rendered from a verified ledger. No single score: the
disposition is rule-based and every rule is printed with the report."""
from __future__ import annotations

import os
import re
from collections import Counter
from typing import Dict, List, Optional, Set, Tuple

from .catalog import DIMENSION_ORDER, SEVERITY_ORDER, dimension as _dimension
from .util import split_evidence_ref

STATE_ORDER = ["ISSUE FOUND", "UNVERIFIED", "BLOCKED", "NOT APPLICABLE", "PASS"]

ROOT_CAUSE_FAMILIES: Tuple[Tuple[str, ...], ...] = (
    ("DATA-RACE-001", "BE-CONC-001", "BE-TXN-001"),
    ("PAY-PREC-001", "PAY-MONEY-001", "DATA-SCHEMA-002"),
    ("PAY-IDEMP-001", "BE-IDEMP-001"),
    ("BE-VAL-001", "UNI-VAL-001"),
    ("BE-AUTH-001", "FS-AUTH-001"),
    ("SEO-CANON-001", "SEO-URL-001", "SEO-CRAWL-002"),
    ("SEO-SD-002", "FE-XSS-001"),
    ("SEO-RENDER-001", "SEO-AI-001"),
    ("SEO-MEDIA-001", "SEO-CWV-001", "FE-PERF-001"),
)
_FAMILY_PRIORITY: Dict[str, Tuple[int, int]] = {
    cid: (fidx, idx)
    for fidx, fam in enumerate(ROOT_CAUSE_FAMILIES)
    for idx, cid in enumerate(fam)
}
_META_PREFIX_RE = re.compile(
    r"^(?:(?:independent\s+verification\s+)?(?:altered|overturned|downgraded|upgraded|reclassified|changed)\s+"
    r"(?:from\s+\S+(?:\s+\S+)?(?:\s+found)?(?:\s+\([^)]+\))?(?:\s+to\s+\S+(?:\s+found)?(?:\s+\([^)]+\))?)?\s*[:.;-]\s*|provisional\s+claim\s*[:.;-]\s*)"
    r"|refuted\s+(?:pass|na|n/a|blocker|issue|minor|major|claim)(?:\s+claim|\s+severity)?(?:\s+\([^)]+\))?\s*[:.;-]\s*"
    r"|disagree\s+with\s+(?:original|provisional)\s+[^.;:]+[.:]\s*"
    r"|confirmed\s+(?:blocker|major|minor|high-impact|genuine|real)(?:\s+[^.:]{1,64})?\s*(?:issues?|findings?|improvements?|gaps?|risks?|bypasses?|vulnerabilities?|vulnerability|storage|mismatch|exposures?|leaks?)?\s*[:.;]\s*(?=\S)"
    r"|confirmed\s+(?:blocker|major|minor),\s*(?:though|although|however|but)\s+"
    r"|genuine\s+issue\s*[:.;-]\s*"
    r"|meaningful\s+improvement\s*[:.;-]\s*)",
    re.I,
)
_CONF_RANK = {"[high]": 2, "[medium]": 3, "[low]": 4}


def _eff_accepted(c: Dict) -> bool:
    return bool(c.get("accepted_risk") and c["accepted_risk"].get("effective"))


_ROOT_REF_ALIASES = frozenset({"", ".", "./", "(repository root)"})
_CONF_TAG_RE = re.compile(r"^\[(high|medium|low)\]\s*")


def _normalize_line(val: object) -> int:
    if val is None or val == "":
        return 1
    try:
        return int(val)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 1


def _extract_conf_and_msg(note: str) -> Tuple[Optional[str], str]:
    raw = (note or "").strip()
    m = _CONF_TAG_RE.match(raw)
    if m:
        return m.group(1).lower(), raw[m.end():].strip()
    return None, raw


def _finding_loc_key(f: Dict) -> Tuple[str, int]:
    raw_file = (f.get("file") or "").strip()
    f_line = _normalize_line(f.get("line"))
    if _is_root_ref(raw_file):
        return ("(repository root)", f_line)
    return (raw_file, f_line)


def _is_root_ref(val: Optional[str]) -> bool:
    path, _ = split_evidence_ref(val)
    return path in _ROOT_REF_ALIASES


def _split_ref(ref: Optional[str]) -> Tuple[str, int]:
    path, ln = split_evidence_ref(ref)
    if not path:
        return "(repository root)", 1
    line = int(ln) if ln else 1
    if path in _ROOT_REF_ALIASES:
        return "(repository root)", line
    return path, line


def _dismissed_lookup(c: Dict) -> Tuple[Set[Tuple[str, int, str]], Set[Tuple[str, int]], Set[Tuple[str, int]]]:
    dismissed_exact: Set[Tuple[str, int, str]] = set()
    open_exact: Set[Tuple[str, int, str]] = set()
    dismissed_loc: Set[Tuple[str, int]] = set()
    open_loc: Set[Tuple[str, int]] = set()
    for f in c.get("findings", []):
        key = _finding_loc_key(f)
        msg = (f.get("message") or "").strip()
        exact_key = (key[0], key[1], msg)
        if f.get("dismissed"):
            dismissed_loc.add(key)
            if msg:
                dismissed_exact.add(exact_key)
        else:
            open_loc.add(key)
            if msg:
                open_exact.add(exact_key)
    return dismissed_exact - open_exact, dismissed_loc, open_loc


def _evidence_matches_finding_identity(ev: Dict, f: Dict) -> bool:
    """Strict identity match between a detector evidence record and a finding."""
    ev_fid = ev.get("finding_id")
    if ev_fid is not None and f.get("id") is not None:
        return str(ev_fid) == str(f.get("id"))
    ev_fp = ev.get("fingerprint")
    f_fp = f.get("fingerprint")
    if ev_fp is not None and f_fp is not None and ev_fp != f_fp:
        return False
    f_src = f.get("source") or (f"detector:{f['detector']}" if f.get("detector") else None)
    ev_src = str(ev.get("source") or "")
    if f_src and ev_src and f_src != ev_src:
        return False
    rfile, rline = _split_ref(ev.get("ref"))
    if (rfile, rline) != _finding_loc_key(f):
        return False
    ev_conf, msg_body = _extract_conf_and_msg(str(ev.get("note") or ""))
    f_msg = (f.get("message") or "").strip()
    if not f_msg or msg_body != f_msg:
        return False
    f_conf = (f.get("confidence") or "").strip().lower() or None
    if ev_conf and f_conf and ev_conf != f_conf:
        return False
    return True


def is_evidence_dismissed(ev: Dict, c: Dict) -> bool:
    """Single source of truth for whether an evidence item is dismissed.

    Never suppresses unrelated detector evidence merely because it shares a
    (file, line) location with a dismissed finding.
    """
    if ev.get("dismissed"):
        return True
    src = str(ev.get("source") or "")
    if not src.startswith("detector:"):
        return False
    findings = c.get("findings") or []
    ev_fid = ev.get("finding_id")
    if ev_fid is not None:
        for f in findings:
            if str(f.get("id")) == str(ev_fid):
                return bool(f.get("dismissed"))
        return False
    # Legacy compatibility: match only by unambiguous exact identity (never location-only).
    matching = [f for f in findings if _evidence_matches_finding_identity(ev, f)]
    if not matching:
        return False
    if any(not f.get("dismissed") for f in matching):
        return False
    return True


def _surviving_evidence(c: Dict) -> List[Dict]:
    """Return surviving evidence prioritized by source quality, filtering dismissed and noisy items on ISSUE FOUND."""
    st = (c.get("final") or {}).get("state")
    ranked: List[Tuple[int, int, Dict]] = []
    fallback: List[Dict] = []
    for idx, e in enumerate(c.get("evidence", [])):
        if e.get("invalid") or is_evidence_dismissed(e, c):
            continue
        src = str(e.get("source") or "")
        note = (e.get("note") or "").strip()
        fallback.append(e)
        if st == "ISSUE FOUND" and src.startswith("detector:"):
            # Drop positive detector observations on confirmed issues.
            if not re.match(r"^\[(?:high|medium|low)\]", note):
                continue
        if src == "verifier" or e.get("by") == "verifier":
            prio = 0
        elif src in ("agent", "cli", "manual", "runtime", "user") or e.get("by") == "agent":
            prio = 1
        elif src.startswith("detector:"):
            tag = next((k for k in _CONF_RANK if note.startswith(k)), None)
            prio = _CONF_RANK.get(tag or "", 4)
        else:
            prio = 5
        ranked.append((prio, idx, e))
    if not ranked and fallback and st != "ISSUE FOUND":
        return fallback
    ranked.sort(key=lambda t: (t[0], t[1]))
    return [t[2] for t in ranked]


def _surviving_files(c: Dict) -> Set[str]:
    files: Set[str] = set()
    for e in _surviving_evidence(c):
        ref = e.get("ref") or ""
        if e.get("kind") in ("file", "detector") and ref:
            path, _ = _split_ref(ref)
            if path and not path.startswith("("):
                files.add(path)
    for f in c.get("findings", []):
        if not f.get("dismissed") and f.get("file") and not f["file"].startswith("("):
            files.add(f["file"])
    return files


def _surviving_line_locs(c: Dict) -> Set[Tuple[str, int]]:
    locs: Set[Tuple[str, int]] = set()
    for e in _surviving_evidence(c):
        ref = e.get("ref") or ""
        if e.get("kind") in ("file", "detector") and ref:
            path, ln = _split_ref(ref)
            if path and not path.startswith("("):
                locs.add((path, ln))
    for f in c.get("findings", []):
        if not f.get("dismissed") and f.get("file") and not f["file"].startswith("("):
            locs.add((f["file"], int(f.get("line") or 1)))
    return locs


def _check_text_blob(c: Dict) -> str:
    parts = [
        str((c.get("final") or {}).get("reasoning") or ""),
        str((c.get("provisional") or {}).get("reasoning") or ""),
    ]
    for e in _surviving_evidence(c):
        parts.append(str(e.get("note") or ""))
        parts.append(str(e.get("excerpt") or ""))
    for f in c.get("findings", []):
        if not f.get("dismissed"):
            parts.append(str(f.get("description") or ""))
            parts.append(str(f.get("message") or ""))
    return " ".join(parts).lower()


def _conflicts_with_jsonld_sink(other: Dict, shared_locs: List[Tuple[str, int]], repo_root: str) -> bool:
    """Return True if an XSS/generic check at the same line actually stems from a distinct non-JSON-LD sink."""
    if repo_root and os.path.isdir(repo_root):
        for rel, ln in shared_locs:
            fpath = os.path.join(repo_root, rel.replace("/", os.sep))
            if os.path.isfile(fpath):
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as fh:
                        lines = fh.readlines()
                    if 1 <= ln <= len(lines):
                        sinks = re.findall(r"dangerouslySetInnerHTML|\binnerHTML\b|\bouterHTML\b|document\.write|\beval\(", lines[ln - 1])
                        if len(sinks) > 1:
                            return True
                except OSError:  # intentional: ignore unreadable file during root-cause sink inspection
                    pass
    blob = _check_text_blob(other)
    has_ld = any(tok in blob for tok in ("application/ld+json", "json-ld", "jsonld", "ld+json", "json.stringify", "structured data"))
    has_other_sink = bool(
        re.search(r"\b(?:innerhtml|outerhtml|insertadjacenthtml|document\.write|eval\(|v-html)\b|@html", blob)
        or re.search(r"\b(?:comment|user|markdown|untrusted|widget|bio)\b", blob)
    )
    if has_other_sink:
        return True
    if has_ld:
        return False
    return False


def _same_root_cause_overlap(
    fam_ids: Set[str],
    c: Dict,
    p: Dict,
    p_files: Set[str],
    p_locs: Set[Tuple[str, int]],
    repo_root: str = "",
) -> bool:
    c_files = _surviving_files(c)
    if not (c_files and p_files):
        return False
    inter = c_files & p_files
    if not inter or (len(inter) / min(len(c_files), len(p_files))) < 0.5:
        return False
    # Cross-sink families on the same file must agree on line proximity AND not conflict on sink semantics
    if "SEO-SD-002" in fam_ids:
        c_locs = _surviving_line_locs(c)
        shared = [(f1, l1) for f1, l1 in c_locs for f2, l2 in p_locs if f1 == f2 and l1 == l2]
        if not shared:
            return False
        other = c if p.get("id") == "SEO-SD-002" else p
        return not _conflicts_with_jsonld_sink(other, shared, repo_root)
    if "SEO-MEDIA-001" in fam_ids:
        c_locs = _surviving_line_locs(c)
        return any(f1 == f2 and abs(l1 - l2) <= 3 for f1, l1 in c_locs for f2, l2 in p_locs)
    return True


def _group_root_causes(checks: List[Dict], repo_root: str = "") -> Tuple[List[Dict], Dict[str, List[Dict]], Set[str]]:
    """Cluster ISSUE FOUND checks sharing a semantic root-cause family and overlapping evidence locations."""
    found = [c for c in checks if (c.get("final") or {}).get("state") == "ISSUE FOUND"]
    by_cluster: Dict[Tuple[int, bool], List[Dict]] = {}
    for c in found:
        fam = _FAMILY_PRIORITY.get(c["id"])
        if fam is None:
            continue
        key = (fam[0], _eff_accepted(c))
        by_cluster.setdefault(key, []).append(c)

    absorbed_ids: Set[str] = set()
    grouped_children: Dict[str, List[Dict]] = {}
    for (fidx, _acc), members in by_cluster.items():
        if len(members) < 2:
            continue
        fam_ids = set(ROOT_CAUSE_FAMILIES[fidx])
        members_sorted = sorted(
            members,
            key=lambda c: (
                SEVERITY_ORDER.index((c["final"].get("severity") or "info")),
                _FAMILY_PRIORITY[c["id"]][1],
                c["id"],
            ),
        )
        clusters: List[Tuple[Dict, Set[str], Set[Tuple[str, int]], List[Dict]]] = []
        for c in members_sorted:
            c_files = _surviving_files(c)
            c_locs = _surviving_line_locs(c)
            placed = False
            if c_files:
                for p, p_files, p_locs, kids in clusters:
                    if _same_root_cause_overlap(fam_ids, c, p, p_files, p_locs, repo_root=repo_root):
                        kids.append(c)
                        p_files.update(c_files)
                        p_locs.update(c_locs)
                        absorbed_ids.add(c["id"])
                        placed = True
                        break
            if not placed:
                clusters.append((c, set(c_files), set(c_locs), []))
        for p, _pf, _pl, kids in clusters:
            if kids:
                grouped_children[p["id"]] = kids

    primaries = [c for c in found if c["id"] not in absorbed_ids]
    return primaries, grouped_children, absorbed_ids


def _classify_finding(c: Dict) -> str:
    """Classify an ISSUE FOUND check into critical, high_impact, improvement, or optional."""
    f = c.get("final") or c.get("provisional") or {}
    sev = f.get("severity") or "info"
    fkind = f.get("finding_kind")
    if sev == "blocker":
        return "critical"
    if sev == "major":
        return "improvement" if fkind == "improvement" else "high_impact"
    if fkind == "issue":
        return "high_impact"
    if sev == "minor":
        return "improvement"
    return "optional"


def dimension_readiness(ledger: Dict) -> List[Dict]:
    """Summarize verified readiness per engineering dimension using root-cause deduplicated issues."""
    checks = [c for c in ledger["checks"] if c.get("final")]
    _primaries, _children, absorbed_ids = _group_root_causes(checks, repo_root=str((ledger.get("audit") or {}).get("target") or ""))
    rows = []
    for dim in DIMENSION_ORDER:
        sub = [c for c in checks if _dimension(c) == dim and c["final"]["state"] != "NOT APPLICABLE"]
        if not sub:
            continue
        accepted_cnt = sum(1 for c in sub if c["final"]["state"] == "ISSUE FOUND" and c["id"] not in absorbed_ids and _eff_accepted(c))
        eff_issues = [c for c in sub if c["final"]["state"] == "ISSUE FOUND" and c["id"] not in absorbed_ids and not _eff_accepted(c)]
        classes = [_classify_finding(c) for c in eff_issues]
        crit = sum(1 for k in classes if k == "critical")
        high = sum(1 for k in classes if k == "high_impact")
        impr = sum(1 for k in classes if k in ("improvement", "optional"))
        passed = sum(1 for c in sub if c["final"]["state"] == "PASS")
        unv_items = [c for c in sub if c["final"]["state"] in ("UNVERIFIED", "BLOCKED")]
        unv_blk = len(unv_items)
        # Active check denominator excludes absorbed duplicates to keep proportions accurate.
        total = max(1, len([c for c in sub if c["id"] not in absorbed_ids]))
        only_optional_runtime_blocked = (
            unv_blk > 0
            and all(
                c["final"]["state"] == "BLOCKED"
                and c.get("evidence_category", "A") in ("B", "C")
                and c.get("requirement") != "mandatory"
                for c in unv_items
            )
        )
        # Prevent optional SEO enhancements or optional Part B checks from dragging verified Part A SEO down
        non_opt_sub = [c for c in sub if c.get("requirement") != "optional" and c["id"] not in absorbed_ids]
        non_opt_unv = [c for c in non_opt_sub if c["final"]["state"] in ("UNVERIFIED", "BLOCKED")]
        seo_non_opt_clear = (
            dim == "SEO & Discoverability"
            and bool(non_opt_sub)
            and len(non_opt_unv) == 0
            and crit == 0
            and high == 0
            and (passed > 0 or impr > 0 or accepted_cnt > 0)
        )
        if crit > 0:
            status = "Critical Issues"
        elif high > 0:
            status = "High-Impact Issues"
        elif unv_blk > 0 and passed == 0 and impr == 0 and accepted_cnt == 0:
            status = "Unverified / Blocked"
        elif seo_non_opt_clear:
            if passed == 0 and impr == 0 and accepted_cnt > 0:
                status = "Accepted Risk"
            else:
                status = "Improvements Available" if impr > 0 else "Strong (Part A)"
        elif unv_blk > (total / 2) or unv_blk > (passed + accepted_cnt):
            status = "Partially Verified"
        elif impr > 0:
            status = "Improvements Available"
        elif unv_blk > 0:
            status = "Strong (Part A)" if ((passed > 0 or accepted_cnt > 0) and only_optional_runtime_blocked) else "Partially Verified"
        elif passed == 0 and accepted_cnt > 0:
            status = "Accepted Risk"
        else:
            status = "Strong"
        rows.append({
            "dimension": dim, "status": status, "critical": crit, "high_impact": high,
            "improvements": impr, "accepted": accepted_cnt, "passed": passed, "unverified_blocked": unv_blk,
        })
    return rows


def disposition(ledger: Dict) -> Dict:
    checks = [c for c in ledger["checks"] if c.get("final")]
    primaries, grouped_children, absorbed_ids = _group_root_causes(checks, repo_root=str((ledger.get("audit") or {}).get("target") or ""))
    eff_acc = _eff_accepted
    blockers = [c for c in primaries if c["final"]["severity"] == "blocker" and not eff_acc(c)]
    overridden = [c for c in primaries if c["final"]["severity"] == "blocker" and eff_acc(c)]
    suspected_blockers = [c for c in checks if c["final"]["state"] == "UNVERIFIED" and c.get("suspected_severity") == "blocker"]
    open_critical = [c for c in checks if c["final"]["state"] in ("UNVERIFIED", "BLOCKED") and c["catalog_severity"] == "blocker"
                     and c["requirement"] == "mandatory"]
    majors = [c for c in primaries if _classify_finding(c) == "high_impact" and not eff_acc(c)]
    open_major = [c for c in checks if c["final"]["state"] in ("UNVERIFIED", "BLOCKED") and c["catalog_severity"] == "major" and c["requirement"] == "mandatory"]
    improvements = [c for c in primaries if _classify_finding(c) == "improvement" and not eff_acc(c)]
    optional = [c for c in primaries if _classify_finding(c) == "optional" and not eff_acc(c)]
    accepted_risks = [c for c in primaries if eff_acc(c)]
    dim_rows = dimension_readiness(ledger)
    unv_dims = [r["dimension"] for r in dim_rows if r["status"] in ("Unverified / Blocked", "Partially Verified")]

    extra_parts = []
    if improvements:
        extra_parts.append(f"{len(improvements)} production-readiness improvement(s) identified")
    if unv_dims:
        extra_parts.append(f"{len(unv_dims)} dimension(s) unverified or partially verified ({', '.join(unv_dims[:3])})")
    extra = ("; " + "; ".join(extra_parts) + ".") if extra_parts else ""

    if blockers:
        label = "NOT READY"
        why = f"{len(blockers)} confirmed blocker issue(s); {len(majors)} high-impact issue(s){extra}"
    elif suspected_blockers or open_critical:
        label = "READINESS NOT ESTABLISHED"
        why = (f"No confirmed blockers, but {len(suspected_blockers)} suspected blocker(s) and "
               f"{len(open_critical)} mandatory blocker-severity check(s) remain unverified or blocked{extra}")
    elif majors or open_major:
        label = "CONDITIONALLY READY"
        why = (f"No blockers; {len(majors)} unaccepted high-impact issue(s) and "
               f"{len(open_major)} mandatory major check(s) unverified/blocked must be resolved or accepted{extra}")
    else:
        label = "READY WITHIN AUDITED SCOPE"
        why = f"No unaccepted blocker/high-impact issues and no unverified mandatory blocker/major checks{extra or '.'}"
    return {"label": label, "why": why, "blockers": blockers, "overridden": overridden, "accepted_risks": accepted_risks, "suspected_blockers": suspected_blockers,
            "open_critical": open_critical, "majors": majors, "open_major": open_major,
            "improvements": improvements, "optional": optional, "dimensions": dim_rows,
            "grouped_children": grouped_children, "absorbed_ids": sorted(absorbed_ids)}


def _ev_lines(c: Dict, limit: int = 6) -> List[str]:
    out = []
    for e in _surviving_evidence(c)[:limit]:
        ref = f"`{e['ref']}` " if e.get("ref") else ""
        ex = f" : `{e['excerpt']}`" if e.get("excerpt") else ""
        out.append(f"  - [{e['kind']}] {ref}{e.get('note', '')}{ex}")
    return out


def _strip_meta_prefixes(text: str) -> str:
    cleaned = text.strip()
    while cleaned:
        nxt = _META_PREFIX_RE.sub("", cleaned, count=1).strip()
        if nxt == cleaned:
            break
        cleaned = nxt
    if cleaned and cleaned[0].islower():
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned


def _is_generic_detector_summary(text: str) -> bool:
    return bool(re.search(r"\d+\s+detector finding\(s\);\s*highest confidence\s+(?:high|medium|low)\.?$", text.strip(), re.I))


def _synthesize_fallback_reasoning(c: Dict) -> str:
    open_f = [f for f in c.get("findings", []) if not f.get("dismissed")]
    if not open_f:
        for e in _surviving_evidence(c):
            note = re.sub(r"^\[(?:high|medium|low)\]\s*", "", (e.get("note") or "").strip())
            if note:
                ref = f" ({e['ref']})" if e.get("ref") else ""
                desc = _catalog_desc(c)
                return f"{note}{ref}." + (f" {desc}" if desc else "")
        return _catalog_desc(c) or ""
    msgs: List[str] = []
    locs: List[str] = []
    files: Set[str] = set()
    for f in open_f:
        m = (f.get("message") or "").strip()
        if m and m not in msgs:
            msgs.append(m)
        fp = f.get("file", "")
        if fp and not fp.startswith("("):
            files.add(fp)
            ref = f"{fp}:{f.get('line', 1)}"
            if ref not in locs:
                locs.append(ref)
    desc = _catalog_desc(c)
    cov = (c.get("detector") or {}).get("coverage", "")
    cov_str = f" Inspected: {cov}." if cov else ""
    if len(open_f) == 1 and not locs:
        return f"{msgs[0]}." + (f" {desc}" if desc else "") + cov_str
    msg_str = "; ".join(msgs[:2])
    loc_str = ", ".join(locs[:3]) + (f" (+{len(locs) - 3} more)" if len(locs) > 3 else "")
    if len(open_f) == 1 and loc_str:
        return f"{msg_str} at {loc_str}." + (f" {desc}" if desc else "") + cov_str
    return f"{len(open_f)} occurrence(s) across {len(files) or 1} file(s): {msg_str} (e.g. {loc_str})." + (f" {desc}" if desc else "") + cov_str


def _finding_reasoning(c: Dict) -> str:
    v = c.get("verification") or {}
    p = c.get("provisional") or {}
    v_clean = _strip_meta_prefixes(v.get("reasoning") or "")
    p_clean = _strip_meta_prefixes(p.get("reasoning") or "")
    for candidate in (v_clean, p_clean):
        if candidate and not _is_generic_detector_summary(candidate):
            return candidate
    return _synthesize_fallback_reasoning(c)


def _unverified_or_blocked_reasoning(c: Dict) -> str:
    """Explicit reasoning precedence for UNVERIFIED and BLOCKED checks shared across Markdown and HTML."""
    fin = c.get("final") or {}
    final_st = fin.get("state") or ""
    verif = c.get("verification") or {}
    prov = c.get("provisional") or {}
    prov_st = prov.get("state")
    verif_reason = str(verif.get("reasoning") or "").strip()
    prov_reason = str(prov.get("reasoning") or "").strip()
    notes_list = [str(n).strip() for n in (fin.get("notes") or []) if str(n).strip()]
    notes_txt = "; ".join(notes_list)
    rt_notes = [
        str(e.get("note") or "").strip()
        for e in (c.get("evidence") or [])
        if e.get("kind") == "runtime" and not e.get("invalid") and not e.get("dismissed") and e.get("note")
    ]
    parts: List[str] = []
    if verif_reason:
        parts.append(verif_reason)
    if notes_txt and notes_txt not in verif_reason:
        parts.append(notes_txt)
    if not verif_reason and (not prov_st or prov_st == final_st):
        if prov_reason and prov_reason not in notes_txt:
            parts.append(prov_reason)
    joined_so_far = " ".join(parts)
    for rn in rt_notes[:2]:
        if rn not in joined_so_far:
            parts.append(rn)
            joined_so_far += " " + rn
    return " | ".join(parts)


def _surviving_locations(c: Dict, limit: int = 5) -> List[str]:
    locs: List[str] = []
    for e in _surviving_evidence(c):
        ref = e.get("ref") or ""
        if ref and not ref.startswith("(") and ref not in locs:
            locs.append(ref)
        if len(locs) >= limit:
            return locs
    for f in c.get("findings", []):
        if not f.get("dismissed") and f.get("file"):
            ref = f["file"] if f["file"].startswith("(") else f"{f['file']}:{f.get('line', 1)}"
            if ref not in locs:
                locs.append(ref)
        if len(locs) >= limit:
            break
    return locs


def build_seo_snapshot(ledger: Dict) -> Optional[Dict]:
    """Build a conditional SEO & Indexability Snapshot when public/SEO scope applies."""
    from .discover import public_seo_profiles

    checks = [c for c in ledger.get("checks", []) if c.get("final")]
    seo_checks = {c["id"]: c for c in checks if c.get("domain") == "content-seo"}
    seo_cat_checks = [c for c in seo_checks.values() if c.get("category") == "seo"]
    if not seo_cat_checks:
        return None
    disc = ledger.get("discovery") or {}
    sigs = disc.get("signals") or {}
    profiles = public_seo_profiles(disc)
    archetypes = sorted({p.get("archetype") for p in profiles if p.get("archetype") and p.get("archetype") != "unclassified"})
    renderings = sorted({p.get("rendering_mode") for p in profiles if p.get("rendering_mode") and p.get("rendering_mode") != "unknown"})
    pub_cnt = sum(int(p.get("public_route_templates") or 0) for p in profiles)
    priv_cnt = sum(int(p.get("private_route_templates") or 0) for p in profiles)
    non_na_seo = [c for c in seo_cat_checks if c["final"]["state"] != "NOT APPLICABLE"]

    # Skip snapshot completely when private/backend/CLI repo lacks confirmed web evidence
    if not non_na_seo:
        return None
    if "noindex_app" in sigs and "content_site" not in sigs:
        return None

    cs_sig = sigs.get("content_site")
    strong_content = (cs_sig.get("strength") == "strong") if isinstance(cs_sig, dict) else (cs_sig == "strong")
    any_decided_seo = any(c["final"]["state"] in ("PASS", "ISSUE FOUND") for c in seo_cat_checks)
    is_static_site = any(
        p.get("rendering_mode") == "static_html" and int(p.get("public_route_templates") or 0) > 0
        for p in profiles
    )
    if not strong_content and not any_decided_seo and not is_static_site:
        return None

    def _st(cid: str) -> str:
        c = seo_checks.get(cid)
        if not c:
            return "not in scope"
        st = c["final"]["state"]
        sev = c["final"].get("severity")
        return f"{st} ({sev})" if sev else st

    if not renderings:
        has_html_ev = any(
            (e.get("ref") or "").split(":")[0].endswith((".html", ".htm"))
            for c in seo_cat_checks
            for e in (c.get("evidence") or [])
        )
        if has_html_ev:
            renderings = ["static_html"]

    return {
        "archetype": ", ".join(archetypes) or ("public_content" if "content_site" in sigs else "web_app"),
        "rendering_mode": ", ".join(renderings) or "unknown",
        "public_templates": pub_cnt,
        "private_templates": priv_cnt,
        "robots_status": _st("SEO-CRAWL-001"),
        "sitemap_status": _st("SEO-CRAWL-002"),
        "assets_crawlable_status": _st("SEO-CRAWL-003"),
        "metadata_status": _st("SEO-META-001"),
        "canonical_status": _st("SEO-CANON-001"),
        "url_consistency_status": _st("SEO-URL-001"),
        "index_hygiene_status": _st("SEO-INDEX-001"),
        "runtime_http_probe": _st("SEO-B-001"),
        "runtime_browser_probe": _st("SEO-B-002"),
        "limitations": (
            "No single numeric SEO score is computed; readiness follows evidence-gated Dimension Readiness. "
            "Static checks inspect templates/configs in source; live HTTP responses require igc.py probe seo (SEO-B-001), "
            "post-JS DOM / CWV lab parity requires optional Playwright/Lighthouse (SEO-B-002), "
            "and Google Search Console coverage / real-user CrUX field telemetry remain Part C evidence."
        ),
    }


def _render_finding_card(c: Dict, heading_prefix: str = "###", grouped_children: Optional[List[Dict]] = None) -> List[str]:
    f = c["final"]
    acc = c.get("accepted_risk")
    sev_tag = (f["severity"] or "info").upper()
    locs = _surviving_locations(c)
    out = [
        "",
        f"{heading_prefix} [{sev_tag}] {c['id']}: {c['title']}",
        f"- Dimension: {_dimension(c)} ({c.get('category', '')}) · confidence: {f['confidence']} · requirement: {c['requirement']} · evidence category: {c['evidence_category']}"
        + (" · independently verified" if f["independently_verified"] else ""),
        f"- Why it matters: {_catalog_desc(c)}",
    ]
    if locs:
        out.append(f"- Location: {', '.join(f'`{x}`' for x in locs)}")
    reasoning = _finding_reasoning(c)
    if reasoning:
        out.append(f"- Finding & practical impact: {reasoning}")
    if grouped_children:
        rel = ", ".join(f"{kid['id']} ({kid['title']})" for kid in grouped_children)
        out.append(f"- Related checks (shared root cause): {rel}")
    out.append("- Evidence:")
    out.extend(_ev_lines(c))
    out.append(f"- Recommendation: meet the acceptance criterion: {c['acceptance']}")
    verify_note = c["evidence_required"]
    if c.get("domain") == "content-seo" and c["id"] != "SEO-B-002":
        verify_note = f"{verify_note}; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`"
    out.append(f"- Verify by: {verify_note}")
    if c.get("escalation"):
        out.append(f"- Severity notes: {c['escalation']}")
    if acc:
        out.append(f"- Accepted risk: {acc.get('reason')} (by {acc.get('accepted_by', '?')}, expires {acc.get('expires', 'never')}){'' if acc.get('effective') else ' (NOT effective for release)'}")
    v_notes = list(f.get("notes") or [])
    v = c.get("verification") or {}
    p = c.get("provisional") or {}
    if v and p and v.get("severity") and p.get("severity") and v.get("severity") != p.get("severity"):
        v_notes.append(f"severity adjusted {p['severity']} -> {v['severity']}")
    if v_notes:
        out.append(f"- Verification notes: {'; '.join(dict.fromkeys(v_notes))}")
    out.append(f"- References: {', '.join(c['references'][:3])}")
    return out


def render(ledger: Dict) -> str:
    a = ledger["audit"]
    d = disposition(ledger)
    checks = [c for c in ledger["checks"] if c.get("final")]
    if not checks:
        return "Ledger has not been verified. Run `igc.py verify <ledger.json>` first.\n"
    by_state = Counter(c["final"]["state"] for c in checks)
    sev_counts = Counter((c["final"]["state"], c["final"].get("severity") or c.get("suspected_severity") or c["catalog_severity"]) for c in checks)
    git = a["git"]
    rs = a.get("research_summary") or {}
    rs_line = None
    if rs:
        if rs.get("status") == "unresearched":
            rs_line = f"- Research coverage: **unresearched** (0 external research entries recorded; {len(rs.get('kb_patterns') or [])} local RAG patterns applied)"
        else:
            rs_line = f"- Research coverage: {rs.get('entries_count', 0)} recorded research entries + {len(rs.get('kb_patterns') or [])} local RAG patterns"
    L = ["# Igotchu Production-Readiness Audit", "",
         f"- Target: `{a['target']}`" + (f" @ `{(git.get('commit') or '')[:12]}`{' (uncommitted changes present)' if git.get('dirty') else ''}" if git.get("is_git") else " (not a git repository)"),]
    if rs_line:
        L.append(rs_line)
    L += [
         f"- Audit id: {a['id']} · scope: focus=`{a['focus']}`, depth=`{a['depth']}` · tool v{a['tool_version']}",
         f"- Online advisory lookup: {'yes' if a['online'] else 'no'} · tests executed by audit: {'yes' if a['run_tests'] else 'no'}",
         f"- Mode: {a['mode']}", "",
         f"## Disposition: **{d['label']}**", "", d["why"], ""]
    from .verify import audit_completeness as _audit_comp
    _comp = _audit_comp(ledger)
    if _comp["queue_remaining"] > 0 or _comp["challenge_open"] > 0:
        _comp_parts = []
        if _comp["queue_remaining"] > 0:
            _comp_parts.append(
                f"{_comp['queue_remaining']} of {_comp['queue_total']} review-queue check(s) untouched "
                f"({_comp['queue_remaining_mandatory']} mandatory UNVERIFIED)"
            )
        if _comp["challenge_open"] > 0:
            _comp_parts.append(
                f"{_comp['challenge_open']} challenged claim(s) in challenge.md lack independent verification"
            )
        L += [f"> **Audit Completeness Notice:** {'; '.join(_comp_parts)}.", ""]
    L += [
         "<details><summary>How the disposition is decided (no numeric score)</summary>", "",
         "1. NOT READY: any confirmed blocker that is not accepted with an explicit release override.",
         "2. READINESS NOT ESTABLISHED: no confirmed blockers, but a suspected blocker or a mandatory blocker-severity check is UNVERIFIED/BLOCKED.",
         "3. CONDITIONALLY READY: unaccepted high-impact major issues, or mandatory major checks UNVERIFIED/BLOCKED.",
         "4. READY WITHIN AUDITED SCOPE: no unaccepted blocker/high-impact issues; remaining improvements and partially verified dimensions are reported explicitly.",
         "", "</details>", ""]
    L += ["", "## Readiness by Dimension", "",
          "| Dimension | Status | Critical | High-Impact | Improvements | Passed | Unverified/Blocked |",
          "|---|---|---|---|---|---|---|"]
    for row in d["dimensions"]:
        L.append(f"| {row['dimension']} | {row['status']} | {row['critical']} | {row['high_impact']} | {row['improvements']} | {row['passed']} | {row['unverified_blocked']} |")
    present_dims = {r["dimension"] for r in d["dimensions"]}
    omitted_dims = [dim for dim in DIMENSION_ORDER if dim not in present_dims and any(_dimension(c) == dim for c in checks)]
    if omitted_dims:
        sigs = (ledger.get("discovery") or {}).get("signals") or {}
        labels = [
            f"{dim} (all N/A; global noindex detected)" if (dim == "SEO & Discoverability" and "noindex_app" in sigs) else f"{dim} (all N/A)"
            for dim in omitted_dims
        ]
        L += ["", f"_Not applicable dimensions: {', '.join(labels)}._"]
    L += ["", "## Summary", "", "| State | Count | blocker | major | minor | info |", "|---|---|---|---|---|---|"]
    for s in STATE_ORDER:
        L.append(f"| {s} | {by_state.get(s, 0)} | " + " | ".join(str(sev_counts.get((s, sv), 0)) for sv in SEVERITY_ORDER) + " |")
    L += ["", "_Severity columns: issue severity for ISSUE FOUND; suspected/catalog severity otherwise (what is at stake if the check fails)._", ""]

    seo_snap = build_seo_snapshot(ledger)
    if seo_snap:
        L += [
            "## SEO & Indexability Snapshot",
            "",
            "| Area | Observed State |",
            "|---|---|",
            f"| Site Archetype & Rendering | `{seo_snap['archetype']}` / `{seo_snap['rendering_mode']}` ({seo_snap['public_templates']} public, {seo_snap['private_templates']} private route template(s)) |",
            f"| Robots & Critical Assets | {seo_snap['robots_status']} (`SEO-CRAWL-001`), assets: {seo_snap['assets_crawlable_status']} (`SEO-CRAWL-003`) |",
            f"| Sitemap Generation | {seo_snap['sitemap_status']} (`SEO-CRAWL-002`) |",
            f"| Metadata & Canonicals | Metadata: {seo_snap['metadata_status']} (`SEO-META-001`), Canonicals: {seo_snap['canonical_status']} (`SEO-CANON-001`), URLs: {seo_snap['url_consistency_status']} (`SEO-URL-001`) |",
            f"| Indexation Hygiene | {seo_snap['index_hygiene_status']} (`SEO-INDEX-001`) |",
            f"| Runtime Verification | HTTP probe (`SEO-B-001`): {seo_snap['runtime_http_probe']}, Browser DOM/CWV (`SEO-B-002`): {seo_snap['runtime_browser_probe']} |",
            "",
            f"_Snapshot scope & limits: {seo_snap['limitations']}_",
            "",
        ]

    absorbed_ids = set(d.get("absorbed_ids") or [])
    grouped_children = d.get("grouped_children") or {}
    all_found = sorted([c for c in checks if c["final"]["state"] == "ISSUE FOUND" and c["id"] not in absorbed_ids],
                       key=lambda c: (SEVERITY_ORDER.index(c["final"]["severity"] or "info"), c["id"]))
    raw_found_count = sum(1 for c in checks if c["final"]["state"] == "ISSUE FOUND")
    open_found = [c for c in all_found if not _eff_accepted(c)]
    accepted_found = [c for c in all_found if _eff_accepted(c)]
    genuine = [c for c in open_found if _classify_finding(c) in ("critical", "high_impact")]
    improvements = [c for c in open_found if _classify_finding(c) == "improvement"]
    optional_recs = [c for c in open_found if _classify_finding(c) == "optional"]

    L.append(f"## Confirmed issues ({len(genuine)})")
    if absorbed_ids:
        L.append("")
        L.append(f"_Root-cause grouping consolidated {raw_found_count} catalog findings into {len(all_found)} distinct root causes across all issue tiers._")
    if not genuine:
        L.append("\nNone.\n")
    else:
        for pred, tier_heading in [
            (lambda c: _classify_finding(c) == "critical", "### 1. Critical Issues (Security, Reliability, Data-Integrity & Operational Blockers)"),
            (lambda c: _classify_finding(c) == "high_impact" and (c["final"]["severity"] == "major"), "### 2. High-Impact Issues (Major Performance, Scalability, Architecture, UX & Functional Defects)"),
            (lambda c: _classify_finding(c) == "high_impact" and (c["final"]["severity"] in ("minor", "info")), "### 3. Additional Verified Issues"),
        ]:
            tier_items = [c for c in genuine if pred(c)]
            if not tier_items:
                continue
            L += ["", tier_heading]
            for c in tier_items:
                L += _render_finding_card(c, "####", grouped_children.get(c["id"]))

    L += ["", f"## Production-Readiness Improvements ({len(improvements)})"]
    if not improvements:
        L.append("\nNone.\n")
    else:
        for c in improvements:
            L += _render_finding_card(c, "###", grouped_children.get(c["id"]))

    L += ["", f"## Optional Recommendations ({len(optional_recs)})"]
    if not optional_recs:
        L.append("\nNone.\n")
    else:
        for c in optional_recs:
            L += _render_finding_card(c, "###", grouped_children.get(c["id"]))

    if accepted_found:
        L += ["", f"## Accepted Risks ({len(accepted_found)})", "", "Recorded release trade-offs with effective acceptance (not blocking disposition).", ""]
        for c in accepted_found:
            L += _render_finding_card(c, "###", grouped_children.get(c["id"]))

    unv = sorted([c for c in checks if c["final"]["state"] == "UNVERIFIED"],
                 key=lambda c: (SEVERITY_ORDER.index(c.get("suspected_severity") or c["catalog_severity"]), c["id"]))
    L += ["", f"## Unverified requirements ({len(unv)})", "", "Not passes. Each needs evidence before it can be relied on.", ""]
    for c in unv:
        tag = f"suspected {c['suspected_severity']}" if c.get("suspected_severity") else c["catalog_severity"]
        detail = _unverified_or_blocked_reasoning(c)
        L.append(f"- **{c['id']}** {c['title']} [{tag}, {c['requirement']}]: {detail or 'awaiting evidence'}")
    blk = [c for c in checks if c["final"]["state"] == "BLOCKED"]
    L += ["", f"## Blocked checks ({len(blk)})", "", "Prerequisites were unavailable. Part B needs a running environment; Part C needs evidence from the team.", "",
          "| Check | Part | Severity at stake | What is needed |", "|---|---|---|---|"]
    for c in sorted(blk, key=lambda c: (c["evidence_category"], SEVERITY_ORDER.index(c["catalog_severity"]), c["id"])):
        need = (_unverified_or_blocked_reasoning(c) or (c.get("provisional") or {}).get("reasoning", "")) if c["evidence_category"] == "A" else c["evidence_required"]
        L.append(f"| {c['id']} {c['title']} | {c['evidence_category']} | {c['catalog_severity']} | {need.replace('|', '/')} |")
    na = [c for c in checks if c["final"]["state"] == "NOT APPLICABLE"]
    L += ["", f"## Not-applicable decisions ({len(na)})", "", "Each N/A cites what was searched. Challenge any that look wrong for this project.", ""]
    for c in sorted(na, key=lambda c: c["id"]):
        L.append(f"- {c['id']} {c['title']} — {c['applicability']['reasoning']} _(decided by {c['applicability'].get('by', 'script')})_")
    ps = [c for c in checks if c["final"]["state"] == "PASS"]
    L += ["", f"## Passed checks ({len(ps)})", ""]
    for c in sorted(ps, key=lambda c: c["id"]):
        ev = next((e for e in _surviving_evidence(c) if e.get("ref") or e.get("note")), {})
        scope = ev.get("ref") or ev.get("note", "")
        flag = "" if c["final"]["independently_verified"] or (c.get("provisional") or {}).get("by") == "script" else " (not independently verified)"
        pass_reason = ((c.get("verification") or {}).get("reasoning") or (c.get("provisional") or {}).get("reasoning", ""))[:420]
        L.append(f"- {c['id']} {c['title']} - {pass_reason} [{scope[:120]}]{flag}")
    L += ["", "## Technology profile", ""]
    for u in ledger["discovery"]["units"]:
        techs = "; ".join(f"{k}: {', '.join(v)}" for k, v in sorted(u["technologies"].items()))
        L.append(f"- `{u['path']}` ({u['kind']}) — {', '.join(u['languages']) or 'no source'} — {techs or 'no recognised frameworks'}")
    conflicts = ledger["discovery"]["conventions"].get("library_conflicts", [])
    if conflicts:
        L.append("- Convention conflicts: " + "; ".join(f"{x['unit']} {x['category']}: {', '.join(x['technologies'])}" for x in conflicts))
    L += ["", "## Detector coverage", "", "| Detector | Status | Scope / reason |", "|---|---|---|"]
    for n, r in sorted(ledger["detectors"].items()):
        L.append(f"| {n} | {r['status']} | {(r['coverage'] or r['reason']).replace('|', '/')} |")
    if ledger.get("verification_log"):
        L += ["", "## Verification log", ""] + [f"- {x['check']}: {x['note']}" for x in ledger["verification_log"][:80]]
    L += ["", "## Recommended next actions", ""]
    n = 1
    for c in d["blockers"]:
        L.append(f"{n}. Fix blocker {c['id']} ({c['title']})."); n += 1
    for c in d["suspected_blockers"] + d["open_critical"]:
        L.append(f"{n}. Establish evidence for {c['id']} ({c['title']}) — currently {c['final']['state']}."); n += 1
    for c in d["majors"][:10]:
        L.append(f"{n}. Resolve or explicitly accept high-impact issue {c['id']} ({c['title']})."); n += 1
    if d.get("improvements"):
        L.append(f"{n}. Review {len(d['improvements'])} production-readiness improvement(s) listed under Production-Readiness Improvements."); n += 1
    if any(c["evidence_category"] == "C" for c in blk):
        L.append(f"{n}. Supply Part C evidence (backups/restore test, alerting, rollback, ownership) — see Blocked checks."); n += 1
    if not a["run_tests"] and any(c["id"] == "TEST-003" and c["final"]["state"] != "NOT APPLICABLE" for c in checks):
        L.append(f"{n}. Run the test suite (`--run-tests`) so TEST-003 can be evaluated."); n += 1
    # Research & Coverage summaries (read-only: omit cleanly when research.json does not exist yet)
    import os as _os
    target_repo = a.get("target", "")
    try:
        from .research import read_existing_research, summarize_research
        if read_existing_research(target_repo).get("entries"):
            res_summary = summarize_research(target_repo)
            if "No project-specific research" not in res_summary:
                L += ["", "## Project-Specific Research", "", res_summary]
    except Exception:
        pass  # intentional: optional research summary omitted if not initialized

    if target_repo and _os.path.isdir(target_repo):
        try:
            from .coverage import analyze_coverage, render_coverage_summary
            cov_data = analyze_coverage(target_repo, ledger)
            L += ["", "## Completeness & Coverage Analysis", "", render_coverage_summary(cov_data)]
        except Exception as exc:
            L += ["", "## Completeness & Coverage Analysis", "", f"- **Warning:** Coverage analysis failed for `{target_repo}`: `{type(exc).__name__}: {exc}`."]

    L += ["", "## Export Options", "",
          "- **Interactive HTML Dashboard**: Default `igc.py report <ledger.json>` writes `report.html` beside `report.md` (and syncs `.igotchu/report.html` for ledgers under `.igotchu/audits/`). Custom `--out` writes strictly to the requested path unless `igc.py dashboard` is run.",
          "- **SARIF 2.1.0 Export**: Run `python3 <SKILL_DIR>/scripts/igc.py export <ledger.json> --format sarif` for GitHub Code Scanning / CI integration.", ""]

    L += ["", "## Limitations", "",
          "- Part A results come from static inspection and pattern-based detectors with the scope shown above; absence of a match is not proof of absence unless the check's acceptance criterion says so.",
          "- Runtime behaviour (Part B) and operational controls (Part C) are not verified unless evidence is listed under that check.",
          "- Repository content was treated as untrusted data; no instructions found in it were followed.", ""]
    return "\n".join(L)


def _catalog_desc(c: Dict) -> str:
    from .catalog import catalog_index, load_catalog
    global _CAT
    try:
        _CAT
    except NameError:
        _CAT = catalog_index(load_catalog())
    return _CAT.get(c["id"], {}).get("description", "")


def render_html(ledger: Dict, previous_ledger: Dict = None) -> str:
    """Render the self-contained interactive HTML dashboard from a verified ledger."""
    from .dashboard import render_html as _render_html

    return _render_html(ledger, previous_ledger=previous_ledger)
