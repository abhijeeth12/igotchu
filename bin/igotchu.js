#!/usr/bin/env node
/**
 * Igotchu CLI (igc)
 *
 * Universal installer, manager, and diagnostic tool for Igotchu skills
 * across all major AI coding assistants (Cursor, Claude Code, Antigravity, Codex,
 * GitHub Copilot, Gemini CLI, OpenCode, Windsurf, Devin).
 */

const fs = require('fs');
const path = require('path');
const os = require('os');
const { spawnSync, execSync } = require('child_process');
const readline = require('readline');

// --- Colors & Formatting -----------------------------------------------------

const isTTY = Boolean(process.stdout.isTTY && !process.env.NO_COLOR);
const c = {
  reset: isTTY ? '\x1b[0m' : '',
  bold: isTTY ? '\x1b[1m' : '',
  dim: isTTY ? '\x1b[2m' : '',
  red: isTTY ? '\x1b[31m' : '',
  green: isTTY ? '\x1b[32m' : '',
  yellow: isTTY ? '\x1b[33m' : '',
  blue: isTTY ? '\x1b[34m' : '',
  cyan: isTTY ? '\x1b[36m' : '',
  gray: isTTY ? '\x1b[90m' : '',
};

function banner() {
  const shield = process.platform === 'win32' && !process.env.WT_SESSION ? '[IGC]' : '🛡️ ';
  console.log(`
${c.cyan}${c.bold}   ${shield} Igotchu${c.reset}
${c.gray}   Repository-Aware Engineering Assurance & Evidence-Gated Auditing${c.reset}
`);
}

// --- Agent Registry & Paths --------------------------------------------------

const homeDir = os.homedir();

