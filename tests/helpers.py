"""Test helpers: materialize fixtures into temp dirs (injecting fake secrets at runtime so the
repository itself never contains secret-shaped strings) and run the toolkit."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKILL = os.path.join(ROOT, "skills", "engineering-guardian")
SCRIPTS = os.path.join(SKILL, "scripts")
EG = os.path.join(SCRIPTS, "eg.py")
FIXTURES = os.path.join(HERE, "fixtures")
sys.path.insert(0, SCRIPTS)

# Assembled at runtime; split so no scanner sees a complete key in this file.
FAKE = {
    "{{FAKE_STRIPE_LIVE}}": "sk_" + "live_" + "51HxQ2eZvKYlo2C8a9b7c6d5e",
    "{{FAKE_AWS_KEY}}": "AK" + "IA" + "Z7QW3RTYU8IOPLKJ",
    "{{FAKE_GENERIC}}": "q8Zt3" + "Lw9vXp2Rk7",
}


def materialize(name: str, git: bool = False) -> str:
    dst = os.path.join(tempfile.mkdtemp(prefix=f"eg-{name}-"), name)
    shutil.copytree(os.path.join(FIXTURES, name), dst)
    for d, _, files in os.walk(dst):
        for f in files:
            p = os.path.join(d, f)
            with open(p, encoding='utf-8', errors='ignore') as fh:
                s = fh.read()
            if "{{FAKE_" in s:
                for k, v in FAKE.items():
                    s = s.replace(k, v)
                with open(p, "w", encoding='utf-8') as fh:
                    fh.write(s)
    if git:
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@example.com"}
        for cmd in (["git", "init", "-q"], ["git", "add", "-A"], ["git", "commit", "-qm", "init"]):
            subprocess.run(cmd, cwd=dst, check=True, env=env, capture_output=True)
    return dst


def read(path: str) -> str:
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def load(path: str):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def eg(*args, check=True):
    p = subprocess.run([sys.executable, EG] + list(args), capture_output=True, text=True)
    if check and p.returncode not in (0,):
        raise AssertionError(f"eg.py {' '.join(args)} failed ({p.returncode}):\n{p.stdout}\n{p.stderr}")
    return p


def audit(repo: str, *extra) -> dict:
    out = tempfile.mkdtemp(prefix="eg-audit-")
    eg("audit", repo, "--out", out, *extra)
    with open(os.path.join(out, "ledger.json")) as fh:
        ledger = json.load(fh)
    ledger["_path"] = os.path.join(out, "ledger.json")
    return ledger


def check(ledger: dict, cid: str) -> dict:
    return next(c for c in ledger["checks"] if c["id"] == cid)


def prov(ledger: dict, cid: str) -> str:
    return check(ledger, cid)["provisional"]["state"]


def tree_hash(root: str, skip=(".engineering-guardian",)) -> dict:
    out = {}
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in skip and x != ".git"]
        for f in files:
            p = os.path.join(d, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, root)] = hashlib.sha256(fh.read()).hexdigest()
    return out
