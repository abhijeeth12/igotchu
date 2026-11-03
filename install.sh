#!/usr/bin/env bash
# Install the portable Engineering Guardian skill into an agent's skill directory.
# Copies (or symlinks) skills/engineering-guardian and optionally all command skill wrappers.
#
# Supports both local and remote one-liner execution:
#   Local:  ./install.sh --agent cursor
#   Remote: curl -fsSL https://raw.githubusercontent.com/abhijeeth12/engineering-guardian/main/install.sh | bash
set -euo pipefail

SCRIPT_DIR=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

TMP_DIR=""
cleanup() {
  if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
    rm -rf "$TMP_DIR"
  fi
}
trap cleanup EXIT

# If running remotely (curl ... | bash) or local skills directory not found, download archive
if [ -z "$SCRIPT_DIR" ] || [ ! -f "$SCRIPT_DIR/skills/engineering-guardian/SKILL.md" ]; then
  echo "Remote/standalone execution detected. Downloading latest Engineering Guardian..." >&2
  TMP_DIR="$(mktemp -d)"
  ARCHIVE_URL="https://github.com/abhijeeth12/engineering-guardian/archive/refs/heads/main.tar.gz"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$ARCHIVE_URL" | tar -xz -C "$TMP_DIR"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- "$ARCHIVE_URL" | tar -xz -C "$TMP_DIR"
  else
    echo "Error: curl or wget is required to download Engineering Guardian." >&2
    exit 1
  fi
  SCRIPT_DIR="$TMP_DIR/engineering-guardian-main"
fi

SKILLS_DIR="$SCRIPT_DIR/skills"
SRC="$SKILLS_DIR/engineering-guardian"
AGENT=""; SCOPE="user"; PROJECT="$PWD"; MODE="copy"; FORCE=0; DRY=0; ALL_COMMANDS=1