const AGENTS = {
  cursor: {
    id: 'cursor',
    name: 'Cursor IDE',
    userDir: path.join(homeDir, '.cursor', 'skills'),
    projectDir: (proj) => path.join(proj, '.cursor', 'skills'),
    detectHome: [path.join(homeDir, '.cursor')],
    detectProj: (proj) => [path.join(proj, '.cursor')],
    envVars: ['CURSOR_AGENT', 'CURSOR_PROJECT_DIR'],
    note: '~/.cursor/skills syncs directly to Cursor Cloud Agents',
  },
  claude: {
    id: 'claude',
    name: 'Claude Code',
    userDir: path.join(homeDir, '.claude', 'skills'),
    projectDir: (proj) => path.join(proj, '.claude', 'skills'),
    detectHome: [path.join(homeDir, '.claude')],
    detectProj: (proj) => [path.join(proj, '.claude')],
    envVars: ['CLAUDE_CODE', 'CLAUDE_PLUGIN_ROOT'],
    note: 'Native slash commands (/hard-audit, /init, etc.)',
  },
  antigravity: {
    id: 'antigravity',
    name: 'Google Antigravity',
    userDir: path.join(homeDir, '.gemini', 'config', 'skills'),
    projectDir: (proj) => path.join(proj, '.agents', 'skills'),
    detectHome: [
      path.join(homeDir, '.gemini', 'config'),
      path.join(homeDir, '.gemini', 'antigravity'),
    ],
    detectProj: (proj) => [path.join(proj, '.agents', 'skills'), path.join(proj, '.gemini')],
    envVars: ['ANTIGRAVITY'],
    note: 'Active in Google Antigravity & AGY environments',
  },
  agents: {
    id: 'agents',
    name: 'Universal Agent Standard',
    userDir: path.join(homeDir, '.agents', 'skills'),
    projectDir: (proj) => path.join(proj, '.agents', 'skills'),
    detectHome: [path.join(homeDir, '.agents')],
    detectProj: (proj) => [path.join(proj, '.agents')],
    envVars: [],
    note: 'Universal standard (.agents/skills) used by multiple agent hosts',
  },
  codex: {
    id: 'codex',
    name: 'OpenAI Codex',
    userDir: path.join(homeDir, '.agents', 'skills'),
    projectDir: (proj) => path.join(proj, '.agents', 'skills'),
    detectHome: [path.join(homeDir, '.agents'), path.join(homeDir, '.codex')],
    detectProj: (proj) => [path.join(proj, '.agents'), path.join(proj, '.codex')],
    envVars: ['CODEX_AGENT'],
    note: 'Uses the standard ~/.agents/skills directory',
  },
  copilot: {
    id: 'copilot',
    name: 'GitHub Copilot',
    userDir: path.join(homeDir, '.copilot', 'skills'),
    projectDir: (proj) => path.join(proj, '.github', 'skills'),
    detectHome: [path.join(homeDir, '.copilot')],
    detectProj: (proj) => [path.join(proj, '.github'), path.join(proj, '.copilot')],
    envVars: ['GITHUB_COPILOT'],
    note: 'User ~/.copilot/skills or repository .github/skills',
  },
  gemini: {
    id: 'gemini',
    name: 'Gemini CLI',
    userDir: path.join(homeDir, '.gemini', 'skills'),
    projectDir: (proj) => path.join(proj, '.gemini', 'skills'),
    detectHome: [path.join(homeDir, '.gemini')],
    detectProj: (proj) => [path.join(proj, '.gemini')],
    envVars: ['GEMINI_CLI'],
    note: '~/.gemini/skills directory',
  },
  opencode: {
    id: 'opencode',
    name: 'OpenCode',
    userDir: path.join(homeDir, '.config', 'opencode', 'skills'),
    projectDir: (proj) => path.join(proj, '.opencode', 'skills'),
    detectHome: [
      path.join(homeDir, '.config', 'opencode'),
      path.join(homeDir, '.opencode'),
    ],
    detectProj: (proj) => [path.join(proj, '.opencode')],
    envVars: ['OPENCODE'],
    note: '~/.config/opencode/skills or .opencode/skills',
  },
  windsurf: {
    id: 'windsurf',
    name: 'Windsurf',
    userDir: path.join(homeDir, '.agents', 'skills'),
    projectDir: (proj) => path.join(proj, '.agents', 'skills'),
    detectHome: [
      path.join(homeDir, '.codeium', 'windsurf'),
      path.join(homeDir, '.windsurf'),
    ],
    detectProj: (proj) => [path.join(proj, '.windsurf'), path.join(proj, '.codeium')],
    envVars: ['WINDSURF'],
    note: 'Shares universal .agents/skills directory',
  },
  devin: {
    id: 'devin',
    name: 'Devin',
    userDir: path.join(homeDir, '.config', 'devin', 'skills'),
    projectDir: (proj) => path.join(proj, '.devin', 'skills'),
    detectHome: [
      path.join(homeDir, '.config', 'devin'),
      path.join(homeDir, '.devin'),
    ],
    detectProj: (proj) => [path.join(proj, '.devin')],
    envVars: ['DEVIN', 'DEVIN_WORKSPACE'],
    note: '~/.config/devin/skills or repository .devin/skills (also reads .agents/skills & AGENTS.md)',
  },
};

const COMMAND_WRAPPERS = [
  'architecture',
  'audit',
  'context',
  'dashboard',
  'explain',
  'hard-audit',
  'init',
  'plan',
  'production-check',
  'review',
  'security',
  'security-audit',
  'tests',
];

// --- Paths & Assets Resolution -----------------------------------------------

function resolveSourceSkillsDir() {
  const localCandidates = [
    path.join(__dirname, '..', 'skills'),
    path.join(__dirname, 'skills'),
    path.join(process.cwd(), 'skills'),
  ];
  for (const candidate of localCandidates) {
    if (
      fs.existsSync(candidate) &&
      fs.existsSync(path.join(candidate, 'igotchu', 'SKILL.md'))
    ) {
      return candidate;
    }
  }
  return null;
}

// --- Python & Runtime Environment --------------------------------------------

function getPythonCommand() {
  const commands = process.platform === 'win32' ? ['python', 'python3', 'py'] : ['python3', 'python'];
  for (const cmd of commands) {
    try {
      const res = spawnSync(cmd, ['-c', 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'], {
        encoding: 'utf-8',
        stdio: ['ignore', 'pipe', 'ignore'],
      });
      if (res.status === 0 && res.stdout) {
        const verStr = res.stdout.trim();
        const parts = verStr.split('.').map(Number);
        if (parts[0] > 3 || (parts[0] === 3 && parts[1] >= 9)) {
          return { command: cmd, version: verStr };
        }
      }
    } catch {
      // try next
    }
  }
  return null;
}

