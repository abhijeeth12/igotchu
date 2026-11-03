#!/usr/bin/env bash
# Install the portable Engineering Guardian skill into an agent's skill directory.
# Copies (or symlinks) skills/engineering-guardian and optionally all command skill wrappers.
# Claude Code users who want the namespaced commands, verifier subagent and opt-in hook should install
# the plugin instead (see README.md).
set -euo pipefail

SKILLS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/skills"
SRC="$SKILLS_DIR/engineering-guardian"
AGENT=""; SCOPE="user"; PROJECT="$PWD"; MODE="copy"; FORCE=0; DRY=0; ALL_COMMANDS=1

usage() {
  cat <<USAGE
Usage: ./install.sh --agent <claude|agents|codex|cursor|copilot|gemini|antigravity|opencode> [--scope user|project]
                    [--project DIR] [--link] [--force] [--dry-run] [--core-only]

  claude       user: ~/.claude/skills            project: <dir>/.claude/skills   (also read by Cursor, Copilot, OpenCode)
  agents|codex user: ~/.agents/skills            project: <dir>/.agents/skills   (Codex, Cursor, Copilot, Gemini CLI, Antigravity, OpenCode)
  cursor       user: ~/.cursor/skills            project: <dir>/.cursor/skills   (~/.cursor/skills is the one that syncs to Cloud Agents)
  copilot      user: ~/.copilot/skills           project: <dir>/.github/skills
  gemini       user: ~/.gemini/skills            project: <dir>/.gemini/skills
  antigravity  user: ~/.gemini/config/skills     project: <dir>/.agents/skills
  opencode     user: ~/.config/opencode/skills   project: <dir>/.opencode/skills
  --link       symlink instead of copy (personal development setups)
  --core-only  only install engineering-guardian (skip individual command wrappers)
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    --agent) AGENT="$2"; shift 2;;
    --scope) SCOPE="$2"; shift 2;;
    --project) PROJECT="$2"; shift 2;;
    --link) MODE="link"; shift;;
    --force) FORCE=1; shift;;
    --dry-run) DRY=1; shift;;
    --core-only) ALL_COMMANDS=0; shift;;
    -h|--help) usage; exit 0;;
    *) echo "Unknown option: $1" >&2; usage; exit 2;;
  esac
done
[ -n "$AGENT" ] || { usage; exit 2; }
[ -f "$SRC/SKILL.md" ] || { echo "Cannot find $SRC/SKILL.md" >&2; exit 1; }

case "$AGENT:$SCOPE" in
  claude:user) BASE="$HOME/.claude/skills";;           claude:project) BASE="$PROJECT/.claude/skills";;
  agents:user|codex:user) BASE="$HOME/.agents/skills";; agents:project|codex:project) BASE="$PROJECT/.agents/skills";;
  cursor:user) BASE="$HOME/.cursor/skills";;           cursor:project) BASE="$PROJECT/.cursor/skills";;
  copilot:user) BASE="$HOME/.copilot/skills";;         copilot:project) BASE="$PROJECT/.github/skills";;
  gemini:user) BASE="$HOME/.gemini/skills";;           gemini:project) BASE="$PROJECT/.gemini/skills";;
  antigravity:user) BASE="$HOME/.gemini/config/skills";; antigravity:project) BASE="$PROJECT/.agents/skills";;
  opencode:user) BASE="$HOME/.config/opencode/skills";; opencode:project) BASE="$PROJECT/.opencode/skills";;
  *) echo "Unsupported --agent/--scope combination: $AGENT/$SCOPE" >&2; exit 2;;
esac
DEST="$BASE/engineering-guardian"

if [ -e "$DEST" ] || [ -L "$DEST" ]; then
  if [ "$FORCE" -ne 1 ]; then
    echo "$DEST already exists. Re-run with --force to replace it (the old copy is moved to $DEST.bak.<time>)." >&2; exit 1
  fi
  BACKUP_DIR="$(dirname "$BASE")/backups"
  mkdir -p "$BACKUP_DIR"
  BACKUP="$BACKUP_DIR/engineering-guardian-bak-$(date +%Y%m%d%H%M%S)"
  echo "Moving existing $DEST -> $BACKUP"
  [ "$DRY" -eq 1 ] || mv "$DEST" "$BACKUP"
fi

echo "Installing Engineering Guardian ($MODE) -> $DEST"
if [ "$DRY" -eq 1 ]; then echo "(dry run: nothing written)"; exit 0; fi
mkdir -p "$BASE"
if [ "$MODE" = "link" ]; then
  ln -s "$SRC" "$DEST"
else
  cp -R "$SRC" "$DEST"
  find "$DEST" -name '__pycache__' -type d -prune -exec rm -rf {} +
fi

if [ "$ALL_COMMANDS" -eq 1 ]; then
  COMMANDS="architecture audit context explain hard-audit init plan production-check review security security-audit tests"
  echo "Installing command wrappers into $BASE..."
  for cmd in $COMMANDS; do
    CMD_SRC="$SKILLS_DIR/$cmd"
    CMD_DEST="$BASE/$cmd"
    if [ -f "$CMD_SRC/SKILL.md" ]; then
      rm -rf "$CMD_DEST"
      if [ "$MODE" = "link" ]; then
        ln -sf "$CMD_SRC" "$CMD_DEST"
      else
        cp -R "$CMD_SRC" "$CMD_DEST"
      fi
    fi
  done
fi

python3 "$DEST/scripts/eg.py" validate --catalog >/dev/null && echo "Self-check passed (catalog valid, Python $(python3 -c 'import sys;print(sys.version.split()[0])'))."
cat <<NEXT

Next steps:
  - Start a new agent session in your project and ask: "use engineering-guardian to init this repo"
    (Codex: \$engineering-guardian init · Claude Code / Cursor / Copilot / Antigravity: /hard-audit or /engineering-guardian init).
  - Optional, per project, with your team's agreement: add adapters/agents-md-snippet.md to AGENTS.md/CLAUDE.md,
    adapters/cursor/*.mdc to .cursor/rules/, adapters/antigravity/*.md to .agents/rules/, CI or pre-commit from adapters/.
NEXT
