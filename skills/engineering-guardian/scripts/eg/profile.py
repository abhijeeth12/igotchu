"""Project engineering profile and baseline scaffolding (`init`) and drift detection (`context`).

Writes only inside <repo>/.engineering-guardian/. Never touches CLAUDE.md, AGENTS.md,
README or other developer-owned files; it prints a suggested snippet instead.
"""
from __future__ import annotations

import json
import os
from typing import Dict, List

from .catalog import evaluate_applicability, load_catalog
from .discover import discover
from .util import now_iso, read_json, skill_dir, write_json

EG_DIR = ".engineering-guardian"
LEVEL_TITLES = [("mandatory", "Mandatory"), ("conditional", "Conditionally mandatory"),
                ("recommended", "Strongly recommended"), ("optional", "Optional")]

INSTRUCTION_SNIPPET = """## Engineering Guardian
This project keeps an engineering profile and baseline in `.engineering-guardian/`
(PROFILE.md, BASELINE.md, decisions/). Before planning or changing auth, payments,
data/migrations, infrastructure, public APIs or AI features, use the
engineering-guardian skill to assess the change against the baseline.
"""


def _template(name: str) -> str:
    with open(os.path.join(skill_dir(), "templates", name), encoding="utf-8") as fh:
        return fh.read()


def build_baseline_rows(disc: Dict) -> Dict[str, List[Dict]]:
    rows: Dict[str, List[Dict]] = {k: [] for k, _ in LEVEL_TITLES}
    rows["uncertain"], rows["future"] = [], []
    for c in load_catalog():
        a = evaluate_applicability(c, disc)
        if a["status"] == "not_applicable":
            continue
        item = {"id": c["id"], "title": c["title"], "severity": c["severity"], "part": c["evidence_category"], "status": c["status"]}
        if a["status"] == "uncertain":
            rows["uncertain"].append(dict(item, why=a["reasoning"]))
        elif c["requirement"] == "optional" and c["status"] == "designed":
            rows["future"].append(item)
        else:
            rows[c["requirement"]].append(item)
    return rows


def _profile_md(disc: Dict) -> str:
    units = []
    for u in disc["units"]:
        techs = "; ".join(f"{cat}: {', '.join(t['label'] + ('' if t['strength'] == 'strong' else ' (declared only)') for t in ts)}"
                          for cat, ts in sorted(u["technologies"].items()))
        cmds = ", ".join(f"{k}=`{v}`" for k, v in u["commands"].items()) or "none discovered"
        units.append(f"### `{u['path']}` — {u['kind']} ({u['name']})\n- Languages: {', '.join(u['languages']) or '—'}\n"
                     f"- Technologies: {techs or '—'}\n- Commands: {cmds}\n- Source files: {u['source_files']}, test files: {u['test_files']}")
    strong = sorted(k for k, v in disc["signals"].items() if v["strength"] == "strong")
    weak = sorted(k for k, v in disc["signals"].items() if v["strength"] == "weak")
    conflicts = "\n".join(f"- {c['unit']}: {c['category']} → {', '.join(c['technologies'])}" for c in disc["conventions"]["library_conflicts"]) or "- none detected"
    return _template("PROFILE.md").format(
        generated=now_iso(), root=os.path.basename(disc["root"]),
        monorepo="yes (" + (", ".join(disc["monorepo"]["markers"]) or "multiple manifests") + ")" if disc["monorepo"]["is_monorepo"] else "no",
        units="\n\n".join(units), strong=", ".join(strong) or "—", weak=", ".join(weak) or "—",
        ci=", ".join(disc["ci"]) or "none found in repository", conflicts=conflicts,
        instruction_files=", ".join(disc["instruction_files"]) or "none")


def _baseline_md(disc: Dict) -> str:
    rows = build_baseline_rows(disc)
    def table(items, extra=False):
        if not items:
            return "_None._"
        head = "| Check | Severity at stake | Part | Status |" + (" Why uncertain |" if extra else "")
        sep = "|---|---|---|---|" + ("---|" if extra else "")
        body = [f"| {i['id']} {i['title']} | {i['severity']} | {i['part']} | {i['status']} |" + (f" {i['why'][:160]} |" if extra else "") for i in items]
        return "\n".join([head, sep] + body)
    sections = "\n\n".join(f"### {title}\n\n{table(rows[key])}" for key, title in LEVEL_TITLES)
    return _template("BASELINE.md").format(generated=now_iso(), sections=sections,
                                           uncertain=table(rows["uncertain"], extra=True), future=table(rows["future"]))


def init(root: str, force: bool = False) -> Dict:
    base = os.path.join(root, EG_DIR)
    os.makedirs(os.path.join(base, "decisions"), exist_ok=True)
    disc = discover(root)
    written, skipped = [], []

    def put(rel: str, content: str, always: bool = False):
        path = os.path.join(base, rel)
        if os.path.exists(path) and not (force or always):
            skipped.append(rel)
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        written.append(rel)

    write_json(os.path.join(base, "profile.json"), disc)
    written.append("profile.json")
    put("PROFILE.md", _profile_md(disc))
    put("BASELINE.md", _baseline_md(disc))
    put("decisions/README.md", _template("decisions-README.md"))
    put("decisions/0000-template.md", _template("adr.md"))
    put("accepted-risks.json", json.dumps([], indent=2) + "\n")
    put("config.json", json.dumps({"exclude": [], "hooks": {"risk_reminders": False},
                                   "release_policy": {"block_on": ["blocker"], "require_independent_verification": ["blocker"]}}, indent=2) + "\n")
    put(".gitignore", "audits/\n")
    return {"dir": base, "written": written, "skipped_existing": skipped, "instruction_snippet": INSTRUCTION_SNIPPET,
            "existing_instruction_files": disc["instruction_files"], "discovery": disc}


def drift(root: str, write: bool = True) -> Dict:
    """Compare current discovery with the stored profile.json. Reports what the baseline must absorb."""
    path = os.path.join(root, EG_DIR, "profile.json")
    if not os.path.exists(path):
        return {"error": f"No {EG_DIR}/profile.json — run `eg.py init` first."}
    old = read_json(path)
    new = discover(root)
    old_s = {k: v["strength"] for k, v in old["signals"].items()}
    new_s = {k: v["strength"] for k, v in new["signals"].items()}
    added = sorted(k for k in new_s if k not in old_s)
    removed = sorted(k for k in old_s if k not in new_s)
    strengthened = sorted(k for k in new_s if old_s.get(k) == "weak" and new_s[k] == "strong")
    def techs(d):
        return {f"{u['path']}:{t['label']}" for u in d["units"] for ts in u["technologies"].values() for t in ts}
    t_added, t_removed = sorted(techs(new) - techs(old)), sorted(techs(old) - techs(new))
    newly_applicable = []
    if added or strengthened:
        for c in load_catalog():
            before = evaluate_applicability(c, old)["status"]
            after = evaluate_applicability(c, new)["status"]
            if before != "applies" and after == "applies":
                newly_applicable.append(f"{c['id']} {c['title']} ({c['requirement']})")
    if write:
        write_json(path, new)
    return {"signals_added": added, "signals_removed": removed, "signals_strengthened": strengthened,
            "technologies_added": t_added, "technologies_removed": t_removed, "newly_applicable_checks": newly_applicable,
            "baseline_review_needed": bool(added or removed or strengthened or t_added or t_removed)}