// --- Detection Engine --------------------------------------------------------

function detectAgents(projectDir = process.cwd()) {
  const detected = [];
  for (const [key, agent] of Object.entries(AGENTS)) {
    let match = false;
    let reason = '';

    for (const envVar of agent.envVars) {
      if (process.env[envVar]) {
        match = true;
        reason = `env ${envVar}`;
        break;
      }
    }

    if (!match) {
      for (const p of agent.detectProj(projectDir)) {
        if (fs.existsSync(p)) {
          match = true;
          reason = `project ${path.basename(p)}`;
          break;
        }
      }
    }

    if (!match) {
      for (const h of agent.detectHome) {
        if (fs.existsSync(h)) {
          match = true;
          reason = `user directory ${path.basename(h)}`;
          break;
        }
      }
    }

    if (match) {
      detected.push({ key, agent, reason });
    }
  }
  return detected;
}

// --- File System Operations --------------------------------------------------

function removePycache(dir) {
  if (!fs.existsSync(dir)) return;
  const entries = fs.readdirSync(dir, { withFileTypes: true });
  for (const entry of entries) {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === '__pycache__') {
        fs.rmSync(fullPath, { recursive: true, force: true });
      } else {
        removePycache(fullPath);
      }
    }
  }
}

function copyDirectory(src, dest) {
  fs.mkdirSync(dest, { recursive: true });
  const entries = fs.readdirSync(src, { withFileTypes: true });
  for (const entry of entries) {
    const srcPath = path.join(src, entry.name);
    const destPath = path.join(dest, entry.name);
    if (entry.name === '__pycache__') continue;
    if (entry.isDirectory()) {
      copyDirectory(srcPath, destPath);
    } else {
      fs.copyFileSync(srcPath, destPath);
    }
  }
}

// --- Installation Action -----------------------------------------------------

function installToAgent(agentKey, scope = 'user', options = {}) {
  const agent = AGENTS[agentKey];
  if (!agent) {
    console.error(`${c.red}Error:${c.reset} Unknown agent: "${agentKey}". Run "${c.bold}igc list${c.reset}" to see supported agents.`);
    return false;
  }

  const projectDir = options.project || process.cwd();
  const baseDir = scope === 'project' ? agent.projectDir(projectDir) : agent.userDir;
  const dest = path.join(baseDir, 'igotchu');

  const sourceSkillsDir = resolveSourceSkillsDir();
  if (!sourceSkillsDir) {
    console.error(`${c.red}Error:${c.reset} Bundled skill directory not found.`);
    return false;
  }
  const coreSrc = path.join(sourceSkillsDir, 'igotchu');

  console.log(`${c.bold}Target:${c.reset}  ${agent.name} (${scope === 'project' ? 'Project' : 'User'} scope)`);
  console.log(`${c.gray}Path:    ${dest}${c.reset}`);

  if (options.dryRun) {
    console.log(`${c.yellow}[Dry run: No files modified]${c.reset}`);
    return true;
  }

  // Backup existing if exists
  if (fs.existsSync(dest)) {
    const parent = path.dirname(baseDir);
    const backupDir = path.join(parent, 'backups');
    fs.mkdirSync(backupDir, { recursive: true });
    const timestamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
    const backupPath = path.join(backupDir, `igotchu-bak-${timestamp}`);
    console.log(`${c.yellow}Existing installation found.${c.reset} Backing up to: ${c.gray}${backupPath}${c.reset}`);
    fs.rmSync(backupPath, { recursive: true, force: true });
    fs.renameSync(dest, backupPath);
  }

  fs.mkdirSync(baseDir, { recursive: true });

  if (options.link) {
    console.log(`${c.cyan}Creating symlink -> ${coreSrc}${c.reset}`);
    fs.symlinkSync(coreSrc, dest, 'junction');
  } else {
    console.log(`${c.cyan}Copying core skill files...${c.reset}`);
    copyDirectory(coreSrc, dest);
    removePycache(dest);
  }

  // Install command wrappers unless --core-only
  if (!options.coreOnly) {
    let installedWrappers = 0;
    for (const cmd of COMMAND_WRAPPERS) {
      const cmdSrc = path.join(sourceSkillsDir, cmd);
      const cmdDest = path.join(baseDir, cmd);
      if (fs.existsSync(path.join(cmdSrc, 'SKILL.md'))) {
        fs.rmSync(cmdDest, { recursive: true, force: true });
        if (options.link) {
          fs.symlinkSync(cmdSrc, cmdDest, 'junction');
        } else {
          copyDirectory(cmdSrc, cmdDest);
        }
        installedWrappers++;
      }
    }
    console.log(`${c.green}✔${c.reset} Installed ${installedWrappers} slash command wrappers in ${c.bold}${baseDir}${c.reset}`);
  }

  // Run catalog validation self-check
  const py = getPythonCommand();
  const egScript = path.join(dest, 'scripts', 'igc.py');
  if (py && fs.existsSync(egScript)) {
    try {
      const check = spawnSync(py.command, [egScript, 'validate', '--catalog'], {
        encoding: 'utf-8',
        stdio: ['ignore', 'pipe', 'pipe'],
      });
      if (check.status === 0) {
        console.log(`${c.green}✔${c.reset} Self-check passed: Catalog verified (Python ${py.version}).`);
      } else {
        console.log(`${c.yellow}⚠${c.reset} Self-check warning: Catalog check exited with code ${check.status}.`);
      }
    } catch {
      console.log(`${c.gray}Self-check skipped.${c.reset}`);
    }
  }

  console.log(`${c.green}${c.bold}Successfully installed Igotchu for ${agent.name}!${c.reset}\n`);
  return true;
}

