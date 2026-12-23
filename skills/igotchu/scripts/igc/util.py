"""Shared helpers: repository walking, safe file reading, redaction, evidence records.

Everything here is read-only with respect to the target repository.
Python 3.9+ standard library only.
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

TOOL_VERSION = "1.2.2"

SKIP_DIRS = {
    ".git", "node_modules", "bower_components", "dist", "build", "out", ".next", ".nuxt",
    ".svelte-kit", ".output", "coverage", ".nyc_output", "htmlcov", "lcov-report",
    "vendor", "venv", ".venv", "env",
    "__pycache__", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".tox", "target", ".terraform",
    "Pods", ".gradle", ".dart_tool", ".idea", ".vscode", ".turbo", ".cache", ".parcel-cache",
    ".igotchu", ".expo", "DerivedData", ".serverless", "site-packages",
}

TEXT_EXTS = {
    ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte", ".astro",
    ".py", ".rb", ".go", ".rs", ".java", ".kt", ".kts", ".scala", ".cs", ".php", ".swift", ".m",
    ".dart", ".sql", ".prisma", ".graphql", ".gql", ".html", ".htm", ".css", ".scss",
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".env", ".properties", ".xml",
    ".tf", ".tfvars", ".hcl", ".sh", ".bash", ".zsh", ".ps1", ".md", ".mdx", ".txt", ".gradle",
    ".plist", ".dockerfile", ".lock", ".mod", ".sum", ".csproj", ".ex", ".exs", ".erb", ".ejs",
    ".hbs", ".j2", ".jinja", ".tpl",
}
TEXT_NAMES = {
    "Dockerfile", "Containerfile", "Makefile", "Procfile", "Gemfile", "Pipfile", "Jenkinsfile",
    ".gitignore", ".dockerignore", ".npmrc", ".env", "requirements.txt", "go.mod", "Cargo.toml",
    "robots.txt", "CODEOWNERS", "Brewfile",
}
SOURCE_EXTS = {
    ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte", ".astro",
    ".py", ".rb", ".go", ".rs", ".java", ".kt", ".scala", ".cs", ".php", ".swift", ".dart",
    ".ex", ".exs",
}
LANG_BY_EXT = {
    ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".mts": "TypeScript", ".cts": "TypeScript",
    ".vue": "Vue", ".svelte": "Svelte", ".astro": "Astro", ".py": "Python", ".rb": "Ruby",
    ".go": "Go", ".rs": "Rust", ".java": "Java", ".kt": "Kotlin", ".scala": "Scala",
    ".cs": "C#", ".php": "PHP", ".swift": "Swift", ".dart": "Dart", ".ex": "Elixir",
    ".exs": "Elixir", ".sql": "SQL", ".tf": "Terraform", ".sh": "Shell", ".html": "HTML",
    ".css": "CSS", ".scss": "SCSS",
}
MAX_FILE_BYTES = 1_000_000

TEST_PATH_RE = re.compile(
    r"(^|/)(tests?|__tests__|spec|specs|e2e|cypress|playwright|testdata|test-data)(/|$)"
    r"|(\.|_|-)(test|spec)\.[a-z]+$|(^|/)test_[^/]+\.py$|_test\.(go|py)$|conftest\.py$",
    re.I,
)
FIXTURE_PATH_RE = re.compile(r"(^|/)(fixtures?|__fixtures__|mocks?|__mocks__|examples?|samples?|stories)(/|$)", re.I)
DOCS_PATH_RE = re.compile(r"(^|/)(docs?|documentation|manuals?|apidocs?|typedoc|jsdoc|javadoc)(/|$)", re.I)
AGENT_META_RE = re.compile(
    r"(^|/)(\.(claude|agents|cursor|codex|gemini|windsurf|opencode)(/|$)|"
    r"\.github/(agents|copilot)(/|$)|"
    r"(AGENTS|CLAUDE|GEMINI)\.md$|\.cursorrules$|copilot-instructions\.md$)",
    re.I,
)
EXAMPLE_PATH_RE = re.compile(
    r"(^|/)example\.[^/]+$|(\.|_|-)(example|sample|demo|boilerplate|starter)\.[a-z0-9]+$",
    re.I,
)
IMPORT_LINE_RE = re.compile(r"\b(?:import|require|from|include_router|app\.use|router\.use)\b")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def is_test_path(rel: str) -> bool:
    return bool(TEST_PATH_RE.search(rel.replace("\\", "/")))


def is_fixture_path(rel: str) -> bool:
    return bool(FIXTURE_PATH_RE.search(rel.replace("\\", "/")))


def is_doc_path(rel: str) -> bool:
    return bool(DOCS_PATH_RE.search(rel.replace("\\", "/")))


def is_non_app_path(rel: str) -> bool:
    """True for test, fixture/example/mock/story, or documentation directories."""
    norm = rel.replace("\\", "/")
    return is_test_path(norm) or is_fixture_path(norm) or is_doc_path(norm)


def split_evidence_ref(ref: Optional[str]) -> Tuple[str, str]:
    """Split 'path[:line]' safely, preserving colons, Windows drive letters, and ASCII-only line numbers."""
    raw = (ref or "").strip()
    if ":" in raw:
        p, _, ln = raw.rpartition(":")
        if ln and ln.isascii() and ln.isdigit() and not (len(p) == 1 and p.isalpha()):
            return p.strip(), ln
    return raw, ""


def is_agent_meta_path(rel: str) -> bool:
    return bool(AGENT_META_RE.search(rel))


def is_example_path(rel: str) -> bool:
    return is_fixture_path(rel) or bool(EXAMPLE_PATH_RE.search(rel))


def is_unimported_example(repo: "Repo", rel: str) -> bool:
    """True when rel is an example/demo/template file not imported by non-example source files."""
    if not is_example_path(rel):
        return False
    if is_fixture_path(rel):
        return True
    name = Path(rel).name.lower()
    if re.match(r"^(?:route|page|layout|middleware)\.[a-z]+$", name):
        return False
    return not repo.is_module_imported(rel)


def is_containerfile_path(rel: str) -> bool:
    """True for Dockerfile/Containerfile build definitions, excluding ignore/doc sidecars."""
    name = Path(rel).name
    if name == ".dockerignore" or name.endswith((".dockerignore", ".md", ".txt")):
        return False
    return name.startswith(("Dockerfile", "Containerfile")) or name.endswith(".dockerfile")


GENERATED_DOC_HTML_RE = re.compile(
    r"(?:^|/)(?:\.[^/]+/|docs?|documentation|manuals?|apidocs?|typedoc|jsdoc|javadoc|htmlcov|coverage|lcov-report)(?:/|$)"
    r"|(?:^|/)(?:[^/]*[-_.])?(?:manual|guide|readme|changelog|coverage|report)\.html?$",
    re.I,
)


def is_generated_or_doc_html(rel: str) -> bool:
    """True for standalone doc, manual, or coverage/API HTML files; never matches JS/TS/framework code."""
    return rel.lower().endswith((".html", ".htm")) and bool(GENERATED_DOC_HTML_RE.search(rel))


def is_error_html_page(rel: str) -> bool:
    return bool(re.search(r"(?:^|/)(?:404|500)\.html?$", rel, re.I))


def is_error_template(rel: str) -> bool:
    """True for static or framework 404/500 error page templates."""
    norm = rel.replace("\\", "/")
    if is_error_html_page(norm):
        return True
    return bool(
        re.search(
            r"(?:^|/)(?:pages|routes|app)/(?:404|500)\.(?:tsx|jsx|ts|js|astro|svelte|vue)$",
            norm,
            re.I,
        )
    )


def strip_html_comments(text: str) -> str:
    """Strip HTML comments while preserving newlines for exact line numbers."""
    return re.sub(r"<!--[\s\S]*?-->", lambda m: "\n" * m.group(0).count("\n"), text)


_REGEX_PREFIX_CHARS = set("=(,:;[{}?!&|^~+-*%<>")
_REGEX_PREFIX_KEYWORDS = {
    "return", "case", "throw", "typeof", "void", "delete",
    "in", "instanceof", "new", "of", "yield", "await", "else", "do",
}


def _can_start_regex(out: List[str]) -> bool:
    """Best-effort JS lexer check for whether `/` can begin a regex literal."""
    tail: List[str] = []
    # Collect recent non-whitespace characters from the end of `out`.
    for chunk in reversed(out):
        for ch in reversed(chunk):
            if ch in " \t\r\n":
                if tail:
                    break
                continue
            tail.append(ch)
            if len(tail) >= 16:
                break
        if len(tail) >= 16 or (tail and chunk and chunk[0] in " \t\r\n" and not chunk.strip()):
            # Keep collecting only contiguous non-ws chars once started.
            if tail and (chunk.endswith((" ", "\t", "\r", "\n")) or any(c in " \t\r\n" for c in chunk)):
                break
    if not tail:
        return True
    last = tail[0]
    if last in _REGEX_PREFIX_CHARS:
        return True
    # Extract identifier word ending at `last`.
    word_chars: List[str] = []
    for idx, ch in enumerate(tail):
        if ch.isalnum() or ch in "_$":
            word_chars.append(ch)
        else:
            if ch == "." and word_chars:
                return False
            break
    if word_chars:
        return "".join(reversed(word_chars)) in _REGEX_PREFIX_KEYWORDS
    return False


def _scan_regex_literal(text: str, start: int) -> int:
    """If `text[start]` begins a single-line JS regex literal, return end index; else -1."""
    n = len(text)
    i = start + 1
    in_class = False
    while i < n:
        ch = text[i]
        if ch == "\n" or ch == "\r":
            return -1
        if ch == "\\":
            if i + 1 < n and text[i + 1] not in ("\n", "\r"):
                i += 2
                continue
            return -1
        if ch == "[":
            in_class = True
        elif ch == "]":
            in_class = False
        elif ch == "/" and not in_class:
            i += 1
            while i < n and text[i].isalpha():
                i += 1
            return i
        i += 1
    return -1


def strip_code_and_html_comments(text: str, is_html: bool = False) -> str:
    """Strip JS/TS/JSX/HTML comments while keeping strings, regex literals, URLs, JSX text `//`, and line numbers."""
    if is_html:
        return strip_html_comments(text)

    out: List[str] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c2 = text[i]
                out.append(c2)
                if c2 == "\\" and i + 1 < n:
                    out.append(text[i + 1])
                    i += 2
                    continue
                if c2 == quote:
                    i += 1
                    break
                i += 1
            continue
        if text.startswith("<!--", i):
            end = text.find("-->", i + 4)
            end = n if end == -1 else end + 3
            out.append("\n" * text[i:end].count("\n"))
            i = end
            continue
        if text.startswith("{/*", i):
            end = text.find("*/}", i + 3)
            if end != -1:
                out.append("\n" * text[i:end + 3].count("\n"))
                i = end + 3
                continue
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end == -1 else end + 2
            out.append("\n" * text[i:end].count("\n"))
            i = end
            continue
        if text.startswith("//", i):
            if i > 0 and text[i - 1] == ":":
                out.append("//")
                i += 2
                continue
            line_start = text.rfind("\n", 0, i) + 1
            before_on_line = text[line_start:i]
            line_end = text.find("\n", i)
            if line_end == -1:
                line_end = n
            after_on_line = text[i:line_end]
            gt_pos = before_on_line.rfind(">")
            in_jsx_text = (
                gt_pos != -1
                and not (gt_pos > 0 and before_on_line[gt_pos - 1] == "=")
                and "{" not in before_on_line[gt_pos + 1:]
                and "<" in after_on_line
            )
            if in_jsx_text or (
                before_on_line.strip()
                and gt_pos == -1
                and re.search(r"<[A-Za-z][^>]*>\s*$", text[:line_start].rstrip())
                and re.search(r"^\s*</", text[line_end:].lstrip())
            ):
                out.append("//")
                i += 2
                continue
            i = line_end
            continue
        if ch == "/" and _can_start_regex(out):
            end = _scan_regex_literal(text, i)
            if end != -1:
                out.append(text[i:end])
                i = end
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def is_text_candidate(rel: str) -> bool:
    p = Path(rel)
    if p.name in TEXT_NAMES or p.name.startswith(".env") or p.name.startswith("Dockerfile"):
        return True
    return p.suffix.lower() in TEXT_EXTS


def run(cmd: List[str], cwd: Optional[str] = None, timeout: int = 60) -> subprocess.CompletedProcess:
    """Run a command without a shell. Never raises on non-zero exit."""
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def git_info(root: str) -> Dict:
    info = {"is_git": False}
    try:
        r = run(["git", "-C", root, "rev-parse", "--is-inside-work-tree"], timeout=10)
        if r.returncode != 0 or r.stdout.strip() != "true":
            return info
        info["is_git"] = True
        head = run(["git", "-C", root, "rev-parse", "HEAD"], timeout=10)
        info["commit"] = head.stdout.strip() if head.returncode == 0 else None
        st = run(["git", "-C", root, "status", "--porcelain"], timeout=30)
        info["dirty"] = bool(st.stdout.strip()) if st.returncode == 0 else None
        br = run(["git", "-C", root, "rev-parse", "--abbrev-ref", "HEAD"], timeout=10)
        info["branch"] = br.stdout.strip() if br.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):  # git missing or hung: report what we have
        pass
    return info


def git_tracked(root: str) -> Optional[set]:
    """Tracked files relative to root, or None when root is not a git work tree."""
    try:
        r = run(["git", "-C", root, "ls-files", "-z"], timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return {p for p in r.stdout.split("\0") if p}


def git_ignored(root: str, rels: List[str]) -> set:
    if not rels:
        return set()
    try:
        r = subprocess.run(["git", "-C", root, "check-ignore", "--stdin"], input="\n".join(rels),
                           capture_output=True, text=True, timeout=30)
        return {line.strip() for line in r.stdout.splitlines() if line.strip()}
    except (OSError, subprocess.SubprocessError):
        return set()


class Repo:
    """Read-only view over a repository with cached file contents."""

    def __init__(self, root: str, exclude: Optional[List[str]] = None):
        self.root = os.path.abspath(root)
        self.exclude = list(exclude or []) + load_config(self.root).get("exclude", [])
        self._cache: Dict[str, Optional[str]] = {}
        self._source_files_cache: Dict[Tuple[str, bool], List[str]] = {}
        self._import_lines: Optional[List[str]] = None
        self._imported_cache: Dict[str, bool] = {}
        self.files = self._walk()
        self.git = git_info(self.root)
        self.tracked = git_tracked(self.root) if self.git.get("is_git") else None

    def _excluded(self, rel: str) -> bool:
        return any(fnmatch.fnmatch(rel, pat) or rel.startswith(pat.rstrip("/*") + "/")
                   for pat in self.exclude)

    def _walk(self) -> List[str]:
        out = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.endswith(".egg-info"))
            for fn in sorted(filenames):
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, self.root).replace(os.sep, "/")
                if self._excluded(rel) or os.path.islink(full):
                    continue
                out.append(rel)
        return out

    def read(self, rel: str) -> Optional[str]:
        if rel in self._cache:
            return self._cache[rel]
        full = os.path.join(self.root, rel)
        text = None
        try:
            if os.path.getsize(full) <= MAX_FILE_BYTES:
                with open(full, "rb") as fh:
                    data = fh.read()
                if b"\0" not in data[:4096]:
                    text = data.decode("utf-8", errors="replace")
        except OSError:
            text = None
        self._cache[rel] = text
        return text

    def read_head(self, rel: str, max_bytes: int = 512) -> str:
        """Read only the first max_bytes of a file without populating the full cache."""
        if rel in self._cache:
            return (self._cache[rel] or "")[:max_bytes]
        full = os.path.join(self.root, rel)
        try:
            with open(full, "rb") as fh:
                data = fh.read(max_bytes)
            if b"\0" in data:
                return ""
            return data.decode("utf-8", errors="replace")
        except OSError:
            return ""

    def lines(self, rel: str) -> List[str]:
        t = self.read(rel)
        return t.splitlines() if t is not None else []

    def exists(self, rel: str) -> bool:
        return os.path.exists(os.path.join(self.root, rel))

    def resolve_evidence_path(self, raw_path: str) -> Tuple[Optional[str], str]:
        """Resolve an evidence file path and ensure it stays inside self.root.

        Handles relative paths, in-repo absolute paths, '../' traversal,
        symlinks/junctions escaping the repo, and cross-drive Windows paths.
        Returns (normalized_rel_path, "") on success, or (None, reason) on error.
        """
        if raw_path is None or not str(raw_path).strip():
            return None, "empty file evidence path"
        cleaned = str(raw_path).strip()
        root_real = os.path.realpath(self.root)
        candidate = cleaned if os.path.isabs(cleaned) else os.path.join(self.root, cleaned)
        try:
            resolved = os.path.realpath(candidate)
            common = os.path.commonpath([root_real, resolved])
        except (OSError, ValueError):
            return None, f"evidence path escapes target repository: {cleaned}"
        if os.path.normcase(common) != os.path.normcase(root_real):
            return None, f"evidence path escapes target repository: {cleaned}"
        rel = os.path.relpath(resolved, root_real).replace(os.sep, "/")
        if rel in ("", "."):
            return None, f"invalid file evidence path: {cleaned}"
        return rel, ""

    def text_files(self, under: str = "") -> List[str]:
        prefix = (under.rstrip("/") + "/") if under and under != "." else ""
        return [f for f in self.files if f.startswith(prefix) and is_text_candidate(f)]

    def source_files(self, under: str = "", include_tests: bool = False) -> List[str]:
        key = (under, include_tests)
        if key in self._source_files_cache:
            return self._source_files_cache[key]
        prefix = (under.rstrip("/") + "/") if under and under != "." else ""
        out = []
        for f in self.files:
            if prefix and not f.startswith(prefix):
                continue
            if is_agent_meta_path(f):
                continue
            _, ext = os.path.splitext(f)
            if ext.lower() not in SOURCE_EXTS:
                continue
            if not include_tests and (is_test_path(f) or is_fixture_path(f)):
                continue
            out.append(f)
        self._source_files_cache[key] = out
        return out

    def app_files(self, under: str = "") -> List[str]:
        prefix = (under.rstrip("/") + "/") if under and under != "." else ""
        return [f for f in self.files if (not prefix or f.startswith(prefix)) and not is_agent_meta_path(f)]

    def is_module_imported(self, rel: str) -> bool:
        if rel in self._imported_cache:
            return self._imported_cache[rel]
        if self._import_lines is None:
            lines: List[str] = []
            for f in self.source_files():
                if is_example_path(f):
                    continue
                for line in self.lines(f):
                    if len(line) <= 300 and IMPORT_LINE_RE.search(line):
                        lines.append(line.strip())
            self._import_lines = lines
        no_ext = os.path.splitext(rel)[0].replace("\\", "/")
        parts = [p for p in no_ext.split("/") if p]
        candidates = []
        if len(parts) >= 2:
            candidates.append("/".join(parts[-2:]))
            candidates.append(".".join(parts[-2:]))
        stem = parts[-1] if parts else ""
        found = False
        for cand in candidates:
            pat = re.compile(rf"""(?:['"`/.]){re.escape(cand)}(?:['"`/\s;)]|$)""")
            if any(cand in ln and pat.search(ln) for ln in self._import_lines):
                found = True
                break
        if not found and stem and stem not in ("index", "main"):
            stem_pat = re.compile(rf"""(?:['"`/]){re.escape(stem)}(?:\.[a-z]+)?['"`]|\bimport\s+[^\n]*\b{re.escape(stem)}\b|\bfrom\s+[^\s]*\.?{re.escape(stem)}\s+import\b""")
            found = any(stem in ln and stem_pat.search(ln) for ln in self._import_lines)
        self._imported_cache[rel] = found
        return found

    def file_hash(self, rel: str) -> Optional[str]:
        try:
            with open(os.path.join(self.root, rel), "rb") as fh:
                return hashlib.sha256(fh.read()).hexdigest()[:16]
        except OSError:
            return None


def load_config(root: str) -> Dict:
    path = os.path.join(root, ".igotchu", "config.json")
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------------------
# Redaction. Reports and ledgers must never contain secret values.
# ---------------------------------------------------------------------------
SECRET_VALUE_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"ASIA[0-9A-Z]{16}"),
    re.compile(r"(?:sk|rk)_(?:live|test)_[0-9A-Za-z]{10,}"),
    re.compile(r"whsec_[0-9A-Za-z]{10,}"),
    re.compile(r"gh[pousr]_[0-9A-Za-z]{30,}"),
    re.compile(r"github_pat_[0-9A-Za-z_]{40,}"),
    re.compile(r"xox[baprs]-[0-9A-Za-z-]{10,}"),
    re.compile(r"sk-(?:proj-|ant-)?[0-9A-Za-z_-]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"),
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    re.compile(r"(?i)(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^:\s/]+:[^@\s]{3,}@"),
]
ASSIGNMENT_SECRET_RE = re.compile(
    r"""(?i)((?:password|passwd|secret|api[_-]?key|access[_-]?key|private[_-]?key|token|client[_-]?secret)"""
    r"""[A-Za-z0-9_]*\s*[:=]\s*['"])([^'"\s]{6,})(['"])"""
)


