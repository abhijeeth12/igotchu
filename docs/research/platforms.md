# Platform research: Agent Skills hosts (verified 2026-11-01)

Scope: where each agent host finds skills, what SKILL.md frontmatter it accepts, how skills are invoked, and what rules, hooks, subagents and commands it supports. Every fact comes from official docs fetched on **2026-11-01** (marked "acc. 2026-11-01") unless it says **unverified** or **third-party**.

---

## 0. Cross-platform summary (the parts that drive implementation)

| Host | Project skill dirs | Personal/global skill dirs | Explicit invoke | Auto-activation | Hooks |
|---|---|---|---|---|---|
| Agent Skills spec | n/a (format only) | n/a | n/a | via name+description | n/a |
| Claude Code | `.claude/skills/<name>/SKILL.md` (plus nested `<subdir>/.claude/skills`) | `~/.claude/skills/` | `/skill-name`, or `/plugin:skill` for plugin skills | yes (unless `disable-model-invocation: true`) | yes, 33 events, JSON `hookSpecificOutput.additionalContext` |
| Cursor | `.agents/skills/`, `.cursor/skills/`; also reads `.claude/skills/`, `.codex/skills/` | `~/.agents/skills/`, `~/.cursor/skills/`; also reads `~/.claude/skills/`, `~/.codex/skills/` | `/` menu, then pick the skill | yes | yes, `.cursor/hooks.json` (camelCase events, `additional_context`) |
| OpenAI Codex | `.agents/skills` in cwd, each parent, and the repo root | `$HOME/.agents/skills`; admin `/etc/codex/skills` | `$skill-name` or `/skills` | yes (`policy.allow_implicit_invocation`) | yes, `hooks.json` with PascalCase events like Claude Code |
| Antigravity | `.agents/skills/` (legacy `.agent/skills/`), plus each parent up to the repo root | `~/.gemini/config/skills/` (IDE also reads legacy `~/.gemini/antigravity/skills/`) | App: `/<skill-name>`; CLI: every skill is a slash command | yes | not covered here (unverified) |
| Gemini CLI | `.gemini/skills/` or `.agents/skills/` | `~/.gemini/skills/` or `~/.agents/skills/` | `activate_skill` tool, which asks for user consent; `/skills ...` | yes (model calls `activate_skill`) | exist (separate docs page, not fetched) |
| GitHub Copilot (VS Code, CLI, cloud agent) | `.github/skills/`, `.claude/skills/`, `.agents/skills/` | `~/.copilot/skills/`, `~/.agents/skills/` (VS Code also reads `~/.claude/skills/`) | `/skill-name` (VS Code) | yes | VS Code has hooks (separate page, not fetched) |
| OpenCode | `.opencode/skills/`, `.claude/skills/`, `.agents/skills/` (walks up to the git worktree) | `~/.config/opencode/skills/`, `~/.claude/skills/`, `~/.agents/skills/` | `skill` tool | yes | not covered |

**Takeaways for Engineering Guardian:**
- `.agents/skills/` is now the common project location for Codex, Cursor, Antigravity, Gemini CLI, Copilot and OpenCode. **Claude Code does not list `.agents/skills/` in its skill locations table.** Claude Code reads only `.claude/skills/`, `~/.claude/skills/`, plugin `skills/`, managed and `--add-dir` locations. Its AGENTS.md docs also say "anything under a `.agents/` directory" is not read.
  - Practical consequence: ship one canonical skill folder. Install or symlink it into `.claude/skills/` for Claude Code, either directly or through the plugin. Use `.agents/skills/` for everyone else. `.claude/skills/` is also read by Cursor, Copilot and OpenCode.