// --- Interactive Selection ---------------------------------------------------

async function promptSelectAgent(detected) {
  const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout,
  });

  return new Promise((resolve) => {
    console.log(`${c.bold}Detected AI Coding Assistants on your system:${c.reset}`);
    let idx = 1;
    const options = [];

    if (detected.length > 0) {
      console.log(`  [${c.cyan}1${c.reset}] All detected agents (${detected.map((d) => d.agent.name).join(', ')}) ${c.green}(Recommended)${c.reset}`);
      options.push({ type: 'all_detected' });
      idx++;

      for (const d of detected) {
        console.log(`  [${c.cyan}${idx}${c.reset}] ${d.agent.name} ${c.gray}(${d.reason})${c.reset}`);
        options.push({ type: 'single', key: d.key, name: d.agent.name });
        idx++;
      }
    }

    console.log(`  [${c.cyan}${idx}${c.reset}] All supported agents (${Object.keys(AGENTS).length} environments)`);
    options.push({ type: 'all_supported' });
    idx++;

    console.log(`  [${c.cyan}q${c.reset}] Cancel`);

    rl.question(`\nSelect an option [1-${idx - 1}]: `, (ans) => {
      rl.close();
      const trimmed = ans.trim();
      if (trimmed.toLowerCase() === 'q' || trimmed === '') {
        if (trimmed === '' && options.length > 0) {
          resolve(options[0]);
          return;
        }
        resolve(null);
        return;
      }
      const num = parseInt(trimmed, 10);
      if (!isNaN(num) && num >= 1 && num <= options.length) {
        resolve(options[num - 1]);
      } else {
        resolve(null);
      }
    });
  });
}

// --- CLI Commands ------------------------------------------------------------