# Unquoted assignments: env files / shell (`JWT_SECRET=abc`) and YAML/INI keys (`password: abc`).
ENV_SECRET_RE = re.compile(
    r"""\b((?:export\s+)?[A-Z0-9_]*(?:SECRET|PASSWORD|PASSWD|TOKEN|API_?KEY|PRIVATE_?KEY|ACCESS_?KEY|DSN|CREDENTIALS?)[A-Z0-9_]*\s*[=:]\s*)"""
    r"""(?!['"]|\$\{|\[REDACTED|process\.env|os\.|getenv|ENV\[)([^\s'"#]{4,})(?=\s|$|#)""")
KEY_LINE_SECRET_RE = re.compile(
    r"""(?im)^(\s*[\w.-]*(?:password|passwd|secret|token|api[_-]?key|client[_-]?secret|private[_-]?key)[\w.-]*\s*[:=]\s*)(?!['"]|\$\{|\[REDACTED)([^\s'"#{(]{4,})\s*$""")


def redact(text: str) -> str:
    if not text:
        return text
    out = text
    for pat in SECRET_VALUE_PATTERNS:
        out = pat.sub(lambda m: m.group(0)[:4] + "…[REDACTED]", out)
    out = ASSIGNMENT_SECRET_RE.sub(lambda m: m.group(1) + "[REDACTED]" + m.group(3), out)
    out = ENV_SECRET_RE.sub(lambda m: m.group(1) + "[REDACTED]", out)
    out = KEY_LINE_SECRET_RE.sub(lambda m: m.group(1) + "[REDACTED]", out)
    return out