- Keep frontmatter portable. Use only the six spec fields (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`) in the canonical SKILL.md.
  - The Claude Code docs warn that outside Claude Code (claude.ai uploads, Skills API, `package_skill.py`), other keys "cause a hard error on packaging or upload".
  - Claude-only extras (`disable-model-invocation`, `context: fork`, `argument-hint`, `paths`, and so on) are silently ignored by Claude Code's spec-only consumers but rejected by the upload paths. Put them in a Claude-specific variant or in plugin commands.
- Description budget:
  - Spec: max 1024 chars.
  - Claude Code: listing truncates `description`+`when_to_use` at 1,536 chars, and the overall listing budget is about 1% of the context window.
  - Codex: the skills list gets 2% of context, or 8,000 chars if unknown. Descriptions are shortened first.
  - Put the trigger keywords first.
- Name: lowercase a-z0-9 and single hyphens, 1–64 chars, must match the directory name. Cursor, OpenCode and VS Code enforce this.

---

## 1. Agent Skills open standard (agentskills.io)

Source: https://agentskills.io/specification (acc. 2026-11-01). Repo: https://github.com/agentskills/agentskills (Apache-2.0, last push 2026-08-09; acc. 2026-11-01 via GitHub API).

**Directory layout:** `skill-name/SKILL.md` is required. `scripts/`, `references/` and `assets/` are optional conventions, and any other files are allowed.

**Frontmatter** (YAML, then Markdown body):

| Field | Required | Constraints |
|---|---|---|
| `name` | yes | 1–64 chars. Unicode lowercase alphanumerics (`a-z`, `0-9`) and `-` only. Must not start or end with `-`, no `--`, and **must match the parent directory name**. |
| `description` | yes | 1–1024 chars, non-empty. Should say what the skill does **and when to use it**, with keywords. |
| `license` | no | Short license name or a reference to a bundled license file, e.g. `Proprietary. LICENSE.txt has complete terms`. |
| `compatibility` | no | 1–500 chars if present. Environment requirements such as product, system packages or network access. "Most skills do not need" it. |
| `metadata` | no | Map of string → string. Use reasonably unique keys. |
| `allowed-tools` | no | **Experimental.** A space-separated string, e.g. `Bash(git:*) Bash(jq:*) Read`. Support varies by host. |

**Progressive disclosure guidance:**
- Metadata is about 100 tokens and loads at startup.
- The SKILL.md body is recommended under 5000 tokens and loads on activation.
- Resources load on demand.
- "Keep your main `SKILL.md` under 500 lines."

**File references:**
- Use relative paths from the skill root, e.g. `references/REFERENCE.md` or `scripts/extract.py`.
- "Keep file references one level deep from `SKILL.md`. Avoid deeply nested reference chains."

**`scripts/`:** Should be self-contained or document their dependencies, give helpful error messages and handle edge cases. Supported languages depend on the host; Python, Bash and JS are common.

**Validator `skills-ref`** (https://github.com/agentskills/agentskills/tree/main/skills-ref, acc. 2026-11-01):
- Install from source: `pip install -e .` or `uv sync` inside `skills-ref/`. No PyPI package name is documented.
- Commands:
  - `skills-ref validate path/to/skill`
  - `skills-ref read-properties path/to/skill` (outputs JSON)
  - `skills-ref to-prompt path/a path/b` (outputs `<available_skills>` XML)
- The README states it is "intended for demonstration purposes only" and "not meant to be used in production". Use it in CI as a lint, not as a contract.
- Apache-2.0.
- Claude Code alternative: `claude plugin validate <dir>` also parses SKILL.md frontmatter (v2.1.233+), e.g. `claude plugin validate .claude/skills`.

**Related: Agent Plugins 1.0** (https://agent-plugins.org/, acc. 2026-11-01). This is a vendor-neutral packaging spec. Its Technical Steering Committee has maintainers from Amazon, Cursor, Microsoft, OpenAI and Vercel; **Anthropic is not listed**.
- Layout: `plugin.json` at the plugin root (with a spec version, typically `$schema`), `skills/` holding Agent Skills, `mcp.json`, and reverse-domain client folders such as `com.example.client/hooks/`.
- The site does not document whether Claude Code supports it, so that is **unverified**.
- Cursor docs state support for this "Agent Plugin" format (see §3).
- Repo: https://github.com/agentplugins/agent-plugins-spec (v1.0.0; a 1.1.0 working draft is reported by third parties and unverified).

---

## 2. Claude Code

### 2.1 Skill locations
Source: https://code.claude.com/docs/en/skills (acc. 2026-11-01)

| Location | Path |
|---|---|
| Enterprise | `.claude/skills/<skill-name>/SKILL.md` in the managed settings dir |
| Personal | `~/.claude/skills/<skill-name>/SKILL.md` |
| Project | `.claude/skills/<skill-name>/SKILL.md` |
| Nested | `<subdir>/.claude/skills/<skill-name>/SKILL.md`, loaded for sessions started in or below `<subdir>` and addressed as `/apps/web:deploy` |
| `--add-dir` | `.claude/skills/` inside the added dir |
| Plugin | `<plugin>/skills/<skill-name>/SKILL.md`, invoked as `/plugin-name:skill-name` |
| claude.ai account | skills enabled on the account, synced |

- **Precedence:** enterprise > personal > project. Plugin skills are namespaced, so they never collide.
- **Live reload:** Claude Code picks up edits to existing skills dirs. A newly created top-level skills dir needs `/reload-skills`.
- **Legacy commands:** `.claude/commands/<name>.md` and `.claude/skills/<name>/SKILL.md` both create `/<name>`. Commands accept the same frontmatter except `name` and `paths`. The docs recommend skills for new work.

### 2.2 SKILL.md frontmatter (Claude Code)
- Frontmatter must start on line 1.
- Unknown keys are silently ignored.
- Booleans accept `true/false`, `yes/no`, `on/off` and `1/0`.

| Field | Meaning |
|---|---|
| `name` | Slash-command name. Defaults to the directory name. |
| `description` | When to use the skill. Falls back to the first non-empty body line. |
| `when_to_use` | Appended to `description`. The combined text is **truncated at 1,536 chars** in the listing (configurable via `skillListingMaxDescChars`). |
| `argument-hint` | Autocomplete hint, e.g. `[issue-number]`. |
| `arguments` | Named positional args for `$name` substitution. |
| `disable-model-invocation` | `true` means only the user can invoke the skill. Its description is then **not** in context, and it is not preloaded into subagents. |
| `user-invocable` | `false` hides the skill from the `/` menu; only Claude invokes it. |
| `allowed-tools` | Tools usable without a prompt **during the invoking turn**. Does not restrict other tools. |
| `disallowed-tools` | Removes tools while the skill is active. |
| `model` | Model override for the turn, or `inherit`. |
| `effort` | `low`/`medium`/`high`/`xhigh`/`max`. |
| `context` | `fork` runs the skill in a forked subagent. |
| `agent` | Subagent type for `context: fork`, e.g. `Explore`, `Plan`, `general-purpose` or a custom agent. |
| `background` | With `fork`: `false` waits for the result in the same turn. Default `true`. |
| `hooks` | Hooks registered when the skill is invoked; they stay active for the rest of the session. |
| `paths` | Globs that limit auto-activation to matching files, relative to the cwd. |
| `shell` | `bash` (default) or `powershell` for `!` injection. |
| `metadata`, `license`, `compatibility` | Accepted for spec compatibility; Claude Code does not act on them. |

**Portability warning (verbatim intent):** outside Claude Code (claude.ai uploads, the Skills API, `package_skill.py`), only `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools` are accepted. Other keys cause a hard error on packaging or upload.

**Substitutions:**
- Arguments: `$ARGUMENTS`, `$ARGUMENTS[N]` / `$N`, `$name`.
- Session values: `${CLAUDE_SESSION_ID}`, `${CLAUDE_EFFORT}`.
- Paths:
  - **`${CLAUDE_SKILL_DIR}`** is the directory containing SKILL.md.
  - `${CLAUDE_PROJECT_DIR}` is the project root.
  - `${CLAUDE_PLUGIN_ROOT}` and `${CLAUDE_PLUGIN_DATA}` work in plugin skills only.
- Escape a literal `$` as `\$`.

**Dynamic context injection:** `` !`cmd` `` or a ` ```! ` fenced block runs a shell command before the skill is sent to Claude.
- A non-zero exit **aborts the whole invocation**; append `|| true` to tolerate failure.
- Commands are checked against permission rules. Outside auto mode they must be covered by `allowed-tools` or an allow rule.
- The setting `disableSkillShellExecution: true` turns this off.
- These commands are never run for skills synced from claude.ai.

**Invocation matrix:**

| Setting | User can invoke | Claude can invoke | Description in context |
|---|---|---|---|
| default | yes | yes | always |
| `disable-model-invocation: true` | yes | no | no |
| `user-invocable: false` | no | yes | always |

Typing `/skill` mid-sentence does not run the skill; it grants Claude permission to run it.

**Size and lifetime:**
- Keep SKILL.md under 500 lines.
- Invoked skill content **stays in context across turns** and is not re-read.
- After auto-compaction each invoked skill keeps its first **5,000 tokens**, with a combined **25,000-token** budget. Put critical rules at the top.
- The skill-listing budget is about 1% of the context window (`skillListingBudgetFraction`, `SLASH_COMMAND_TOOL_CHAR_BUDGET`). Least-used skills lose their descriptions first.

**Troubleshooting:**
- Malformed YAML still loads the body, but with empty metadata, so the skill cannot auto-trigger.
- Find these with `claude plugin validate .claude/skills`.
- `claude plugin eval` with a `tool_used: Skill` grader measures trigger rate.
- If a rule must always hold, use a hook rather than a skill instruction.

### 2.3 Plugin layout
Source: https://code.claude.com/docs/en/plugins-reference (manifest reference) and https://code.claude.com/docs/en/plugins/components (acc. 2026-11-01)

```
plugin-root/
├── .claude-plugin/plugin.json   # optional manifest; ONLY this file goes in .claude-plugin/
├── skills/<name>/SKILL.md       # preferred
├── commands/*.md                # legacy; "Prefer skills/ for new plugins"
├── agents/*.md                  # subfolders allowed → plugin:sub:name
├── hooks/hooks.json             # {"hooks": {...}} wrapper required
├── .mcp.json  .lsp.json  output-styles/  themes/  workflows/  monitors/monitors.json
├── bin/                         # added to Bash PATH; claude.ai/Cowork refuse plugins with top-level bin/
├── settings.json                # only `agent` and `subagentStatusLine` honored
└── scripts/                     # convention only
```

- A `CLAUDE.md` at the plugin root is **not loaded**, and `claude plugin validate` warns about it. Put always-on guidance in a skill. Put invariants in a hook.
- A plugin with a root `SKILL.md`, no `skills/` and no `skills` key loads as a single skill. In that case set `name`, or the skill is named after the cache dir.

**plugin.json fields:**
- `name` is the only required field.
  - It must be kebab-case, with no spaces, `@`, `:` or path separators.
  - Reserved prefixes (`claude-`, `anthropic-`, `cc-plugin-`, ...) are an error.
  - A whole word `claude` or `anthropic` elsewhere in the name is a warning.
  - All components are namespaced under the plugin name.
- Other fields: `$schema`, `displayName`, `version` (pins users until changed; not semver-checked), `description`, `author{name,email,url}`, `homepage` (must parse as a URL), `repository`, `license` (SPDX), `keywords`, `metadata`.
- Directory-listing fields (`icon`, `documentationUrl`, `supportUrl`, `privacyPolicyUrl`, `termsOfServiceUrl`): Claude Code ignores them.
- `defaultEnabled`, `dependencies`, `settings`, `userConfig`, `channels`, `types`.
- Component keys and how they combine with the default dirs:
  - `skills` **adds to** the default `skills/` scan.
  - `commands`, `agents`, `outputStyles` and `workflows` **replace** their default dirs.
  - `hooks`, `mcpServers` and `lspServers` **merge** with the default files.
- `experimental.{themes,monitors,evals}`.

**Path rules:**
- Every component path must start with `./` and resolve inside the plugin root.
- `..` is a validation error.
- `skills` also accepts `"."` (v2.1.221+; use `"./"` for older versions).

**userConfig:**
- Each option has `type` (`string|number|boolean|directory|file`), `title`, `description`, and optional `required`, `default`, `options`, `multiple`, `sensitive`, `min`/`max`.
- Values are referenced as `${user_config.KEY}` in MCP/LSP configs, exec-form hook args and skill/agent bodies (non-sensitive values only).
- Hooks receive them as the env var `CLAUDE_PLUGIN_OPTION_<KEY>`.
- **Shell-form hook commands reject `${user_config.*}`.**

**Environment variables:**
- **`${CLAUDE_PLUGIN_ROOT}`** is the install dir. It changes on every update, so do not write state there.
- **`${CLAUDE_PLUGIN_DATA}`** is `~/.claude/plugins/data/<id>/`. It persists across updates and is deleted on the final uninstall.
- `${CLAUDE_PROJECT_DIR}`.
- Where they apply:
  - They are substituted in skill, command and agent bodies.
  - Hooks get them both in `command`/`args` and in the process env.
  - They are **not** present in the env of the Bash tool, so write the `${...}` reference into the skill body instead.
- **Quoting:** wrap the path in double quotes in shell-form hooks, e.g. `"\"${CLAUDE_PLUGIN_ROOT}\"/scripts/x.sh"`. Exec form, `command` + `args`, needs no quoting.

**Validation:**
- `claude plugin validate ./plugin` reports `Validation passed`, `passed with warnings` or `failed`.
- `--strict` turns warnings into failures for CI.
- Missing `version`, `description` or `author` is a warning.

### 2.4 Plugin agents (`agents/*.md`)
Source: components page and https://code.claude.com/docs/en/sub-agents (acc. 2026-11-01)
- **Supported in plugin agents:** `name`, `description`, `model`, `effort`, `maxTurns`, `autoCompactWindow`, `tools`, `disallowedTools`, `skills` (preloads full skill content), `memory` (`user|project|local`), `background`, `omitClaudeMd`, `isolation` (only `"worktree"`), `color`, and `experimental.cacheTtl`.
- **Ignored for plugin agents:** `permissionMode`, `hooks`, `mcpServers`, `initialPrompt`. Use plugin-level hooks and MCP instead.
- **Naming:** the agent is named `<plugin>:<name>`, or `<plugin>:<subfolder>:<name>` when it sits in a subfolder. Users can invoke it explicitly with `@agent-<plugin>:<name>`. A `name` is limited to 256 chars and cannot contain `:`.
- **Non-plugin agent locations:** `.claude/agents/` (project) and `~/.claude/agents/` (user). Priority: managed > `--agents` > project > user > plugin.
- **Nesting:** subagents can spawn subagents up to 3 levels deep by default (`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`).
- **Built-in agents:** `Explore` and `Plan` (both read-only) and `general-purpose`.

### 2.5 Hooks
Source: https://code.claude.com/docs/en/hooks (acc. 2026-11-01)

**Events (33):** `SessionStart`, `Setup`, `UserPromptSubmit`, `UserPromptExpansion`, `PreToolUse`, `PermissionRequest`, `PermissionDenied`, `PostToolUse`, `PostToolUseFailure`, `PostToolBatch`, `Notification`, `MessageDisplay`, `SubagentStart`, `SubagentStop`, `TaskCreated`, `TaskCompleted`, `Stop`, `StopFailure`, `TeammateIdle`, `InstructionsLoaded`, `ConfigChange`, `CwdChanged`, `DirectoryAdded`, `FileChanged`, `WorktreeCreate`, `WorktreeRemove`, `PreCompact`, `PostCompact`, `PreModelSwitch`, `PostModelSwitch`, `Elicitation`, `ElicitationResult`, `SessionEnd`.

**Handler types:** `command`, `http`, `mcp_tool`, `prompt`, `agent`.

**Default timeouts:**
- 600 s for `command`, `http` and `mcp_tool`.
- 30 s for `prompt`.
- 60 s for `agent`.
- 30 s on `UserPromptSubmit`.

**Input (common fields):** `session_id`, `prompt_id`, `transcript_path`, `cwd`, `scratchpad_dir`, `permission_mode`, `effort`, `hook_event_name`. Inside subagents, also `agent_id` and `agent_type`.
- PostToolUse adds `tool_name`, `tool_input`, `tool_response`, `tool_use_id` and an optional `duration_ms`.

**PostToolUse context injection (canonical example):**
```json
{ "hookSpecificOutput": { "hookEventName": "PostToolUse",
    "additionalContext": "String added to Claude's context alongside the tool result." } }
```
- PostToolUse also accepts:
  - `decision: "block"` + `reason`, which adds the reason next to the result. The tool has already run.
  - `updatedToolOutput`, which replaces what Claude sees.
  - `updatedMCPToolOutput`.
- `additionalContext` is supported for `SessionStart`, `SubagentStart`, `UserPromptSubmit`, `UserPromptExpansion`, `PreToolUse`, `PostToolUse`, `PostToolUseFailure`, `PostToolBatch`, `Stop`, `SubagentStop` and `PostModelSwitch`.
- Plain stdout from `SessionStart` and `UserPromptSubmit` is also added as context.
- **Size cap:** each of `additionalContext`, `systemMessage`, `initialUserMessage` and plain stdout is capped at **10,000 chars**. Overflow goes to a file and Claude sees only the path plus a 2,000-char preview. Literal `<system-reminder>` tags are escaped.

**Exit codes:**
- `0`: stdout is parsed as JSON only if it is a single JSON object.
- `2`: blocks, on events that can block; stderr is the reason.
- Other codes: non-blocking error, unless the hook sets `"onFailure": "block"` (v2.1.295+).

**Plugin hooks:** they register when the plugin loads and fire regardless of skill use, so narrow the `matcher`, e.g. `"Write|Edit"`. MCP tools are matched as `mcp__plugin_<plugin>_<server>__<tool>`.

### 2.6 Marketplace and installation
Sources: https://code.claude.com/docs/en/plugins/marketplace-reference and https://code.claude.com/docs/en/plugins/install (acc. 2026-11-01)

**`.claude-plugin/marketplace.json`** (at the marketplace root):
```json
{ "name": "eng-guardian", "owner": { "name": "..." }, "description": "...",
  "plugins": [ { "name": "engineering-guardian", "source": "./", "description": "..." } ] }
```
- Required fields: `name`, `owner.name`, `plugins[]`. Each entry needs `name` and `source`.
- Marketplace names may use letters, digits, `.`, `_` and `-`, starting alphanumeric.
- **Reserved marketplace names include** `claude-code-plugins`, `claude-plugins-official`, `agent-skills`, `anthropic-agent-skills`, `inline`, `skills-dir`, `github`, `npm`, ... Names that impersonate official marketplaces are rejected.
- Optional fields: `version`, `metadata.pluginRoot` (bare source names), `forceRemoveDeletedPlugins`, `renames`, `allowCrossMarketplaceDependenciesOn`.
- Entry fields: `category`, `tags`, `strict` (default `true`), `relevance`, `defaultEnabled`, `displayName`, plus any plugin.json field.
- **Plugin `source` types:**
  - Relative `"./path"` (resolved from the marketplace root; `"."` is allowed).
  - `{"source":"github","repo":"o/r","ref","sha"}`.
  - `{"source":"url","url":"https://...git"}`.
  - `{"source":"git-subdir","url","path"}`.
  - `{"source":"npm","package","version","registry"}`.
  - `{"source":"archive","url","sha256"}`.
  - `{"source":"command",...}`.
- Relative sources do **not** resolve when the marketplace is added by a direct `marketplace.json` URL.

**Install commands:**
- In a session: `/plugin marketplace add owner/repo` (or `owner/repo#ref`, a full git URL, `./local-dir`, or an `https://.../marketplace.json` URL), then `/plugin install <plugin>@<marketplace>`.
  - Local paths **must** start with `./` or `../`. A bare `a/b` is treated as GitHub shorthand.
- Shell: `claude plugin marketplace add ...` and `claude plugin install <p>@<m> [--scope user|project|local]`.
- One-shot, v2.1.292+ in the shell (v2.1.275+ in a session): `claude plugin install <p> --marketplace owner/repo`.
- Scopes and where they are recorded:
  - user: `~/.claude/settings.json` `enabledPlugins`.
  - project: `.claude/settings.json`. Collaborators still run the install.
  - local: `.claude/settings.local.json`.
- **Dev loop:** `claude --plugin-dir ./path` loads the plugin for one session under the reserved marketplace name `inline`. Run `/reload-plugins` after edits.
- Other commands: `claude plugin list`, `claude plugin details <name>` (shows always-on token cost), `claude plugin validate`, `claude plugin eval`.
- **Auto-update** is off by default for third-party marketplaces.
- **Namespacing:**
  - Plugin skills: `/<plugin>:<skill>`, e.g. `/engineering-guardian:audit`.
  - Agents: `<plugin>:<agent>`.
  - MCP servers: `plugin:<plugin>:<server>`.
  - When a plugin command collides with a built-in such as `/review`, users must type the namespaced form.

### 2.7 Project instructions
Source: https://code.claude.com/docs/en/memory (acc. 2026-11-01)
- **CLAUDE.md locations:** managed policy, `~/.claude/CLAUDE.md`, `./CLAUDE.md` or `./.claude/CLAUDE.md`, and `./CLAUDE.local.md`. Ancestors load at launch; subdirectories load on demand.
- **Imports:** `@path` imports go up to 4 hops.
- **Size:** target under 200 lines.
- **Rules:** `.claude/rules/**/*.md`, optionally scoped with `paths:` frontmatter. User-level rules live in `~/.claude/rules/`.
- **AGENTS.md** is read natively (v2.1.277+) **only when no CLAUDE.md, `.claude/CLAUDE.md` or `CLAUDE.local.md` exists** in the cwd or its ancestors. It reads `AGENTS.md` and `.claude/AGENTS.md`. `AGENTS.override.md`, `AGENTS.local.md` and anything under `.agents/` are not read.

---

## 3. Cursor

**Skills.** Source: https://cursor.com/docs/context/skills (acc. 2026-11-01)
- Supports Agent Skills (SKILL.md, citing agentskills.io).
- Project dirs: `.agents/skills/` and `.cursor/skills/`.
- User dirs: `~/.agents/skills/` and `~/.cursor/skills/`.
- **Compat dirs:** `.claude/skills/`, `.codex/skills/`, `~/.claude/skills/`, `~/.codex/skills/`.
- Nested `.cursor/skills/` or `.agents/skills/` folders in subprojects are found recursively and scoped to that subtree.
- **Frontmatter:**
  - `name` (required; lowercase/digits/hyphens; must match the folder).
  - `description` (required).
  - `paths` (globs).
  - `disable-model-invocation`.
  - `icon` and `color` (for Custom Mode).
  - `metadata`.
  - `license` and `compatibility` are not listed, so they are presumably ignored (**unverified**).
- **Invocation:**
  - Type `/` in Agent chat and pick the skill; it applies to one message.
  - Using a skill as a "Custom Mode" (Option/Alt+Enter) keeps it active for the session.
  - Auto-activation is on unless `disable-model-invocation: true`.
- **Limits:**
  - Only `~/.cursor/skills/` syncs to Cloud Agents. `~/.agents/skills/` does not.
  - Automations only see the repo's `.cursor/skills/`.
  - Keep SKILL.md focused and move detail into `references/`.
- `/migrate-to-skills` (Cursor 2.4+) converts dynamic rules and slash commands into skills, with `disable-model-invocation: true` for commands.

**Rules.** Source: https://cursor.com/docs/context/rules (acc. 2026-11-01)
- `.cursor/rules/**/*.mdc` (a plain `.md` file there is ignored).
- Frontmatter: `description`, `globs`, `alwaysApply`. The combination sets the rule type:

| Rule type | Frontmatter |
|---|---|
| Always Apply | `alwaysApply: true` |
| Apply to Specific Files | `alwaysApply: false` + `globs` |
| Apply Intelligently | `alwaysApply: false` + `description`, no globs |
| Apply Manually | none of the above; used via `@rule` |

- **AGENTS.md** is supported at the root and in nested directories; the more specific file wins.
- User Rules are set in the UI. Team Rules are dashboard-managed; precedence is Team → Project → User.
- Keep rules under 500 lines.
- The current page does not mention `.cursorrules`, so its legacy status is **unverified**.

**Hooks.** Source: https://cursor.com/docs/agent/hooks (acc. 2026-11-01)
- **Files:**
  - Project: `<root>/.cursor/hooks.json`.
  - User: `~/.cursor/hooks.json`.
  - Enterprise: `/Library/Application Support/Cursor/hooks.json` (macOS), `/etc/cursor/hooks.json` (Linux).
  - Plugin hooks run last.
- **Schema:** `{"version": 1, "hooks": {"<event>": [{"command": "...", "type": "command"|"prompt", "timeout", "loop_limit", "failClosed", "matcher"}]}}`.
- **Events:**
  - Agent: `sessionStart`, `sessionEnd`, `preToolUse`, `postToolUse`, `postToolUseFailure`, `subagentStart`, `subagentStop`, `beforeShellExecution`, `afterShellExecution`, `beforeMCPExecution`, `afterMCPExecution`, `beforeReadFile`, `afterFileEdit`, `beforeSubmitPrompt`, `preCompact`, `stop`, `afterAgentResponse`, `afterAgentThought`.
  - Tab: `beforeTabFileRead`, `afterTabFileEdit`.
  - App lifecycle: `workspaceOpen`.
- **Context injection:**
  - `postToolUse` and `postToolUseFailure` return `additional_context` (snake_case).
  - `sessionStart` returns `additional_context` and `env`.
  - `stop` and `subagentStop` can auto-continue via `followup_message`.
- **Blocking:**
  - Return `permission: allow|deny|ask` from `preToolUse`, `beforeShellExecution`, `beforeMCPExecution` or `beforeReadFile`.
  - Exit code 2 blocks.
- **Claude Code compatibility:** Cursor can load Claude Code hooks. `CLAUDE_PROJECT_DIR` is aliased to `CURSOR_PROJECT_DIR`. The details are on the "Third Party Hooks" page (not fetched; **unverified**).

**Plugins and commands.** Source: https://cursor.com/docs/plugins (acc. 2026-11-01)
- Cursor plugin manifest: `.cursor-plugin/plugin.json` (only `name` required). Components: skills, rules (`.mdc`), agents, commands, hooks and MCP. Use `${CURSOR_PLUGIN_ROOT}` in MCP config.
- Cursor also accepts the "Agent Plugin" open format (root `plugin.json`), which carries skills and MCP only.
- Local dev path: `~/.cursor/plugins/local`.
- Compatibility with the Claude Code plugin format is **not stated (unverified)**.
- Commands: the commands page (https://cursor.com/docs/context/commands) no longer documents `.cursor/commands` paths and points to skills. Paths are **unverified**; treat commands as legacy.
- Subagent dirs (`.cursor/agents`) are **unverified**.

---

## 4. OpenAI Codex (CLI / IDE / app)

**Skills.** Source: https://learn.chatgpt.com/docs/build-skills (redirected from developers.openai.com/codex/skills; acc. 2026-11-01)
- **Discovery:**
  - Repo: `.agents/skills` in the cwd, each parent, and the repo root.
  - User: `$HOME/.agents/skills`.
  - Admin: `/etc/codex/skills`.
  - System: bundled skills, e.g. `skill-creator`, `plan`.
  - Symlinks are followed.
  - Same-name skills are **not merged**; both can show up.
- The current page does **not** mention `~/.codex/skills` or `$CODEX_HOME/skills`. Treat those as legacy or **unverified**. Cursor still reads `.codex/skills` for compatibility.
- **Frontmatter:** `name` and `description` are required. The page states no length limits; follow the spec's 64/1024.
- **Optional `agents/openai.yaml`** inside the skill folder:
  - `interface`: `display_name`, `short_description`, `icon_small`, `icon_large`, `brand_color`, `default_prompt`.
  - `policy.allow_implicit_invocation` (default `true`).
  - `dependencies.tools`, e.g. MCP servers.
- **Invocation:** CLI and IDE use `/skills` or a `$skill-name` mention. ChatGPT uses `@`. Codex can also select a skill implicitly by its description.
- **Budget:** the skills list gets at most 2% of the context window, or 8,000 chars if unknown. `skills.max_context_tokens` can raise it to 10,000 tokens. Descriptions are shortened first, then skills are omitted.
- **Disable a skill:** in `~/.codex/config.toml`, add `[[skills.config]]` with `path = ".../SKILL.md"` and `enabled = false`.
- **Install helpers:** `$skill-installer <name>` and `$skill-creator`.
- **Plugins:** manifest at `.codex-plugin/plugin.json`. Plugins are distributed through a shared ChatGPT/Codex directory (https://github.com/openai/plugins).
  - The Trail of Bits README (third-party, acc. 2026-11-01) says "Codex supports Claude plugin marketplaces directly" via `codex plugin marketplace add owner/repo`. This is **unverified** in official docs.

**AGENTS.md.** Source: https://learn.chatgpt.com/docs/agent-configuration/agents-md (acc. 2026-11-01)
- **Global:** `$CODEX_HOME` (default `~/.codex`). Codex reads `AGENTS.override.md` if present, else `AGENTS.md`, using the first non-empty one.
- **Project:** walks from the git root down to the cwd. In each directory it reads one file, in this order of preference: `AGENTS.override.md` → `AGENTS.md` → names in `project_doc_fallback_filenames`.
- **Order:** files are concatenated from the root down, so closer files override.
- **Size:** `project_doc_max_bytes` caps the total, default **32 KiB**. Beyond the cap, files are truncated or skipped.

**Hooks.** Source: https://learn.chatgpt.com/docs/hooks (acc. 2026-11-01)
- **Files:**
  - User: `~/.codex/hooks.json` or `~/.codex/config.toml`.
  - Project: `<repo>/.codex/hooks.json` or `config.toml`; only loaded if the project layer is trusted.
  - Plugin: `hooks/hooks.json`, or a `hooks` key in `.codex-plugin/plugin.json`.
  - Managed: `requirements.toml`.
- **Events (PascalCase, Claude-like):** `SessionStart`, `SessionEnd`, `PreToolUse`, `PermissionRequest`, `PostToolUse`, `PreCompact`, `PostCompact`, `UserPromptSubmit`, `SubagentStart`, `SubagentStop`, `Stop`, `Interrupt`.
- **Context injection:**
  - `hookSpecificOutput.additionalContext` works on `SessionStart`, `UserPromptSubmit`, `SubagentStart`, `PreToolUse` and `PostToolUse`.
  - Plain stdout counts as context for `SessionStart`, `UserPromptSubmit` and `SubagentStart`.
  - The default cap is **2,500 tokens** (`additionalContextLimit`).
- **Enablement:** hooks are on by default; disable with `[features] hooks = false`. **Hooks need user review/trust before running**, and enabling a plugin does not trust its hooks.
- **Plugin env:** hook commands get `PLUGIN_ROOT` and `PLUGIN_DATA`, plus `CLAUDE_PLUGIN_ROOT` and `CLAUDE_PLUGIN_DATA` for compatibility.
- **Subagents / custom agents:** TOML files, reportedly in `.codex/agents/` and registered under an `[agents]` table in config.toml. This comes from third-party sources (codex.danielvaughan.com) and is **unverified**.

---

## 5. Google Antigravity

**Skills.** Source: https://antigravity.google/docs/skills (acc. 2026-11-01)

| Surface | Workspace | Global | Extra |
|---|---|---|---|
| App | `<root>/.agents/skills/<skill>/` | `~/.gemini/config/skills/<skill>/` | none |
| CLI (`agy`) | same | same | Plugin skills in `~/.gemini/config/plugins/<plugin>/skills/`; also reads `~/.gemini/antigravity-cli/skills/` and `~/.gemini/skills/` |
| IDE | same | same, plus legacy `~/.gemini/antigravity/skills/` | none |

- The agent also reads `.agents/skills/` in each parent folder up to the repo root.
- `.agent/skills` (singular) is still supported for backward compatibility.
- `.claude/skills` is not mentioned.
- **Frontmatter:**
  - `name` is optional (defaults to the folder name).
  - `description` is required.
- **Activation:** autonomous, based on name and description seen each turn.
- **Explicit invocation:**
  - App: `/<skill-name>`.
  - CLI: each skill is automatically a slash command; run `/skills reload` after adding one.
  - IDE: listed under the Customizations menu.
- **Plugins:** `agy plugin install <git-url>` is the method used by obra/superpowers and addyosmani/agent-skills (third-party READMEs). The official plugin docs were not fetched (**unverified**).

**Rules.** Source: https://antigravity.google/docs/rules (acc. 2026-11-01)
- **Workspace** (each folder up to the repo root): `AGENTS.md` or `GEMINI.md`, `.agents/AGENTS.md` or `.agents/GEMINI.md`, and `.agents/rules/*.md` (legacy `.agent/rules/*.md`).
- **Global:** `~/.gemini/AGENTS.md` or `GEMINI.md`, `~/.gemini/config/AGENTS.md` or `GEMINI.md`, and `~/.gemini/config/rules/*.md`.
- **Triggers** (frontmatter `trigger`):
  - `always_on`
  - `model_decision` (needs `description`)
  - `glob` (needs `globs`)
  - `manual` (via `@` mention; not available in the CLI)
- A rule without frontmatter in `.agents/rules/` is **silently discarded**. AGENTS.md and GEMINI.md need no frontmatter.
- **Limits:**
  - 24,000 bytes per rule file (truncated beyond that).
  - 20,000-token aggregate budget for global and `always_on` rules; overflow becomes on-demand pointers.
- Guidance: use rules for invariants and skills for multi-step workflows.
- **Workflows:** documented at `/docs/ide/workflows/`, with a "workflows to skills" migration guide. Not fetched; the paths (`.agents/workflows/`, `/workflow-name`) are **unverified**.

---

## 6. Gemini CLI
Source: https://geminicli.com/docs/cli/skills/ (acc. 2026-11-01)
- **Status note:** the page says Gemini CLI was **replaced by Antigravity CLI on 2026-06-18** for unpaid-tier and Google One users. Treat Antigravity CLI as the primary Google target.
- **Skill locations** (lowest → highest precedence):
  1. Built-in skills.
  2. Extension skills.
  3. User: `~/.gemini/skills/` or `~/.agents/skills/`.
  4. Workspace: `.gemini/skills/` or `.agents/skills/`.
  - Within a tier, `.agents/skills/` beats `.gemini/skills/`.
- **Lifecycle:**
  1. Name and description go into the system prompt.
  2. The model calls the `activate_skill` tool.
  3. **The user consents.**
  4. The body is injected and the skill dir becomes readable.
- **Commands:** `/skills list|link|enable|disable|reload`. Shell: `gemini skills install <git-url|path> [--scope] [--path] [--consent]`.
- `GEMINI.md` is the always-on context file. Hooks and extensions are on separate pages (not fetched).

---

## 7. GitHub Copilot

**VS Code.** Source: https://code.visualstudio.com/docs/copilot/customization/agent-skills (acc. 2026-11-01)
- Project dirs: `.github/skills/`, `.claude/skills/`, `.agents/skills/`.
- Personal dirs: `~/.copilot/skills/`, `~/.claude/skills/`, `~/.agents/skills/`.
- `chat.agentSkillsLocations` adds more locations. The docs are inconsistent about whether it is deprecated, and Copilot-harness sessions ignore it.
- **Frontmatter:**
  - `name` (required, ≤64 chars, lowercase/digits/hyphens, matches the directory).
  - `description` (required, ≤1024 chars).
  - `argument-hint`.
  - `user-invocable` (default `true`).
  - `disable-model-invocation` (default `false`).
  - `context: fork` (experimental; needs `github.copilot.chat.skillTool.enabled`).
  - Setting both `user-invocable: false` and `disable-model-invocation: true` disables the skill.
- **Invocation:** `/skill-name` plus optional context, or auto-loading.
- **Related customizations:** `.github/copilot-instructions.md`, `AGENTS.md`, prompt files, custom agents and hooks (on separate pages; details not fetched).

**GitHub.com / CLI.** Source: https://docs.github.com/en/copilot/concepts/agents/about-agent-skills (acc. 2026-11-01)
- **Supported surfaces:** Copilot app, Copilot CLI, Copilot cloud agent, Copilot code review, and agent mode in VS Code, Visual Studio and JetBrains.
- Project dirs: `.github/skills`, `.claude/skills`, `.agents/skills`.
- Personal dirs: `~/.copilot/skills`, `~/.agents/skills`. `~/.claude/skills` is **not** listed here.
- Cloud sandbox sessions only get personal skills that sit in `.copilot/skills` of the user's dotfiles repo.

---

## 8. OpenCode
Source: https://opencode.ai/docs/skills/ (acc. 2026-11-01)
- **Project:** `.opencode/skills/`, `.claude/skills/`, `.agents/skills/`, searched from the cwd up to the git worktree.
- **Global:** `~/.config/opencode/skills/`, `~/.claude/skills/`, `~/.agents/skills/`.
- **Frontmatter:** `name` and `description` are required; `license`, `compatibility` and `metadata` (string map) are optional; unknown fields are ignored.
- **Constraints:**
  - `name` must match `^[a-z0-9]+(-[a-z0-9]+)*$`, be 1–64 chars and equal the directory name.
  - `description` is 1–1024 chars.
  - Names must be unique across all locations.
  - The file must be `SKILL.md` in uppercase.
- **Loading:** skills appear in an `<available_skills>` list in the `skill` tool description and load via `skill({name})`.
- **Permissions:** `permission.skill` in `opencode.json` sets `allow`, `deny` or `ask` (wildcards allowed).

---

## 9. Other adopters and distribution channels
- **`npx skills`** (vercel-labs/skills, MIT, ~37k stars, active as of 2026-10-30, per GitHub API acc. 2026-11-01). A cross-agent installer used by addyosmani/agent-skills and getsentry/skills.
  - Example: `npx skills add owner/repo [--skill name] [--list]`.
  - Its README claims "70+ agents" (third-party claim).
  - Caveat: per-skill installs copy only `skills/<name>/`, so **repo-level shared `references/` are lost** (addyosmani/agent-skills issue #361). Keep every reference a skill needs inside its own folder.
- **Claude.ai / Skills API:** accept the six spec fields only (see §2.2).
- Kiro, Cline, Windsurf, Zed and Devin are named as skill or plugin adopters in third-party sources. **Not verified** in this pass.

---

## 10. Implementation implications (summary)
1. **Canonical skill:** `skills/engineering-guardian/SKILL.md` using spec-only frontmatter. Reference files live in `references/` one level deep, and `scripts/` are invoked by relative path. In Claude, run scripts through `${CLAUDE_SKILL_DIR}/scripts/...`, because the Bash tool's env does not contain the plugin vars.
2. **Claude Code plugin wrapper:**
   - `.claude-plugin/plugin.json` with `name` (no `claude-` prefix), `version`, `description`, `author` and `license`.
   - `skills/` for the main skill plus thin user-invoked entry skills (`disable-model-invocation: true`, `argument-hint`) for `/engineering-guardian:review` and similar.
   - `agents/*.md` without `hooks`, `mcpServers` or `permissionMode`.
   - `hooks/hooks.json` with the `{"hooks":{...}}` wrapper.
   - `.claude-plugin/marketplace.json` with `"source": "./"`, so `/plugin marketplace add owner/repo` works.
3. **Hooks:**
   - Use PostToolUse `matcher: "Write|Edit"` and return `hookSpecificOutput.additionalContext`.
   - Size limits: Claude Code caps at 10,000 chars (2,000-char preview beyond that); Codex defaults to 2,500 tokens; Cursor uses snake_case `additional_context`. Keep injected advice short.
   - Exit 2 blocks consistently across Claude Code, Cursor and Codex.
4. **Portability adapters:**
   - Symlink or copy the skill into `.agents/skills/` (Codex, Cursor, Antigravity, Gemini, Copilot, OpenCode) and `.claude/skills/` (Claude Code, plus Cursor, Copilot and OpenCode).
   - Optionally add `agents/openai.yaml` for Codex UI metadata.
   - Optionally add `.cursor/rules/*.mdc` or `.agents/rules/*.md` (Antigravity, which needs `trigger` frontmatter) for short always-on guardrails.
5. **Validation in CI:**
   - `skills-ref validate` (demo-grade).
   - `claude plugin validate --strict ./`.
   - Own checks: name equals the directory, description ≤1024 chars, which also keeps it under Claude's 1,536-char listing cap; SKILL.md under 500 lines; body under 5k tokens.
