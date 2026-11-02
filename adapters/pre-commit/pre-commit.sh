#!/usr/bin/env bash
# Optional git pre-commit hook. Install (with consent) as .git/hooks/pre-commit or call from your hook manager.
# Blocks commits that add high-confidence secrets; prints other high-risk findings as warnings.
set -euo pipefail
EG="${EG_SCRIPT:-.agents/skills/engineering-guardian/scripts/eg.py}"
[ -f "$EG" ] || EG=".claude/skills/engineering-guardian/scripts/eg.py"
[ -f "$EG" ] || { echo "engineering-guardian not found; skipping" >&2; exit 0; }
OUT="$(python3 "$EG" triage . --staged --json)"
python3 - "$OUT" <<'PY'
import json, sys
t = json.loads(sys.argv[1])
block = [f for f in t["quick_findings"] if f["check"].startswith("SEC-SECRETS") and f["confidence"] == "high"]
for f in t["quick_findings"]:
    tag = "BLOCK" if f in block else "warn"
    print(f"[{tag}] {f['check']} {f['file']}:{f['line']} {f['message']}", file=sys.stderr)
if t["risk"] in ("high", "critical"):
    print(f"engineering-guardian: {t['risk']} risk change ({', '.join(sorted(t['categories']))}); consider a review.", file=sys.stderr)
sys.exit(1 if block else 0)
PY