def contains_secret(text: str) -> bool:
    return bool(text) and redact(text) != text


def snippet(line: str, limit: int = 160) -> str:
    s = redact(line.strip())
    return s if len(s) <= limit else s[: limit - 1] + "…"


def evidence(kind: str, ref: Optional[str] = None, note: str = "", excerpt: Optional[str] = None,
             source: str = "script", file_hash: Optional[str] = None, **extra) -> Dict:
    """Build an evidence record. kind: file|absence|detector|command|runtime|user|research|discovery."""
    ev = {"kind": kind, "note": note, "source": source, "collected_at": now_iso()}
    if ref:
        ev["ref"] = ref
    if excerpt:
        ev["excerpt"] = snippet(excerpt)
    if file_hash:
        ev["file_hash"] = file_hash
    ev.update({k: v for k, v in extra.items() if v is not None})
    return ev


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def extract_brace_block(text: str, open_idx: int) -> str:
    """Return content inside `{ ... }` starting at `open_idx`, respecting string literals."""
    if open_idx < 0 or open_idx >= len(text) or text[open_idx] != "{":
        return ""
    depth = 0
    i = open_idx
    in_q: Optional[str] = None
    while i < len(text):
        ch = text[i]
        if in_q:
            if ch == "\\" and i + 1 < len(text):
                i += 2
                continue
            if ch == in_q:
                in_q = None
        else:
            if ch in ("'", '"', "`"):
                in_q = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[open_idx + 1:i]
        i += 1
    return text[open_idx + 1:]


