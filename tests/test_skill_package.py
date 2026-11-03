"""Packaging and cross-agent compatibility guarantees for the skill itself."""
import glob
import json
import os
import re
import shutil
import subprocess
import unittest

from helpers import load, read, EG, ROOT, SKILL, eg

from eg.catalog import load_catalog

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
        eg("validate", "--catalog")
        checks = load_catalog()
        self.assertGreaterEqual(len(checks), 150)
        for part in "ABC":
            self.assertTrue(any(c["evidence_category"] == part for c in checks), part)

    def test_scripts_stdlib_only(self):
        allowed = {"__future__", "argparse", "collections", "datetime", "fnmatch", "glob", "hashlib", "http", "json", "os", "pathlib",
                   "re", "shlex", "shutil", "subprocess", "sys", "tempfile", "threading", "time", "typing", "urllib", "eg"}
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
        self.assertEqual(p["name"], "engineering-guardian")
        m = load(os.path.join(ROOT, ".claude-plugin/marketplace.json"))
        self.assertEqual(m["plugins"][0]["source"], "./")

    def test_command_skills_are_thin_and_resolve(self):
        cmds = ["init", "context", "plan", "review", "architecture", "security", "tests", "explain", "audit", "hard-audit",
                "security-audit", "production-check"]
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


class NpmCliPackage(unittest.TestCase):
    def test_package_json(self):
        pkg_path = os.path.join(ROOT, "package.json")
        self.assertTrue(os.path.exists(pkg_path))
        pkg = load(pkg_path)
        self.assertEqual(pkg["name"], "engineering-guardian")
        self.assertIn("engineering-guardian", pkg["bin"])
        self.assertIn("eg", pkg["bin"])
        self.assertTrue(os.path.exists(os.path.join(ROOT, pkg["bin"]["engineering-guardian"])))

    @unittest.skipUnless(shutil.which("node"), "Node.js not installed")
    def test_node_cli_doctor(self):
        cli = os.path.join(ROOT, "bin", "eg.js")
        p = subprocess.run(["node", cli, "doctor"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Engineering Guardian", p.stdout)
        self.assertIn("Diagnostics", p.stdout)

    @unittest.skipUnless(shutil.which("node"), "Node.js not installed")
    def test_node_cli_list(self):
        cli = os.path.join(ROOT, "bin", "eg.js")
        p = subprocess.run(["node", cli, "list"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("cursor", p.stdout)
        self.assertIn("antigravity", p.stdout)

    @unittest.skipUnless(shutil.which("node"), "Node.js not installed")
    def test_node_cli_dry_run_install(self):
        cli = os.path.join(ROOT, "bin", "eg.js")
        p = subprocess.run(["node", cli, "install", "cursor", "--dry-run"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Dry run", p.stdout)


class Dogfood(unittest.TestCase):
    def test_repo_contains_no_secrets(self):
        p = subprocess.run(["python3", EG, "scan", ROOT, "--json", "--fail-on", "none"], capture_output=True, text=True)
        issues = json.loads(p.stdout)
        secrets = [f for c in issues if c["id"].startswith("SEC-SECRETS-001") for f in c["findings"] if f["confidence"] == "high"]
        self.assertEqual(secrets, [])


if __name__ == "__main__":
    unittest.main()