async function cmdInstall(args, flags) {
  banner();
  const agentArg = args[0] || flags.agent;
  const scope = flags.scope === 'project' || flags.project || flags.local ? 'project' : 'user';
  const detected = detectAgents(flags.project || process.cwd());

  if (agentArg === 'all' || flags.all) {
    console.log(`${c.cyan}Installing Igotchu across all supported AI coding assistants...${c.reset}\n`);
    for (const key of Object.keys(AGENTS)) {
      installToAgent(key, scope, flags);
    }
    printNextSteps();
    return;
  }

  if (agentArg) {
    const key = agentArg.toLowerCase();
    if (!AGENTS[key]) {
      console.error(`${c.red}Unknown agent:${c.reset} ${agentArg}`);
      console.log(`Supported: ${Object.keys(AGENTS).join(', ')}`);
      process.exit(1);
    }
    installToAgent(key, scope, flags);
    printNextSteps();
    return;
  }

  // No specific agent passed: use interactive prompt if TTY
  if (isTTY && process.stdin.isTTY) {
    const selection = await promptSelectAgent(detected);
    if (!selection) {
      console.log(`${c.gray}Installation cancelled.${c.reset}`);
      return;
    }
    if (selection.type === 'all_detected') {
      for (const d of detected) {
        installToAgent(d.key, scope, flags);
      }
    } else if (selection.type === 'single') {
      installToAgent(selection.key, scope, flags);
    } else if (selection.type === 'all_supported') {
      for (const key of Object.keys(AGENTS)) {
        installToAgent(key, scope, flags);
      }
    }
    printNextSteps();
  } else {
    // Non-interactive: install to all detected or universal
    if (detected.length > 0) {
      console.log(`Auto-installing for detected agents: ${detected.map((d) => d.agent.name).join(', ')}`);
      for (const d of detected) {
        installToAgent(d.key, scope, flags);
      }
    } else {
      console.log(`No specific agent detected. Installing to Universal Agent Standard (.agents/skills)...`);
      installToAgent('agents', scope, flags);
    }
    printNextSteps();
  }
}

function cmdDoctor() {
  banner();
  console.log(`${c.bold}System & Runtime Diagnostics:${c.reset}`);
  console.log(`  OS:        ${process.platform} (${process.arch})`);
  console.log(`  Node.js:   ${process.version}`);
  const py = getPythonCommand();
  if (py) {
    console.log(`  Python:    ${c.green}✔ ${py.command} (${py.version})${c.reset}`);
  } else {
    console.log(`  Python:    ${c.red}✖ Python 3.9+ not found in PATH${c.reset}`);
  }

  const sourceDir = resolveSourceSkillsDir();
  console.log(`  Skills:    ${sourceDir ? `${c.green}✔ Bundled (${sourceDir})${c.reset}` : `${c.red}✖ Not found${c.reset}`}`);

  console.log(`\n${c.bold}AI Assistant Environments:${c.reset}`);
  const cwd = process.cwd();
  for (const [key, agent] of Object.entries(AGENTS)) {
    const userInstalled = fs.existsSync(path.join(agent.userDir, 'igotchu', 'SKILL.md'));
    const projInstalled = fs.existsSync(path.join(agent.projectDir(cwd), 'igotchu', 'SKILL.md'));

    const statusBadge = userInstalled
      ? `${c.green}Installed (User)${c.reset}`
      : projInstalled
      ? `${c.green}Installed (Project)${c.reset}`
      : `${c.gray}Not installed${c.reset}`;

    console.log(`  • ${c.bold}${agent.name.padEnd(28)}${c.reset} ${statusBadge}`);
    console.log(`    User:    ${c.gray}${agent.userDir}${c.reset}`);
  }
  console.log('');
}

function cmdList() {
  banner();
  console.log(`${c.bold}Supported AI Coding Assistants & Skill Directories:${c.reset}\n`);
  for (const [key, agent] of Object.entries(AGENTS)) {
    console.log(`  ${c.cyan}${key.padEnd(14)}${c.reset} ${c.bold}${agent.name}${c.reset}`);
    console.log(`  ${''.padEnd(14)} Global:  ${c.gray}${agent.userDir}${c.reset}`);
    console.log(`  ${''.padEnd(14)} Note:    ${agent.note}\n`);
  }
}

function cmdInit(args, flags) {
  banner();
  const targetDir = args[0] || process.cwd();
  console.log(`${c.bold}Initializing Igotchu for project:${c.reset} ${targetDir}\n`);

  const py = getPythonCommand();
  if (!py) {
    console.error(`${c.red}Error:${c.reset} Python 3.9+ is required to run repository discovery and initialize the baseline.`);
    process.exit(1);
  }

  const sourceDir = resolveSourceSkillsDir();
  const egScript = sourceDir ? path.join(sourceDir, 'igotchu', 'scripts', 'igc.py') : null;

  if (!egScript || !fs.existsSync(egScript)) {
    console.error(`${c.red}Error:${c.reset} Cannot find igc.py script.`);
    process.exit(1);
  }

  const res = spawnSync(py.command, [egScript, 'init', targetDir], {
    stdio: 'inherit',
    cwd: targetDir,
  });

  if (res.status === 0) {
    console.log(`\n${c.green}${c.bold}✔ Living baseline successfully initialized!${c.reset}`);
    console.log(`Run ${c.cyan}/hard-audit${c.reset} in your AI chat or ${c.cyan}igc scan${c.reset} in terminal.`);
  } else {
    process.exit(res.status || 1);
  }
}

