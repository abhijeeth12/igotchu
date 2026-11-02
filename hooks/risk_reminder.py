#!/usr/bin/env python3
"""PostToolUse hook (opt-in): remind the agent of relevant checks after it edits a high-risk file.

Silent unless <project>/.engineering-guardian/config.json has {"hooks": {"risk_reminders": true}}.
Emits at most one reminder per risk category per session. Never blocks, never edits files.
"""
import json
import os
import sys
import tempfile

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "skills", "engineering-guardian", "scripts"))


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    project = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()
    try:
        with open(os.path.join(project, ".engineering-guardian", "config.json")) as fh:
            if not json.load(fh).get("hooks", {}).get("risk_reminders"):
                return 0
    except (OSError, ValueError):
        return 0
    path = (event.get("tool_input") or {}).get("file_path") or ""
    if not path:
        return 0
    rel = os.path.relpath(os.path.abspath(path), project)
    if rel.startswith(".."):
        return 0
    from eg.triage import triage  # imported lazily: the opt-out path stays fast

    t = triage(project, files=[rel], run_detectors=True)
    if t["risk"] not in ("high", "critical"):
        return 0
    cats = sorted(c for c in t["categories"] if c not in ("general-code", "tests", "docs"))
    state = os.path.join(tempfile.gettempdir(), f"eg-hook-{event.get('session_id', 'none')}.json")
    try:
        seen = set(json.load(open(state)))
    except (OSError, ValueError):
        seen = set()
    new = [c for c in cats if c not in seen]
    findings = [f for f in t["quick_findings"] if f["file"] == rel]
    if not new and not findings:
        return 0
    with open(state, "w") as fh:
        json.dump(sorted(seen | set(cats)), fh)
    lines = [f"Engineering Guardian: {rel} is a {t['risk']}-risk change ({', '.join(cats)})."]
    if new:
        lines.append(f"Before finishing, check: {', '.join(t['related_checks'][:8])} "
                     f"(details: eg.py checks --id <ID>; guidance: {', '.join(t['load_references'])}).")
    for f in findings[:5]:
        lines.append(f"- {f['check']} line {f['line']} [{f['confidence']}]: {f['message']}")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "\n".join(lines)[:2000]}}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # a reminder hook must never break the session
        sys.exit(0)
