#!/usr/bin/env bash
# Install the portable Igotchu skill into one or more AI coding assistants.
# Copies (or symlinks) skills/igotchu and optionally all command skill wrappers.
# Claude Code plugin users who want namespaced /igotchu:* commands, verifier subagent,
# and opt-in hooks can install the marketplace plugin directly (see README.md).
#
# Supports both local and remote one-liner execution:
#   Local:  ./install.sh [--agent cursor|all] [--scope user|project] [--project DIR]
#   Remote: curl -fsSL https://raw.githubusercontent.com/abhijeeth12/igotchu/main/install.sh | bash
set -euo pipefail

SCRIPT_DIR=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

TMP_DIR=""
TX_STARTED=0
TX_COMMITTED=0
ROLLED_BACK=0
BACKUP_SEQ=0
TX_DESTS=()
TX_BACKUPS=()
TX_CMD_DESTS=()
TX_CMD_BACKUPS=()

rollback_tx() {
  if [ "$ROLLED_BACK" -eq 1 ]; then
    return 0
  fi
  ROLLED_BACK=1
  echo "Installation failed; rolling back changes..." >&2
  local rollback_errors=0

  local i=$((${#TX_CMD_DESTS[@]} - 1))
  while [ "$i" -ge 0 ]; do
    local cdest="${TX_CMD_DESTS[$i]}"
    local cbak="${TX_CMD_BACKUPS[$i]}"
    local rm_ok=1
    if [ -L "$cdest" ]; then
      if ! rm -f "$cdest"; then
        echo "Error: failed to remove partial command symlink $cdest (backup preserved at ${cbak:-none})" >&2
        rollback_errors=1
        rm_ok=0
      fi
    elif [ -e "$cdest" ]; then
      if ! rm -rf "$cdest"; then
        echo "Error: failed to remove partial command directory $cdest (backup preserved at ${cbak:-none})" >&2
        rollback_errors=1
        rm_ok=0
      fi
    fi
    if [ "$rm_ok" -eq 1 ] && [ -n "$cbak" ] && { [ -e "$cbak" ] || [ -L "$cbak" ]; }; then
      if ! { [ -d "$(dirname "$cdest")" ] || mkdir -p "$(dirname "$cdest")"; } || ! mv "$cbak" "$cdest"; then
        echo "Error: failed to restore $cdest from backup $cbak" >&2
        rollback_errors=1
      fi
    fi
    i=$((i - 1))
  done

  i=$((${#TX_DESTS[@]} - 1))
  while [ "$i" -ge 0 ]; do
    local dest="${TX_DESTS[$i]}"
    local bak="${TX_BACKUPS[$i]}"
    local rm_ok=1
    if [ -L "$dest" ]; then
      if ! rm -f "$dest"; then
        echo "Error: failed to remove partial symlink $dest (backup preserved at ${bak:-none})" >&2
        rollback_errors=1
        rm_ok=0
      fi
    elif [ -e "$dest" ]; then
      if ! rm -rf "$dest"; then
        echo "Error: failed to remove partial directory $dest (backup preserved at ${bak:-none})" >&2
        rollback_errors=1
        rm_ok=0
      fi
    fi
    if [ "$rm_ok" -eq 1 ] && [ -n "$bak" ] && { [ -e "$bak" ] || [ -L "$bak" ]; }; then
      if ! { [ -d "$(dirname "$dest")" ] || mkdir -p "$(dirname "$dest")"; } || ! mv "$bak" "$dest"; then
        echo "Error: failed to restore $dest from backup $bak" >&2
        rollback_errors=1
      else
        echo "Restored previous installation: $dest" >&2
      fi
    fi
    i=$((i - 1))
  done
  return "$rollback_errors"
}

cleanup() {
  local exit_code=$?
  if [ "${DRY:-0}" -eq 0 ] && [ "$TX_STARTED" -eq 1 ] && [ "$TX_COMMITTED" -eq 0 ]; then
    if ! rollback_tx; then
      exit_code=1
    fi
  fi
  if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
    rm -rf "$TMP_DIR"
  fi
  exit "$exit_code"
}

handle_signal() {
  local sig_code=$1
  trap - INT TERM EXIT
  if [ "${DRY:-0}" -eq 0 ] && [ "$TX_STARTED" -eq 1 ] && [ "$TX_COMMITTED" -eq 0 ]; then
    if ! rollback_tx; then
      sig_code=1
    fi
  fi
  if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
    rm -rf "$TMP_DIR"
  fi
  exit "$sig_code"
}
trap cleanup EXIT
trap 'handle_signal 130' INT
trap 'handle_signal 143' TERM

# If running remotely (curl ... | bash) or local skills directory not found, download archive
if [ -z "$SCRIPT_DIR" ] || [ ! -f "$SCRIPT_DIR/skills/igotchu/SKILL.md" ]; then
  echo "Remote/standalone execution detected. Downloading latest Igotchu..." >&2
  TMP_DIR="$(mktemp -d)"
  ARCHIVE_URL="https://github.com/abhijeeth12/igotchu/archive/refs/heads/main.tar.gz"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$ARCHIVE_URL" | tar -xz -C "$TMP_DIR"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- "$ARCHIVE_URL" | tar -xz -C "$TMP_DIR"
  else
    echo "Error: curl or wget is required to download Igotchu." >&2
    exit 1
  fi
  SCRIPT_DIR="$TMP_DIR/igotchu-main"
fi

SKILLS_DIR="$SCRIPT_DIR/skills"
SRC="$SKILLS_DIR/igotchu"
AGENT=""; SCOPE="user"; PROJECT="$PWD"; MODE="copy"; FORCE=0; DRY=0; ALL_COMMANDS=1

usage() {
  cat <<USAGE
Usage: ./install.sh [--agent <claude|cursor|agents|codex|copilot|gemini|antigravity|opencode|windsurf|devin|all>]
                    [--scope user|project] [--project DIR] [--link] [--force] [--dry-run] [--core-only]

  claude       user: ~/.claude/skills            project: <dir>/.claude/skills
  cursor       user: ~/.cursor/skills            project: <dir>/.cursor/skills   (syncs to Cloud Agents)
  antigravity  user: ~/.gemini/config/skills     project: <dir>/.agents/skills
  agents|codex user: ~/.agents/skills            project: <dir>/.agents/skills   (Universal Agent Standard)
  copilot      user: ~/.copilot/skills           project: <dir>/.github/skills
  gemini       user: ~/.gemini/skills            project: <dir>/.gemini/skills
  opencode     user: ~/.config/opencode/skills   project: <dir>/.opencode/skills
  windsurf     user: ~/.agents/skills            project: <dir>/.agents/skills
  devin        user: ~/.config/devin/skills      project: <dir>/.devin/skills
  all          Installs across all supported agent environments

  --link       symlink instead of copy (personal development setups)
  --force      overwrite/backup existing installation without prompting
  --core-only  only install igotchu (skip individual command wrappers)
  --dry-run    print actions without modifying files
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    --agent)
      [ $# -ge 2 ] || { echo "--agent requires a value" >&2; usage; exit 2; }
      AGENT="$2"; shift 2;;
    --scope)
      [ $# -ge 2 ] || { echo "--scope requires a value" >&2; usage; exit 2; }
      SCOPE="$2"; shift 2;;
    --project)
      [ $# -ge 2 ] || { echo "--project requires a value" >&2; usage; exit 2; }
      PROJECT="$2"; shift 2;;
    --link) MODE="link"; shift;;
    --force) FORCE=1; shift;;
    --dry-run) DRY=1; shift;;
    --core-only) ALL_COMMANDS=0; shift;;
    -h|--help) usage; exit 0;;
    *) echo "Unknown option: $1" >&2; usage; exit 2;;
  esac
done

case "$SCOPE" in
  user|project) ;;
  *) echo "Invalid --scope '$SCOPE' (expected user or project)." >&2; exit 2;;
