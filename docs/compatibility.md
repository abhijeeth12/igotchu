# Compatibility matrix

"Verified" = executed in this environment (Claude Code 2.1.316, macOS, Python 3.9.6) on 2026-11-01.
"Documented" = follows the host's official documentation as researched in
[research/platforms.md](research/platforms.md) on 2026-11-01, but **not executed in that host here**.

| Host | Skill install path | Invocation | Commands | Subagent verifier | Hook | Status |
|---|---|---|---|---|---|---|
| Claude Code (plugin) | plugin `skills/` | `/igotchu:<cmd>`, auto | 14 namespaced commands | `igc-verifier` | opt-in PostToolUse | **Verified**: `claude plugin validate --strict` passes; hook script and command wrappers tested; behavioral evals via `claude plugin eval` (see testing-results.md) |
| Claude Code (skill only) | `~/.claude/skills`, `.claude/skills` | `/igotchu`, auto | via words | general subagent | — | **Verified**: install.sh copies a self-checking skill; frontmatter spec-only |
| Codex | `~/.agents/skills`, `.agents/skills` | `$igotchu`, `/skills`, auto | via words | fresh session | Codex hooks not packaged | Documented |
| Cursor | `~/.cursor/skills`, `.cursor/skills`, `.agents/skills` (also reads `.claude/skills`) | `/` skill menu, auto | via words | — | Cursor hooks not packaged | Documented; rule adapter provided |
| GitHub Copilot | `~/.copilot/skills`, `.github/skills`, `.agents/skills`, `.claude/skills` | `/igotchu` (VS Code), auto | via words | — | — | Documented |
| Gemini CLI | `~/.gemini/skills`, `.gemini/skills`, `.agents/skills` | `activate_skill` / `/skills` | via words | — | — | Documented |
| Antigravity | `~/.gemini/config/skills`, `.agents/skills` | `/igotchu`, auto | via words | — | — | Documented; rule adapter (`trigger: model_decision`) provided |
| OpenCode | `~/.config/opencode/skills`, `.opencode/skills`, `.agents/skills`, `.claude/skills` | `skill` tool | via words | — | — | Documented |
| Devin | `~/.config/devin/skills`, `.devin/skills`, `.agents/skills`, `AGENTS.md` | `/igotchu`, auto | via words | — | — | Documented |

Portability measures: the core SKILL.md uses only Agent Skills spec frontmatter (`name`, `description`,
`license`, `compatibility`, `metadata`) because some consumers reject unknown keys; Claude-only keys
(`disable-model-invocation`, `argument-hint`) live in the plugin's command wrappers. `${CLAUDE_SKILL_DIR}`
in SKILL.md is substituted by Claude Code; the text tells other hosts to use the skill's own directory.
All references are inside the skill folder, so per-skill installers (`npx skills`, copy) work.

Not provided (deliberately): Codex/Cursor plugin manifests and hooks — formats were only partially
verifiable; adding untested manifests would be fake compatibility. See the roadmap.
