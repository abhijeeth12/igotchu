(() => {
  const tabs = document.querySelectorAll('[data-install-tab]');
  const codeEl = document.getElementById('install-code');
  const noteEl = document.getElementById('install-note');
  const copyBtn = document.getElementById('copy-install-btn');
  const liveStatus = document.getElementById('copy-status');

  const commands = {
    npm: {
      cmd: 'npx igotchu install',
      note: 'Installs core SKILL.md + 7 prefixed /igc-* slash commands across Claude Code, Cursor, Codex, Antigravity, Copilot, Windsurf, OpenCode, and Devin.'
    },
    skills: {
      cmd: 'npx skills add abhijeeth12/igotchu --all',
      note: 'Discovers and installs all 8 Agent Skills (igotchu + 7 /igc-* command skills) directly from GitHub via the Vercel Agent Skills CLI.'
    },
    plugin: {
      cmd: '/plugin marketplace add abhijeeth12/igotchu',
      note: 'Adds Igotchu directly inside Claude Code via .claude-plugin/marketplace.json with strict plugin validation.'
    },
    cli: {
      cmd: 'igc scan . --fail-on blocker',
      note: 'Deterministic Python 3.9+ standard-library pre-commit or CI scan running at zero LLM tokens.'
    }
  };

  tabs.forEach((tab) => {
    tab.addEventListener('click', () => {
      const key = tab.getAttribute('data-install-tab');
      const entry = commands[key];
      if (!entry || !codeEl) return;
      tabs.forEach((btn) => btn.setAttribute('aria-selected', btn === tab ? 'true' : 'false'));
      codeEl.textContent = entry.cmd;
      if (noteEl) noteEl.textContent = entry.note;
    });
  });

  if (copyBtn && codeEl) {
    copyBtn.addEventListener('click', async () => {
      const text = codeEl.textContent || '';
      try {
        await navigator.clipboard.writeText(text);
        copyBtn.textContent = 'Copied';
        if (liveStatus) liveStatus.textContent = 'Install command copied to clipboard.';
        setTimeout(() => {
          copyBtn.textContent = 'Copy';
          if (liveStatus) liveStatus.textContent = '';
        }, 1800);
      } catch {
        copyBtn.textContent = 'Select & Copy';
      }
    });
  }
})();