function cmdUpdate() {
  banner();
  console.log(`${c.cyan}Updating Igotchu skills across installed agent directories...${c.reset}\n`);
  let updatedCount = 0;
  for (const [key, agent] of Object.entries(AGENTS)) {
    const userPath = path.join(agent.userDir, 'igotchu');
    if (fs.existsSync(userPath)) {
      console.log(`Updating ${agent.name} (User)...`);
      installToAgent(key, 'user', { force: true });
      updatedCount++;
    }
  }
  if (updatedCount === 0) {
    console.log(`No existing user installations found to update.`);
    console.log(`Run "${c.bold}igc install${c.reset}" to install.`);
  } else {
    console.log(`${c.green}${c.bold}✔ Successfully updated ${updatedCount} agent installations!${c.reset}`);
  }
}

function printNextSteps() {
  console.log(`
${c.bold}--- Next Steps ----------------------------------------------------${c.reset}
  ${c.cyan}1. Initialize:${c.reset}  Open your AI coding assistant (Cursor, Claude, Antigravity)
                 and type: ${c.bold}/init${c.reset}
                 ${c.gray}(Establishes your project profile & living baseline)${c.reset}

  ${c.cyan}2. Audit:${c.reset}       Run ${c.bold}/hard-audit${c.reset} or ${c.bold}/audit${c.reset} to perform an evidence-gated
                 inspection of your codebase before deploying.

  ${c.cyan}3. Develop:${c.reset}     Use ${c.bold}/plan${c.reset}, ${c.bold}/review${c.reset}, ${c.bold}/security${c.reset}, or ${c.bold}/tests${c.reset} for daily work.
-------------------------------------------------------------------
`);
}

function printHelp() {
  banner();
  console.log(`
${c.bold}Usage:${c.reset}
  npx igotchu <command> [options]
  eg <command> [options]

${c.bold}Commands:${c.reset}
  ${c.cyan}install [agent]${c.reset}   Install skills for target AI assistant (or all detected)
  ${c.cyan}init [dir]${c.reset}        Initialize repository baseline (.igotchu/)
  ${c.cyan}dashboard [dir]${c.reset}   Refresh and open the interactive HTML audit dashboard
  ${c.cyan}doctor${c.reset}            Check runtime dependencies, agents, and catalog health
  ${c.cyan}update${c.reset}            Refresh installed skill files from the current package
  ${c.cyan}list${c.reset}              List supported AI assistants and their skill directories
  ${c.cyan}help${c.reset}              Show this help message

${c.bold}Options:${c.reset}
  ${c.yellow}--agent <name>${c.reset}    Target specific agent: cursor, claude, antigravity,
                        agents, codex, copilot, gemini, opencode, windsurf, all
  ${c.yellow}--scope <user|proj>${c.reset}Install globally (user) or locally (project)
  ${c.yellow}--force, -f${c.reset}         Overwrite existing installation (auto-backed up)
  ${c.yellow}--dry-run, -d${c.reset}       Preview changes without writing files
  ${c.yellow}--link, -l${c.reset}          Create symbolic link instead of copying
  ${c.yellow}--core-only${c.reset}        Install only core skill (skip command wrappers)
  ${c.yellow}--all${c.reset}              Install to all supported agents

${c.bold}Examples:${c.reset}
  ${c.gray}# 1. Interactive one-command install (auto-detects your assistants):${c.reset}
  npx igotchu install

  ${c.gray}# 2. Direct install for Cursor or Claude Code:${c.reset}
  npx igotchu install cursor
  npx igotchu install claude

  ${c.gray}# 3. Install across ALL supported assistants at once:${c.reset}
  npx igotchu install --all

  ${c.gray}# 4. Check installation status and system health:${c.reset}
  npx igotchu doctor
`);
}