esac

[ -f "$SRC/SKILL.md" ] || { echo "Cannot find $SRC/SKILL.md" >&2; exit 1; }

# Target Agent Resolution & Auto-detection
TARGET_AGENTS=()
if [ "$AGENT" = "all" ]; then
  TARGET_AGENTS=("cursor" "claude" "antigravity" "agents" "copilot" "gemini" "opencode" "windsurf" "devin")
elif [ -n "$AGENT" ]; then
  TARGET_AGENTS=("$AGENT")
else
  echo "Auto-detecting installed AI coding assistants..." >&2
  [ -d "$HOME/.cursor" ] && TARGET_AGENTS+=("cursor")
  [ -d "$HOME/.claude" ] && TARGET_AGENTS+=("claude")
  { [ -d "$HOME/.gemini/config" ] || [ -d "$HOME/.gemini/antigravity" ]; } && TARGET_AGENTS+=("antigravity")
  [ -d "$HOME/.agents" ] && TARGET_AGENTS+=("agents")
  [ -d "$HOME/.copilot" ] && TARGET_AGENTS+=("copilot")
  if [ -d "$HOME/.gemini" ] && ! [ -d "$HOME/.gemini/config" ] && ! [ -d "$HOME/.gemini/antigravity" ]; then
    TARGET_AGENTS+=("gemini")
  fi
  [ -d "$HOME/.config/opencode" ] && TARGET_AGENTS+=("opencode")
  [ -d "$HOME/.codeium/windsurf" ] && TARGET_AGENTS+=("windsurf")
  { [ -d "$HOME/.config/devin" ] || [ -d "$HOME/.devin" ]; } && TARGET_AGENTS+=("devin")

  if [ ${#TARGET_AGENTS[@]} -eq 0 ]; then
    echo "No specific agent directory detected. Defaulting to Universal Agent Standard (.agents/skills)." >&2
    TARGET_AGENTS=("agents")
  else
    echo "Detected: ${TARGET_AGENTS[*]}" >&2
  fi
fi

COMMANDS="igc-audit igc-init igc-plan igc-review igc-security igc-seo igc-tests"
LEGACY_COMMANDS="architecture audit context dashboard explain hard-audit init plan production-check review security security-audit seo-audit tests"
LAST_DEST=""
PROCESSED_BASES="|"

for cur_agent in "${TARGET_AGENTS[@]}"; do
  case "$cur_agent:$SCOPE" in
    claude:user) BASE="$HOME/.claude/skills";;            claude:project) BASE="$PROJECT/.claude/skills";;
    agents:user|codex:user) BASE="$HOME/.agents/skills";;  agents:project|codex:project) BASE="$PROJECT/.agents/skills";;
    cursor:user) BASE="$HOME/.cursor/skills";;            cursor:project) BASE="$PROJECT/.cursor/skills";;
    copilot:user) BASE="$HOME/.copilot/skills";;          copilot:project) BASE="$PROJECT/.github/skills";;
    gemini:user) BASE="$HOME/.gemini/skills";;            gemini:project) BASE="$PROJECT/.gemini/skills";;
    antigravity:user) BASE="$HOME/.gemini/config/skills";; antigravity:project) BASE="$PROJECT/.agents/skills";;
    opencode:user) BASE="$HOME/.config/opencode/skills";;  opencode:project) BASE="$PROJECT/.opencode/skills";;
    windsurf:user) BASE="$HOME/.agents/skills";;          windsurf:project) BASE="$PROJECT/.agents/skills";;
    devin:user) BASE="$HOME/.config/devin/skills";;       devin:project) BASE="$PROJECT/.devin/skills";;
    *) echo "Unsupported --agent/--scope combination: $cur_agent/$SCOPE" >&2; exit 2;;
  esac

  case "$PROCESSED_BASES" in
    *"|${BASE}|"*)
      echo ""
      echo "--> Skipping $cur_agent ($SCOPE scope): destination $BASE already updated in this run."
      continue
      ;;
  esac
  PROCESSED_BASES="${PROCESSED_BASES}${BASE}|"

  DEST="$BASE/igotchu"
  echo ""
  echo "--> Installing for $cur_agent ($SCOPE scope) -> $DEST ($MODE)..."

  if [ "$DRY" -eq 1 ]; then
    if [ -e "$DEST" ] || [ -L "$DEST" ]; then
      echo "Existing installation found at $DEST (would back up safely before replacing)."
    fi
    echo "(dry run: nothing written)"
    continue
  fi

  TX_STARTED=1
  BACKUP=""
  BACKUP_DIR="$(dirname "$BASE")/backups"
  BACKUP_TS="$(date +%Y%m%d%H%M%S)"
  if [ -e "$DEST" ] || [ -L "$DEST" ]; then
    if [ "$FORCE" -ne 1 ]; then
      echo "Existing installation found at $DEST (pass --force or creating backup automatically)."
    fi
    BACKUP_SEQ=$((BACKUP_SEQ + 1))
    BACKUP="$BACKUP_DIR/igotchu-bak-${BACKUP_TS}-$$-${BACKUP_SEQ}"
    while [ -e "$BACKUP" ] || [ -L "$BACKUP" ]; do
      BACKUP_SEQ=$((BACKUP_SEQ + 1))
      BACKUP="$BACKUP_DIR/igotchu-bak-${BACKUP_TS}-$$-${BACKUP_SEQ}"
    done
    echo "Backing up existing $DEST -> $BACKUP"
    mkdir -p "$BACKUP_DIR"
    mv "$DEST" "$BACKUP"
  fi
  TX_DESTS+=("$DEST")
  TX_BACKUPS+=("$BACKUP")

  mkdir -p "$BASE"
  if [ "$MODE" = "link" ]; then
    ln -sfn "$SRC" "$DEST"
    if [ ! -L "$DEST" ] || [ ! -f "$DEST/SKILL.md" ]; then
      echo "Error: symlink verification failed at $DEST" >&2
      exit 1
    fi
  else
    mkdir -p "$DEST"
    if command -v tar >/dev/null 2>&1; then
      tar -cf - --exclude='__pycache__' --exclude='*.pyc' --exclude='*.pyo' -C "$SRC" . | tar -xf - -C "$DEST"
    else
      cp -R "$SRC"/. "$DEST"/
      find "$DEST" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
    fi
    if [ ! -d "$DEST" ] || [ ! -f "$DEST/SKILL.md" ]; then
      echo "Error: copy verification failed at $DEST" >&2
      exit 1
    fi
  fi
  LAST_DEST="$DEST"

  if [ "$ALL_COMMANDS" -eq 1 ]; then
    echo "Installing command wrappers into $BASE..."
    for cmd in $COMMANDS; do
      CMD_SRC="$SKILLS_DIR/$cmd"
      CMD_DEST="$BASE/$cmd"
      if [ -f "$CMD_SRC/SKILL.md" ]; then
        CMD_BAK=""
        if [ -e "$CMD_DEST" ] || [ -L "$CMD_DEST" ]; then
          BACKUP_SEQ=$((BACKUP_SEQ + 1))
          CMD_BAK="$BACKUP_DIR/cmd-bak-${BACKUP_TS}-$$-${BACKUP_SEQ}-${cmd}"
          while [ -e "$CMD_BAK" ] || [ -L "$CMD_BAK" ]; do
            BACKUP_SEQ=$((BACKUP_SEQ + 1))
            CMD_BAK="$BACKUP_DIR/cmd-bak-${BACKUP_TS}-$$-${BACKUP_SEQ}-${cmd}"
          done
          mkdir -p "$BACKUP_DIR"
          mv "$CMD_DEST" "$CMD_BAK"
        fi
        TX_CMD_DESTS+=("$CMD_DEST")
        TX_CMD_BACKUPS+=("$CMD_BAK")
        if [ "$MODE" = "link" ]; then
          ln -sfn "$CMD_SRC" "$CMD_DEST"
          [ -L "$CMD_DEST" ] && [ -f "$CMD_DEST/SKILL.md" ] || { echo "Error: wrapper link verification failed for $cmd" >&2; exit 1; }
        else
          cp -R "$CMD_SRC" "$CMD_DEST"
          [ -d "$CMD_DEST" ] && [ -f "$CMD_DEST/SKILL.md" ] || { echo "Error: wrapper copy verification failed for $cmd" >&2; exit 1; }
        fi
      fi
    done
    for legacy_cmd in $LEGACY_COMMANDS; do
      LEGACY_DEST="$BASE/$legacy_cmd"
      if [ -f "$LEGACY_DEST/SKILL.md" ] && grep -q "skills/igotchu" "$LEGACY_DEST/SKILL.md" 2>/dev/null; then
        BACKUP_SEQ=$((BACKUP_SEQ + 1))
        LEGACY_BAK="$BACKUP_DIR/legacy-cmd-bak-${BACKUP_TS}-$$-${BACKUP_SEQ}-${legacy_cmd}"
        while [ -e "$LEGACY_BAK" ] || [ -L "$LEGACY_BAK" ]; do
          BACKUP_SEQ=$((BACKUP_SEQ + 1))
          LEGACY_BAK="$BACKUP_DIR/legacy-cmd-bak-${BACKUP_TS}-$$-${BACKUP_SEQ}-${legacy_cmd}"
        done
        mkdir -p "$BACKUP_DIR"
        mv "$LEGACY_DEST" "$LEGACY_BAK"
        TX_CMD_DESTS+=("$LEGACY_DEST")
        TX_CMD_BACKUPS+=("$LEGACY_BAK")
      fi
    done
  fi

  echo "Successfully installed Igotchu for $cur_agent."
