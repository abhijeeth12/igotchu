"""Packaging and cross-agent compatibility guarantees for the skill itself."""
import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

from helpers import load, read, IGC, ROOT, SKILL, igc

from igc.catalog import load_catalog

SPEC_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
DOMAIN_HEADINGS = ["## When this applies", "## Commonly overlooked — by task", "## Standards", "## Decisions and trade-offs",
                   "## Don't overengineer", "## How to verify", "## References"]


def frontmatter(path):
    text = read(path)
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    assert m, f"{path}: no frontmatter"
    keys, fm = {}, m.group(1)
    for line in fm.splitlines():
        km = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if km:
            keys[km.group(1)] = km.group(2).strip().strip('"')
    return keys, m.group(2)


class CoreSkillSpec(unittest.TestCase):
    def test_agent_skills_frontmatter(self):
        keys, body = frontmatter(os.path.join(SKILL, "SKILL.md"))
        self.assertLessEqual(set(keys), SPEC_KEYS, "portable SKILL.md must only use Agent Skills spec keys")
        self.assertEqual(keys["name"], os.path.basename(SKILL))
        self.assertRegex(keys["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(keys["name"]), 64)
        self.assertTrue(0 < len(keys["description"]) <= 1024, len(keys["description"]))
        self.assertLessEqual(len(keys.get("compatibility", "")), 500)
        self.assertLess(len(body.splitlines()), 500)
        self.assertLess(len(body.split()), 3500, "keep SKILL.md under ~5k tokens")

    def test_links_resolve_and_every_reference_is_reachable(self):
        _, body = frontmatter(os.path.join(SKILL, "SKILL.md"))
        links = set(re.findall(r"\]\((references/[^)]+)\)", body))
        for l in links:
            self.assertTrue(os.path.exists(os.path.join(SKILL, l)), l)
        tech_index = read(os.path.join(SKILL, "references/tech/README.md"))
        for f in glob.glob(os.path.join(SKILL, "references/**/*.md"), recursive=True):
            rel = os.path.relpath(f, SKILL).replace("\\", "/")
            reachable = rel in links or (rel.startswith("references/tech/") and os.path.basename(f) in tech_index)
            self.assertTrue(reachable, f"{rel} is not linked from SKILL.md (or tech/README.md)")

    def test_domain_files_structure(self):
        for f in glob.glob(os.path.join(SKILL, "references/domains/*.md")):
            text = read(f)
            positions = [text.find(h) for h in DOMAIN_HEADINGS]
            self.assertTrue(all(p >= 0 for p in positions), f"{f}: missing headings")
            self.assertEqual(positions, sorted(positions), f"{f}: headings out of order")

    def test_cited_check_ids_exist(self):
        ids = {c["id"] for c in load_catalog()}
        cited = set()
        for f in glob.glob(os.path.join(SKILL, "references/**/*.md"), recursive=True) + [os.path.join(SKILL, "SKILL.md")]:
            cited |= set(re.findall(r"\b((?:SEC|SC|BE|FE|FS|AI|DATA|MOB|INF|OPS|PAY|SEO|UNI|TEST|LIB|CONTENT)(?:-[A-Z0-9]+)*-\d{3})\b", read(f)))
        expanded = set()
        for c in cited:
            expanded.add(c)
        missing = sorted(c for c in expanded if c not in ids)
        self.assertEqual(missing, [], f"references cite unknown checks: {missing}")

    def test_catalog_valid_and_detectors_exist(self):
        igc("validate", "--catalog")
        checks = load_catalog()
        self.assertGreaterEqual(len(checks), 150)
        for part in "ABC":
            self.assertTrue(any(c["evidence_category"] == part for c in checks), part)

    def test_scripts_stdlib_only(self):
        allowed = {"__future__", "argparse", "ast", "collections", "datetime", "fnmatch", "glob", "hashlib", "html", "http", "importlib", "ipaddress", "json", "os", "pathlib",
                   "re", "select", "shlex", "shutil", "socket", "subprocess", "sys", "tempfile", "threading", "time", "typing", "urllib", "xml", "igc"}
        for f in glob.glob(os.path.join(SKILL, "scripts/**/*.py"), recursive=True):
            for m in re.finditer(r"^\s*(?:from|import)\s+([\w.]+)", read(f), re.M):
                root = m.group(1).split(".")[0]
                self.assertTrue(root in allowed or root == "", f"{f}: non-stdlib import {m.group(1)}")


    def test_no_inline_regex_flags_mid_pattern(self):
        """Python 3.11+ rejects (?i)/(?m) after the start of a pattern; 3.9 only warns."""
        import ast
        import tokenize
        bad = []
        for f in glob.glob(os.path.join(SKILL, "scripts/**/*.py"), recursive=True) + [os.path.join(ROOT, "hooks", "risk_reminder.py")]:
            with open(f, "rb") as fh:
                for tok in tokenize.tokenize(fh.readline):
                    if tok.type == tokenize.STRING:
                        try:
                            val = ast.literal_eval(tok.string)
                        except (ValueError, SyntaxError):
                            continue
                        if isinstance(val, str) and any(m.start() > 0 for m in re.finditer(r"\(\?[aiLmsux]+\)", val)):
                            bad.append(f"{os.path.relpath(f, ROOT)}:{tok.start[0]}")
        self.assertEqual(bad, [])


class ClaudeCodePlugin(unittest.TestCase):
    def test_manifest(self):
        p = load(os.path.join(ROOT, ".claude-plugin/plugin.json"))
        self.assertEqual(p["name"], "igotchu")
        m = load(os.path.join(ROOT, ".claude-plugin/marketplace.json"))
        self.assertEqual(m["plugins"][0]["source"], "./")

    def test_command_skills_are_thin_and_resolve(self):
        cmds = ["igc-init", "igc-plan", "igc-review", "igc-tests", "igc-audit", "igc-security", "igc-seo"]
        for c in cmds:
            path = os.path.join(ROOT, "skills", c, "SKILL.md")
            keys, body = frontmatter(path)
            self.assertEqual(keys["name"], c)
            self.assertEqual(keys.get("disable-model-invocation"), "true", c)
            includes = re.findall(r"@\$\{CLAUDE_PLUGIN_ROOT\}/(\S+)", body)
            self.assertGreaterEqual(len(includes), 2, c)
            for inc in includes:
                self.assertTrue(os.path.exists(os.path.join(ROOT, inc)), f"{c}: {inc}")
            self.assertLess(len(body.splitlines()), 30, f"{c} should stay a thin wrapper")

    def test_installer_command_lists_match_packaged_skills(self):
        packaged = sorted(
            d for d in os.listdir(os.path.join(ROOT, "skills"))
            if d != "igotchu" and os.path.isfile(os.path.join(ROOT, "skills", d, "SKILL.md"))
        )
        self.assertIn("igc-seo", packaged)

        js_txt = read(os.path.join(ROOT, "bin", "igotchu.js"))
        m_js = re.search(r"const COMMAND_WRAPPERS\s*=\s*\[(.*?)\];", js_txt, re.S)
        self.assertIsNotNone(m_js)
        js_cmds = sorted(re.findall(r"'([^']+)'", m_js.group(1)))
        self.assertEqual(js_cmds, packaged)

        sh_txt = read(os.path.join(ROOT, "install.sh"))
        for m_sh in re.finditer(r'^COMMANDS="([^"]+)"', sh_txt, re.M):
            self.assertEqual(sorted(m_sh.group(1).split()), packaged)

        ps_txt = read(os.path.join(ROOT, "install.ps1"))
        m_ps = re.search(r"\$Commands\s*=\s*@\(([^)]+)\)", ps_txt)
        self.assertIsNotNone(m_ps)
        ps_cmds = sorted(re.findall(r'"([^"]+)"', m_ps.group(1)))
        self.assertEqual(ps_cmds, packaged)

    def test_hook_is_opt_in(self):
        hooks = load(os.path.join(ROOT, "hooks/hooks.json"))
        cmd = hooks["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
        self.assertIn("risk_reminder.py", cmd)
        p = subprocess.run(["python3", os.path.join(ROOT, "hooks/risk_reminder.py")], input=json.dumps(
            {"session_id": "x", "cwd": ROOT, "tool_input": {"file_path": os.path.join(ROOT, "install.sh")}}), capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout.strip(), "", "hook must be silent unless the project opted in")

    @unittest.skipUnless(shutil.which("claude"), "claude CLI not installed")
    def test_claude_plugin_validate_strict(self):
        p = subprocess.run(["claude", "plugin", "validate", ROOT], capture_output=True, text=True, timeout=120)
        if p.returncode != 0 and "--strict" in p.stderr:
            p = subprocess.run(["claude", "plugin", "validate", ROOT, "--strict"], capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_skill_frontmatter_yaml_safe(self):
        """Ensure every SKILL.md frontmatter avoids unquoted YAML mapping hazards (e.g. ': ') that break npx skills."""
        skills_dir = os.path.join(ROOT, "skills")
        discovered = []
        for entry in sorted(os.listdir(skills_dir)):
            sm = os.path.join(skills_dir, entry, "SKILL.md")
            if not os.path.isfile(sm):
                continue
            discovered.append(entry)
            text = read(sm)
            m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
            self.assertIsNotNone(m, f"Missing YAML frontmatter in {sm}")
            for raw_line in m.group(1).splitlines():
                if not raw_line.strip() or raw_line.startswith((" ", "\t", "#")):
                    continue
                km = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", raw_line)
                self.assertIsNotNone(km, f"Invalid frontmatter line in {sm}: {raw_line}")
                val = km.group(2).strip()
                if val and not ((val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'"))):
                    self.assertNotIn(": ", val, f"{sm} key '{km.group(1)}' must quote values containing ': '")
        self.assertIn("igotchu", discovered)
        self.assertGreaterEqual(len(discovered), 8)


class NpmCliPackage(unittest.TestCase):
    def test_package_json(self):
        pkg_path = os.path.join(ROOT, "package.json")
        self.assertTrue(os.path.exists(pkg_path))
        pkg = load(pkg_path)
        self.assertEqual(pkg["name"], "igotchu")
        self.assertIn("igotchu", pkg["bin"])
        self.assertIn("igc", pkg["bin"])
        self.assertTrue(os.path.exists(os.path.join(ROOT, pkg["bin"]["igotchu"])))

    def test_version_metadata_aligned(self):
        import sys
        pkg = load(os.path.join(ROOT, "package.json"))
        plugin = load(os.path.join(ROOT, ".claude-plugin", "plugin.json"))
        marketplace = load(os.path.join(ROOT, ".claude-plugin", "marketplace.json"))
        scripts_dir = os.path.join(ROOT, "skills", "igotchu", "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from igc.util import TOOL_VERSION

        expected = pkg["version"]
        self.assertEqual(plugin["version"], expected)
        self.assertEqual(marketplace["plugins"][0]["version"], expected)
        self.assertEqual(TOOL_VERSION, expected)
        if shutil.which("node"):
            cli = os.path.join(ROOT, "bin", "igotchu.js")
            p = subprocess.run(["node", cli, "--version"], capture_output=True, text=True, timeout=10)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(p.stdout.strip(), expected)

    @unittest.skipUnless(shutil.which("node"), "Node.js not installed")
    def test_node_cli_doctor(self):
        cli = os.path.join(ROOT, "bin", "igotchu.js")
        p = subprocess.run(["node", cli, "doctor"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Igotchu", p.stdout)
        self.assertIn("Diagnostics", p.stdout)

    @unittest.skipUnless(shutil.which("node"), "Node.js not installed")
    def test_node_cli_list(self):
        cli = os.path.join(ROOT, "bin", "igotchu.js")
        p = subprocess.run(["node", cli, "list"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("cursor", p.stdout)
        self.assertIn("antigravity", p.stdout)

    @unittest.skipUnless(shutil.which("node"), "Node.js not installed")
    def test_node_cli_dry_run_install(self):
        cli = os.path.join(ROOT, "bin", "igotchu.js")
        p = subprocess.run(["node", cli, "install", "cursor", "--dry-run"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Dry run", p.stdout)

    @unittest.skipUnless(shutil.which("node"), "Node.js not installed")
    def test_node_cli_help_and_project_dedup(self):
        cli = os.path.join(ROOT, "bin", "igotchu.js")
        ph = subprocess.run(["node", cli, "help"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(ph.returncode, 0, ph.stderr)
        self.assertIn("igc <command>", ph.stdout)
        self.assertIn("devin", ph.stdout)
        self.assertIn("--project", ph.stdout)
        for py_cmd in ("kb-retrieve", "research-plan", "horizon-scan"):
            pk = subprocess.run(["node", cli, py_cmd, "--help"], capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertEqual(pk.returncode, 0, f"{py_cmd}: {pk.stderr}")
        with tempfile.TemporaryDirectory() as proj:
            os.makedirs(os.path.join(proj, ".agents", "skills", "igotchu"), exist_ok=True)
            with open(os.path.join(proj, ".agents", "skills", "igotchu", "OLD.txt"), "w", encoding="utf-8") as fh:
                fh.write("old")
            pi = subprocess.run(["node", cli, "install", "--all", "--scope", "project", "--project", proj, "--force"],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertEqual(pi.returncode, 0, pi.stderr + pi.stdout)
            baks = os.listdir(os.path.join(proj, ".agents", "backups"))
            self.assertEqual(len(baks), 1, baks)
            self.assertTrue(os.path.exists(os.path.join(proj, ".agents", "backups", baks[0], "OLD.txt")))


class Dogfood(unittest.TestCase):
    def test_repo_contains_no_secrets(self):
        p = subprocess.run(["python3", IGC, "scan", ROOT, "--json", "--fail-on", "none"], capture_output=True, text=True)
        issues = json.loads(p.stdout)
        secrets = [f for c in issues if c["id"].startswith("SEC-SECRETS-001") for f in c["findings"] if f["confidence"] == "high"]
        self.assertEqual(secrets, [])

    def test_posix_installer_syntax_and_project_install(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash not installed")
        probe = subprocess.run([bash, "-c", "echo ok"], capture_output=True, text=True)
        if probe.returncode != 0:
            self.skipTest("bash runtime unavailable in environment")
        syn = subprocess.run([bash, "-n", "install.sh"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(syn.returncode, 0, syn.stderr)
        with open(os.path.join(ROOT, "install.sh"), "rb") as sh_fh:
            sh_bytes = sh_fh.read()
        self.assertNotIn(b"\r\n", sh_bytes, "install.sh must use LF line endings for POSIX compatibility")
        posix_cmd = (
            'set -e\n'
            'tmpdir=$(mktemp -d)\n'
            'trap \'rm -rf "$tmpdir"\' EXIT\n'
            'bash ./install.sh --agent cursor --scope project --project "$tmpdir"\n'
            'test -f "$tmpdir/.cursor/skills/igotchu/SKILL.md"\n'
            'test -f "$tmpdir/.cursor/skills/igc-seo/SKILL.md"\n'
        ).encode("utf-8")
        inst = subprocess.run([bash, "-s"], input=posix_cmd, cwd=ROOT, capture_output=True)
        out = (inst.stdout + inst.stderr).decode("utf-8", errors="replace")
        self.assertEqual(inst.returncode, 0, out)

        # Verify shared-destination collision protection, rollback on failure, and failed self-check exit code propagation
        tx_cmd = (
            'set -e\n'
            'tmpdir=$(mktemp -d)\n'
            'trap \'rm -rf "$tmpdir"\' EXIT\n'
            'mkdir -p "$tmpdir/p1/.agents/skills/igotchu"\n'
            'echo "KEEP" > "$tmpdir/p1/.agents/skills/igotchu/KEEP.txt"\n'
            'bash ./install.sh --agent all --scope project --project "$tmpdir/p1" --link --force\n'
            'bak_cnt=$(find "$tmpdir/p1/.agents/backups" -maxdepth 1 -name "igotchu-bak-*" | wc -l)\n'
            'test "$bak_cnt" -eq 1\n'
            'bak_dir=$(find "$tmpdir/p1/.agents/backups" -maxdepth 1 -name "igotchu-bak-*" | head -n 1)\n'
            'test -f "$bak_dir/KEEP.txt"\n'
            'mkdir -p "$tmpdir/p2/.cursor/skills/igotchu" "$tmpdir/fakebin"\n'
            'echo "PRECIOUS" > "$tmpdir/p2/.cursor/skills/igotchu/PRECIOUS.txt"\n'
            'printf "#!/usr/bin/env bash\nexit 1\n" > "$tmpdir/fakebin/cp"\n'
            'chmod +x "$tmpdir/fakebin/cp"\n'
            'rc=0; PATH="$tmpdir/fakebin:$PATH" bash ./install.sh --agent cursor --scope project --project "$tmpdir/p2" --force || rc=$?\n'
            'test "$rc" -ne 0\n'
            'test -f "$tmpdir/p2/.cursor/skills/igotchu/PRECIOUS.txt"\n'
            'mkdir -p "$tmpdir/p3/.cursor/skills/igotchu" "$tmpdir/fakebin2"\n'
            'echo "SAFE" > "$tmpdir/p3/.cursor/skills/igotchu/SAFE.txt"\n'
            'printf "#!/usr/bin/env bash\nexit 1\n" > "$tmpdir/fakebin2/ln"\n'
            'chmod +x "$tmpdir/fakebin2/ln"\n'
            'rc2=0; PATH="$tmpdir/fakebin2:$PATH" bash ./install.sh --agent cursor --scope project --project "$tmpdir/p3" --link --force || rc2=$?\n'
            'test "$rc2" -ne 0\n'
            'test -f "$tmpdir/p3/.cursor/skills/igotchu/SAFE.txt"\n'
        ).encode("utf-8")
        tx = subprocess.run([bash, "-s"], input=tx_cmd, cwd=ROOT, capture_output=True)
        tx_out = (tx.stdout + tx.stderr).decode("utf-8", errors="replace")
        self.assertEqual(tx.returncode, 0, tx_out)

    @unittest.skipUnless(shutil.which("node"), "Node.js not installed")
    def test_node_installer_transactional_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            # 1. Backup failure must leave original destination untouched
            p_bak = os.path.join(tmp, "p_bak")
            orig = os.path.join(p_bak, ".cursor", "skills", "igotchu")
            os.makedirs(orig, exist_ok=True)
            with open(os.path.join(orig, "KEEP.txt"), "w", encoding="utf-8") as fh:
                fh.write("keep")
            # Block backups dir by creating a regular file at .cursor/backups
            with open(os.path.join(p_bak, ".cursor", "backups"), "w", encoding="utf-8") as fh:
                fh.write("not-a-dir")
            cli = os.path.join(ROOT, "bin", "igotchu.js")
            r1 = subprocess.run(["node", cli, "install", "--agent", "cursor", "--scope", "project", "--project", p_bak, "--force"],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertNotEqual(r1.returncode, 0)
            self.assertTrue(os.path.isfile(os.path.join(orig, "KEEP.txt")))

            # 2. Multi-agent partial failure (second agent's backups blocked) rolls back first agent
            p_multi = os.path.join(tmp, "p_multi")
            c_dir = os.path.join(p_multi, ".cursor", "skills", "igotchu")
            cl_dir = os.path.join(p_multi, ".claude", "skills", "igotchu")
            os.makedirs(c_dir, exist_ok=True)
            os.makedirs(cl_dir, exist_ok=True)
            with open(os.path.join(c_dir, "C.txt"), "w", encoding="utf-8") as fh:
                fh.write("orig-c")
            with open(os.path.join(cl_dir, "L.txt"), "w", encoding="utf-8") as fh:
                fh.write("orig-l")
            with open(os.path.join(p_multi, ".claude", "backups"), "w", encoding="utf-8") as fh:
                fh.write("block")
            r2 = subprocess.run(["node", cli, "install", "--all", "--scope", "project", "--project", p_multi, "--force"],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertNotEqual(r2.returncode, 0)
            self.assertTrue(os.path.isfile(os.path.join(c_dir, "C.txt")))
            self.assertFalse(os.path.isfile(os.path.join(c_dir, "SKILL.md")))
            self.assertTrue(os.path.isfile(os.path.join(cl_dir, "L.txt")))

    @unittest.skipUnless(shutil.which("pwsh"), "pwsh not installed")
    def test_powershell_installer_transactional_and_link_fallback(self):
        ps1 = os.path.join(ROOT, "install.ps1")
        with tempfile.TemporaryDirectory() as tmp:
            p_bak = os.path.join(tmp, "ps_bak")
            orig = os.path.join(p_bak, ".cursor", "skills", "igotchu")
            os.makedirs(orig, exist_ok=True)
            with open(os.path.join(orig, "KEEP.txt"), "w", encoding="utf-8") as fh:
                fh.write("keep")
            with open(os.path.join(p_bak, ".cursor", "backups"), "w", encoding="utf-8") as fh:
                fh.write("not-a-dir")
            r1 = subprocess.run(["pwsh", "-NoProfile", "-File", ps1, "-Agent", "cursor", "-Scope", "project", "-Project", p_bak, "-Force"],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertNotEqual(r1.returncode, 0)
            self.assertTrue(os.path.isfile(os.path.join(orig, "KEEP.txt")))

            p_lnk = os.path.join(tmp, "ps_lnk")
            r2 = subprocess.run(["pwsh", "-NoProfile", "-File", ps1, "-Agent", "cursor", "-Scope", "project", "-Project", p_lnk, "-Link", "-Force"],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertEqual(r2.returncode, 0, r2.stderr + r2.stdout)
            self.assertTrue(os.path.isfile(os.path.join(p_lnk, ".cursor", "skills", "igotchu", "SKILL.md")))


if __name__ == "__main__":
    unittest.main()