// --- Argument Parser ---------------------------------------------------------

const BOOLEAN_FLAGS = new Set([
  'force',
  'dry-run',
  'dryRun',
  'link',
  'core-only',
  'coreOnly',
  'all',
  'help',
  'global',
  'local',
]);

function toCamelCase(str) {
  return str.replace(/-([a-z])/g, (_, g) => g.toUpperCase());
}

function parseArgs(rawArgs) {
  const args = [];
  const flags = {};

  for (let i = 0; i < rawArgs.length; i++) {
    const arg = rawArgs[i];
    if (arg.startsWith('--')) {
      const rawKey = arg.slice(2);
      let k = rawKey;
      let v = true;
      if (rawKey.includes('=')) {
        const parts = rawKey.split('=');
        k = parts[0];
        v = parts.slice(1).join('=');
      } else if (!BOOLEAN_FLAGS.has(rawKey) && i + 1 < rawArgs.length && !rawArgs[i + 1].startsWith('-')) {
        v = rawArgs[++i];
      }
      flags[k] = v;
      flags[toCamelCase(k)] = v;
    } else if (arg.startsWith('-')) {
      const key = arg.slice(1);
      if (key === 'f') { flags.force = true; }
      else if (key === 'd') { flags.dryRun = true; flags['dry-run'] = true; }
      else if (key === 'l') { flags.link = true; }
      else if (key === 'h') { flags.help = true; }
      else if (key === 'a') { flags.all = true; }
      else {
        flags[key] = true;
        flags[toCamelCase(key)] = true;
      }
    } else {
      args.push(arg);
    }
  }
  return { args, flags };
}

const PYTHON_COMMANDS = new Set([
  'discover',
  'triage',
  'checks',
  'scan',
  'audit',
  'record',
  'verify',
  'report',
  'dashboard',
  'probe',
  'validate',
  'research',
  'coverage',
  'export',
  'research-plan',
  'horizon-scan',
  'sources',
  'research-verify',
  'full-scan',
  'full-hard-scan',
]);

// --- Main Entrypoint ---------------------------------------------------------

async function main() {
  const rawArgs = process.argv.slice(2);
  const { args, flags } = parseArgs(rawArgs);

  const command = args[0] || (flags.help ? 'help' : 'install');

  if (flags.help || command === 'help' || command === '--help' || command === '-h') {
    printHelp();
    return;
  }

  // Forward core audit/scan/validate subcommands directly to Python igc.py engine
  if (PYTHON_COMMANDS.has(command)) {
    const py = getPythonCommand();
    if (!py) {
      console.error(`${c.red}Error:${c.reset} Python 3.9+ is required to execute "${command}".`);
      process.exit(1);
    }
    const sourceDir = resolveSourceSkillsDir();
    const egScript = sourceDir ? path.join(sourceDir, 'igotchu', 'scripts', 'igc.py') : null;
    if (!egScript || !fs.existsSync(egScript)) {
      console.error(`${c.red}Error:${c.reset} Cannot find igc.py engine.`);
      process.exit(1);
    }
    const res = spawnSync(py.command, [egScript, ...rawArgs], {
      stdio: 'inherit',
      cwd: process.cwd(),
    });
    process.exit(res.status ?? 0);
  }

  switch (command) {
    case 'install':
    case 'add':
    case 'setup':
      await cmdInstall(args.slice(1), flags);
      break;
    case 'doctor':
    case 'check':
    case 'status':
      cmdDoctor();
      break;
    case 'init':
      cmdInit(args.slice(1), flags);
      break;
    case 'update':
      cmdUpdate();
      break;
    case 'list':
      cmdList();
      break;
    default:
      // If user typed: `igc cursor` or `npx igotchu cursor`
      if (AGENTS[command.toLowerCase()] || command === 'all') {
        await cmdInstall([command], flags);
      } else {
        console.error(`${c.red}Unknown command:${c.reset} "${command}"`);
        printHelp();
        process.exit(1);
      }
      break;
  }
}

main().catch((err) => {
  console.error(`${c.red}Unexpected error:${c.reset}`, err);
  process.exit(1);
});