done

# Self-check (mandatory on real installations when Python is available)
PY_CMD=""
if command -v python3 >/dev/null 2>&1; then
  PY_CMD="python3"
elif command -v python >/dev/null 2>&1; then
  PY_CMD="python"
fi

if [ "$DRY" -eq 0 ]; then
  CHECK_SCRIPT="$SRC/scripts/igc.py"
  if [ -n "$LAST_DEST" ] && [ -f "$LAST_DEST/scripts/igc.py" ]; then
    CHECK_SCRIPT="$LAST_DEST/scripts/igc.py"
  fi
  if [ ! -f "$CHECK_SCRIPT" ]; then
    echo "Self-check failed: catalog script missing at $CHECK_SCRIPT" >&2
    exit 1
  fi
  if [ -n "$PY_CMD" ]; then
    val_rc=0
    "$PY_CMD" "$CHECK_SCRIPT" validate --catalog >/dev/null || val_rc=$?
    if [ "$val_rc" -ne 0 ]; then
      echo "Self-check failed: Catalog validation exited with code $val_rc." >&2
      exit "$val_rc"
    fi
    PY_VER="$("$PY_CMD" -c 'import sys;print(sys.version.split()[0])' 2>/dev/null || echo 'unknown')"
    echo "Self-check passed: Catalog verified ($PY_VER)."
  fi
fi

TX_COMMITTED=1

cat <<NEXT

Next steps:
  - Start a new agent session in your project and ask: "use igotchu to init this repo"
    (Codex: \$igotchu init | Claude Code / Cursor / Copilot / Antigravity: /igc-audit, /igc-security, /igc-seo, or /igc-init).
  - Type /igc-init to establish the repository baseline, or /igc-seo / /igc-security for focused audits.
  - Optional (with team agreement): add adapters/agents-md-snippet.md to AGENTS.md/CLAUDE.md,
    adapters/cursor/*.mdc to .cursor/rules/, or CI/pre-commit templates from adapters/.
NEXT
