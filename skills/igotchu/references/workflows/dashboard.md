# Workflow: dashboard (interactive audit report viewer)

Every `/audit`, `/hard-audit`, `/security-audit`, and `/production-check` run automatically generates both `report.md` and a self-contained interactive `report.html` (plus `.igotchu/report.html`) during Step 8 (`igc.py report`).

Use this workflow when the user wants to open, refresh, or inspect the visual dashboard after an audit or after recording new Part B/C evidence.

## Steps

1. **Locate or verify the latest audit ledger:**
   Run:
   ```
   python3 SKILL_DIR/scripts/igc.py dashboard <repo> --open
   ```
   - If the latest ledger exists and is verified, this regenerates `report.md`, `report.html`, and `.igotchu/report.html` (picking up any recent `record` or `probe` updates) and opens it in the browser.
   - If the user asks for an HTTP preview instead of `file://`, run with `--serve` (serves read-only on `127.0.0.1` until stopped).
   - If no audit ledger exists yet, tell the user and offer to run `/audit` first.
   - If the latest ledger is not yet verified (`final` states missing), run `igc.py verify <ledger>` first (or complete the review queue) before rendering the dashboard.

2. **Reply concisely:**
   Share the current disposition, the file path / clickable `file://` URI to `.igotchu/report.html`, and remind the user they can toggle Light/Dark mode, filter findings by dimension or severity, and track remediation progress locally in the browser.