usage() {
  cat <<USAGE
Usage: ./install.sh [--agent <claude|cursor|agents|codex|copilot|gemini|antigravity|opencode|windsurf|all>]
                    [--scope user|project] [--project DIR] [--link] [--force] [--dry-run] [--core-only]

  claude       user: ~/.claude/skills            project: <dir>/.claude/skills
  cursor       user: ~/.cursor/skills            project: <dir>/.cursor/skills   (syncs to Cloud Agents)
  antigravity  user: ~/.gemini/config/skills     project: <dir>/.agents/skills
  agents|codex user: ~/.agents/skills            project: <dir>/.agents/skills   (Universal Agent Standard)
  copilot      user: ~/.copilot/skills           project: <dir>/.github/skills
  gemini       user: ~/.gemini/skills            project: <dir>/.gemini/skills
  opencode     user: ~/.config/opencode/skills   project: <dir>/.opencode/skills
  windsurf     user: ~/.agents/skills            project: <dir>/.agents/skills
  all          Installs across all supported agent environments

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

[ -f "$SRC/SKILL.md" ] || { echo "Cannot find $SRC/SKILL.md" >&2; exit 1; }

# Target Agent Resolution & Auto-detection
TARGET_AGENTS=()
if [ "$AGENT" = "all" ]; then
  TARGET_AGENTS=("cursor" "claude" "antigravity" "agents" "copilot" "gemini" "opencode" "windsurf")
elif [ -n "$AGENT" ]; then
  TARGET_AGENTS=("$AGENT")
else
  echo "Auto-detecting installed AI coding assistants..." >&2
  [ -d "$HOME/.cursor" ] && TARGET_AGENTS+=("cursor")
  [ -d "$HOME/.claude" ] && TARGET_AGENTS+=("claude")
  { [ -d "$HOME/.gemini/config" ] || [ -d "$HOME/.gemini/antigravity" ]; } && TARGET_AGENTS+=("antigravity")
  [ -d "$HOME/.agents" ] && TARGET_AGENTS+=("agents")
  [ -d "$HOME/.copilot" ] && TARGET_AGENTS+=("copilot")
  [ -d "$HOME/.config/opencode" ] && TARGET_AGENTS+=("opencode")
  [ -d "$HOME/.codeium/windsurf" ] && TARGET_AGENTS+=("windsurf")

  if [ ${#TARGET_AGENTS[@]} -eq 0 ]; then
    echo "No specific agent directory detected. Defaulting to Universal Agent Standard (.agents/skills)." >&2
    TARGET_AGENTS=("agents")
  else
    echo "Detected: ${TARGET_AGENTS[*]}" >&2
  fi
fi

COMMANDS="architecture audit context explain hard-audit init plan production-check review security security-audit tests"

for cur_agent in "${TARGET_AGENTS[@]}"; do
  case "$cur_agent:$SCOPE" in
    claude:user) BASE="$HOME/.claude/skills";;           claude:project) BASE="$PROJECT/.claude/skills";;
    agents:user|codex:user) BASE="$HOME/.agents/skills";; agents:project|codex:project) BASE="$PROJECT/.agents/skills";;
    cursor:user) BASE="$HOME/.cursor/skills";;           cursor:project) BASE="$PROJECT/.cursor/skills";;
    copilot:user) BASE="$HOME/.copilot/skills";;         copilot:project) BASE="$PROJECT/.github/skills";;
    gemini:user) BASE="$HOME/.gemini/skills";;           gemini:project) BASE="$PROJECT/.gemini/skills";;
    antigravity:user) BASE="$HOME/.gemini/config/skills";; antigravity:project) BASE="$PROJECT/.agents/skills";;
    opencode:user) BASE="$HOME/.config/opencode/skills";; opencode:project) BASE="$PROJECT/.opencode/skills";;
    windsurf:user) BASE="$HOME/.agents/skills";;         windsurf:project) BASE="$PROJECT/.agents/skills";;
    *) echo "Unsupported --agent/--scope combination: $cur_agent/$SCOPE" >&2; exit 2;;
  esac

  DEST="$BASE/engineering-guardian"
  echo ""
  echo "--> Installing for $cur_agent ($SCOPE scope) to $DEST..."

  if [ -e "$DEST" ] || [ -L "$DEST" ]; then
    BACKUP_DIR="$(dirname "$BASE")/backups"
    mkdir -p "$BACKUP_DIR"
    BACKUP="$BACKUP_DIR/engineering-guardian-bak-$(date +%Y%m%d%H%M%S)"
    echo "Existing installation found. Moving $DEST -> $BACKUP"
    [ "$DRY" -eq 1 ] || mv "$DEST" "$BACKUP"
  fi

  if [ "$DRY" -eq 1 ]; then
    echo "(dry run: nothing written)"
    continue
  fi

  mkdir -p "$BASE"
  if [ "$MODE" = "link" ]; then
    ln -sf "$SRC" "$DEST"
  else
    cp -R "$SRC" "$DEST"
    find "$DEST" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
  fi

  if [ "$ALL_COMMANDS" -eq 1 ]; then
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

  echo "✔ Successfully installed Engineering Guardian for $cur_agent!"
done

# Self-check
PY_CMD=""
if command -v python3 >/dev/null 2>&1; then
  PY_CMD="python3"
elif command -v python >/dev/null 2>&1; then
  PY_CMD="python"
fi

if [ -n "$PY_CMD" ] && [ -f "$SRC/scripts/eg.py" ]; then
  "$PY_CMD" "$SRC/scripts/eg.py" validate --catalog >/dev/null 2>&1 && echo "Self-check passed: Catalog verified ($($PY_CMD -c 'import sys;print(sys.version.split()[0])'))."
fi

cat <<NEXT

Next steps in your AI coding assistant:
  1. Type /init to establish the repository baseline.
  2. Type /hard-audit to perform an evidence-gated audit.
NEXT
