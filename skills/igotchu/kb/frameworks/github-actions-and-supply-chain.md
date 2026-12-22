# GitHub Actions & Supply-Chain Security Knowledge Pack

Applies when `.github/workflows/*.yml`, `action.yml`, or package manifests/lockfiles are present (`SC-CI-*`, `SC-DEP-*`, `SC-PROV-*`).

## High-Signal Pitfalls
1. **Pwn Requests (`pull_request_target` / `workflow_run`)**: Workflows triggered by external PRs or fork comments become exploitable whenever they check out PR head code, execute scripts, load PR-branch `CLAUDE.md`/`AGENTS.md`/`Makefile`/`./.github/actions`, or run with elevated token permissions.
2. **Expression & `env:` intermediary injection**: Untrusted fields (`github.event.pull_request.title`, `comment.body`, `github.head_ref`) interpolated directly into `run:` execute arbitrary shell commands; passing them through `env:` blocks into unquoted `$VAR`, `eval`, or AI agent prompts (`claude-code-action`, `gemini-cli`) is the #1 missed indirect vector.
3. **SHA pinning & token scope**: Pin third-party `uses:` steps to full 40-char commit SHAs (never mutable `@v4`/`@main` tags), declare minimal `permissions:` (`contents: read`) at workflow or job level, and avoid dangerous AI sandbox flags (`--yolo`, `Bash(*)`).
4. **Threat-model precision**: Only report CI injection findings exploitable by external contributors without repo write access; do NOT flag `workflow_dispatch` inputs or `push`-only protected-branch workflows unless fork artifacts cross trust boundaries.
5. **Supply chain & provenance**: Require lockfiles (`npm ci`, never unpinned `npm install`), verify install-script risk (`--ignore-scripts` viability), scope `.npmrc`/`pip.conf` private registries against dependency confusion, and enable OIDC/provenance (`--provenance`, `id-token: write`) on published packages.