def strip_nested_braces(block: str) -> str:
    """Strip nested `{ ... }` sub-objects from a JS/TS object body while keeping string literals."""
    out: List[str] = []
    depth = 0
    i = 0
    in_q: Optional[str] = None
    while i < len(block):
        ch = block[i]
        if in_q:
            if depth == 0:
                out.append(ch)
            if ch == "\\" and i + 1 < len(block):
                if depth == 0:
                    out.append(block[i + 1])
                i += 2
                continue
            if ch == in_q:
                in_q = None
        else:
            if ch in ("'", '"', "`"):
                in_q = ch
                if depth == 0:
                    out.append(ch)
            elif ch == "{":
                depth += 1
            elif ch == "}":
                if depth > 0:
                    depth -= 1
            elif depth == 0:
                out.append(ch)
        i += 1
    return "".join(out)


def find_all(repo: Repo, files: Iterable[str], pattern: re.Pattern, limit: int = 200) -> List[Dict]:
    """Return [{file, line, text}] for regex matches (line-oriented)."""
    hits = []
    for f in files:
        for i, line in enumerate(repo.lines(f), 1):
            if pattern.search(line):
                hits.append({"file": f, "line": i, "text": line})
                if len(hits) >= limit:
                    return hits
    return hits


class _FileLock:
    """Cross-process exclusive lock file for concurrent subagent ledger writes."""

    def __init__(self, path: str, timeout: float = 30.0) -> None:
        self.lock_path = os.path.abspath(path) + ".lock"
        self.timeout = timeout
        self.fd: Optional[int] = None

    def __enter__(self):
        os.makedirs(os.path.dirname(self.lock_path), exist_ok=True)
        deadline = time.monotonic() + self.timeout
        while True:
            try:
                self.fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(self.fd, f"{os.getpid()}\n".encode("ascii", errors="ignore"))
                return self
            except FileExistsError as exc:
                try:
                    if time.time() - os.path.getmtime(self.lock_path) > 60.0:
                        os.unlink(self.lock_path)
                        continue
                except OSError:
                    pass
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Timed out waiting for lock {self.lock_path}") from exc
                time.sleep(0.05)

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
        try:
            os.unlink(self.lock_path)
        except OSError:
            pass


def file_lock(path: str, timeout: float = 30.0) -> _FileLock:
    """Return a cross-process exclusive file-lock context manager."""
    return _FileLock(path, timeout=timeout)


def write_json(path: str, data) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=False)
        fh.write("\n")
    os.replace(tmp, path)


def read_json(path: str):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def skill_dir() -> str:
    return str(Path(__file__).resolve().parents[2])
