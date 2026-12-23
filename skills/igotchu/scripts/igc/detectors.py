"""Deterministic Part A detectors.

A detector never decides PASS by itself for judgement-based checks. It returns:
  findings      - concrete suspected problems (file:line, confidence)
  observations  - positive evidence (e.g. "helmet applied at server.js:12");
                  `satisfies: True` when the observation alone meets a
                  presence-style acceptance criterion
  na            - {check_id: reason} when the detector can show a check does not apply
  coverage      - what was scanned, so "no findings" is reported with its scope
  status        - ran | blocked | error
Confidence: high (pattern is the problem), medium (likely), low (needs review).
"""
from __future__ import annotations

import ast
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from .discover import is_path_in_public_seo_scope, is_unit_doc_artifact, unit_is_public_seo
from .seo_detectors import route_subpath as _seo_route_subpath, run_seo_detectors
from .util import (Repo, git_ignored, is_agent_meta_path, is_containerfile_path, is_fixture_path,
                   is_generated_or_doc_html, is_test_path, is_unimported_example, redact, run, snippet)

REGISTRY: Dict[str, Callable] = {}

JS_EXT = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")
UI_EXT = (".jsx", ".tsx", ".vue", ".svelte", ".astro", ".html", ".htm")
PY_EXT = (".py",)
CODE_EXT = JS_EXT + PY_EXT + (".go", ".rb", ".php", ".java", ".kt", ".rs", ".vue", ".svelte", ".astro", ".cs")


def detector(name: str):
    def wrap(fn):
        REGISTRY[name] = fn
        return fn
    return wrap


class Result:
    def __init__(self, name: str):
        self.name = name
        self.status = "ran"
        self.reason = ""
        self.coverage = ""
        self.findings: List[Dict] = []
        self.observations: List[Dict] = []
        self.na: Dict[str, str] = {}
        self.inconclusive: Dict[str, str] = {}
        self.artifacts: Dict = {}

    def finding(self, check: str, file: str, line: int, message: str, confidence: str = "medium",
                excerpt: str = "", severity: Optional[str] = None) -> None:
        rank = {"high": 0, "medium": 1, "low": 2}
        for prev in self.findings:
            if prev["check"] == check and prev["file"] == file and prev["line"] == line:
                if rank[confidence] < rank[prev["confidence"]]:
                    prev.update(message=message, confidence=confidence)
                return
        f = {"check": check, "file": file, "line": line, "message": message, "confidence": confidence}
        if excerpt:
            f["excerpt"] = snippet(excerpt)
        if severity:
            f["severity"] = severity
        self.findings.append(f)

    def observe(self, check: str, note: str, file: Optional[str] = None, line: Optional[int] = None,
                satisfies: bool = False, excerpt: str = "") -> None:
        o = {"check": check, "note": note, "satisfies": satisfies}
        if file:
            o["file"], o["line"] = file, line or 1
        if excerpt:
            o["excerpt"] = snippet(excerpt)
        self.observations.append(o)

    def to_dict(self) -> Dict:
        return {"name": self.name, "status": self.status, "reason": self.reason, "coverage": self.coverage,
                "findings": self.findings, "observations": self.observations, "na": self.na,
                "inconclusive": self.inconclusive, "artifacts": self.artifacts}


class Ctx:
    def __init__(self, repo: Repo, discovery: Dict, options: Optional[Dict] = None):
        self.repo = repo
        self.d = discovery
        self.options = options or {}
        self._results: Dict[str, Result] = {}

    def strong(self, signal: str) -> bool:
        return self.d["signals"].get(signal, {}).get("strength") == "strong"

    def has(self, signal: str) -> bool:
        return signal in self.d["signals"]

    def code_files(self, exts=CODE_EXT, include_tests: bool = False) -> List[str]:
        return [
            f for f in self.repo.files
            if f.endswith(exts)
            and not is_agent_meta_path(f)
            and not is_unit_doc_artifact(f, self.d)
            and (include_tests or not (is_test_path(f) or is_fixture_path(f) or is_unimported_example(self.repo, f)))
        ]

    def app_files(self, include_tests: bool = False) -> List[str]:
        return [
            f for f in self.repo.files
            if not is_agent_meta_path(f)
            and not is_unit_doc_artifact(f, self.d)
            and (include_tests or not (is_test_path(f) or is_fixture_path(f) or is_unimported_example(self.repo, f)))
        ]

    def result(self, name: str) -> Result:
        if name not in self._results:
            fn = REGISTRY[name]
            res = Result(name)
            try:
                fn(self, res)
            except Exception as exc:  # a broken detector must surface as an error, never as a pass
                res.status, res.reason = "error", f"{type(exc).__name__}: {exc}"
            self._results[name] = res
        return self._results[name]


def statement(lines: List[str], idx: int, max_lines: int = 12) -> str:
    """Text from lines[idx] until parentheses balance (best effort) or max_lines."""
    depth, out = 0, []
    for j in range(idx, min(idx + max_lines, len(lines))):
        out.append(lines[j])
        depth += lines[j].count("(") - lines[j].count(")")
        if j > idx and depth <= 0:
            break
        if j == idx and depth <= 0 and "(" in lines[j]:
            break
    return "\n".join(out)


def strip_strings(line: str) -> str:
    return re.sub(r"""(['"`])(?:\\.|(?!\1).)*\1""", '""', line)


# ---------------------------------------------------------------------------
# Line-rule engine used by code_patterns
# ---------------------------------------------------------------------------
# (check, extensions, regex, confidence, message, unless-regex-on-same-line)
RULES = [
    # SQL injection
    ("SEC-INJ-001", JS_EXT, r"\.(?:query|execute|raw|exec|unsafe)\s*\(\s*`[^`]*\$\{", "medium", "SQL built with template-literal interpolation passed to a query call", None),
    ("SEC-INJ-001", JS_EXT, r"\$(?:query|execute)RawUnsafe\s*\(", "medium", "Prisma *RawUnsafe query: confirm all inputs are bound parameters", None),
    ("SEC-INJ-001", JS_EXT, r"\.(?:query|execute)\s*\(\s*['\"][^'\"]*\b(?:SELECT|INSERT|UPDATE|DELETE)\b[^'\"]*['\"]\s*\+", "high", "SQL built by string concatenation", None),
    ("SEC-INJ-001", JS_EXT, r"(?<!sql)(?<!\$queryRaw)(?<!\$executeRaw)`\s*(?:SELECT|INSERT\s+INTO|UPDATE|DELETE\s+FROM)\b[^`]*\$\{", "low", "SQL text with interpolation (safe only if passed to a tagged-template/parameterizing API)", r"\bsql\s*`|Prisma\.sql"),
    ("SEC-INJ-001", PY_EXT, r"\.execute\(\s*f['\"]", "high", "SQL built with an f-string", None),
    ("SEC-INJ-001", PY_EXT, r"\.execute\(\s*['\"][^'\"]*['\"]\s*(?:%|\+)\s*", "high", "SQL built with % formatting or concatenation", None),
    ("SEC-INJ-001", PY_EXT, r"\.execute\(\s*['\"].*['\"]\s*\.format\(", "high", "SQL built with str.format", None),
    ("SEC-INJ-001", PY_EXT, r"\btext\(\s*f['\"]", "high", "SQLAlchemy text() with an f-string", None),
    ("SEC-INJ-001", PY_EXT, r"\.raw\(\s*f['\"]|\.extra\(\s*where\s*=\s*\[\s*f['\"]", "high", "Django raw/extra query with an f-string", None),
    ("SEC-INJ-001", PY_EXT, r"(?i)=\s*f['\"]\s*(?:SELECT|INSERT\s+INTO|UPDATE|DELETE\s+FROM)\b.*\{", "medium", "SQL statement assembled with an f-string", None),
    # Command injection
    ("SEC-INJ-002", JS_EXT, r"\bexec(?:Sync)?\(\s*`[^`]*\$\{", "high", "Shell command with template-literal interpolation", None),
    ("SEC-INJ-002", JS_EXT, r"\bexec(?:Sync)?\(\s*['\"][^'\"]*['\"]\s*\+", "high", "Shell command built by concatenation", None),
    ("SEC-INJ-002", JS_EXT, r"\bspawn(?:Sync)?\([^)]*shell\s*:\s*true", "medium", "spawn with shell:true", None),
    ("SEC-INJ-002", JS_EXT, r"(?<![\w.])(?:child_process\.)?exec(?:Sync)?\(\s*(?![`'\"][^`'\"$]*[`'\"]\s*[,)])[\w.\[]", "medium", "Shell command built from a variable", r"\.exec\(|regex|RegExp"),
    ("SEC-INJ-002", PY_EXT, r"subprocess\.\w+\([^)]*shell\s*=\s*True", "medium", "subprocess with shell=True", None),
    ("SEC-INJ-002", PY_EXT, r"\bos\.(?:system|popen)\(\s*(?:f['\"]|['\"][^'\"]*['\"]\s*[%+])", "high", "os.system/popen with formatted command", None),
    ("SEC-INJ-002", PY_EXT, r"\bos\.(?:system|popen)\(\s*(?!['\"][^'\"]*['\"]\s*\))[\w]", "medium", "os.system/popen with a variable command", None),
    ("SEC-INJ-002", (".go",), r"exec\.Command\(\s*\"(?:sh|bash)\"\s*,\s*\"-c\"", "medium", "exec.Command via a shell", None),
    # Code evaluation
    ("SEC-INJ-003", JS_EXT, r"(?<![\w.$])eval\s*\(", "medium", "eval() call", None),
    ("SEC-INJ-003", JS_EXT, r"\bnew\s+Function\s*\(", "medium", "new Function() call", None),
    ("SEC-INJ-003", JS_EXT, r"\bvm\.runIn\w*Context\s*\(", "low", "vm.runIn*Context (not a security sandbox)", None),
    ("SEC-INJ-003", PY_EXT, r"(?<![\w.])(?:eval|exec)\s*\(", "medium", "eval()/exec() call", r"^\s*#"),
    # Deserialization & XXE
    ("SEC-DESER-001", PY_EXT, r"\bpickle\.loads?\(|\bcPickle\.loads?\(|\bdill\.loads?\(|\bmarshal\.loads\(|\bjsonpickle\.decode\(", "medium", "Unsafe deserializer: confirm input is trusted", None),
    ("SEC-DESER-001", PY_EXT, r"\byaml\.load\((?![^)]*Loader\s*=\s*(?:yaml\.)?C?SafeLoader)", "high", "yaml.load without SafeLoader", None),
    ("SEC-DESER-001", PY_EXT, r"\byaml\.unsafe_load\(|\btorch\.load\((?![^)]*weights_only\s*=\s*True)", "medium", "Unsafe YAML/torch load of possibly untrusted data", None),
    ("SEC-DESER-001", PY_EXT, r"\b(?:xml\.etree\.ElementTree|ElementTree|minidom)\.(?:parse|parseString|fromstring)\(|\blxml\.etree\.XMLParser\([^)]*resolve_entities\s*=\s*True", "medium", "XML parser may allow external entities (XXE; prefer defusedxml or disable entity expansion)", None),
    ("SEC-DESER-001", JS_EXT, r"\bunserialize\s*\(|node-serialize", "medium", "Unsafe JS deserialization", None),
    ("SEC-DESER-001", JS_EXT, r"\blibxmljs\.parseXml\([^)]*noent\s*:\s*true", "high", "libxmljs external entity resolution enabled (XXE)", None),
    ("SEC-DESER-001", (".php",), r"\bunserialize\s*\(", "medium", "PHP unserialize", None),
    # Prototype pollution
    ("SEC-PROTO-001", JS_EXT, r"(?:_|\blodash)\.merge\([^)]*(?:req|request)\.(?:body|query)|Object\.assign\(\s*(?![\w.]+\s*,\s*\{\}|\{\})[\w.]+\s*,\s*(?:req|request)\.(?:body|query)\b", "medium", "Untrusted request properties merged directly into target object (prototype pollution risk)", None),
    # Archive traversal (Zip-slip / symlink traversal)
    ("SEC-PATH-001", PY_EXT, r"\.(?:extractall|extract)\((?![^)]*filter\s*=)", "medium", "Archive extraction without PEP 706 filter='data' or path containment guard", None),
    # TLS
    ("SEC-TLS-001", PY_EXT, r"\bverify\s*=\s*False\b|_create_unverified_context|\bCERT_NONE\b", "high", "TLS certificate verification disabled", None),
    ("SEC-TLS-001", JS_EXT, r"rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED['\"]?\s*\]?\s*=\s*['\"]?0", "high", "TLS certificate verification disabled", None),
    ("SEC-TLS-001", (".go",), r"InsecureSkipVerify\s*:\s*true", "high", "TLS certificate verification disabled", None),
    # Crypto / randomness
    ("SEC-CRYPTO-001", JS_EXT, r"(?i)Math\.random\(\).*\b(?:token|secret|password|otp|nonce|salt|apikey|api_key|reset|invite|session)\b|\b(?:token|secret|password|otp|nonce|salt|reset|invite|session)\w*\s*[:=][^;\n]*Math\.random\(\)", "medium", "Math.random used for a security-sensitive value", None),
    ("SEC-CRYPTO-001", PY_EXT, r"(?i)\b(?:token|secret|password|otp|nonce|salt|reset|invite|session)\w*\s*=.*\brandom\.(?:random|randint|choice|choices|getrandbits)\(", "medium", "random module used for a security-sensitive value (use secrets)", None),
    ("SEC-CRYPTO-001", JS_EXT + PY_EXT, r"(?i)(?:createHash\(\s*['\"](?:md5|sha1)['\"]|hashlib\.(?:md5|sha1)\().*(?:token|sign|secret|hmac|auth)", "medium", "MD5/SHA1 used for a security purpose", None),
    ("SEC-CRYPTO-001", JS_EXT + PY_EXT + (".go", ".java"), r"(?i)aes-\d+-ecb|MODE_ECB|AES/ECB", "high", "ECB block cipher mode", None),
    ("SEC-PWD-001", JS_EXT + PY_EXT, r"(?i)(?:createHash\(\s*['\"](?:md5|sha1|sha256|sha512)['\"]\)|hashlib\.(?:md5|sha1|sha256|sha512)\().*password|password.*(?:createHash\(\s*['\"](?:md5|sha1|sha256|sha512)|hashlib\.(?:md5|sha1|sha256|sha512)\()", "high", "Password hashed with a fast hash instead of an adaptive KDF", None),
    # JWT
    ("SEC-AUTH-001", JS_EXT, r"\bjwt\.decode\s*\(|\bdecodeJwt\s*\(", "medium", "JWT decoded without verification (confirm a verify() call guards this path)", None),
    ("SEC-AUTH-001", JS_EXT, r"\ballowDangerousEmailAccountLinking\s*:\s*true\b", "high", "allowDangerousEmailAccountLinking enables cross-provider account takeover if unverified email updates are possible", None),
    ("SEC-AUTH-001", PY_EXT, r"verify_signature['\"]?\s*:\s*False|verify\s*=\s*False.*jwt|jwt\.decode\([^)]*verify\s*=\s*False", "high", "JWT signature verification disabled", None),
    ("SEC-AUTH-001", JS_EXT + PY_EXT, r"(?i)algorithms?\s*[:=]\s*\[?[^\]\n]*['\"]none['\"]", "high", "JWT 'none' algorithm accepted", None),
    ("SEC-AUTH-001", JS_EXT, r"\bignoreExpiration\s*:\s*true", "high", "JWT expiry ignored", None),
    # CORS
    ("SEC-CORS-001", JS_EXT, r"origin\s*:\s*(?:true|['\"]\*['\"])", "low", "CORS allows any origin (high risk if credentials are enabled)", None),
    ("SEC-CORS-001", PY_EXT, r"allow_origins\s*=\s*\[\s*['\"]\*['\"]|CORS_ALLOW_ALL_ORIGINS\s*=\s*True|CORS_ORIGIN_ALLOW_ALL\s*=\s*True", "low", "CORS allows any origin (high risk if credentials are enabled)", None),
    ("SEC-CORS-001", JS_EXT, r"Access-Control-Allow-Origin['\"]\s*,\s*(?:req\.headers\.origin|req\.get\(['\"]origin)", "high", "CORS reflects the request Origin", None),
    ("SEC-CORS-001", (".go",), r"""(?i)Access-Control-Allow-Origin["']\s*,\s*(?:origin|c\.Request\(\)\.Header\.Get|r\.Header\.Get)""", "high", "Go HTTP handler reflects request Origin header in Access-Control-Allow-Origin", None),
    # Debug mode
    ("SEC-CFG-001", PY_EXT, r"^\s*DEBUG\s*=\s*True\b", "high", "DEBUG = True in settings", None),
    ("SEC-CFG-001", PY_EXT, r"\.run\([^)]*debug\s*=\s*True", "high", "Server started with debug=True", None),
    ("SEC-CFG-001", PY_EXT, r"^\s*DEBUG\s*=.*(?:getenv|environ).*['\"](?:True|true|1)['\"]", "medium", "DEBUG defaults to true when env var is missing", None),
    # SSRF
    ("SEC-SSRF-001", JS_EXT, r"(?:\bfetch|axios(?:\.\w+)?|\bgot|\bneedle|\brequest)\(\s*(?:req|request|ctx\.request)\.(?:body|query|params)\b", "medium", "Outbound request to a URL taken from the request", None),
    ("SEC-SSRF-001", PY_EXT, r"(?:requests|httpx|urllib\.request)\.\w+\(\s*request\.(?:args|json|form|GET|POST|query_params)", "medium", "Outbound request to a URL taken from the request", None),
    ("SEC-SSRF-001", (".go",), r"\bDisableLocalhostProtection\s*:\s*true\b", "high", "DisableLocalhostProtection enabled: localhost/Host-header DNS-rebinding protection explicitly disabled on MCP/server config", None),
    # Path traversal
    ("SEC-PATH-001", JS_EXT, r"(?:sendFile|readFile(?:Sync)?|createReadStream|download|unlink(?:Sync)?|writeFile(?:Sync)?)\([^)]*req\.(?:params|query|body)", "medium", "File-system access with a request-derived path", None),
    ("SEC-PATH-001", PY_EXT, r"(?:\bopen|send_file|send_from_directory|os\.path\.join|FileResponse)\([^)]*request\.(?:args|GET|form|json|query_params|path_params)", "medium", "File-system access with a request-derived path", None),
    # Error leakage
    ("SEC-ERR-001", JS_EXT, r"res\.(?:status\(\s*\d+\s*\)\.)?(?:send|json)\([^)]*\b(?:err|error|e)\.stack", "high", "Stack trace returned to the client", None),
    ("SEC-ERR-001", JS_EXT, r"res\.status\(\s*5\d\d\s*\)\.(?:send|json)\(\s*(?:err|error|e)\s*\)", "medium", "Raw error object returned to the client", None),
    ("SEC-ERR-001", JS_EXT, r"\bres\.status\(\s*(?:err|error|e)\.code\b", "medium", "Non-numeric database/OS error code passed to res.status() (e.g. Prisma P2025 crashes handler)", None),
    ("SEC-ERR-001", PY_EXT, r"return.*traceback\.format_exc\(\)|detail\s*=\s*traceback\.format_exc\(\)", "medium", "Traceback returned to the client", None),
    ("SEC-ERR-001", PY_EXT, r"(?:detail|error|message)\s*=\s*str\(\s*(?:e|exc|err|ex)\s*\).*(?:status_code\s*=\s*5|HTTPException)", "low", "Exception text returned to the client", None),
    # Mass assignment / unvalidated bodies
    ("BE-VAL-001", JS_EXT, r"\.(?:create|update|updateMany|upsert|insert|insertOne|save|findByIdAndUpdate|updateOne|build)\(\s*(?:\{\s*data\s*:\s*)?req\.body\s*[,)}]", "medium", "Raw request body passed to persistence (mass assignment)", None),
    ("BE-VAL-001", JS_EXT, r"\.(?:create|update|upsert|insert|save)\([^)]*\.\.\.req\.body", "medium", "Request body spread into persistence (mass assignment)", None),
    ("BE-VAL-001", JS_EXT, r"\{\s*\.\.\.(?:req|request)\.query\s*,\s*\.\.\.(?:req|request)\.body\b", "high", "Query and request body merged via spread (req.body overrides route/query parameters such as teamId/id)", None),
    ("BE-VAL-001", PY_EXT, r"\(\s*\*\*request\.(?:json|data|POST|form)\b", "medium", "Raw request data unpacked into a model (mass assignment)", None),
    # Sensitive logging handled procedurally below.
    # Raw HTML sinks
    ("FE-XSS-001", JS_EXT + (".vue", ".svelte", ".astro"), r"dangerouslySetInnerHTML", "medium", "Raw HTML injection sink", r"(?i)sanitize|DOMPurify|purify"),
    ("FE-XSS-001", JS_EXT + (".vue", ".svelte"), r"\.(?:innerHTML|outerHTML)\s*=(?!=)|\binsertAdjacentHTML\(", "medium", "Raw HTML assignment", r"(?i)sanitize|DOMPurify|purify|=\s*['\"`]{2}"),
    ("FE-XSS-001", (".vue",), r"\bv-html\s*=", "medium", "v-html raw HTML binding", r"(?i)sanitize|purify"),
    ("FE-XSS-001", (".svelte", ".astro"), r"\{@html\s|set:html=", "medium", "Raw HTML directive", r"(?i)sanitize|purify"),
    ("FE-XSS-001", PY_EXT + (".html", ".jinja", ".j2"), r"\bmark_safe\(|\|\s*safe\b|Markup\(", "low", "Template auto-escaping bypassed", None),
    # Token storage
    ("FE-SEC-001", JS_EXT + (".vue", ".svelte"), r"(?i)(?:localStorage|sessionStorage)\.setItem\(\s*['\"`][^'\"`]*(?:token|jwt|auth|session|access|refresh)", "medium", "Auth token stored in web storage", None),
    ("FE-SEC-001", JS_EXT + (".vue", ".svelte"), r"(?i)(?:localStorage|sessionStorage)\.(?:token|jwt|accessToken|authToken)\s*=", "medium", "Auth token stored in web storage", None),
]
# Rules whose sink is code (not text inside a string) are matched against the line with string literals
# removed, so regex definitions, messages and docs that merely mention a sink do not match.
NEEDS_STRINGS = re.compile(r"`|\['\"]|f\['\"]|SELECT|INSERT|UPDATE|DELETE|createHash|setItem|algorithms|aes-|NODE_TLS|node-serialize|Access-Control|os\\\.\(\?:system")
COMPILED_RULES = [(c, exts, re.compile(p), conf, msg, re.compile(u) if u else None, not NEEDS_STRINGS.search(p))
                  for c, exts, p, conf, msg, u in RULES]
# Rules whose pattern lives in a string argument but only matters when the call itself is code.
REQUIRE_CALL = {"ECB block cipher mode": re.compile(r"createCipher\w*\(|Cipher\.getInstance\(|AES\.new\(|\bCipher\(")}
SENSITIVE_LOG_CALL = re.compile(r"\b(?:console\.(?:log|info|debug|warn|error)|logger\.\w+|log\.(?:info|debug|warn|error|trace)|logging\.\w+|print)\s*\(")
SENSITIVE_WORDS = re.compile(r"(?i)\b(?:password|passwd|secret|token|api_?key|authorization|card_?number|cvv|ssn|private_?key)\b")
WHOLE_REQUEST_LOG = re.compile(r"\b(?:console\.(?:log|info|debug)|logger\.\w+|print)\s*\(\s*(?:req|request)\.(?:body|headers|json|data)\s*\)")
DEBT_RE = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")
CRITICAL_PATH_RE = re.compile(r"(?i)auth|payment|billing|checkout|security|permission|migration|webhook|crypto|password|session|tenant|belongs|owner|validat|sanitiz|escape|rate.?limit|idempoten")


@detector("code_patterns")
def d_code_patterns(ctx: Ctx, res: Result) -> None:
    files = ctx.code_files(CODE_EXT + (".html", ".jinja", ".j2"))
    debt_total = 0
    for f in files:
        lines = ctx.repo.lines(f)
        is_py = f.endswith(".py")
        for i, line in enumerate(lines, 1):
            if len(line) > 2000:
                continue
            code_only_line = strip_strings(line)
            for check, exts, rx, conf, msg, unless, code_only in COMPILED_RULES:
                if f.endswith(exts) and rx.search(code_only_line if code_only else line) and not (unless and unless.search(line)):
                    if msg in REQUIRE_CALL and not REQUIRE_CALL[msg].search(code_only_line):
                        continue
                    res.finding(check, f, i, msg, conf, line)
            if SENSITIVE_LOG_CALL.search(line):
                if WHOLE_REQUEST_LOG.search(line):
                    res.finding("OPS-LOG-002", f, i, "Whole request body/headers logged", "medium", line)
                elif SENSITIVE_WORDS.search(strip_strings(line)):
                    res.finding("OPS-LOG-002", f, i, "Log statement includes a sensitive-looking variable", "medium", line)
            stripped = line.strip()
            if not is_py and "//" not in line and re.search(r"catch\s*(?:\([^)]*\))?\s*\{\s*\}|\.catch\(\s*\(\s*\w*\s*\)\s*=>\s*(?:\{\s*\}|null|undefined)\s*\)", line):
                res.finding("UNI-ERR-001", f, i, "Empty catch handler swallows errors", "medium", line)
            if is_py and re.match(r"^\s*except\b[^:]*:\s*(?:#.*)?$", line):
                nxt = next((l for l in lines[i:i + 3] if l.strip()), "")
                if re.match(r"^\s*(?:pass|\.\.\.)\s*$", nxt) and "#" not in line:  # a comment documents an intentional ignore
                    res.finding("UNI-ERR-001", f, i, "except block that only passes", "medium", line)
            if DEBT_RE.search(line) and (stripped.startswith(("//", "#", "/*", "*", "<!--")) or "//" in line or "#" in line):
                debt_total += 1
                if CRITICAL_PATH_RE.search(f) or CRITICAL_PATH_RE.search(line):
                    res.finding("UNI-DEBT-001", f, i, "Debt marker in a security/payment/data-critical path", "high", line, severity="info")
        # JWT decode is fine when the same file also verifies
        text = ctx.repo.read(f) or ""
        if re.search(r"\bjwt\.verify\(|\bjwtVerify\(", text):
            res.findings = [x for x in res.findings if not (x["file"] == f and x["check"] == "SEC-AUTH-001" and "decoded without verification" in x["message"])]
        # CORS any-origin is high risk when credentials are enabled in the same file
        if re.search(r"credentials\s*:\s*true|allow_credentials\s*=\s*True|CORS_ALLOW_CREDENTIALS\s*=\s*True", text):
            for x in res.findings:
                if x["file"] == f and x["check"] == "SEC-CORS-001" and x["confidence"] == "low":
                    x["confidence"], x["message"] = "high", "CORS allows any origin while credentials are enabled"
        _cross_component_security_checks(f, lines, text, res)
        _cookie_checks(f, lines, res)
        _jwt_and_timing_checks(f, lines, text, res)
        _secret_serialization_checks(f, lines, text, res)
        if f.endswith(JS_EXT) and re.search(r"(?:^|/)(?:app|src/app)/.*(?:api/.*/route|proxy|middleware)\.(?:t|j)s$", f):
            for i, line in enumerate(lines):
                if re.search(r"\bif\s*\(\s*!session\s*\)", line) and "auth()" in text:
                    res.finding("SEC-AUTH-001", f, i + 1, "Auth.js `if (!session)` check can fail open on truthy error objects (use `if (!session?.user)`)", "medium", line)
                if re.search(r"\bgetToken\s*\(", line):
                    ctx_win = "\n".join(lines[max(0, i - 10):i + 1])
                    if "try" not in ctx_win:
                        res.finding("SEC-AUTH-001", f, i + 1, "getToken() called without try/catch (malformed Authorization: Bearer headers can crash request handling)", "low", line)
        if f.endswith(PY_EXT):
            for i, line in enumerate(lines):
                if re.search(r"\b(?:jinja2\.)?Template\s*\(", line) and "autoescape" not in statement(lines, i, 4):
                    res.finding("FE-XSS-001", f, i + 1, "jinja2.Template() defaults to autoescape=False (use Environment(autoescape=select_autoescape(...)))", "medium", line)
    if not ctx.has("database"):
        res.na["SEC-INJ-001"] = "No database usage was found (see discovery 'database' indicators)."
    res.observe("UNI-DEBT-001", f"{debt_total} TODO/FIXME/HACK markers in non-test source")
    covered = JS_EXT + PY_EXT + (".php", ".vue", ".svelte", ".astro", ".go")
    uncovered = sorted({Path(f).suffix for f in files if f.endswith(CODE_EXT) and not f.endswith(covered)})
    if uncovered:
        for c in ("SEC-INJ-002", "SEC-INJ-003", "SEC-DESER-001"):
            res.inconclusive[c] = f"No sink rules for {', '.join(uncovered)} source files; review those manually."
    res.coverage = f"{len(files)} non-test source/template files, {len(RULES)} line rules + log/catch/cookie heuristics"


def _cookie_checks(f: str, lines: List[str], res: Result) -> None:
    for i, line in enumerate(lines):
        m = re.search(r"\bres\.cookie\(\s*['\"`]([^'\"`]+)|cookies\(\)\.set\(\s*['\"`]([^'\"`]+)|\.set_cookie\(\s*['\"]([^'\"]+)|\bsetCookie\(\s*['\"`]([^'\"`]+)", line)
        if not m:
            continue
        name = next(g for g in m.groups() if g)
        window = "\n".join(lines[i:i + 8])
        sensitive = re.search(r"(?i)sess|token|auth|sid|jwt|refresh|access", name)
        if re.search(r"(?i)httpOnly\s*[:=]\s*(?:false|False)|secure\s*[:=]\s*(?:false|False)", window):
            res.finding("SEC-SESS-001", f, i + 1, f"Cookie '{name}' explicitly disables HttpOnly/Secure", "high", line)
        elif sensitive and not re.search(r"(?i)httponly", window):
            res.finding("SEC-SESS-001", f, i + 1, f"Auth-like cookie '{name}' set without HttpOnly", "medium", line)
        elif sensitive and not re.search(r"(?i)samesite", window):
            res.finding("SEC-SESS-001", f, i + 1, f"Auth-like cookie '{name}' set without explicit SameSite", "low", line)


def _cross_component_security_checks(f: str, lines: List[str], text: str, res: Result) -> None:
    """Detect NextAuth HTTPS cookie-prefix mismatches and Go upload/SVG parser differentials."""
    if f.endswith(JS_EXT):
        if "next-auth.session-token" in text and "__Secure-next-auth.session-token" not in text:
            if re.search(r"(?i)(?:delete|clear|expire|maxAge\s*:\s*0|expires\s*:\s*new Date\(0\))", text):
                ln = next((idx + 1 for idx, l in enumerate(lines) if "next-auth.session-token" in l), 1)
                res.finding("SEC-SESS-001", f, ln, "Clears 'next-auth.session-token' without handling HTTPS '__Secure-next-auth.session-token' prefix", "medium", lines[ln - 1])
    elif f.endswith(".go"):
        if re.search(r"""strings\.HasPrefix\(\s*\w+\s*,\s*["']image/["']\)""", text) and "image/svg+xml" not in text:
            ln = next((idx + 1 for idx, l in enumerate(lines) if "image/" in l and "HasPrefix" in l), 1)
            res.finding("SEC-UPLOAD-001", f, ln, "Go MIME check permits 'image/*' prefix without excluding/sandboxing image/svg+xml (stored XSS risk)", "medium", lines[ln - 1])
        if re.search(r"\bxssUnsafe\w*\s*\[|\bunsafe(?:Mime)?Types\s*\[", text) and "ParseMediaType" not in text:
            ln = next((idx + 1 for idx, l in enumerate(lines) if re.search(r"(?:xssUnsafe|unsafe(?:Mime)?Types)\s*\[", l)), 1)
            res.finding("SEC-UPLOAD-001", f, ln, "Exact string lookup on Content-Type without mime.ParseMediaType can be bypassed via parameters", "medium", lines[ln - 1])


_TIMING_CMP_RE = re.compile(
    r"\b(?:\w*(?:signature|hmac|digest|webhook_?secret|api_?key|expected_?sig)\w*|sig|expectedSig|apiKey)\s*(?:===|!==|==|!=)\s*([A-Za-z_][\w.]*)|"
    r"([A-Za-z_][\w.]*)\s*(?:===|!==|==|!=)\s*\b(?:\w*(?:signature|hmac|digest|webhook_?secret|api_?key|expected_?sig)\w*|sig|expectedSig|apiKey)\b",
    re.I,
)
_TRIVIAL_CMP_RHS = frozenset({"null", "none", "undefined", "true", "false"})
_CRED_FIELD_RE = re.compile(
    r"^\s{2,8}([a-z_]*(?:secret|token|password|passwd|api_?key|private_?key|signing_?key|webhook_?secret|access_key)[a-z_]*)\s*:",
    re.I,
)


def _jwt_and_timing_checks(f: str, lines: List[str], text: str, res: Result) -> None:
    is_js = f.endswith(JS_EXT)
    is_py = f.endswith(PY_EXT)
    if not (is_js or is_py):
        return
    for i, line in enumerate(lines):
        if is_js and re.search(r"\bjwt\.verify\(", strip_strings(line)):
            stmt = statement(lines, i, 8)
            if not re.search(r"\balgorithms\s*:", stmt):
                res.finding("SEC-JWT-002", f, i + 1, "jwt.verify() omits explicit algorithms allowlist (risk of RS256/HS256 algorithm confusion)", "low", line)
        elif is_py and re.search(r"\bjwt\.decode\(", strip_strings(line)):
            stmt = statement(lines, i, 8)
            if "verify_signature" not in stmt and "algorithms" not in stmt and "import jwt" in text:
                res.finding("SEC-JWT-002", f, i + 1, "PyJWT decode() without explicit algorithms=[...] allowlist", "medium", line)
        if ("timingSafeEqual" not in line and "compare_digest" not in line and not line.strip().startswith(("//", "#"))):
            m_t = _TIMING_CMP_RE.search(strip_strings(line))
            if m_t:
                other = (m_t.group(1) or m_t.group(2) or "").lower()
                if other and other not in _TRIVIAL_CMP_RHS:
                    res.finding("SEC-TIME-001", f, i + 1, "Secret/HMAC signature compared with non-constant-time ==/=== (prefer timingSafeEqual / compare_digest)", "medium", line)


def _secret_serialization_checks(f: str, lines: List[str], text: str, res: Result) -> None:
    has_sink = bool(re.search(r"(?:set_data|set_attribute|setAttribute|set_extra|setExtra|set_context|asdict\(|model_dump\(|JSON\.stringify\(\s*(?:req|config|args)|vars\()", text))
    if f.endswith(PY_EXT) and ("@dataclass" in text or "BaseModel" in text):
        in_holder = False
        is_pydantic = False
        for i, line in enumerate(lines):
            if re.match(r"^\s*@(?:dataclasses\.)?dataclass", line):
                in_holder, is_pydantic = True, False
                continue
            cm = re.match(r"^\s*class\s+\w+\(([^)]+)\):", line)
            if cm:
                bases = cm.group(1)
                if "BaseSettings" in bases:
                    in_holder = False
                elif "BaseModel" in bases:
                    in_holder, is_pydantic = True, True
                elif not in_holder:
                    in_holder = False
                continue
            if in_holder and line and not line[0].isspace() and not line.startswith("@"):
                in_holder = False
            if not in_holder:
                continue
            fm = _CRED_FIELD_RE.match(line)
            if not fm:
                continue
            if re.search(r"\bSecret(?:Str|Bytes)\b", line):
                continue
            if not is_pydantic and "repr=False" in line and not has_sink:
                continue
            if is_pydantic and "repr=False" in line and "exclude=True" in line:
                continue
            conf = "medium" if has_sink else "low"
            res.finding("OPS-LOG-002", f, i + 1, f"Credential field '{fm.group(1)}' on serialized model lacks full exclusion (SecretStr or repr=False + exclude=True)", conf, line)
    if re.search(r"\b(?:span\.set_attribute|set_data|set_extra|sentry_sdk\.set_context)\([^)]*(?:settings|config|request|user)\s*\)", text):
        for i, line in enumerate(lines, 1):
            if re.search(r"\b(?:span\.set_attribute|set_data|set_extra|sentry_sdk\.set_context)\([^)]*(?:settings|config|request)\s*\)", line):
                res.finding("OPS-LOG-002", f, i, "Whole request/config object attached to telemetry span or error context", "medium", line)


# ---------------------------------------------------------------------------
# Secrets
# ---------------------------------------------------------------------------
SECRET_RULES = [
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "high"),
    ("AWS secret access key", re.compile(r"(?i)aws_?secret_?access_?key\s*[:=]\s*['\"]?[A-Za-z0-9/+=]{40}"), "high"),
    ("Stripe live secret key", re.compile(r"\b(?:sk|rk)_live_[0-9A-Za-z]{16,}"), "high"),
    ("Stripe test secret key", re.compile(r"\b(?:sk|rk)_test_[0-9A-Za-z]{16,}"), "medium"),
    ("Stripe webhook secret", re.compile(r"\bwhsec_[0-9A-Za-z]{16,}"), "high"),
    ("Private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"), "high"),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[0-9A-Za-z]{30,}|github_pat_[0-9A-Za-z_]{40,})"), "high"),
    ("Slack token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}"), "high"),
    ("OpenAI/Anthropic API key", re.compile(r"\bsk-(?:proj-|ant-(?:api\d\d-)?)[0-9A-Za-z_-]{20,}|\bsk-[A-Za-z0-9]{40,}"), "high"),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), "medium"),
    ("Connection string with password", re.compile(r"(?i)\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqps?)://[^:\s/'\"]+:([^@\s'\"]{3,})@([^/\s'\":]+)"), "high"),
    ("JWT literal", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"), "medium"),
]
GENERIC_SECRET = re.compile(r"""(?i)\b([A-Za-z0-9_]*(?:password|passwd|secret|api_?key|apikey|access_?key|private_?key|auth_?token|client_?secret)[A-Za-z0-9_]*)\s*[:=]\s*['"]([^'"\s]{8,})['"]""")
FALLBACK_SECRET = re.compile(
    r"""(?:process\.env\.([A-Z0-9_]*(?:SECRET|KEY|TOKEN|PASSWORD|PASS)[A-Z0-9_]*)\s*(?:\|\||\?\?)\s*['"`]([^'"`]{4,})['"`])"""
    r"""|(?:os\.(?:getenv|environ\.get)\(\s*['"]([A-Z0-9_]*(?:SECRET|KEY|TOKEN|PASSWORD|PASS)[A-Z0-9_]*)['"]\s*,\s*['"]([^'"]{4,})['"])""")
PLACEHOLDER = re.compile(r"(?i)your[_-]|example|changeme|change_me|placeholder|dummy|fake|sample|xxx|\*\*\*|<[^>]+>|\$\{|\{\{|process\.env|^test|test$|redacted|replace|todo|secret$|^password$|^[a-z_]+$")
LOCAL_HOSTS = re.compile(r"(?i)^(localhost|127\.0\.0\.1|0\.0\.0\.0|db|postgres|mysql|mongo|redis|database|host\.docker\.internal)$")
SKIP_SECRET_FILES = re.compile(r"(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|uv\.lock|Cargo\.lock|go\.sum|\.min\.js|\.map)$")


def _secret_scope(ctx: Ctx) -> List[str]:
    if ctx.repo.tracked is not None:
        others = run(["git", "-C", ctx.repo.root, "ls-files", "-o", "--exclude-standard"], timeout=60).stdout.split("\n")
        scope = set(ctx.repo.tracked) | {o for o in others if o}
        return [f for f in ctx.repo.files if f in scope and not SKIP_SECRET_FILES.search(f)]
    return [f for f in ctx.repo.text_files() if not SKIP_SECRET_FILES.search(f)]


@detector("secrets")
def d_secrets(ctx: Ctx, res: Result) -> None:
    files = _secret_scope(ctx)
    for f in files:
        low_ctx = is_test_path(f) or is_fixture_path(f) or re.search(r"\.env\.(example|sample|template)$|\.md$", f)
        for i, line in enumerate(ctx.repo.lines(f), 1):
            if len(line) > 4000:
                continue
            for label, rx, conf in SECRET_RULES:
                m = rx.search(line)
                if not m:
                    continue
                if label == "Connection string with password":
                    pw, host = m.group(1), m.group(2)
                    if PLACEHOLDER.search(pw) or (LOCAL_HOSTS.match(host) and re.match(r"(?i)^(postgres|password|root|admin|secret|pass|mysql|dev|local)\w*$", pw)):
                        conf = "low"
                c = "low" if low_ctx and conf != "high" else ("medium" if low_ctx else conf)
                res.finding("SEC-SECRETS-001", f, i, f"{label} committed to source", c, line,
                            severity="blocker" if c == "high" and "live" in label.lower() or label in ("Private key", "AWS access key id") else None)
            if f.endswith((".md", ".mdx", ".rst", ".txt")):
                continue  # docs show example code; only provider-format patterns above apply to them
            for m in GENERIC_SECRET.finditer(line):
                name, value = m.group(1), m.group(2)
                if PLACEHOLDER.search(value) or re.search(r"(?i)(_?url|_?path|_?file|_?name|_?id|_?header|_?env|_?field|length|min|max)$", name):
                    continue
                if not re.search(r"[0-9]", value) and len(value) < 16:
                    continue
                res.finding("SEC-SECRETS-001", f, i, f"Hardcoded value assigned to '{name}'", "low" if low_ctx else "medium", line)
            m = FALLBACK_SECRET.search(line)
            if m:
                name = m.group(1) or m.group(3)
                res.finding("SEC-SECRETS-001", f, i, f"Hardcoded fallback for secret '{name}' used when the env var is missing",
                            "low" if low_ctx else "medium", line)
    res.coverage = f"{len(files)} {'tracked/unignored' if ctx.repo.tracked is not None else 'text'} files at current working tree; {len(SECRET_RULES)} provider patterns + generic assignment + env fallback heuristics"


@detector("envfiles")
def d_envfiles(ctx: Ctx, res: Result) -> None:
    envs = [f for f in ctx.repo.files if Path(f).name.startswith(".env") and not is_fixture_path(f)]
    templates = [f for f in envs if re.search(r"\.(example|sample|template|dist|defaults)$", f)]
    real = [f for f in envs if f not in templates]
    gi = ctx.repo.read(".gitignore") or ""
    covered = bool(re.search(r"(?m)^\s*/?\*?\.env[\w.*]*\s*$|^\s*\.env\*?\s*$", gi))
    if ctx.repo.tracked is not None:
        for f in real:
            if f in ctx.repo.tracked:
                res.finding("SEC-SECRETS-002", f, 1, "Environment file is tracked by git", "high")
        ignored = git_ignored(ctx.repo.root, real) if real else set()
        for f in real:
            if f not in ctx.repo.tracked and f not in ignored:
                res.finding("SEC-SECRETS-002", f, 1, "Environment file is neither tracked nor ignored (one `git add .` from being committed)", "high")
    else:
        for f in real:
            if not covered:
                res.finding("SEC-SECRETS-002", f, 1, "Environment file present and .gitignore has no .env rule", "medium")
        res.observe("SEC-SECRETS-002", "Not a git repository: tracked status unknown; checked .gitignore coverage only")
    if not real and not covered:
        res.finding("SEC-SECRETS-002", ".gitignore" if gi else "(repository root)", 1, "No .gitignore rule for .env files", "high", severity="minor")
    if templates:
        res.observe("SEC-SECRETS-002", f"Env templates present: {', '.join(templates[:5])}", templates[0], 1)
    res.coverage = f"{len(envs)} .env* files ({len(templates)} templates); .gitignore {'covers' if covered else 'does not cover'} .env"


@detector("gitleaks")
def d_gitleaks(ctx: Ctx, res: Result) -> None:
    if not ctx.repo.git.get("is_git"):
        res.status, res.reason = "blocked", "Not a git repository; there is no history to scan."
        res.na["SEC-SECRETS-003"] = "Directory is not a git repository (git rev-parse failed)."
        return
    exe = shutil.which("gitleaks")
    if not exe:
        res.status, res.reason = "blocked", "gitleaks is not installed; history was not scanned. Install: https://github.com/gitleaks/gitleaks"
        return
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "gl.json")
        r = run([exe, "git", ctx.repo.root, "--redact", "--no-banner", "--report-format", "json", "--report-path", out], timeout=600)
        if r.returncode not in (0, 1) or not os.path.exists(out):
            r = run([exe, "detect", "--source", ctx.repo.root, "--redact", "--no-banner", "--report-format", "json", "--report-path", out], timeout=600)
        if not os.path.exists(out):
            res.status, res.reason = "error", f"gitleaks failed: {redact(r.stderr[-300:])}"
            return
        try:
            items = json.load(open(out)) or []
        except ValueError:
            items = []
    for it in items[:200]:
        res.finding("SEC-SECRETS-003", it.get("File", "?"), int(it.get("StartLine") or 1),
                    f"gitleaks {it.get('RuleID')} in commit {str(it.get('Commit', ''))[:10]}", "high")
    res.coverage = f"gitleaks full-history scan ({len(items)} findings)"


@detector("env_client_secrets")
def d_env_client(ctx: Ctx, res: Result) -> None:
    rx = re.compile(r"\b((?:NEXT_PUBLIC|VITE|REACT_APP|EXPO_PUBLIC|NUXT_PUBLIC|PUBLIC|GATSBY|VUE_APP)_[A-Z0-9_]*(?:SECRET|PRIVATE|PASSWORD|SERVICE_ROLE|SERVICE_KEY|ADMIN_KEY|_SK_|WEBHOOK|DATABASE_URL|DB_PASS)[A-Z0-9_]*)\b")
    files = [f for f in ctx.repo.files if (f.endswith(CODE_EXT + (".json", ".yml", ".yaml", ".toml")) or Path(f).name.startswith(".env")) and not is_fixture_path(f)]
    seen = set()
    for f in files:
        for i, line in enumerate(ctx.repo.lines(f), 1):
            for m in rx.finditer(line):
                if "PUBLISHABLE" in m.group(1) or m.group(1) in seen:
                    continue
                seen.add(m.group(1))
                res.finding("SEC-SECRETS-004", f, i, f"Client-exposed variable '{m.group(1)}' looks like a secret", "high", line)
    res.coverage = f"{len(files)} code/config/env files for client-prefixed variable names"


# ---------------------------------------------------------------------------
# Dependencies & supply chain
# ---------------------------------------------------------------------------
@detector("deps_lockfile")
def d_lockfile(ctx: Ctx, res: Result) -> None:
    root_locks = {Path(l).name for l in ctx.repo.files if "/" not in l}
    checked = 0
    for u in ctx.d["units"]:
        base = "" if u["path"] == "." else u["path"] + "/"
        locks = {Path(l).name for l in u["lockfiles"]} | (root_locks if ctx.d["monorepo"]["is_monorepo"] else set())
        for m in u["manifests"]:
            name = Path(m).name
            text = ctx.repo.read(m) or ""
            need = None
            if name == "package.json":
                try:
                    data = json.loads(text or "{}")
                except ValueError:
                    data = {}
                if data.get("dependencies") or data.get("devDependencies"):
                    need = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock", "npm-shrinkwrap.json"}
            elif name in ("pyproject.toml", "Pipfile"):
                need = {"poetry.lock", "uv.lock", "Pipfile.lock", "pdm.lock", "requirements.lock"}
                if name == "pyproject.toml" and not re.search(r"(?m)^\s*dependencies\s*=|\[tool\.poetry\.dependencies\]", text):
                    need = None
                if need and any(Path(x).name.startswith("requirements") for x in u["manifests"]):
                    need = None  # requirements file judged below
            elif name.startswith("requirements") and name.endswith(".txt"):
                reqs = [l.split("#")[0].strip() for l in text.splitlines() if l.strip() and not l.strip().startswith(("#", "-"))]
                unpinned = [r for r in reqs if "==" not in r and "@" not in r]
                if reqs and unpinned and not (locks & {"poetry.lock", "uv.lock", "Pipfile.lock", "pdm.lock"}):
                    res.finding("SC-DEP-001", m, 1, f"{len(unpinned)} of {len(reqs)} requirements are not pinned with == and no lockfile exists", "high")
                checked += 1
                continue
            elif name == "go.mod":
                need = {"go.sum"} if "require" in text else None
            elif name == "Cargo.toml":
                need = {"Cargo.lock"} if "[[bin]]" in text or ctx.repo.exists(base + "src/main.rs") else None
            elif name == "Gemfile":
                need = {"Gemfile.lock"}
            elif name == "composer.json":
                need = {"composer.lock"}
            elif name == "pubspec.yaml":
                need = {"pubspec.lock"}
            if need is None:
                continue
            checked += 1
            if locks & need:
                res.observe("SC-DEP-001", f"{m}: lockfile present ({', '.join(sorted(locks & need))})", m, 1, satisfies=True)
            else:
                res.finding("SC-DEP-001", m, 1, f"No lockfile for {name} (expected one of {', '.join(sorted(need))})", "high")
    if checked == 0:
        res.na["SC-DEP-001"] = "No dependency manifests declaring dependencies were found."
    res.coverage = f"{checked} manifests across {len(ctx.d['units'])} units"


@detector("deps_unpinned")
def d_unpinned(ctx: Ctx, res: Result) -> None:
    n = 0
    for u in ctx.d["units"]:
        for m in u["manifests"]:
            if not m.endswith("package.json"):
                continue
            n += 1
            for i, line in enumerate(ctx.repo.lines(m), 1):
                mm = re.match(r'\s*"([^"]+)"\s*:\s*"([^"]*)"', line)
                if not mm:
                    continue
                name, spec = mm.groups()
                if spec in ("*", "latest", "x", "") and name not in ("name", "version", "description", "main", "license"):
                    res.finding("SC-DEP-003", m, i, f"'{name}' uses floating version '{spec or '(empty)'}'", "high", line)
                elif re.match(r"^(?:git\+|git:|github:|https?://.*\.git)", spec) and not re.search(r"#[0-9a-f]{7,40}$", spec):
                    res.finding("SC-DEP-003", m, i, f"'{name}' points at an unpinned git reference", "high", line)
    res.coverage = f"{n} package.json manifests (Python pinning is judged by SC-DEP-001)"


_VULN_SEV_RANK = {"critical": 0, "high": 1, "moderate": 2, "medium": 2, "low": 3, "info": 4}


def _lockfile_pkg_line(lines: List[str], name: str, lock_rel: str) -> int:
    if not lines or not name or name == "?":
        return 1
    escaped = re.escape(name)
    if lock_rel.endswith("pnpm-lock.yaml"):
        pat = re.compile(rf"^\s*['\"]?(?:/?{escaped})@")
    elif lock_rel.endswith("package-lock.json"):
        pat = re.compile(rf'"(?:node_modules/)?{escaped}"\s*:')
    else:
        return 1
    for i, line in enumerate(lines, 1):
        if pat.search(line):
            return i
    return 1


def _emit_advisory_findings(res: Result, repo: Repo, lock_rel: str, rows: List[Dict]) -> None:
    if not rows:
        return
    rows.sort(key=lambda r: (_VULN_SEV_RANK.get(str(r.get("severity", "")).lower(), 5), r.get("name", "")))
    lines = repo.lines(lock_rel)
    by_line: Dict[int, List[Dict]] = {}
    for item in rows[:100]:
        ln = _lockfile_pkg_line(lines, item.get("name", ""), lock_rel)
        by_line.setdefault(ln, []).append(item)
    for ln, group in by_line.items():
        if len(group) == 1:
            g = group[0]
            detail = f": {g['title']}" if g.get("title") else ""
            msg = f"{g['name']} ({g['severity']}) range {g['range']}{detail} (validate usage)"
        else:
            head = "; ".join(
                f"{g['name']} ({g['severity']}, {g['range']}{': ' + g['title'][:60] if g.get('title') else ''})"
                for g in group[:6]
            )
            extra = f" (+{len(group) - 6} more)" if len(group) > 6 else ""
            msg = f"{len(group)} advisories: {head}{extra} (validate usage)"
        res.finding("SC-DEP-002", lock_rel, ln, msg, "medium")


def _parse_pnpm_advisories(raw: str, returncode: int) -> Tuple[Optional[List[Dict]], Dict[str, int], Optional[str]]:
    try:
        data = json.loads(raw or "{}")
    except ValueError:
        return None, {}, "pnpm audit output was not valid JSON"
    if not isinstance(data, dict):
        return None, {}, "pnpm audit output had unexpected JSON shape"
    if "advisories" not in data and "metadata" not in data:
        err = data.get("error")
        if isinstance(err, dict):
            return None, {}, str(err.get("summary") or err.get("message") or err.get("code") or "pnpm audit failed")
        if returncode != 0:
            return None, {}, "pnpm audit did not return advisory metadata"
        return [], {}, None
    rows: List[Dict] = []
    for adv in (data.get("advisories") or {}).values():
        if not isinstance(adv, dict):
            continue
        rows.append({
            "name": adv.get("module_name") or "?",
            "severity": str(adv.get("severity") or "unknown").lower(),
            "range": adv.get("vulnerable_versions") or "*",
            "title": (adv.get("title") or "").strip(),
        })
    counts = dict((data.get("metadata") or {}).get("vulnerabilities") or {})
    return rows, counts, None


@detector("deps_vulns")
def d_vulns(ctx: Ctx, res: Result) -> None:
    if not ctx.options.get("online"):
        res.status, res.reason = "blocked", "Online advisory lookup not enabled. Re-run with --online (sends dependency names/versions to OSV or the package registry) or run osv-scanner yourself and attach the output."
        return
    osv = shutil.which("osv-scanner")
    if osv:
        r = run([osv, "scan", "source", "-r", "--format", "json", ctx.repo.root], timeout=600)
        if r.returncode not in (0, 1):
            r = run([osv, "--format", "json", "-r", ctx.repo.root], timeout=600)
        try:
            data = json.loads(r.stdout or "{}")
        except ValueError:
            res.status, res.reason = "error", "osv-scanner output was not JSON: " + redact(r.stderr[-300:])
            return
        for result in data.get("results", []):
            src = os.path.relpath(result.get("source", {}).get("path", "?"), ctx.repo.root).replace(os.sep, "/")
            rows = []
            for pkg in result.get("packages", []):
                p = pkg.get("package", {})
                ids = [v.get("id") for v in pkg.get("vulnerabilities", []) if v.get("id")]
                if ids:
                    rows.append({
                        "name": f"{p.get('name')}@{p.get('version')}",
                        "severity": "advisory",
                        "range": ", ".join(ids[:5]),
                        "title": "",
                    })
            _emit_advisory_findings(res, ctx.repo, src, rows)
        res.coverage = "osv-scanner recursive source scan"
        return

    npm = shutil.which("npm")
    pnpm = shutil.which("pnpm")
    coverages: List[str] = []
    errors: List[str] = []
    artifact_runs: List[Dict] = []
    ran_npm = False
    ran_pnpm = False
    seen_pnpm_bases = set()

    for u in ctx.d["units"]:
        base = "" if u["path"] == "." else u["path"]
        cwd = os.path.join(ctx.repo.root, base) if base else ctx.repo.root
        if npm and any(l.endswith("package-lock.json") for l in u["lockfiles"]):
            r = run([npm, "audit", "--json", "--omit=dev"], cwd=cwd, timeout=300)
            ran_npm = True
            try:
                vulns = json.loads(r.stdout or "{}").get("vulnerabilities", {})
            except ValueError:
                vulns = {}
            rows = [{
                "name": name,
                "severity": str(v.get("severity") or "unknown").lower(),
                "range": v.get("range") or "*",
                "title": "",
            } for name, v in vulns.items()]
            lock_rel = (base + "/" if base else "") + "package-lock.json"
            _emit_advisory_findings(res, ctx.repo, lock_rel, rows)
            artifact_runs.append({"tool": "npm", "lockfile": lock_rel, "count": len(rows)})
        if pnpm and any(l.endswith("pnpm-lock.yaml") for l in u["lockfiles"]):
            seen_pnpm_bases.add(base)
            lock_rel = (base + "/" if base else "") + "pnpm-lock.yaml"
            r = run([pnpm, "audit", "--json", "--prod"], cwd=cwd, timeout=300)
            rows, counts, err = _parse_pnpm_advisories(r.stdout, r.returncode)
            if err:
                errors.append(f"{lock_rel}: {err}")
            else:
                ran_pnpm = True
                _emit_advisory_findings(res, ctx.repo, lock_rel, rows or [])
                artifact_runs.append({"tool": "pnpm", "lockfile": lock_rel, "counts": counts, "total": len(rows or [])})

    if pnpm and "pnpm-lock.yaml" in ctx.repo.files and "" not in seen_pnpm_bases:
        r = run([pnpm, "audit", "--json", "--prod"], cwd=ctx.repo.root, timeout=300)
        rows, counts, err = _parse_pnpm_advisories(r.stdout, r.returncode)
        if err:
            errors.append(f"pnpm-lock.yaml: {err}")
        else:
            ran_pnpm = True
            _emit_advisory_findings(res, ctx.repo, "pnpm-lock.yaml", rows or [])
            artifact_runs.append({"tool": "pnpm", "lockfile": "pnpm-lock.yaml", "counts": counts, "total": len(rows or [])})

    if ran_npm:
        coverages.append("npm audit (production dependencies) per npm unit")
    if ran_pnpm:
        coverages.append("pnpm audit (production dependencies)")
    if artifact_runs:
        res.artifacts["deps_vulns"] = artifact_runs
    if not coverages:
        if errors:
            res.status, res.reason = "blocked", "; ".join(errors)
        else:
            res.status, res.reason = "blocked", "--online given but neither osv-scanner nor a supported lockfile+tool (npm/pnpm) is available."
    else:
        res.coverage = "; ".join(coverages)


@detector("repo_hygiene")
def d_hygiene(ctx: Ctx, res: Result) -> None:
    files = set(ctx.repo.files)
    readme = next((f for f in ctx.repo.files if re.match(r"(?i)^readme(\.\w+)?$", f)), None)
    if readme:
        t = ctx.repo.read(readme) or ""
        has_run = re.search(r"(?im)^#+.*\b(install|setup|getting started|quick ?start|usage|run|development|local)\b", t)
        has_test = re.search(r"(?i)\btest", t)
        if has_run and has_test:
            res.observe("UNI-DOC-001", "README documents setup/run and testing", readme, 1, satisfies=True)
        else:
            res.finding("UNI-DOC-001", readme, 1, "README lacks " + " and ".join(x for x, ok in (("setup/run instructions", has_run), ("test instructions", has_test)) if not ok), "high")
    else:
        res.finding("UNI-DOC-001", "(repository root)", 1, "No README found", "high")
    lint_files = [f for f in files if re.search(r"(^|/)(eslint\.config\.\w+|\.eslintrc(\.\w+)?|biome\.jsonc?|ruff\.toml|\.ruff\.toml|\.flake8|\.pylintrc|\.golangci\.ya?ml|\.rubocop\.yml|\.swiftlint\.yml|detekt\.yml|analysis_options\.yaml|oxlintrc\.json)$", f)]
    if not lint_files:
        for f in files:
            if f.endswith(("pyproject.toml", "setup.cfg", "package.json")) and re.search(r"\[tool\.ruff|\[flake8\]|\[tool\.pylint|\"eslintConfig\"|\"lint\"\s*:", ctx.repo.read(f) or ""):
                lint_files.append(f)
    if lint_files:
        res.observe("UNI-LINT-001", f"Lint configuration: {', '.join(sorted(lint_files)[:4])}", sorted(lint_files)[0], 1, satisfies=True)
    else:
        res.finding("UNI-LINT-001", "(repository root)", 1, "No linter configuration found", "high")
    tsconfigs = [f for f in files if re.search(r"(^|/)tsconfig(\.[\w-]+)?\.json$", f) and not is_fixture_path(f)]
    py_typed = sum(1 for f in ctx.code_files(PY_EXT) if re.search(r"def \w+\([^)]*:\s*\w+|\)\s*->\s*\w+", ctx.repo.read(f) or ""))
    if tsconfigs:
        strict = [t for t in tsconfigs if re.search(r'"strict"\s*:\s*true', ctx.repo.read(t) or "")]
        extends = [t for t in tsconfigs if re.search(r'"extends"', ctx.repo.read(t) or "")]
        if strict:
            res.observe("UNI-TYPE-001", f"TypeScript strict mode in {', '.join(strict[:3])}", strict[0], 1, satisfies=True)
        elif extends:
            res.finding("UNI-TYPE-001", extends[0], 1, "tsconfig extends a base config; strict mode not visible (confirm in the base)", "low")
        else:
            res.finding("UNI-TYPE-001", tsconfigs[0], 1, "TypeScript strict mode is not enabled", "high")
    if py_typed >= 3:
        checker = [f for f in files if re.search(r"(^|/)(mypy\.ini|\.mypy\.ini|pyrightconfig\.json)$", f)] or \
                  [f for f in files if f.endswith(("pyproject.toml", "setup.cfg")) and re.search(r"\[tool\.mypy|\[mypy\]|\[tool\.pyright", ctx.repo.read(f) or "")]
        if checker:
            res.observe("UNI-TYPE-001", f"Python type checker configured ({checker[0]})", checker[0], 1, satisfies=True)
        else:
            res.finding("UNI-TYPE-001", "(repository root)", 1, f"{py_typed} Python files use type hints but no type checker is configured", "medium")
    if not tsconfigs and py_typed < 3:
        res.na["UNI-TYPE-001"] = "No TypeScript config and fewer than 3 type-hinted Python files; no statically typed language with optional checking detected."
    dep_cfg = [f for f in files if re.search(r"^\.github/dependabot\.ya?ml$|(^|/)renovate\.json5?$|^\.renovaterc(\.json)?$|^\.github/renovate\.json5?$", f)]
    if dep_cfg:
        res.observe("SC-DEP-004", f"Dependency update automation: {dep_cfg[0]}", dep_cfg[0], 1, satisfies=True)
    else:
        res.finding("SC-DEP-004", "(repository root)", 1, "No Dependabot/Renovate configuration found (may be configured at org level)", "medium")
    res.coverage = "README, linter, type-checker and dependency-update configuration files"


GHA_UNTRUSTED = re.compile(r"\$\{\{\s*(?:github\.event\.(?:issue\.title|issue\.body|pull_request\.title|pull_request\.body|comment\.body|review\.body|review_comment\.body|pages\.[^}]*page_name|commits\.[^}]*message|head_commit\.message|head_commit\.author\.(?:email|name)|pull_request\.head\.ref|pull_request\.head\.label|pull_request\.head\.repo\.default_branch|workflow_run\.head_branch|discussion\.(?:title|body))|github\.head_ref)\s*\}\}")


@detector("ci_actions")
def d_ci_actions(ctx: Ctx, res: Result) -> None:
    wfs = [f for f in ctx.repo.files if re.match(r"^\.github/workflows/[^/]+\.ya?ml$", f)]
    if not wfs:
        for c in ("SC-CI-001", "SC-CI-002", "SC-CI-003", "SC-CI-004"):
            res.na[c] = "No .github/workflows/*.yml files."
        return
    release_wfs: List[str] = []
    provenance_ok = False
    for f in wfs:
        lines = ctx.repo.lines(f)
        text = "\n".join(lines)
        ext_trigger = bool(re.search(r"(?m)^\s*(?:pull_request_target|issue_comment|pull_request_review_comment|workflow_run)\s*:", text) or
                           re.search(r"on:\s*\[?[^\]\n]*(?:pull_request_target|issue_comment|workflow_run)", text))
        if re.search(r"(?i)\b(?:npm publish|twine upload|gh release create|action-gh-release|docker/build-push-action|attest-build-provenance|slsa-github-generator)\b", text) or \
           re.search(r"(?m)^\s*release\s*:", text):
            release_wfs.append(f)
        if re.search(r"actions/attest-build-provenance|slsa-framework/slsa-github-generator|npm\s+publish[^\n]*--provenance|sigstore|cosign", text):
            provenance_ok = True
        in_run, run_indent = False, 0
        env_untrusted: Dict[str, int] = {}
        for i, line in enumerate(lines, 1):
            m = re.search(r"uses:\s*['\"]?([^@'\"\s]+)@([^\s'\"#]+)", line)
            if m and not m.group(1).startswith(("./", "docker://")):
                owner = m.group(1).split("/")[0]
                if not re.fullmatch(r"[0-9a-f]{40}", m.group(2)) and owner not in ("actions", "github"):
                    res.finding("SC-CI-001", f, i, f"Third-party action {m.group(1)}@{m.group(2)} is not pinned to a commit SHA", "high", line)
            if ext_trigger and GHA_UNTRUSTED.search(line) and re.match(r"^\s*([A-Z_][A-Z0-9_]*)\s*:\s*", line):
                ev_m = re.match(r"^\s*([A-Z_][A-Z0-9_]*)\s*:", line)
                if ev_m:
                    env_untrusted[ev_m.group(1)] = i
            if ext_trigger and re.search(r"(?:--yolo\b|--dangerously-skip-permissions\b|danger-full-access|Bash\(\*\))", line):
                res.finding("SC-CI-002", f, i, "Externally triggerable AI/CI step disables tool sandbox safeguards", "high", line)
            if re.search(r"\baction-tmate\b", line):
                res.finding("SC-CI-004", f, i, "Workflow includes action-tmate interactive SSH debug shell", "high", line)
            if re.search(r"^\s*runs-on:\s*self-hosted\b", line):
                res.finding("SC-CI-002", f, i, "Workflow uses self-hosted runner (verify strict repo/PR isolation)", "medium", line)
            indent = len(line) - len(line.lstrip())
            check_run_body = False
            if re.match(r"^\s*-?\s*run:\s*", line):
                in_run, run_indent = True, indent
                check_run_body = True
            elif in_run:
                if line.strip() and indent <= run_indent:
                    in_run = False
                else:
                    check_run_body = True
            if check_run_body:
                if GHA_UNTRUSTED.search(line):
                    res.finding("SC-CI-004", f, i, "Untrusted event field interpolated into a run step", "high", line)
                elif ext_trigger:
                    for ev_name in env_untrusted:
                        if re.search(rf"(?<!\")\$\{{?{re.escape(ev_name)}\}}?(?!\")|\beval\b[^#\n]*\b{re.escape(ev_name)}\b", line):
                            res.finding("SC-CI-004", f, i, f"Untrusted env intermediary '{ev_name}' expanded unquoted inside run step", "medium", line)
        if re.search(r"(?m)^\s*(?:pull_request_target|workflow_run)\s*:|on:\s*\[?[^\]\n]*(?:pull_request_target|workflow_run)", text):
            for i, line in enumerate(lines, 1):
                if re.search(r"ref:\s*\$\{\{\s*(?:github\.event\.(?:pull_request|workflow_run)\.head\.(?:sha|ref)|github\.head_ref)", line):
                    res.finding("SC-CI-002", f, i, "Privileged PR/workflow_run trigger checks out untrusted PR head", "high", line)
        if not re.search(r"(?m)^permissions\s*:", text):
            jobs = re.findall(r"(?m)^  [\w-]+:\s*$", text.split("\njobs:", 1)[-1]) if "\njobs:" in text else []
            job_perms = len(re.findall(r"(?m)^    permissions\s*:", text))
            if not jobs or job_perms < len(jobs):
                res.finding("SC-CI-003", f, 1, "No top-level permissions block (and not every job declares one)", "high")
    if release_wfs and not provenance_ok:
        res.finding("SC-PROV-002", release_wfs[0], 1, "Release/publish workflow has no signed build provenance attestation step (attest-build-provenance / --provenance / SLSA)", "medium")
    elif provenance_ok:
        res.observe("SC-PROV-002", "Build provenance / attestation configured in release workflow", release_wfs[0] if release_wfs else wfs[0], 1, satisfies=True)
    else:
        res.na["SC-PROV-002"] = "CI workflows only run build/test checks without package or artifact release publishing."
    res.coverage = f"{len(wfs)} GitHub Actions workflows"


CI_TEST_RE = re.compile(r"\b(?:python3? -m (?:unittest|pytest)|npm (?:run )?test|pnpm (?:run )?test|yarn (?:run )?test|bun test|pytest|python -m pytest|go test|cargo test|make (?:test|check)|vitest|jest|tox|nox|gradle\w* test|mvn\w* (?:test|verify)|rspec|phpunit|dart test|flutter test|turbo (?:run )?test|nx (?:run-many|affected)[^\n]*test)\b")
DEPLOY_RE = re.compile(r"(?i)\b(?:deploy|vercel|flyctl|fly deploy|kubectl apply|helm upgrade|terraform apply|aws ecs|gcloud run deploy|docker push|serverless deploy|sam deploy|netlify|wrangler (?:deploy|publish)|railway up|cdk deploy)\b")


@detector("ci_tests")
def d_ci_tests(ctx: Ctx, res: Result) -> None:
    ci_files = [f for f in ctx.repo.files if re.match(r"^\.github/workflows/|(^|/)\.gitlab-ci\.yml$|^\.circleci/|(^|/)Jenkinsfile$|(^|/)azure-pipelines\.ya?ml$|(^|/)bitbucket-pipelines\.yml$|^\.buildkite/", f)]
    if not ci_files:
        res.finding("OPS-CI-001", "(repository root)", 1, "No CI configuration found in the repository (CI may be configured elsewhere — confirm)", "medium")
    else:
        hit = None
        for f in ci_files:
            for i, line in enumerate(ctx.repo.lines(f), 1):
                if CI_TEST_RE.search(line):
                    hit = (f, i, line)
                    break
            if hit:
                break
        if hit:
            res.observe("OPS-CI-001", "CI runs a test command", hit[0], hit[1], satisfies=True, excerpt=hit[2])
        else:
            res.finding("OPS-CI-001", ci_files[0], 1, "CI configuration exists but no test command was found in it", "medium")
    deploy = None
    for f in ci_files:
        for i, line in enumerate(ctx.repo.lines(f), 1):
            if DEPLOY_RE.search(line):
                deploy = (f, i, line)
                break
        if deploy:
            break
    if deploy:
        res.observe("OPS-DEPLOY-001", "CI contains a deployment step", deploy[0], deploy[1], excerpt=deploy[2])
    elif ctx.has("deploy_config"):
        ev = ctx.d["signals"]["deploy_config"]["evidence"][0]
        res.observe("OPS-DEPLOY-001", f"Platform deployment configuration present ({ev.get('note')}); automation of deploys must be confirmed", ev.get("ref", "").split(":")[0], 1)
    else:
        res.finding("OPS-DEPLOY-001", "(repository root)", 1, "No deployment automation or platform configuration found", "low")
    res.coverage = f"{len(ci_files)} CI configuration files"


# ---------------------------------------------------------------------------
# HTTP routes, auth and webhooks
# ---------------------------------------------------------------------------
AUTH_HINT = re.compile(
    r"(?i)\b(?:auth\w*|requireAuth|isAuthenticated|ensureAuth\w*|ensureLoggedIn|protect(?:ed)?|verifyToken|verifyJWT|jwtAuth|checkJwt|"
    r"requireUser|requireLogin|login_required|jwt_required|permission_required|authenticated|passport\.authenticate|getServerSession|"
    r"currentUser|get_current_user|get_current_active_user|current_user|UseGuards|AuthGuard|withAuth|withApiAuth|clerkMiddleware|"
    r"requireSession|getSession|getUser|getCurrentUser|getUserFromRequest|throwIfNoTeamAccess|throwIfNotAllowed|extractAuthToken|"
    r"AuthInterceptor|validateSession|permission_classes|IsAuthenticated|requires_auth|guard|verifySession|"
    r"supabase\.auth|getToken|LoginRequiredMixin)\b")
ROLE_HINT = re.compile(r"(?i)\brole|isAdmin|is_admin|is_staff|is_superuser|permission|requireAdmin|adminOnly|hasRole|can\(|authorize\(|policy|Roles\(")
PUBLIC_PATH = re.compile(r"(?i)(^/?$|health|healthz|livez|readyz|ready|ping|status|version|login|signin|sign-in|signup|sign-up|register|logout|forgot|reset|verify|callback|oauth|webhook|public|docs|openapi|swagger|robots|sitemap|favicon|\.well-known|auth/)")
ROUTE_PATTERNS = [
    ("express", JS_EXT, re.compile(r"\b(?:app|router|server|api|routes?|r|v\d)\.(get|post|put|patch|delete|all)\(\s*['\"`]([^'\"`]+)['\"`]\s*(.*)")),
    ("nest", JS_EXT, re.compile(r"@(Get|Post|Put|Patch|Delete|All)\(\s*['\"]?([^'\")]*)['\"]?\s*\)")),
    ("fastapi", PY_EXT, re.compile(r"@\w+\.(get|post|put|patch|delete|api_route)\(\s*['\"]([^'\"]+)['\"](.*)")),
    ("flask", PY_EXT, re.compile(r"@\w+\.route\(\s*['\"]([^'\"]+)['\"](.*)")),
    ("go", (".go",), re.compile(r"\.(GET|POST|PUT|PATCH|DELETE|Get|Post|Put|Patch|Delete|HandleFunc)\(\s*\"([^\"]+)\"(.*)")),
]
GLOBAL_AUTH = re.compile(r"(?i)\b(?:app|router|server)\.use\(\s*(?:['\"`][^'\"`]*['\"`]\s*,\s*)?[^)]*\b(?:auth\w*|requireAuth|isAuthenticated|protect\w*|verifyToken|jwt\w*|passport\.authenticate|checkJwt|requireUser|ensureAuth\w*|session\w*)\b|APIRouter\([^)]*dependencies\s*=\s*\[[^\]]*(?:auth|user|token)|before_request|@UseGuards\(")


def _route_inventory(ctx: Ctx) -> List[Dict]:
    routes: List[Dict] = []
    for f in ctx.code_files(JS_EXT + PY_EXT + (".go",)):
        lines = ctx.repo.lines(f)
        text = "\n".join(lines)
        global_line = None
        for i, line in enumerate(lines, 1):
            if GLOBAL_AUTH.search(line):
                global_line = global_line or i
            for kind, exts, rx in ROUTE_PATTERNS:
                if not f.endswith(exts):
                    continue
                m = rx.search(line)
                if not m:
                    continue
                if kind == "flask":
                    path, rest = m.group(1), m.group(2)
                    mm = re.search(r"methods\s*=\s*\[([^\]]+)\]", rest)
                    method = ",".join(x.strip(" '\"").upper() for x in mm.group(1).split(",")) if mm else "GET"
                elif kind == "nest":
                    method, path, rest = m.group(1).upper(), m.group(2), ""
                else:
                    method, path, rest = m.group(1).upper(), m.group(2), (m.group(3) if m.lastindex and m.lastindex >= 3 else "")
                if kind == "go" and method == "HANDLEFUNC":
                    method = "ANY"
                ctx_lines = lines[max(0, i - 6):i + 6] if kind in ("fastapi", "flask", "nest") else lines[i - 1:i + 2]
                local = AUTH_HINT.search(rest + " " + " ".join(ctx_lines))
                auth = "local" if local else ("global" if global_line and global_line < i else "none")
                if kind == "nest" and re.search(r"@UseGuards\(", text):
                    auth = "local" if auth == "none" else auth
                routes.append({"file": f, "line": i, "framework": kind, "method": method, "path": path, "auth": auth,
                               "public_hint": bool(PUBLIC_PATH.search(path) or re.search(r"(?i)webhook|health|(?:^|/)(?:login|public)[^/]*$", f)), "role_check": bool(ROLE_HINT.search(" ".join(ctx_lines))),
                               "has_id_param": bool(re.search(r":\w*id\b|\{\w*id\}|<(?:\w+:)?\w*id>|\[\w*id\]", path, re.I))})
    for f in ctx.app_files():
        m = re.search(r"(?:^|/)(?:src/)?(app|pages/api)(?:/(.*?))?(?:/route|/index)?\.(?:t|j)sx?$", f)
        if not m:
            continue
        if m.group(1) == "app" and not re.search(r"(?:^|/)route\.(?:t|j)sx?$", f):
            continue
        text = ctx.repo.read(f) or ""
        methods = re.findall(r"export\s+(?:async\s+)?(?:function|const)\s+(GET|POST|PUT|PATCH|DELETE)\b", text) or (["ANY"] if m.group(1) == "pages/api" else [])
        sub = re.sub(r"\([^)]+\)/?", "", (m.group(2) or "")).strip("/")
        if sub == "route":
            sub = ""
        path = "/" + ("api/" if m.group(1) == "pages/api" else "") + sub
        for meth in methods:
            line = next((i for i, l in enumerate(text.splitlines(), 1) if re.search(rf"\b{meth}\b", l)), 1)
            routes.append({"file": f, "line": line, "framework": "next", "method": meth, "path": path,
                           "auth": "local" if AUTH_HINT.search(text) else "none", "public_hint": bool(PUBLIC_PATH.search(path)),
                           "role_check": bool(ROLE_HINT.search(text)), "has_id_param": bool(re.search(r"\[\w*id\]", path, re.I))})
    # ConnectRPC / gRPC unary & stream service RPC handlers in Go
    go_files = ctx.code_files((".go",))
    go_interceptor_auth = False
    go_public_rpcs: Set[str] = set()
    for gf in go_files:
        gtxt = ctx.repo.read(gf) or ""
        if re.search(r"connect\.WithInterceptors\([^)]*(?:Auth|ACL|Guard)", gtxt) or re.search(r"\bNewAuthInterceptor\b", gtxt):
            go_interceptor_auth = True
        for pm in re.finditer(r"""["'](/[A-Za-z0-9_.]+\.[A-Za-z0-9_]+/([A-Za-z0-9_]+))["']\s*:\s*true""", gtxt):
            go_public_rpcs.add(pm.group(2))
    for gf in go_files:
        gtxt = ctx.repo.read(gf) or ""
        if "connect.Request" not in gtxt and "pb." not in gtxt:
            continue
        for m in re.finditer(r"^func\s+\([^)]+\*(\w+)\)\s+([A-Z]\w+)\s*\(\s*\w+\s+context\.Context\s*,\s*[^)]*(?:connect\.Request|\*pb\.|\*\w+pb\.)", gtxt, re.M):
            svc, method_name = m.group(1), m.group(2)
            ln = gtxt.count("\n", 0, m.start()) + 1
            if method_name in go_public_rpcs:
                auth_st = "interceptor-public"
            elif go_interceptor_auth or AUTH_HINT.search(gtxt[m.start():m.start() + 600]):
                auth_st = "interceptor"
            else:
                auth_st = "none"
            routes.append({
                "file": gf, "line": ln, "framework": "connectrpc", "method": "RPC",
                "path": f"/{svc}/{method_name}", "auth": auth_st,
                "public_hint": bool(method_name in go_public_rpcs or PUBLIC_PATH.search(method_name)),
                "role_check": bool(ROLE_HINT.search(gtxt[m.start():m.start() + 800])),
                "has_id_param": bool(re.search(r"(?i)User|Memo|Team|Org|Token|Webhook|Setting|Resource|Id\b", method_name)),
            })
    return routes


@detector("routes")
def d_routes(ctx: Ctx, res: Result) -> None:
    routes = _route_inventory(ctx)
    mw = next((f for f in ctx.repo.files if re.match(r"^(?:src/)?(?:middleware|proxy)\.(?:t|j)s$", f)), None)
    mw_text = ctx.repo.read(mw) if mw else ""
    res.artifacts["routes"] = routes
    if not routes:
        if not ctx.strong("http_server"):
            for c in ("BE-AUTH-001", "BE-AUTHZ-001", "FS-AUTH-001"):
                res.na[c] = "No HTTP route definitions or server framework usage found."
        res.coverage = "route patterns: Express/Koa/Fastify/Hono, NestJS, FastAPI, Flask, Go routers, Next.js route handlers"
    any_auth_in_repo = ctx.has("auth") or any(r["auth"] != "none" for r in routes)
    reported = 0
    for r in routes:
        if mw and r["framework"] == "next" and r["auth"] == "none" and AUTH_HINT.search(mw_text or ""):
            r["auth"] = "middleware?"
            res.observe("BE-AUTH-001", f"{r['method']} {r['path']} may be covered by {mw} (confirm matcher covers this path)", r["file"], r["line"])
            continue
        if r["auth"] == "none" and not r["public_hint"]:
            mutating = r["method"] in ("POST", "PUT", "PATCH", "DELETE", "ANY", "ALL")
            conf = "medium" if mutating and any_auth_in_repo else "low"
            note = "" if any_auth_in_repo else " (no authentication mechanism found anywhere in the repository; may be intentionally public/internal — ask)"
            if reported < 40:
                res.finding("BE-AUTH-001", r["file"], r["line"], f"{r['method']} {r['path']} has no visible authentication{note}", conf)
            reported += 1
        elif r["auth"] != "none":
            res.observe("BE-AUTH-001", f"{r['method']} {r['path']}: auth {r['auth']}", r["file"], r["line"])
        if r["has_id_param"]:
            res.observe("BE-AUTHZ-001", f"Review ownership check: {r['method']} {r['path']}", r["file"], r["line"])
        if re.search(r"(?i)admin|staff|internal|manage", r["path"]) and not r["role_check"]:
            res.finding("BE-AUTHZ-002", r["file"], r["line"], f"{r['method']} {r['path']} looks privileged but no role/permission check is visible", "medium")
    if reported > 40:
        res.observe("BE-AUTH-001", f"{reported - 40} more routes without visible authentication (see artifacts.routes)")
    actions = 0
    for f in ctx.code_files(JS_EXT):
        text = ctx.repo.read(f) or ""
        if re.search(r"(?:^|/)(?:pages/api|app/api|routes?|controllers?|endpoints?|handlers?)/|/route\.(?:t|j)s$", f):
            flines = text.splitlines()
            for i, line in enumerate(flines):
                if line.strip().startswith(("//", "*")):
                    continue
                if re.search(r"\bres\.status\(\s*40[0134]\s*\)\.(?:json|send|end)\(", line):
                    prev_nonempty = next((flines[k].strip() for k in range(i - 1, max(-1, i - 3), -1) if flines[k].strip()), "")
                    if re.search(r"\breturn\b|\bthrow\b", line) or prev_nonempty.endswith("return (") or prev_nonempty == "return":
                        continue
                    stmt_lines = statement(flines, i, 6).splitlines()
                    end_idx = i + len(stmt_lines) - 1
                    if end_idx + 1 < len(flines):
                        rem = [
                            flines[k].strip()
                            for k in range(end_idx + 1, min(len(flines), end_idx + 6))
                            if flines[k].strip() and not flines[k].strip().startswith("//")
                        ]
                        nxt = rem[0] if rem else ""
                        if nxt == "}" and len(rem) > 1 and not re.match(r"^(?:else\b|\}|return\b|throw\b|catch\b|finally\b)", rem[1]):
                            nxt = rem[1]
                        if nxt and not re.match(r"^(?:\}|else\b|return\b|throw\b|break;|case\b|default:|catch\b|finally\b)", nxt):
                            res.finding("BE-AUTHZ-001", f, i + 1, "Response sent via res.status(4xx) without early return; subsequent handler logic may still execute", "medium", line)
        if re.search(r"^\s*['\"]use server['\"]", text, re.M):
            actions += 1
            if re.search(r"export\s+async\s+function", text) and not AUTH_HINT.search(text):
                res.finding("FS-AUTH-001", f, 1, "Server actions without any visible session/auth check", "medium")
                if re.search(r"\b(?:prisma|db|stripe|s3|fetch|create|update|delete|insert|revalidatePath)\b", text):
                    fn_m = re.search(r"export\s+(?:async\s+)?function\s+(\w+)", text)
                    ln = text.count("\n", 0, fn_m.start()) + 1 if fn_m else 1
                    fn_name = fn_m.group(1) if fn_m else "action"
                    res.finding("BE-ACT-001", f, ln, f"Server Action '{fn_name}' mutates state with no visible session/auth check inside module", "high")
            else:
                res.observe("FS-AUTH-001", "Server action file with auth check", f, 1)
                res.observe("BE-ACT-001", "Server Actions module invokes authentication guard", f, 1)
    if not actions and not any(r["framework"] == "next" for r in routes):
        res.na["FS-AUTH-001"] = "No server actions ('use server') or framework route handlers found."
    res.coverage = f"{len(routes)} routes inventoried; {actions} server-action files; heuristics recognise common auth middleware/decorators/guards"


@detector("webhooks")
def d_webhooks(ctx: Ctx, res: Result) -> None:
    verify = re.compile(r"constructEvent(?:Async)?|webhooks?\.verify|verify_?[Ss]ignature|validateWebhookSignature|validate_webhook_signature|Webhook\.construct_event|"
                        r"svix|createHmac|hmac\.new|compare_digest|timingSafeEqual|verifyWebhook|validate_request|X-Hub-Signature|x-hub-signature-256|"
                        r"Webhook\([^)]*\)\.verify|verifyHeader|WebhookSignature", re.I)
    routes = ctx.result("routes").artifacts.get("routes", [])
    files = {r["file"] for r in routes if re.search(r"(?i)webhook", r["path"]) or (re.search(r"(?i)webhook", r["file"]) and r["method"] in ("POST", "ANY", "ALL"))}
    non_ui_webhook_exts = (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts") + PY_EXT + (".go", ".rb", ".php")
    for f in ctx.code_files(non_ui_webhook_exts):
        if re.search(r"(?i)(?:^|/)(?:ui|components|icons?|modals?|sheets?|views|lib|utils?|helpers?|types?|schemas?|seeds?)/|(?:converters?|serializers?|types?|schemas?|errors?|constants?)\.", f):
            continue
        if re.search(r"(?i)webhook", f) and re.search(r"(?m)^\s*(?:export\s+(?:async\s+)?function\s+(?:POST|PUT|PATCH|handler|\w*webhook)|(?:async\s+)?def\s+\w*webhook|router\.post|app\.post|func\s+\w*Webhook)", ctx.repo.read(f) or ""):
            files.add(f)
    if not files:
        res.na["BE-WEBHOOK-001"] = "No webhook handler files or webhook route paths found."
        res.na["BE-WEBHOOK-002"] = res.na["BE-WEBHOOK-001"]
    for f in sorted(files):
        text = ctx.repo.read(f) or ""
        lines = text.splitlines()
        line = next((i for i, l in enumerate(lines, 1) if re.search(r"(?i)webhook", l)), 1)
        m = verify.search(text)
        if m:
            sig_line = text.count("\n", 0, m.start()) + 1
            m_plat = re.search(r"process\.env\.VERCEL\s*!==\s*['\"]1['\"]", text)
            if m_plat:
                plat_line = text.count("\n", 0, m_plat.start()) + 1
                res.finding("BE-WEBHOOK-001", f, plat_line, "Webhook signature verification bypassed when VERCEL !== '1' (fails open in self-hosted production)", "medium")
            else:
                res.observe("BE-WEBHOOK-001", f"Signature verification call ({m.group(0)})", f, sig_line)
            if re.search(r"constructEvent\([^)]*(?:tolerance\s*:\s*0|tolerance\s*:\s*Infinity)", text) or \
               (re.search(r"createHmac|hmac\.new", m.group(0), re.I) and not re.search(r"(?i)(?:timestamp|t=|tolerance|skew|replay|max_age|window)", text)):
                res.finding("PAY-TIME-001", f, sig_line, "Webhook HMAC verification lacks replay timestamp tolerance window", "medium")
            else:
                res.observe("PAY-TIME-001", "Webhook signature verification includes timestamp validation", f, sig_line, satisfies=True)
        else:
            money = re.search(r"payment_intent|checkout\.session|charge\.|invoice\.|order\.paid|payment\.captured|subscription", text)
            res.finding("BE-WEBHOOK-001", f, line, "Webhook handler without visible signature verification" + (" (handles payment events)" if money else ""),
                        "high" if money else "medium", severity="blocker" if money else None)
            if money:
                res.finding("PAY-TIME-001", f, line, "Payment webhook handler lacks signature and replay timestamp verification", "high")
        if re.search(r"express\.json\(\)", text) and not re.search(r"express\.raw\(|verify\s*:", text):
            res.finding("BE-WEBHOOK-001", f, line, "Webhook file calls express.json() without rawBody preservation (constructEvent requires raw bytes)", "medium")
        if re.search(r"(?i)event\.id|event_id|eventId|processed_?events|idempoten|already.?processed", text):
            res.observe("BE-WEBHOOK-002", "Event-id/idempotency handling present", f, line)
        else:
            res.finding("BE-WEBHOOK-002", f, line, "No event-id dedupe or idempotency handling visible in webhook handler", "low")
        if "checkout.session.completed" in text and "async_payment_succeeded" not in text and "payment_status" not in text:
            res.finding("PAY-STATE-001", f, line, "Checkout webhook handles checkout.session.completed without payment_status or async_payment_succeeded check", "medium")
    res.coverage = f"{len(files)} webhook handler files"


# ---------------------------------------------------------------------------
# Data access, payments, schema, migrations
# ---------------------------------------------------------------------------
HANDLER_PATH = re.compile(r"(?i)(route|controller|handler|api/|views?\.py|resolvers?|endpoints?|server|app\.(?:t|j)s|pages/)")


@detector("queries")
def d_queries(ctx: Ctx, res: Result) -> None:
    files = [f for f in ctx.code_files(JS_EXT + PY_EXT)]
    n = 0
    for f in files:
        lines = ctx.repo.lines(f)
        handler = bool(HANDLER_PATH.search(f))
        for i, line in enumerate(lines):
            if re.search(r"\.findMany\(", line):
                n += 1
                stmt = statement(lines, i, 15)
                if not re.search(r"\btake\s*:", stmt) and handler:
                    res.finding("BE-PAGE-001", f, i + 1, "findMany without take/limit in a request path", "low", line)
            elif re.search(r"\.(?:findAll|find)\(\s*(?:\{[^}]*\})?\s*\)\s*;?\s*$", line) and handler and not re.search(r"\.limit\(|limit\s*:", "\n".join(lines[i:i + 3])):
                n += 1
                res.finding("BE-PAGE-001", f, i + 1, "Collection query without a limit in a request path", "low", line)
            elif f.endswith(".py") and handler and re.search(r"\.objects\.all\(\)|\.query\.all\(\)|\)\.all\(\)\s*$", line) and not re.search(r"paginat|\[:\s*\d+\]|limit", "\n".join(lines[max(0, i - 3):i + 3]), re.I):
                n += 1
                res.finding("BE-PAGE-001", f, i + 1, "Unbounded .all() in a request path", "low", line)
            if re.search(r"^\s*for\s*(?:\(|\w+\s+in\b)|\.(?:map|forEach)\(\s*async", line):
                body = "\n".join(lines[i + 1:i + 5]) if not re.search(r"\.(?:map|forEach)\(\s*async", line) else "\n".join(lines[i:i + 4])
                if re.search(r"await\s+[\w.]*\.(?:findUnique|findFirst|findOne|findById|findByPk|query|get|count|aggregate)\(|\.objects\.get\(|session\.get\(|\.query\([^)]*\)\.filter", body):
                    res.finding("DATA-QUERY-001", f, i + 1, "Database query inside a loop (possible N+1)", "low", line)
            # Detect read-modify-write concurrency races on balances, stock, credits, quotas
            if re.search(r"(?:balance|credits?|stock|inventory|quota)\s*[-+]=", line, re.I) or \
               re.search(r"new_?(?:balance|credits?|stock|quota)\s*=", line, re.I):
                win = "\n".join(lines[max(0, i - 6):min(len(lines), i + 6)])
                if re.search(r"\.(?:findUnique|findFirst|objects\.get|SELECT)\b", win, re.I) and \
                   not re.search(r"FOR UPDATE|increment|decrement|with_for_update|\$transaction", win, re.I):
                    res.finding("DATA-RACE-001", f, i + 1, "Potential read-modify-write race on balance/stock without row lock or atomic update", "low", line)
            # Detect DB connection pool setup without explicit max cap or timeout
            if re.search(r"\b(?:new\s+Pool|createPool|create_engine|create_async_engine)\s*\(", line):
                stmt = statement(lines, i, 8)
                if not re.search(r"sqlite", stmt, re.I):
                    if not re.search(r"\b(?:max|pool_size|connectionLimit|maxPoolSize)\s*[:=]", stmt):
                        res.finding("DATA-VAC-001", f, i + 1, "Database engine/pool created without explicit max pool_size limit", "medium", line)
                    elif not re.search(r"statement_timeout|idleTimeout|pool_timeout|connect_args", stmt):
                        res.finding("DATA-VAC-001", f, i + 1, "Database pool configured without statement/idle execution timeout", "low", line)
                    else:
                        res.observe("DATA-VAC-001", "Database connection pool bounded with explicit size and timeout", f, i + 1, satisfies=True)
    if not ctx.has("database"):
        res.na["BE-PAGE-001"] = "No database usage found."
        res.na["DATA-QUERY-001"] = res.na["BE-PAGE-001"]
        res.na["DATA-RACE-001"] = res.na["BE-PAGE-001"]
        res.na["DATA-VAC-001"] = res.na["BE-PAGE-001"]
    sql_files = [x for x in ctx.app_files() if x.endswith(".sql")]
    for f in sql_files:
        sql_lines = ctx.repo.lines(f)
        for i, line in enumerate(sql_lines, 1):
            if re.search(r"\bauth\.uid\s*\(", line, re.I) and not re.search(r"\(\s*select\s+auth\.uid\s*\(", line, re.I):
                win_pre = "\n".join(sql_lines[max(0, i - 4):i])
                if re.search(r"CREATE\s+POLICY|USING\s*\(|WITH\s+CHECK", win_pre, re.I):
                    res.finding("DATA-QUERY-001", f, i, "PostgreSQL RLS policy calls auth.uid() per row without (select auth.uid()) initPlan caching", "medium", line)
    res.coverage = f"{len(files) + len(sql_files)} source/sql files; {n} collection queries examined"


@detector("http_timeouts")
def d_timeouts(ctx: Ctx, res: Result) -> None:
    calls = 0
    axios_create_timeout = any(re.search(r"axios\.create\(\s*\{[^}]*timeout", ctx.repo.read(f) or "", re.S) for f in ctx.code_files(JS_EXT))
    for f in ctx.code_files(JS_EXT + PY_EXT + (".go",)):
        if f.endswith((".jsx", ".tsx")) or re.search(r"(?i)(^|/)(components|hooks|client|public|static)/", f):
            continue  # browser code: user-facing timeouts are a UX concern, not BE-TIMEOUT
        lines = ctx.repo.lines(f)
        for i, line in enumerate(lines):
            if f.endswith(".py") and re.search(r"\brequests\.(?:get|post|put|patch|delete|head|request)\(", line):
                calls += 1
                if "timeout" not in statement(lines, i, 8):
                    res.finding("BE-TIMEOUT-001", f, i + 1, "requests call without timeout (requests never times out by default)", "high", line)
            elif f.endswith(JS_EXT) and re.search(r"(?<![\w.])fetch\(", line):
                calls += 1
                if not re.search(r"signal|timeout", statement(lines, i, 10)):
                    res.finding("BE-TIMEOUT-001", f, i + 1, "server-side fetch without AbortSignal/timeout", "low", line)
            elif f.endswith(JS_EXT) and re.search(r"\baxios\.(?:get|post|put|patch|delete|request)\(", line) and not axios_create_timeout:
                calls += 1
                if "timeout" not in statement(lines, i, 10):
                    res.finding("BE-TIMEOUT-001", f, i + 1, "axios call without timeout (default is none)", "medium", line)
            elif f.endswith(".go") and re.search(r"http\.(?:Get|Post|Head)\(|&http\.Client\{\s*\}|http\.DefaultClient", line):
                calls += 1
                res.finding("BE-TIMEOUT-001", f, i + 1, "Go default HTTP client has no timeout", "high", line)
            elif f.endswith(".go") and re.search(r"\bio\.ReadAll\(\s*resp\.Body\s*\)", line):
                calls += 1
                res.finding("BE-TIMEOUT-001", f, i + 1, "Unbounded io.ReadAll(resp.Body) without io.LimitReader risks memory exhaustion", "medium", line)
    if calls == 0:
        res.observe("BE-TIMEOUT-001", "No raw HTTP client calls found; SDK clients (payments, LLM, cloud) need their timeouts reviewed")
    res.coverage = f"{calls} outbound HTTP call sites in server-side code"


@detector("payments")
def d_payments(ctx: Ctx, res: Result) -> None:
    create_rx = re.compile(r"\.(?:paymentIntents|charges|refunds|payouts|transfers|subscriptions|invoices|checkout\.sessions|setupIntents)\.create\(|"
                           r"stripe\.(?:PaymentIntent|Charge|Refund|Payout|Transfer|Subscription|Invoice|checkout\.Session|SetupIntent)\.create\(|"
                           r"\.payments\.refund\(|\.orders\.create\(|OrdersCreateRequest\(|\.payments\.capture\(")
    card_rx = re.compile(r"(?i)\b(?:card_?number|cardNumber|cc_?num(?:ber)?|credit_?card_?number|cvv2?|card_?cvc|cvc_?code|security_?code)\b")
    sites = 0
    for f in ctx.code_files(JS_EXT + PY_EXT + (".rb", ".php", ".go")):
        lines = ctx.repo.lines(f)
        text = "\n".join(lines)
        for i, line in enumerate(lines):
            if create_rx.search(line):
                sites += 1
                stmt = statement(lines, i, 25)
                if not re.search(r"(?i)idempotency[_-]?key|Idempotency-Key", stmt):
                    res.finding("PAY-IDEMP-001", f, i + 1, "Money-moving provider call without an idempotency key", "medium", line)
                elif re.search(r"(?i)idempotency[_-]?key\s*[:=]\s*(?:uuid|randomUUID|crypto\.random|uuid4|nanoid)\(", stmt):
                    res.finding("PAY-IDEMP-001", f, i + 1, "Idempotency key is freshly random per call (retries will not dedupe)", "medium", line)
                if re.search(r"(?:amount|unit_amount|price)\s*[:=]\s*(?:req(?:uest)?\.(?:body|json|data|query)|body\.|data\[['\"](?:amount|price))", stmt):
                    res.finding("PAY-AMOUNT-001", f, i + 1, "Charge amount taken directly from the client request", "high", line, severity="blocker")
                elif re.search(r"(?:const|let|var)\s*\{[^}]*\bamount\b[^}]*\}\s*=\s*req\.body|amount\s*=\s*request\.(?:json|data|POST)\[", text):
                    res.finding("PAY-AMOUNT-001", f, i + 1, "Amount read from the request body in a file that creates charges (confirm it is not charged as-is)", "medium", line)
        for i, line in enumerate(lines, 1):
            if card_rx.search(line) and not re.search(r"(?i)last_?4|brand|exp_|Element|placeholder|stripe\.js|mask", line):
                res.finding("PAY-SEC-001", f, i, "Raw card data field handled by application code", "medium", line)
            if re.search(r"^\s*stripe\.api_key\s*=", line):
                res.finding("PAY-SEC-001", f, i, "Deprecated global stripe.api_key mutation (prefer explicit StripeClient instance)", "low", line)
    for f in ctx.code_files(JS_EXT + PY_EXT):
        if re.search(r"(?i)payment|billing|checkout|invoice|refund|ledger|price|fee|tax", f):
            for i, line in enumerate(ctx.repo.lines(f), 1):
                if re.search(r"(?:parseFloat|Number\([^)]*\)\.toFixed|float\()\s*(?:[\w.\[\]'\"]*(?:amount|price|total|fee|tax|balance))", line, re.I):
                    res.finding("PAY-PREC-001", f, i, "Floating-point parsing/rounding used in billing arithmetic (prefer integer minor units or Decimal)", "medium", line)
    res.coverage = f"{sites} money-moving provider call sites"
    if not ctx.has("payments"):
        for c in ("PAY-IDEMP-001", "PAY-AMOUNT-001", "PAY-SEC-001", "PAY-PREC-001"):
            res.na[c] = "No payment SDKs, provider API hosts or provider env-vars found."


MONEY_NAME = r"[\"`]?\w*(?:price|amount|total|balance|cost|fee|subtotal|tax|payout|refund|revenue|budget|salary|wage|discount|credit|debit)\w*[\"`]?"


@detector("schema")
def d_schema(ctx: Ctx, res: Result) -> None:
    files = [
        f for f in ctx.app_files()
        if f.endswith((".prisma", ".sql", ".py", ".ts", ".js", ".rb", ".go"))
        and (f.endswith((".prisma", ".sql")) or re.search(r"models?\.py$|/models/|entities/|schema\.(?:t|j)s$|/db/", f))
    ]
    rules = [
        (re.compile(rf"(?i)^\s*{MONEY_NAME}\s+Float\b"), "Prisma Float used for money"),
        (re.compile(rf"(?i)\b{MONEY_NAME}\s+(?:float|double(?:\s+precision)?|real)\b"), "SQL floating type used for money"),
        (re.compile(rf"(?i)\b{MONEY_NAME}\s*=\s*models\.FloatField"), "Django FloatField used for money"),
        (re.compile(rf"(?i)\b{MONEY_NAME}\s*(?::\s*Mapped\[float\])?\s*=\s*(?:Column|mapped_column|db\.Column)\(\s*(?:sa\.|db\.)?Float"), "SQLAlchemy Float used for money"),
        (re.compile(rf"(?i)\b{MONEY_NAME}\s*:\s*(?:real|doublePrecision)\("), "Drizzle floating type used for money"),
    ]
    for f in files:
        for i, line in enumerate(ctx.repo.lines(f), 1):
            for rx, msg in rules:
                if rx.search(line):
                    res.finding("DATA-SCHEMA-002", f, i, msg, "high", line)
                    res.finding("PAY-MONEY-001", f, i, msg, "high", line)
    for f in [x for x in files if x.endswith("schema.prisma")]:
        text = ctx.repo.read(f) or ""
        for model in re.finditer(r"model\s+(\w+)\s*\{(.*?)\n\}", text, re.S):
            body = model.group(2)
            for rel in re.finditer(r"@relation\([^)]*fields:\s*\[([\w\s,]+)\]", body):
                cols = [c.strip() for c in rel.group(1).split(",")]
                indexed = re.search(r"@@(?:index|unique|id)\(\s*\[\s*" + re.escape(cols[0]) + r"\b", body) or \
                          re.search(r"^\s*" + re.escape(cols[0]) + r"\s+\w+.*@(?:unique|id)\b", body, re.M)
                if not indexed:
                    line = text.count("\n", 0, model.start(2) + rel.start()) + 1
                    res.finding("DATA-IDX-001", f, line, f"Relation field {model.group(1)}.{cols[0]} has no index", "low")
    for f in [x for x in files if x.endswith(".sql")]:
        sql_lines = ctx.repo.lines(f)
        for i, line in enumerate(sql_lines, 1):
            if re.search(r"\bSECURITY\s+DEFINER\b", line, re.I):
                win_post = "\n".join(sql_lines[max(0, i - 2):min(len(sql_lines), i + 12)])
                if not re.search(r"SET\s+search_path\s*=", win_post, re.I):
                    res.finding("SEC-MT-001", f, i, "PostgreSQL SECURITY DEFINER function omits explicit SET search_path = ''", "high", line)
    for f in ctx.code_files(JS_EXT + PY_EXT):
        flines = ctx.repo.lines(f)
        ftxt = "\n".join(flines)
        if f.endswith(JS_EXT) and "prisma." in ftxt:
            for i, line in enumerate(flines):
                if re.search(r"\bprisma\.\w+\.(?:findFirst|findUnique|findMany|updateMany|deleteMany|count)\s*\(", line):
                    stmt = statement(flines, i, 10)
                    if re.search(r"\b(?:teamId|orgId|organizationId|tenantId|workspaceId|userId)\s*:\s*(?:session|req\.user|user|ctx)\?\.", stmt):
                        guard_ctx = "\n".join(flines[max(0, i - 6):i + 1])
                        if not re.search(r"\bif\s*\(\s*!.*(?:teamId|orgId|organizationId|tenantId|workspaceId|session\?\.user)", guard_ctx):
                            res.finding("SEC-MT-001", f, i + 1, "Prisma where filter receives optional-chained tenant/user field (undefined widens scope if unguarded)", "medium", line)
        for i, line in enumerate(flines, 1):
            if re.search(rf"(?i)parseFloat\(\s*[\w.]*(?:price|amount|total)|float\(\s*[\w.\[\]'\"]*(?:price|amount|total)", line):
                res.finding("PAY-MONEY-001", f, i, "Money parsed as floating point", "low", line)
    if not ctx.has("database"):
        res.na["DATA-SCHEMA-002"] = "No database usage found."
        res.na["DATA-IDX-001"] = res.na["DATA-SCHEMA-002"]
    res.coverage = f"{len(files)} schema/model/migration files"


MIG_SQL_RULES = [
    (r"(?i)\bDROP\s+TABLE\b", "DATA-MIG-001", "high", "DROP TABLE (irreversible data loss)", "blocker"),
    (r"(?i)\bDROP\s+COLUMN\b", "DATA-MIG-001", "high", "DROP COLUMN (data loss; breaks code still reading it)", None),
    (r"(?i)\bRENAME\s+(?:COLUMN|TO)\b", "DATA-MIG-001", "high", "RENAME breaks running code during rollout (use expand/contract)", None),
    (r"(?i)\bALTER\s+COLUMN\s+\S+\s+(?:SET\s+DATA\s+)?TYPE\b", "DATA-MIG-001", "high", "Column type change (rewrite/lock, possible data loss)", None),
    (r"(?i)\bSET\s+NOT\s+NULL\b", "DATA-MIG-001", "medium", "SET NOT NULL fails on existing nulls and scans the table", None),
    (r"(?i)\bADD\s+COLUMN\b(?![^;]*\bDEFAULT\b)[^;]*\bNOT\s+NULL\b", "DATA-MIG-001", "high", "ADD COLUMN NOT NULL without DEFAULT fails on non-empty tables", None),
    (r"(?i)\bTRUNCATE\b", "DATA-MIG-001", "high", "TRUNCATE in a migration", "blocker"),
    (r"(?i)\bDELETE\s+FROM\s+[\w.\"]+\s*;", "DATA-MIG-001", "high", "DELETE without WHERE in a migration", "blocker"),
    (r"(?i)\bCREATE\s+(?:UNIQUE\s+)?INDEX\s+(?!CONCURRENTLY)", "DATA-MIG-002", "low", "CREATE INDEX without CONCURRENTLY blocks writes on large existing tables", None),
    (r"(?i)\bADD\s+CONSTRAINT\b[^;]*\bFOREIGN\s+KEY\b(?![^;]*NOT\s+VALID)", "DATA-MIG-002", "low", "Foreign key added without NOT VALID (validates under lock)", None),
]
MIG_CODE_RULES = [
    (r"op\.drop_table\(|migrations\.DeleteModel\(|drop_table\b", "DATA-MIG-001", "high", "Table dropped in migration", "blocker"),
    (r"op\.drop_column\(|migrations\.RemoveField\(|remove_column\b", "DATA-MIG-001", "high", "Column dropped in migration", None),
    (r"op\.alter_column\([^)]*(?:type_|new_column_name)|migrations\.RenameField\(|migrations\.AlterField\(|rename_column\b|change_column\b|op\.rename_table\(", "DATA-MIG-001", "medium", "Column/table altered or renamed (check rollout compatibility)", None),
    (r"op\.add_column\([^)]*nullable\s*=\s*False(?![^)]*server_default)", "DATA-MIG-001", "high", "NOT NULL column added without server_default", None),
    (r"op\.create_index\((?![^)]*postgresql_concurrently)", "DATA-MIG-002", "low", "Index created without postgresql_concurrently=True", None),
]


@detector("migrations")
def d_migrations(ctx: Ctx, res: Result) -> None:
    from .discover import MIGRATION_PATH_RE
    migs = [f for f in ctx.app_files() if (MIGRATION_PATH_RE.search(f) or re.search(r"/migrations/\d{4}_[^/]+\.py$", f))]
    only = set(ctx.options.get("changed_files") or [])
    if only:
        migs = [m for m in migs if m in only]
    for f in migs:
        text = ctx.repo.read(f) or ""
        created = {t.lower().strip('"') for t in re.findall(r"(?i)CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"]+)", text)}
        rules = MIG_SQL_RULES if f.endswith(".sql") else MIG_CODE_RULES
        in_down = False
        for i, line in enumerate(text.splitlines(), 1):
            top_def = re.match(r"^(?:async\s+)?def\s+(\w+)|^class\s", line)
            if top_def:
                in_down = bool(top_def.group(1) and top_def.group(1) in ("downgrade", "down"))  # rollback paths are expected to undo the upgrade
            if in_down or line.strip().startswith(("--", "#")):
                continue
            for pat, check, conf, msg, sev in rules:
                if re.search(pat, line):
                    if check == "DATA-MIG-002":
                        tbl = re.search(r"(?i)\bON\s+([\w.\"]+)|ALTER\s+TABLE\s+([\w.\"]+)", line)
                        name = (tbl.group(1) or tbl.group(2)).lower().strip('"') if tbl else None
                        if name and name in created:
                            continue  # index on a table created in the same migration is harmless
                    res.finding(check, f, i, msg, conf, line, severity=sev)
    for f in [m for m in migs if m.endswith(".sql")]:
        text = ctx.repo.read(f) or ""
        created = {t.lower().strip('"') for t in re.findall(r"(?i)CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"]+)", text)}
        altered = [(m.group(1).lower().strip('"'), text.count("\n", 0, m.start()) + 1) for m in re.finditer(r"(?i)ALTER\s+TABLE\s+(?:ONLY\s+)?(?:IF\s+EXISTS\s+)?([\w.\"]+)", text)]
        existing = [(t, ln) for t, ln in altered if t not in created]
        if existing and not re.search(r"(?i)lock_timeout", text):
            res.finding("DATA-MIG-005", f, existing[0][1], f"ALTER TABLE {existing[0][0]} without lock_timeout (confirm runner sets it)", "low")
    if migs:
        res.observe("DATA-MIG-003", f"{len(migs)} versioned migration files (e.g. {migs[0]})", migs[0], 1, satisfies=True)
    elif ctx.strong("database"):
        orms = [t["label"] for u in ctx.d["units"] for t in u["technologies"].get("orm", []) + u["technologies"].get("query_builder", [])]
        if orms and all(o in ("Mongoose",) for o in orms):
            res.na["DATA-MIG-003"] = "Only schemaless document stores (Mongoose) detected."
        else:
            res.finding("DATA-MIG-003", "(repository root)", 1, "Database in use but no versioned migration files found", "medium")
        for u in ctx.d["units"]:
            pkg = (u["path"] + "/" if u["path"] != "." else "") + "package.json"
            if re.search(r"prisma db push", ctx.repo.read(pkg) or ""):
                res.finding("DATA-MIG-003", pkg, 1, "Schema applied with `prisma db push` (unversioned)", "high")
    else:
        for c in ("DATA-MIG-001", "DATA-MIG-002", "DATA-MIG-003"):
            res.na[c] = "No migration files and no database usage found."
    res.coverage = f"{len(migs)} migration files" + (" (changed files only)" if only else "")


# ---------------------------------------------------------------------------
# Infrastructure
# ---------------------------------------------------------------------------
@detector("docker")
def d_docker(ctx: Ctx, res: Result) -> None:
    dfs = [f for f in ctx.repo.files if is_containerfile_path(f) and not is_fixture_path(f)]
    if not dfs:
        for c in ("INF-CTR-001", "INF-CTR-002", "INF-CTR-003", "INF-CTR-004"):
            res.na[c] = "No Dockerfile/Containerfile found."
        return
    for f in dfs:
        lines = ctx.repo.lines(f)
        stages = [i for i, l in enumerate(lines) if re.match(r"(?i)^\s*FROM\s", l)]
        aliases = {m.group(1).lower() for l in lines for m in [re.search(r"(?i)^\s*FROM\s+\S+\s+AS\s+(\S+)", l)] if m}
        for i in stages:
            img = lines[i].split()[1] if len(lines[i].split()) > 1 else ""
            if img.startswith("--"):
                img = next((t for t in lines[i].split()[1:] if not t.startswith("--")), "")
            if img.lower() in aliases or img == "scratch" or "$" in img:
                continue
            if "@sha256:" not in img and (img.endswith(":latest") or ":" not in img.split("/")[-1]):
                res.finding("INF-CTR-002", f, i + 1, f"Base image '{img}' is not pinned to a version", "high", lines[i])
        final = stages[-1] if stages else 0
        final_img = lines[final].split()[1] if stages and len(lines[final].split()) > 1 else ""
        users = [(i, l) for i, l in enumerate(lines) if i > final and re.match(r"(?i)^\s*USER\s", l)]
        if users and not re.match(r"(?i)^\s*USER\s+(?:root|0)(?::\S+)?\s*$", users[-1][1]):
            res.observe("INF-CTR-001", f"Final stage runs as '{users[-1][1].split()[1]}'", f, users[-1][0] + 1, satisfies=True)
        elif "nonroot" in final_img or re.search(r"chainguard|distroless.*:nonroot", final_img):
            res.observe("INF-CTR-001", f"Base image {final_img} defaults to non-root", f, final + 1, satisfies=True)
        else:
            res.finding("INF-CTR-001", f, (users[-1][0] + 1) if users else final + 1, "Final stage runs as root (no non-root USER)", "high")
        for i, l in enumerate(lines, 1):
            if re.match(r"(?i)^\s*(?:ENV|ARG)\s+\w*(?:SECRET|PASSWORD|PASSWD|TOKEN|API_?KEY|PRIVATE_?KEY|ACCESS_?KEY)\w*", l):
                has_value = re.search(r"[=\s]\s*\S+\s*$", l.split(None, 2)[-1] if len(l.split()) > 2 else "") or "=" in l
                res.finding("INF-CTR-003", f, i, "Secret-like build arg/env " + ("with a value baked into the image" if has_value else "(build args are visible in image history; use --mount=type=secret)"),
                            "high" if has_value else "medium", l)
            if re.match(r"(?i)^\s*(?:COPY|ADD)\s+.*\.env\b", l) and ".env.example" not in l:
                res.finding("INF-CTR-003", f, i, ".env file copied into the image", "high", l)
        if any(re.match(r"(?i)^\s*(?:COPY|ADD)\s+(?:--\S+\s+)*\.\s", l) for l in lines):
            d = str(Path(f).parent).replace(".", "") if str(Path(f).parent) != "." else ""
            ign = ctx.repo.read((d + "/" if d else "") + ".dockerignore") or ctx.repo.read(".dockerignore")
            if ign is None:
                res.finding("INF-CTR-004", f, 1, "COPY . without a .dockerignore (sends .git/.env into the build context)", "high",
                            severity="major" if any(Path(x).name.startswith(".env") for x in ctx.repo.files) else None)
            elif not re.search(r"(?m)^\s*\*?\*?/?\.env", ign):
                res.finding("INF-CTR-004", f, 1, ".dockerignore does not exclude .env files", "medium")
            else:
                res.observe("INF-CTR-004", ".dockerignore excludes .env", f, 1, satisfies=True)
        else:
            res.observe("INF-CTR-004", "No whole-context COPY; .dockerignore not required", f, 1, satisfies=True)
    compose_files = [
        f for f in ctx.repo.files
        if re.search(r"(?:^|/)(?:docker-compose|compose)[^/]*\.ya?ml$", f, re.I) and not is_fixture_path(f)
    ]
    for cf in compose_files:
        cf_lines = ctx.repo.lines(cf)
        cf_text = "\n".join(cf_lines)
        for i, l in enumerate(cf_lines, 1):
            if re.search(r"privileged:\s*true|/var/run/docker\.sock", l):
                res.finding("INF-CTR-001", cf, i, "Compose service enables privileged mode or mounts host docker.sock (equivalent to root on host)", "high", l)
        if re.search(r"(?m)^\s*(?:adminer|pgadmin|phpmyadmin|mongo-express|redis-commander)\s*:", cf_text):
            if re.search(r"traefik\.enable\s*=\s*true", cf_text) and not re.search(r"basicauth|forwardauth|ipallowlist", cf_text, re.I):
                res.finding("INF-CTR-001", cf, 1, "Database/admin UI service enabled on Traefik without auth or IP-allowlist middleware", "medium")
    res.coverage = f"{len(dfs)} container build files" + (f", {len(compose_files)} compose files" if compose_files else "")


@detector("k8s")
def d_k8s(ctx: Ctx, res: Result) -> None:
    from .discover import K8S_KIND_RE
    n = 0
    rbac_n = 0
    has_netpol_egress = False
    first_workload: Optional[Tuple[str, int]] = None
    for f in ctx.repo.files:
        if not f.endswith((".yaml", ".yml")) or is_fixture_path(f):
            continue
        text = ctx.repo.read(f) or ""
        if "apiVersion:" not in text:
            continue
        offset = 0
        for doc in re.split(r"(?m)^---\s*$", text):
            start_line = text.count("\n", 0, text.find(doc, offset)) + 1 if doc else 1
            offset += len(doc)
            if re.search(r"^kind:\s*NetworkPolicy\s*$", doc, re.M) and re.search(r"\begress\s*:", doc) and "Egress" in doc:
                has_netpol_egress = True
                res.observe("INF-EGR-001", "Kubernetes NetworkPolicy defines egress filtering", f, start_line, satisfies=True)
            if re.search(r"^kind:\s*(?:ValidatingWebhookConfiguration|MutatingWebhookConfiguration)\s*$", doc, re.M):
                rbac_n += 1
                if re.search(r"failurePolicy:\s*Fail\b", doc) and not re.search(r"namespaceSelector[\s\S]{0,200}kube-system", doc):
                    res.finding("INF-K8S-002", f, start_line, "Admission webhook uses failurePolicy: Fail without excluding kube-system (risk of control-plane/CNI deadlock)", "medium")
            if re.search(r"^kind:\s*(?:ClusterRole|Role)\s*$", doc, re.M):
                rbac_n += 1
                if re.search(r"""verbs:\s*\[\s*["']\*["']\s*\]|verbs:\s*\n\s*-\s*["']?\*["']?""", doc):
                    res.finding("INF-K8S-002", f, start_line, "Kubernetes Role/ClusterRole grants wildcard RBAC verbs ('*')", "high")
            if re.search(r"^kind:\s*(?:ClusterRoleBinding|RoleBinding)\s*$", doc, re.M):
                rbac_n += 1
                if re.search(r"name:\s*(?:cluster-admin|system:masters)\b", doc):
                    res.finding("INF-K8S-002", f, start_line, "Kubernetes RoleBinding grants cluster-admin or system:masters privilege", "high")
            km = K8S_KIND_RE.search(doc)
            if not km:
                continue
            n += 1
            kind = km.group(1)
            if "containers:" not in doc:
                continue
            if first_workload is None:
                first_workload = (f, start_line)
            if not (re.search(r"(?m)^\s+limits:", doc) and re.search(r"(?m)^\s+requests:", doc)):
                res.finding("INF-K8S-001", f, start_line, f"{kind} without resource requests and limits", "high")
            for pat, msg in ((r"privileged:\s*true", "privileged container"), (r"allowPrivilegeEscalation:\s*true", "allowPrivilegeEscalation: true"),
                             (r"host(?:Network|PID|IPC):\s*true", "host namespace sharing"), (r"runAsUser:\s*0\b", "runs as UID 0")):
                mm = re.search(pat, doc)
                if mm:
                    res.finding("INF-K8S-002", f, start_line + doc.count("\n", 0, mm.start()), f"{kind}: {msg}", "high")
            if not re.search(r"runAsNonRoot:\s*true", doc):
                res.finding("INF-K8S-002", f, start_line, f"{kind} does not set runAsNonRoot: true", "medium")
            if kind in ("Deployment", "StatefulSet", "DaemonSet") and "readinessProbe" not in doc:
                res.finding("INF-K8S-003", f, start_line, f"{kind} without readinessProbe", "high")
            for mm in re.finditer(r"image:\s*['\"]?([^\s'\"]+)", doc):
                img = mm.group(1)
                if "{{" not in img and "@sha256" not in img and (img.endswith(":latest") or ":" not in img.split("/")[-1]):
                    res.finding("INF-CTR-002", f, start_line + doc.count("\n", 0, mm.start()), f"Workload image '{img}' not pinned", "high")
    if first_workload and not has_netpol_egress:
        res.finding("INF-EGR-001", first_workload[0], first_workload[1], "Kubernetes workloads have no NetworkPolicy egress rules restricting pod outbound traffic", "medium")
    if n == 0:
        if rbac_n == 0:
            for c in ("INF-K8S-001", "INF-K8S-002", "INF-K8S-003"):
                res.na[c] = "No Kubernetes workload manifests found."
        else:
            res.na["INF-K8S-003"] = "No Kubernetes Deployment/StatefulSet/DaemonSet workload manifests found."
    res.coverage = f"{n} Kubernetes workload documents, {rbac_n} RBAC/webhook manifests"


SENSITIVE_PORTS = {22, 23, 3389, 3306, 5432, 1433, 1521, 6379, 27017, 9200, 9300, 11211, 2375, 2379, 5601, 8080}


def _tf_blocks(text: str, header: str):
    for m in re.finditer(header, text):
        i = text.find("{", m.end() - 1)
        depth, j = 0, i
        while j < len(text):
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        yield m, text[i:j + 1], text.count("\n", 0, m.start()) + 1


@detector("terraform")
def d_terraform(ctx: Ctx, res: Result) -> None:
    tfs = [f for f in ctx.repo.files if f.endswith(".tf") and not is_fixture_path(f)]
    if not tfs:
        for c in ("INF-TF-001", "INF-TF-002", "INF-TF-003", "INF-TF-004", "INF-IAM-001"):
            res.na[c] = "No Terraform (*.tf) files found."
        return
    backend = False
    for f in tfs:
        text = ctx.repo.read(f) or ""
        if re.search(r'backend\s+"\w+"|cloud\s*\{', text):
            backend = True
        for m, block, line in _tf_blocks(text, r'(?:ingress\s*\{|resource\s+"aws_security_group_rule"\s+"\w+"\s*\{|resource\s+"aws_vpc_security_group_ingress_rule"\s+"\w+"\s*\{|resource\s+"google_compute_firewall"\s+"\w+"\s*\{)'):
            if "aws_security_group_rule" in m.group(0) and 'type' in block and '"ingress"' not in block:
                continue
            if not re.search(r'0\.0\.0\.0/0|::/0', block):
                continue
            fp = re.search(r"from_port\s*=\s*(\d+)", block)
            tp = re.search(r"to_port\s*=\s*(\d+)", block)
            ports = re.findall(r'ports\s*=\s*\[([^\]]*)\]', block)
            lo, hi = (int(fp.group(1)), int(tp.group(1))) if fp and tp else (None, None)
            proto_all = re.search(r'(?:ip_)?protocol\s*=\s*"(?:-1|all)"', block)
            gcp_ports = {int(p) for grp in ports for p in re.findall(r"\d+", grp)}
            exposed = proto_all or (lo is not None and (any(lo <= p <= hi for p in SENSITIVE_PORTS) or hi - lo > 1000)) or (gcp_ports & SENSITIVE_PORTS)
            if exposed:
                res.finding("INF-TF-001", f, line, "Internet-open ingress (0.0.0.0/0) on a sensitive or all ports", "high", m.group(0))
        tf_lines = text.splitlines()
        for i, l in enumerate(tf_lines, 1):
            if re.search(r'acl\s*=\s*"public-read(?:-write)?"', l) or re.search(r'"allUsers"|"allAuthenticatedUsers"', l):
                res.finding("INF-TF-002", f, i, "Publicly readable storage", "high", l)
            if re.search(r"(?:block_public_acls|block_public_policy|ignore_public_acls|restrict_public_buckets)\s*=\s*false|allow_nested_items_to_be_public\s*=\s*true|allow_blob_public_access\s*=\s*true", l):
                res.finding("INF-TF-002", f, i, "Public access protection disabled", "medium", l)
            if re.search(r"(?:storage_encrypted|encrypted)\s*=\s*false", l):
                res.finding("INF-TF-003", f, i, "Encryption at rest explicitly disabled", "high", l)
            if re.search(r'"?Action"?\s*[:=]\s*\[?\s*"\*"', l) or re.search(r'actions\s*=\s*\[\s*"\*"\s*\]', l):
                res.finding("INF-IAM-001", f, i, "IAM policy grants all actions ('*')", "high", l)
            elif re.search(r'"[a-z0-9-]+:\*"', l) and re.search(r'Resource|resources', text):
                res.finding("INF-IAM-001", f, i, "Service-wide wildcard action", "low", l)
            if re.search(r'"?StringLike"?', l):
                win = "\n".join(tf_lines[max(0, i - 4):min(len(tf_lines), i + 7)])
                if "serviceaccount:" in win or ":sub" in win:
                    res.finding("INF-IAM-001", f, i, "IRSA OIDC trust policy uses StringLike on :sub subject claim (prefer exact StringEquals)", "medium", l)
            if re.search(r":ssm:\*:\*:", l):
                res.finding("INF-IAM-001", f, i, "IAM policy/condition uses wildcard account and region (':ssm:*:*:')", "medium", l)
            if re.search(r"\bhttp_put_response_hop_limit\s*=\s*2\b", l) and "metadata_options" in text:
                res.finding("INF-IMDS-001", f, i, "metadata_options sets http_put_response_hop_limit = 2 (allows non-hostNetwork containers to reach IMDSv2)", "medium", l)
            if re.search(r"\bbootstrap_cluster_creator_admin_permissions\s*=\s*true\b", l):
                res.finding("INF-IAM-001", f, i, "EKS bootstrap_cluster_creator_admin_permissions grants implicit cluster-admin to creator identity", "medium", l)
            if re.search(r"\bendpoint_public_access_cidrs\b", l) and "0.0.0.0/0" in "\n".join(tf_lines[max(0, i - 1):min(len(tf_lines), i + 4)]):
                res.finding("INF-TF-001", f, i, "EKS public control plane endpoint defaults or allows 0.0.0.0/0 CIDR access", "medium", l)
        role_labels = set(re.findall(r'resource\s+"aws_iam_role"\s+"(\w+)"', text))
        if role_labels:
            for m, block, line in _tf_blocks(text, r'resource\s+"aws_iam_role_policy_attachment"\s+"(\w+)"\s*\{'):
                att_label = m.group(1)
                role_ref = re.search(r"\brole\s*=\s*aws_iam_role\.(\w+)", block)
                if att_label in role_labels and role_ref and role_ref.group(1) != att_label:
                    res.finding(
                        "INF-IAM-001",
                        f,
                        line,
                        f"IAM policy attachment '{att_label}' binds to aws_iam_role.{role_ref.group(1)} instead of matching aws_iam_role.{att_label}",
                        "high",
                        m.group(0),
                    )
        for m, block, line in _tf_blocks(text, r'variable\s+"([^"]*(?:source_arn|source_account)_condition[^"]*)"\s*\{'):
            if re.search(r"\bdefault\s*=\s*false\b", block):
                res.finding("INF-IAM-001", f, line, f"Confused-deputy trust condition '{m.group(1)}' defaults to false", "medium", m.group(0))
        for m, block, line in _tf_blocks(text, r'variable\s+"cloudwatch_log_group_kms_key_id"\s*\{'):
            if re.search(r"\bdefault\s*=\s*null\b", block):
                res.finding("INF-TF-003", f, line, "CloudWatch control-plane log group KMS CMK variable defaults to null", "low", m.group(0))
        for m, block, line in _tf_blocks(text, r'data\s+"http"\s+"\w+"\s*\{'):
            if re.search(r'url\s*=\s*"http://', block):
                res.finding("INF-TF-001", f, line, "HTTP data source fetches over plaintext http://", "medium", m.group(0))
        for m, block, line in _tf_blocks(text, r'resource\s+"local_file"\s+"\w+"\s*\{'):
            if re.search(r"private_key|activation_code|secret", block) and "file_permission" not in block:
                res.finding("INF-TF-004", f, line, "local_file writes credential/activation material without file_permission and persists it in state", "medium", m.group(0))
        for m, block, line in _tf_blocks(text, r'resource\s+"aws_(?:db_instance|rds_cluster)"\s+"\w+"\s*\{'):
            if "storage_encrypted" not in block:
                res.finding("INF-TF-003", f, line, "RDS instance/cluster without storage_encrypted", "medium", m.group(0))
        for m, block, line in _tf_blocks(text, r'resource\s+"aws_(?:instance|launch_template)"\s+"\w+"\s*\{'):
            if 'http_tokens' not in block or re.search(r'http_tokens\s*=\s*"optional"', block):
                res.finding("INF-IMDS-001", f, line, "EC2 instance/launch_template does not require IMDSv2 (http_tokens = \"required\")", "high", m.group(0))
            else:
                res.observe("INF-IMDS-001", "IMDSv2 token enforcement configured", f, line, satisfies=True)
    ex_tfs = [f for f in ctx.repo.files if f.endswith(".tf") and re.search(r"(?:^|/)examples?/", f) and not is_test_path(f)]
    for ef in ex_tfs:
        etxt = ctx.repo.read(ef) or ""
        if re.search(r'url\s*=\s*"http://|AdministratorAccess|endpoint_public_access\s*=\s*true', etxt):
            res.observe("INF-TF-001", f"Example/demo configuration in {ef} contains demo-only permissive defaults (note separately for adopters without flagging reusable module defaults)", ef, 1)
        if re.search(r'resource\s+"local_file"', etxt) and re.search(r"private_key|activation_code", etxt):
            res.observe("INF-TF-004", f"Example configuration in {ef} writes local credential/activation files into disk/state; advise state/permission hygiene for adopters", ef, 1)
    states = [f for f in ctx.repo.files if f.endswith((".tfstate", ".tfstate.backup"))]
    for s in states:
        res.finding("INF-TF-004", s, 1, "Terraform state file committed (contains secrets in plain text)", "high", severity="blocker")
    if backend:
        res.observe("INF-TF-004", "Remote backend configured", tfs[0], 1, satisfies=not states)
    else:
        res.finding("INF-TF-004", tfs[0], 1, "No remote backend configured (local state)", "medium")
    res.coverage = f"{len(tfs)} Terraform files (textual HCL analysis; use checkov/trivy for depth)"


# ---------------------------------------------------------------------------
# Configuration, operations, observability
# ---------------------------------------------------------------------------
ENV_REF = [re.compile(p) for p in (r"process\.env\.([A-Z][A-Z0-9_]{2,})", r"process\.env\[['\"]([A-Z][A-Z0-9_]{2,})['\"]\]",
                                   r"import\.meta\.env\.([A-Z][A-Z0-9_]{2,})", r"os\.environ(?:\.get)?[\[(]\s*['\"]([A-Z][A-Z0-9_]{2,})['\"]",
                                   r"os\.getenv\(\s*['\"]([A-Z][A-Z0-9_]{2,})['\"]", r"os\.Getenv\(\"([A-Z][A-Z0-9_]{2,})\"\)",
                                   r"Deno\.env\.get\(['\"]([A-Z][A-Z0-9_]{2,})['\"]", r"ENV(?:\.fetch\(|\[)['\"]([A-Z][A-Z0-9_]{2,})['\"]")]
PLATFORM_ENV = re.compile(r"^(NODE_ENV|PORT|HOST|HOSTNAME|CI|HOME|PATH|PWD|TZ|DEBUG|LOG_LEVEL|NEXT_RUNTIME|NEXT_PHASE|VERCEL\w*|NETLIFY\w*|RENDER\w*|FLY_\w+|"
                          r"RAILWAY_\w+|K_SERVICE|K_REVISION|AWS_REGION|AWS_DEFAULT_REGION|AWS_LAMBDA_\w+|AWS_EXECUTION_ENV|LAMBDA_TASK_ROOT|DYNO|GITHUB_\w+|RUNNER_\w+|"
                          r"PYTHONPATH|PYTHONUNBUFFERED|npm_\w+|MODE|DEV|PROD|SSR|BASE_URL|TERM|SHELL|USER|LANG|KUBERNETES_\w+|POD_\w+|GOOGLE_CLOUD_PROJECT|FUNCTION_\w+|WEB_CONCURRENCY)$")


@detector("env_docs")
def d_env_docs(ctx: Ctx, res: Result) -> None:
    refs: Dict[str, tuple] = {}
    for f in ctx.code_files(CODE_EXT):
        for i, line in enumerate(ctx.repo.lines(f), 1):
            for rx in ENV_REF:
                for m in rx.finditer(line):
                    if not PLATFORM_ENV.match(m.group(1)):
                        refs.setdefault(m.group(1), (f, i, line))
    for f in ctx.code_files(PY_EXT):
        text = ctx.repo.read(f) or ""
        for m in re.finditer(r"^class\s+\w+\((?:\w+\.)?BaseSettings\):\s*\n((?:[ \t]+.*\n?|\s*\n)*)", text, re.M):
            prefix = re.search(r"env_prefix\s*=\s*['\"](\w*)['\"]", m.group(1))
            for fm in re.finditer(r"^[ \t]{4}([a-z_][a-z0-9_]*)\s*:", m.group(1), re.M):
                if fm.group(1) != "model_config":
                    name = ((prefix.group(1) if prefix else "") + fm.group(1)).upper()
                    line = text.count("\n", 0, m.start(1) + fm.start()) + 1
                    refs.setdefault(name, (f, line, fm.group(0)))
    if not refs:
        res.na["OPS-ENV-001"] = "Code reads no application-specific environment variables (process.env/os.environ/getenv/import.meta.env/BaseSettings searched)."
        return
    doc_files = [f for f in ctx.repo.files if re.search(r"(?i)\.env\.(example|sample|template|dist|defaults)$|readme|^docs/|\.md$|docker-compose|compose\.ya?ml|values\.ya?ml|fly\.toml|render\.yaml|app\.json|vercel\.json|serverless\.ya?ml|\.github/workflows/|k8s|helm|deploy|turbo\.json|env\.(?:t|j)s$|config\.py$|settings\.py$", f)]
    corpus = "\n".join((ctx.repo.read(f) or "") for f in doc_files if f not in {r[0] for r in refs.values()} or f.endswith((".md", ".example", ".sample", ".template")))
    missing = [n for n in sorted(refs) if not re.search(rf"\b{re.escape(n)}\b", corpus)]
    for n in missing[:25]:
        f, i, line = refs[n]
        res.finding("OPS-ENV-001", f, i, f"Env var {n} is read by code but not documented in env templates/docs", "high", line)
    if len(missing) > 25:
        res.observe("OPS-ENV-001", f"{len(missing) - 25} more undocumented env vars")
    res.observe("OPS-ENV-001", f"{len(refs)} env vars referenced; {len(refs) - len(missing)} documented")
    res.artifacts["env_vars"] = sorted(refs)
    res.coverage = f"{len(refs)} env var references vs {len(doc_files)} templates/docs/deploy configs"


@detector("env_validation")
def d_env_validation(ctx: Ctx, res: Result) -> None:
    rx = re.compile(r"cleanEnv\(|createEnv\(|envSchema|z\.object\([^)]*process\.env|\.parse\(\s*process\.env\s*\)|BaseSettings\b|class \w*Settings\(\w*Settings\)|"
                    r"if\s*\(\s*!process\.env\.\w+\s*\)\s*(?:\{\s*)?throw|required_env|assert\s+os\.environ|envalid|from\s+environs|Joi\.object\([^)]*\)\.validate\(\s*process\.env")
    for f in ctx.code_files(CODE_EXT):
        for i, line in enumerate(ctx.repo.lines(f), 1):
            if rx.search(line):
                res.observe("OPS-ENV-002", "Configuration validation found", f, i, excerpt=line)
                res.coverage = "source files for env schema validation patterns"
                return
    res.finding("OPS-ENV-002", "(repository root)", 1, "No startup validation of configuration found", "low")
    res.coverage = "source files for env schema validation patterns"


@detector("observability")
def d_observability(ctx: Ctx, res: Result) -> None:
    techs = {t["label"]: t for u in ctx.d["units"] for cat in ("logging", "error_tracking", "observability", "metrics") for t in u["technologies"].get(cat, [])}
    patterns = {
        "OPS-OBS-001": re.compile(r"Sentry\.init\(|sentry_sdk\.init\(|Bugsnag\.start\(|Rollbar\(|rollbar\.init\(|Honeybadger\.configure|instrumentation\.(?:t|j)s|@sentry/"),
        "OPS-OBS-002": re.compile(r"NodeSDK\(|registerOTel\(|opentelemetry|dd-trace|ddtrace|newrelic|prom-client|prometheus_client|statsd|metrics\.(?:counter|histogram)|meter\.create"),
        "OPS-LOG-001": re.compile(r"\bpino\(|winston\.createLogger|structlog\.|from loguru|logging\.config\.dictConfig|bunyan\.createLogger|zap\.New|slog\.New|logrus\."),
    }
    found = {}
    for f in ctx.code_files(CODE_EXT):
        for i, line in enumerate(ctx.repo.lines(f), 1):
            for check, rx in patterns.items():
                if check not in found and rx.search(line):
                    found[check] = (f, i, line)
        if len(found) == len(patterns):
            break
    for check, (f, i, line) in found.items():
        res.observe(check, "Instrumentation/configuration present (presence is not proof that alerts or dashboards work)", f, i, excerpt=line)
    if "OPS-OBS-001" not in found:
        res.finding("OPS-OBS-001", "(repository root)", 1, "No error-tracking SDK initialization found (platform log alerts may exist — confirm)", "medium")
    if "OPS-OBS-002" not in found:
        res.finding("OPS-OBS-002", "(repository root)", 1, "No metrics/tracing instrumentation found", "low")
    if "OPS-LOG-001" not in found:
        console = sum(len(re.findall(r"console\.log\(|\bprint\(", ctx.repo.read(f) or "")) for f in ctx.code_files(JS_EXT + PY_EXT))
        res.finding("OPS-LOG-001", "(repository root)", 1, f"No structured logger configured ({console} console.log/print calls in source)", "medium")
    res.coverage = f"source scan for logging/error-tracking/telemetry setup; declared libraries: {', '.join(sorted(techs)) or 'none'}"


@detector("health")
def d_health(ctx: Ctx, res: Result) -> None:
    rx = re.compile(r"""['"`/](?:api/)?(?:health|healthz|livez|readyz|ready|readiness|liveness|ping|_health|status|up)['"`/]""")
    for f in ctx.code_files(CODE_EXT) + [x for x in ctx.repo.files if x.endswith((".yaml", ".yml", "Dockerfile")) and not is_fixture_path(x)]:
        for i, line in enumerate(ctx.repo.lines(f), 1):
            if rx.search(line) and (re.search(r"(?i)get|route|path|probe|HEALTHCHECK|app\.|router\.|@", line) or "/route." in f):
                res.observe("BE-HEALTH-001", "Health/readiness endpoint or probe", f, i, satisfies=True, excerpt=line)
                return
    for f in ctx.repo.files:
        if re.search(r"(?:^|/)app/(?:api/)?(?:health|healthz|status|ping)/route\.(?:t|j)s$", f):
            res.observe("BE-HEALTH-001", "Health route handler", f, 1, satisfies=True)
            return
    res.finding("BE-HEALTH-001", "(repository root)", 1, "No health/readiness endpoint found", "high")


@detector("shutdown")
def d_shutdown(ctx: Ctx, res: Result) -> None:
    rx = re.compile(r"process\.on\(\s*['\"]SIG(?:TERM|INT)|signal\.signal\(\s*signal\.SIGTERM|@godaddy/terminus|createTerminus|enableShutdownHooks|lifespan|on_event\(\s*['\"]shutdown|signal\.Notify|server\.Shutdown\(|app\.close\(|server\.close\(")
    for f in ctx.code_files(CODE_EXT):
        for i, line in enumerate(ctx.repo.lines(f), 1):
            if rx.search(line):
                res.observe("BE-SHUT-001", "Shutdown handling present", f, i, excerpt=line)
                return
    managed = [t["label"] for u in ctx.d["units"] for t in u["technologies"].get("fullstack_framework", [])]
    if managed:
        res.observe("BE-SHUT-001", f"Lifecycle may be platform-managed ({', '.join(managed)}); confirm hosting model")
        return
    for f in [x for x in ctx.repo.files if is_containerfile_path(x) or re.search(r"(?:^|/)(Procfile|.*\.ya?ml|.*\.toml)$", x)]:
        for i, line in enumerate(ctx.repo.lines(f), 1):
            if re.search(r"\b(?:uvicorn|gunicorn|hypercorn|daphne|puma|unicorn)\b", line):
                res.observe("BE-SHUT-001", "Served by a process manager that handles SIGTERM gracefully (confirm worker/job draining and timeouts)", f, i, excerpt=line)
                return
    res.finding("BE-SHUT-001", "(repository root)", 1, "No SIGTERM/graceful shutdown handling found", "low")


@detector("rate_limit")
def d_rate_limit(ctx: Ctx, res: Result) -> None:
    rx = re.compile(r"rateLimit\(|RateLimiter|Ratelimit\(|@limiter\.limit|Limiter\(|slowapi|throttle|ThrottlerModule|@Throttle|ratelimit|rate_limit|RateLimit")
    for f in ctx.code_files(CODE_EXT):
        for i, line in enumerate(ctx.repo.lines(f), 1):
            if rx.search(line) and not re.search(r"^\s*(?://|#)", line):
                res.observe("SEC-RATE-001", "Rate limiting in code (confirm it covers auth/expensive routes)", f, i, excerpt=line)
                return
    res.finding("SEC-RATE-001", "(repository root)", 1, "No application-level rate limiting found (may exist at gateway/WAF — confirm)", "low")


@detector("security_headers")
def d_headers(ctx: Ctx, res: Result) -> None:
    applied = re.compile(r"\.use\(\s*helmet|register\(\s*(?:helmet|fastifyHelmet)|Content-Security-Policy|Strict-Transport-Security|X-Frame-Options|frame-ancestors|"
                         r"SECURE_HSTS_SECONDS|SecurityMiddleware|X-Content-Type-Options|secure_headers|Talisman\(|SecureHeaders")
    files = ctx.code_files(CODE_EXT) + [f for f in ctx.repo.files if re.search(r"(?:^|/)(next\.config\.\w+|vercel\.json|netlify\.toml|_headers|nginx[^/]*\.conf|Caddyfile|settings\.py|firebase\.json|staticwebapp\.config\.json)$", f)]
    for f in files:
        ftxt = ctx.repo.read(f) or ""
        if re.search(r"securityHeadersEnabled\s*\?\?\s*false", ftxt) and applied.search(ftxt):
            ln = next((i for i, l in enumerate(ftxt.splitlines(), 1) if "securityHeadersEnabled" in l), 1)
            res.finding("SEC-HDR-001", f, ln, "Security headers exist in configuration but appear disabled by default via securityHeadersEnabled ?? false", "medium", ftxt.splitlines()[ln - 1])
            res.coverage = f"{len(files)} code/config files"
            return
        for i, line in enumerate(ctx.repo.lines(f), 1):
            if applied.search(line):
                res.observe("SEC-HDR-001", "Security header configuration applied", f, i, excerpt=line)
                res.coverage = f"{len(files)} code/config files"
                return
    declared = [t for u in ctx.d["units"] for t in u["technologies"].get("security_headers", [])]
    if declared:
        res.finding("SEC-HDR-001", declared[0]["evidence"].split(":")[0], 1, f"{declared[0]['label']} is a dependency but is never applied", "medium")
    else:
        res.finding("SEC-HDR-001", "(repository root)", 1, "No security header configuration found in the repository (may be set by CDN/platform — confirm)", "low")
    res.coverage = f"{len(files)} code/config files"


# ---------------------------------------------------------------------------
# Frontend, SEO, AI, mobile, tests
# ---------------------------------------------------------------------------
BLOCKING_ASYNC_CALLS = {
    "requests.get", "requests.post", "requests.put", "requests.patch",
    "requests.delete", "requests.head", "requests.request", "requests.Session",
    "time.sleep", "urllib.request.urlopen",
    "httpx.get", "httpx.post", "httpx.put", "httpx.patch",
    "httpx.delete", "httpx.head", "httpx.Client",
}


def _collect_py_aliases(tree: ast.AST) -> Dict[str, str]:
    """Map local imported module/symbol names in a Python AST to canonical dotted paths."""
    aliases: Dict[str, str] = {}
    for node in getattr(tree, "body", []):
        if isinstance(node, ast.Import):
            for alias in node.names:
                local = alias.asname or alias.name.split(".")[0]
                if alias.asname or "." not in alias.name:
                    aliases[local] = alias.name
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            for alias in node.names:
                if alias.name == "*":
                    continue
                local = alias.asname or alias.name
                aliases[local] = f"{node.module}.{alias.name}"
    return aliases


def _resolve_py_callee(node: ast.AST, aliases: Dict[str, str]) -> str:
    raw = _dotted_name(node)
    if not raw:
        return ""
    head, _, rest = raw.partition(".")
    mapped = aliases.get(head)
    if not mapped:
        return raw
    return f"{mapped}.{rest}" if rest else mapped


@detector("async_blocking")
def d_async_blocking(ctx: Ctx, res: Result) -> None:
    py_files = ctx.code_files(PY_EXT)
    js_files = ctx.code_files(JS_EXT)
    fw_names = {
        t["name"]
        for u in ctx.d["units"]
        for cat in ("backend_framework", "fullstack_framework")
        for t in u["technologies"].get(cat, [])
    }
    sync_py_fw = fw_names & {"flask", "django"}
    async_py_fw = fw_names & {"fastapi", "starlette", "aiohttp", "litestar", "sanic", "tornado"}
    async_fns = 0
    for f in py_files:
        text = ctx.repo.read(f)
        if not text or "async def" not in text:
            continue
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        aliases = _collect_py_aliases(tree)

        def _visit_async(node: ast.AST, fn_name: str) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    continue
                if isinstance(child, ast.Call):
                    callee = _resolve_py_callee(child.func, aliases)
                    if callee in BLOCKING_ASYNC_CALLS:
                        lines_list = text.splitlines()
                        ex = lines_list[child.lineno - 1] if 0 < child.lineno <= len(lines_list) else ""
                        res.finding(
                            "BE-ASYNC-001", f, child.lineno,
                            f"Blocking call `{callee}()` inside async function `{fn_name}` stalls the event loop",
                            "high", ex,
                        )
                _visit_async(child, fn_name)

        for node in ast.walk(tree):
            if isinstance(node, ast.AsyncFunctionDef):
                async_fns += 1
                _visit_async(node, node.name)
    if py_files and not js_files and sync_py_fw and not async_py_fw and async_fns == 0:
        res.na["BE-ASYNC-001"] = "Synchronous Python web framework (Flask/Django) with no async handlers in source."
        res.coverage = f"{len(py_files)} Python files (0 async handlers)"
        return
    if async_fns:
        res.observe("BE-ASYNC-001", f"Scanned {async_fns} Python async function(s) across {len(py_files)} files")
    elif js_files:
        res.observe("BE-ASYNC-001", f"Node.js/JS codebase ({len(js_files)} files): confirm handlers avoid heavy *Sync I/O/CPU calls")
    res.coverage = f"{len(py_files)} Python, {len(js_files)} JS/TS files ({async_fns} async Python functions)"


def _dotted_name(node: ast.AST) -> str:
    parts = []
    cur = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
        return ".".join(reversed(parts))
    return ""


@detector("frontend")
def d_frontend(ctx: Ctx, res: Result) -> None:
    ui = [f for f in ctx.app_files() if f.endswith(UI_EXT) and "/stories/" not in f and not is_generated_or_doc_html(f)]
    if ctx.options.get("focus") == "seo":
        priv_route_re = re.compile(r"(?:^|/)(?:admin|dashboard|app|account|settings|billing|auth|login|signin|sign-in|signup|sign-up|portal|internal)(?:/|$)", re.I)
        ui = [
            f for f in ui
            if is_path_in_public_seo_scope(f, ctx.d)
            and not priv_route_re.search(_seo_route_subpath(f))
        ]
    if not ui:
        for c in ("FE-A11Y-001", "FE-A11Y-002", "FE-A11Y-003", "FE-ERR-001", "FE-PERF-001", "FE-UX-002"):
            res.na[c] = "No UI source files (.jsx/.tsx/.vue/.svelte/.astro/.html) found."
        return
    pub_units = [u for u in ctx.d["units"] if unit_is_public_seo(u)]
    next_units = pub_units if (ctx.options.get("focus") == "seo" and pub_units) else ctx.d["units"]
    if ctx.options.get("focus") == "seo" and not pub_units:
        next_units = [
            u for u in ctx.d["units"]
            if (u.get("seo_profile") or {}).get("unit_role") not in ("private_noindex", "private_csr_app", "shared_package")
        ]
    next_prefixes = [
        (u.get("path") or ".").strip("./")
        for u in next_units
        if any(t["name"] == "next" for ts in u["technologies"].values() for t in ts)
    ]

    def _in_next(path: str) -> bool:
        return any((not p) or path == p or path.startswith(p + "/") for p in next_prefixes)

    code_list = ctx.code_files(JS_EXT)
    asset_list = ctx.app_files()
    if ctx.options.get("focus") == "seo":
        code_list = [f for f in code_list if is_path_in_public_seo_scope(f, ctx.d)]
        asset_list = [f for f in asset_list if is_path_in_public_seo_scope(f, ctx.d)]

    shells, boundary, viewport_ref = [], None, None
    has_dynamic_alt = False
    mdx_ui = [
        f for f in ctx.repo.files
        if f.lower().endswith((".md", ".mdx")) and f.replace("\\", "/").startswith(("content/", "src/content/", "docs/", "posts/", "blog/", "guides/", "pages/"))
        and not is_test_path(f) and not is_fixture_path(f)
        and (ctx.options.get("focus") != "seo" or is_path_in_public_seo_scope(f, ctx.d))
    ]
    _PLACEHOLDER_ALT_RE = re.compile(
        r"\balt\s*=\s*(['\"])\s*(?:image|img|photo|picture|pic|avatar|thumbnail|thumb|banner|hero|icon|logo|placeholder)\s*\1",
        re.I,
    )
    _FILENAME_ALT_RE = re.compile(
        r"\balt\s*=\s*\{[^}]*(?:\.(?:url|src|filename|fileName)\b|\.split\s*\(\s*['\"]/['\"]\s*\))",
    )
    for f in ui + code_list + mdx_ui:
        text = ctx.repo.read(f) or ""
        if f in mdx_ui:
            for m in re.finditer(r"<(?:img|Image)\b[^>]*?/?>", text, re.S):
                tag = m.group(0)
                if _PLACEHOLDER_ALT_RE.search(tag):
                    res.finding("FE-A11Y-001", f, text.count("\n", 0, m.start()) + 1, "MDX image uses generic placeholder alt text", "medium", tag.split("\n")[0])
            continue
        if f in ui:
            for m_scr in re.finditer(r"<(?:Script|script)\b[^>]*\bsrc\s*=\s*['\"]https://[^'\"]+['\"][^>]*>", text, re.S):
                stag = m_scr.group(0)
                if "integrity" not in stag:
                    res.finding("SC-DEP-005", f, text.count("\n", 0, m_scr.start()) + 1, "External HTTPS script loaded without Subresource Integrity (integrity attribute)", "medium", stag.split("\n")[0])
            is_og_route = "/og/" in f or "ImageResponse" in text
            for m in re.finditer(r"<(?:img|Image|AvatarImage)\b[^>]*?/?>", text, re.S):
                tag = m.group(0)
                if not re.search(r"\balt\s*=", tag) and "{...props}" not in tag and "{...rest}" not in tag:
                    res.finding("FE-A11Y-001", f, text.count("\n", 0, m.start()) + 1, "Image without alt attribute", "high", tag.split("\n")[0])
                elif _PLACEHOLDER_ALT_RE.search(tag):
                    res.finding("FE-A11Y-001", f, text.count("\n", 0, m.start()) + 1, "Image uses generic placeholder alt text instead of descriptive text", "medium", tag.split("\n")[0])
                elif _FILENAME_ALT_RE.search(tag):
                    res.finding("FE-A11Y-001", f, text.count("\n", 0, m.start()) + 1, "Image alt falls back to raw URL or filename expression", "medium", tag.split("\n")[0])
                if re.search(r"\balt\s*=\s*\{", tag):
                    has_dynamic_alt = True
                if _in_next(f) and not is_og_route and tag.startswith("<img") and not re.search(r"\.svg\b|src\s*=\s*['\"](?:data|blob):", tag, re.I) and "{...props}" not in tag and "{...rest}" not in tag:
                    if not (re.search(r"\bwidth\s*=", tag) and re.search(r"\bheight\s*=", tag)):
                        res.finding("FE-PERF-001", f, text.count("\n", 0, m.start()) + 1, "Unoptimized raw <img> in Next.js app (prefer next/image or explicit dimensions)", "low", tag.split("\n")[0])
            # Repeated static aria-label inside .map() loops for gallery/thumbnail/item controls
            for m_map in re.finditer(r"\.map\s*\((?:\([^)]{0,120}\)|[A-Za-z_$][\w$]*)\s*=>\s*[\({]", text):
                blk_end = min(len(text), m_map.end() + 1200)
                blk = text[m_map.end():blk_end]
                for m_aria in re.finditer(r"<(?:button|a|Link)\b(?:[^>{}]|\{[^}]*\})*?\baria-label\s*=\s*(['\"])([^'\"${}]+)\1", blk, re.S):
                    lbl = m_aria.group(2).strip()
                    if re.search(r"\b(?:image|photo|slide|thumb|variant|product|item|page)\b", lbl, re.I):
                        pos = m_map.end() + m_aria.start()
                        res.finding("FE-A11Y-003", f, text.count("\n", 0, pos) + 1, f"Repeated static aria-label={lbl!r} inside .map() loop makes sibling controls indistinguishable", "medium", m_aria.group(0).split("\n")[0])
                        break
            # Unlabeled <input> controls relying only on placeholder without <label>/aria-label
            for m_in in re.finditer(r"<input\b(?:[^>{}]|\{[^}]*\})*?/?>", text, re.S):
                itag = m_in.group(0)
                if "{...props}" in itag or "{...rest}" in itag or "{...field}" in itag or "{...register" in itag:
                    continue
                if re.search(r"\btype\s*=\s*['\"]?(?:hidden|submit|button|reset|image|checkbox|radio)['\"]?", itag, re.I):
                    continue
                if re.search(r"\b(?:aria-label|aria-labelledby|title)\s*=", itag):
                    continue
                mid = re.search(r"\bid\s*=\s*['\"]([^'\"{}]+)['\"]", itag)
                if mid and re.search(rf"\b(?:htmlFor|for)\s*=\s*['\"]{re.escape(mid.group(1))}['\"]", text):
                    continue
                pre_ctx = text[max(0, m_in.start() - 160):m_in.start()]
                if "<label" in pre_ctx.lower() and "</label>" not in pre_ctx.lower():
                    continue
                res.finding("FE-A11Y-003", f, text.count("\n", 0, m_in.start()) + 1, "Form <input> lacks <label> or aria-label (placeholder text alone is not an accessible label)", "medium", itag.split("\n")[0])
            # Disclosure / mobile drawer toggle buttons omitting aria-expanded
            for m_btn in re.finditer(r"<button\b(?:[^>{}]|\{[^}]*\})*>", text, re.S):
                btag = m_btn.group(0)
                if "{...props}" in btag or "aria-expanded" in btag:
                    continue
                if re.search(r"\bonClick\s*=\s*\{[^}]*(?:open|toggle|setIsOpen|setOpen)[^}]*\}", btag, re.I) and re.search(r"\b(?:menu|drawer|mobile|nav|sidebar|accordion|dropdown)\b", btag, re.I):
                    if not re.search(r"\bclose\b", btag, re.I):
                        res.finding("FE-A11Y-003", f, text.count("\n", 0, m_btn.start()) + 1, "Interactive menu/disclosure <button> omits aria-expanded state", "medium", btag.split("\n")[0])
            for m in re.finditer(r"<(div|span|li|td|tr|p|section|article)\b[^>]*?(?:onClick|@click|on:click|v-on:click)\s*=[^>]*>", text, re.S):
                tag = m.group(0)
                if not re.search(r"\brole\s*=", tag) or not re.search(r"onKey(?:Down|Up|Press)|@key|on:key|tabIndex|tabindex", tag):
                    res.finding("FE-A11Y-003", f, text.count("\n", 0, m.start()) + 1, f"Clickable <{m.group(1)}> without role/keyboard support", "medium", tag.split("\n")[0])
            if re.search(r"<html\b", text):
                shells.append(f)
                if not re.search(r"<html\b[^>]*\blang\s*=", text):
                    res.finding("FE-A11Y-002", f, text.count("\n", 0, text.find("<html")) + 1, "<html> without lang attribute", "high")
            for vm in re.finditer(r"<meta\b[^>]*\bname\s*=\s*['\"]viewport['\"][^>]*>", text, re.I):
                vline = text.count("\n", 0, vm.start()) + 1
                viewport_ref = viewport_ref or (f, vline)
                if re.search(r"user-scalable\s*=\s*(?:no|0)|maximum-scale\s*=\s*1(?:\.0+)?(?![0-9])", vm.group(0), re.I):
                    res.finding("FE-UX-002", f, vline, "Viewport meta disables user pinch-zoom", "high", vm.group(0))
        if not viewport_ref and re.search(r"export\s+(?:const|async\s+function)\s+(?:generateV|v)iewport\b", text):
            m_vp = re.search(r"export\s+(?:const|async\s+function)\s+(?:generateV|v)iewport\b", text)
            if m_vp:
                viewport_ref = (f, text.count("\n", 0, m_vp.start()) + 1)
                if re.search(r"userScalable\s*:\s*false", text):
                    res.finding("FE-UX-002", f, viewport_ref[1], "Next.js viewport export disables user pinch-zoom", "high")
        if re.search(r"ErrorBoundary|componentDidCatch|getDerivedStateFromError|onErrorCaptured|errorElement|handleError", text) or re.search(r"(?:^|/)(?:global-)?error\.(?:t|j)sx?$|\+error\.svelte$|error\.vue$", f):
            boundary = boundary or f
        for m in re.finditer(r"import\s+(?:_|\*\s+as\s+_)\s+from\s+['\"]lodash['\"]|from\s+['\"]moment['\"]|import\s+\*\s+as\s+\w*Icons?\s+from", text):
            res.finding("FE-PERF-001", f, text.count("\n", 0, m.start()) + 1, "Wholesale import of a heavy library", "low", m.group(0))
    for asset in asset_list:
        low_a = asset.lower()
        if any(seg in low_a for seg in ("app-tests/", "visual-regression/", "screenshots/", "__screenshots__/", "/e2e/", "cypress/", "playwright/", ".storybook/")):
            continue
        if low_a.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")):
            full_asset = os.path.join(ctx.repo.root, asset)
            try:
                sz = os.path.getsize(full_asset)
            except OSError:
                sz = 0
            if sz > 512 * 1024:
                res.finding("FE-PERF-001", asset, 1, f"Oversized frontend image asset ({sz // 1024} KB > 512 KB)", "medium")
    if viewport_ref:
        res.observe("FE-UX-002", f"Viewport configuration present ({viewport_ref[0]}:{viewport_ref[1]})", viewport_ref[0], viewport_ref[1])
    elif shells:
        non_next_shells = [s for s in shells if s.endswith((".html", ".htm")) or not _in_next(s)]
        if non_next_shells:
            res.finding("FE-UX-002", non_next_shells[0], 1, "HTML document shell lacks <meta name=\"viewport\"> configuration", "medium")
        else:
            res.observe("FE-UX-002", f"Next.js App Router layout relies on default viewport ({shells[0]})", shells[0], 1)
    if shells:
        res.observe("FE-A11Y-002", f"Document shells: {', '.join(shells[:3])}")
    else:
        res.observe("FE-A11Y-002", "No HTML document shell found in source (framework or hosting may generate it; confirm lang)")
    if boundary:
        res.observe("FE-ERR-001", "Error boundary / error route present", boundary, 1, satisfies=True)
    else:
        res.finding("FE-ERR-001", "(repository root)", 1, "No error boundary or framework error route found", "medium")
    if has_dynamic_alt and not any(f["check"] == "FE-A11Y-001" for f in res.findings):
        res.inconclusive["FE-A11Y-001"] = (
            "UI components compute alt attributes dynamically (alt={...}); verify runtime fallbacks against generic placeholders or filenames before passing."
        )
    res.coverage = f"{len(ui)} UI files"


@detector("seo")
def d_seo(ctx: Ctx, res: Result) -> None:
    run_seo_detectors(ctx, res)


LLM_CALL = re.compile(r"chat\.completions\.create\(|\.responses\.create\(|messages\.create\(|generateContent\(|generate_content\(|generateText\(|streamText\(|generateObject\(|"
                      r"\bcompletion\(|acompletion\(|ChatOpenAI\(|ChatAnthropic\(|\.invoke\(|\.ainvoke\(|ollama\.chat\(")


@detector("llm")
def d_llm(ctx: Ctx, res: Result) -> None:
    calls = 0
    for f in ctx.code_files(JS_EXT + PY_EXT):
        lines = ctx.repo.lines(f)
        text = "\n".join(lines)
        has_llm = bool(LLM_CALL.search(text))
        is_mcp_or_tool = bool(re.search(r"(?:@mcp\.tool|McpServer|server\.tool\(|@tool\b)", text))
        has_loop = bool(re.search(r"\bwhile\s*\(?\s*(?:true|True|1)\s*\)?|AgentExecutor|createReactAgent|StateGraph\(", text))
        has_rag = bool(re.search(r"\b(?:similarity_search|match_documents|VectorStoreIndex|cosine_distance|query_points)\b", text))
        for i, line in enumerate(lines):
            if re.search(r"""role['"]?\s*:\s*['"]system['"]\s*,\s*['"]?content['"]?\s*:\s*(?:f['"]|`[^`]*\$\{)""", line) or \
               re.search(r"""(?i)\bsystem(?:_?prompt|Prompt|_message)?\s*[:=]\s*(?:f['"][^'"]*\{\s*(?:user|query|request|input|message|body|question)|`[^`]*\$\{\s*(?:req|request|body|input|user|query|message|question))""", line):
                res.finding("AI-PI-001", f, i + 1, "Untrusted-looking input interpolated into the system prompt", "medium", line)
            if has_llm and re.search(r"(?:eval|exec|execSync|new Function|\.innerHTML\s*=|dangerouslySetInnerHTML|os\.system|subprocess\.\w+|\.execute\(|\.query\(|\$queryRawUnsafe)", line) and \
               re.search(r"(?:completion|response|result|output|answer|message|llm\w*|resp)\w*(?:\.choices|\.content|\.text|\.output_text|\[['\"]content|\.message)", line):
                res.finding("AI-OUT-001", f, i + 1, "Model output flows into an interpreter/renderer sink", "high", line)
            if is_mcp_or_tool and re.search(r"(?:subprocess\.\w+|os\.system|execSync|exec\(|spawn\(|fs\.writeFile|open\([^)]*['\"]w['\"])", line) and \
               not re.search(r"resolve\(\)|is_relative_to|startsWith\(", text):
                res.finding("AI-TOOL-002", f, i + 1, "MCP/agent tool handler executes shell or filesystem write without canonical path confinement", "high", line)
            if LLM_CALL.search(line):
                calls += 1
                stmt = statement(lines, i, 25)
                if not re.search(r"max_tokens|max_output_tokens|maxTokens|maxOutputTokens|max_completion_tokens|num_predict|maxRetries", stmt) and not re.search(r"\.invoke\(|\.ainvoke\(", line):
                    res.finding("AI-COST-001", f, i + 1, "Model call without an output token limit", "medium", line)
        if has_loop and not re.search(r"maxSteps|max_iterations|recursion_limit|stopWhen", text):
            res.finding("AI-LOOP-001", f, 1, "Agent/graph loop missing explicit maxSteps / max_iterations / recursion_limit circuit breaker", "medium")
        if has_rag and not re.search(r"\b(?:where|filter|tenant_id|org_id|user_id|owner_id)\b", text):
            res.finding("AI-RAG-002", f, 1, "Vector retrieval query omits tenant/user metadata filter", "medium")
        if has_llm and re.search(r"(?<![\w.])(?:eval|exec)\s*\(|new Function\(", text) and not any(x["file"] == f and x["check"] == "AI-OUT-001" for x in res.findings):
            res.finding("AI-OUT-001", f, 1, "File calls an LLM and also uses eval/exec (trace whether model output can reach it)", "low")
    evals = [f for f in ctx.repo.app_files() if re.search(r"(?i)(?:^|/)evals?/|promptfoo[^/]*\.ya?ml$|(?:^|/)(?:[^/]*[_.-])?evals?(?:[_.-][^/]*)?\.(?:py|ts|js|ya?ml|jsonl)$", f) and not is_fixture_path(f)]
    eval_deps = [t["label"] for u in ctx.d["units"] for t in u["technologies"].get("llm_eval", [])]
    if evals or eval_deps:
        res.observe("AI-EVAL-001", f"Evaluation assets: {', '.join((evals[:3] + eval_deps)[:4])}", evals[0] if evals else None, 1)
    else:
        res.finding("AI-EVAL-001", "(repository root)", 1, "No evaluation suite/datasets for model behaviour found", "medium")
    if calls == 0 and not ctx.has("llm"):
        for c in ("AI-PI-001", "AI-OUT-001", "AI-COST-001", "AI-LOOP-001"):
            res.na[c] = "No LLM SDKs, model calls or provider endpoints found."
    res.coverage = f"{calls} model call sites"


@detector("mobile")
def d_mobile(ctx: Ctx, res: Result) -> None:
    files = [f for f in ctx.repo.files if not is_fixture_path(f) and (f.endswith(JS_EXT + (".dart", ".swift", ".kt", ".java", ".xml", ".plist")))]
    dangerous = {"READ_SMS", "RECEIVE_SMS", "READ_CONTACTS", "ACCESS_FINE_LOCATION", "ACCESS_BACKGROUND_LOCATION", "RECORD_AUDIO", "READ_CALL_LOG",
                 "SYSTEM_ALERT_WINDOW", "REQUEST_INSTALL_PACKAGES", "MANAGE_EXTERNAL_STORAGE", "READ_PHONE_STATE", "QUERY_ALL_PACKAGES"}
    perms = []
    for f in files:
        text = ctx.repo.read(f) or ""
        for i, line in enumerate(text.splitlines(), 1):
            if re.search(r"(?i)AsyncStorage\.setItem\(\s*['\"`][^'\"`]*(?:token|jwt|auth|session|password|secret)|SharedPreferences.*set\w+\(\s*['\"][^'\"]*(?:token|password)|"
                         r"UserDefaults[^\n]*set\([^\n]*(?:token|password)|putString\(\s*\"[^\"]*(?:token|password)", line):
                res.finding("MOB-SEC-001", f, i, "Credential stored in insecure key-value storage", "medium", line)
            if 'android:usesCleartextTraffic="true"' in line or 'cleartextTrafficPermitted="true"' in line:
                res.finding("MOB-NET-001", f, i, "Cleartext traffic permitted", "high", line)
            if 'android:debuggable="true"' in line:
                res.finding("MOB-CFG-001", f, i, "Debuggable manifest", "high", line)
            if 'android:allowBackup="true"' in line:
                res.finding("MOB-CFG-001", f, i, "allowBackup enabled (confirm backup rules exclude secrets)", "low", line)
            m = re.search(r'uses-permission\s+android:name="android\.permission\.(\w+)"', line)
            if m:
                perms.append(m.group(1))
                if m.group(1) in dangerous:
                    res.finding("MOB-PERM-001", f, i, f"Sensitive permission {m.group(1)} — confirm it is required", "low", line)
        if re.search(r"<key>NSAllowsArbitraryLoads</key>\s*<true\s*/>", text):
            res.finding("MOB-NET-001", f, text.count("\n", 0, text.find("NSAllowsArbitraryLoads")) + 1, "iOS ATS disabled (NSAllowsArbitraryLoads)", "high")
    if perms:
        res.observe("MOB-PERM-001", f"Declared Android permissions: {', '.join(sorted(set(perms)))}")
    if not ctx.has("mobile"):
        for c in ("MOB-SEC-001", "MOB-NET-001", "MOB-CFG-001", "MOB-PERM-001"):
            res.na[c] = "No mobile platform files or mobile frameworks found."
    res.coverage = f"{len(files)} mobile-relevant files"


@detector("tests")
def d_tests(ctx: Ctx, res: Result) -> None:
    app_units = [u for u in ctx.d["units"] if u["source_files"] >= 3]
    for u in app_units:
        base = u["manifests"][0] if u["manifests"] else u["path"]
        if u["test_files"]:
            res.observe("TEST-001", f"{u['path']}: {u['test_files']} test files for {u['source_files']} source files", base, 1, satisfies=True)
        else:
            res.finding("TEST-001", base, 1, f"Unit '{u['path']}' has {u['source_files']} source files and no test files", "high")
        if u["commands"].get("test"):
            res.observe("TEST-002", f"{u['path']}: test command `{u['commands']['test']}`", base, 1, satisfies=True)
        elif u["test_files"]:
            res.finding("TEST-002", base, 1, f"Unit '{u['path']}' has tests but no test command/script", "high")
    if not app_units:
        res.na["TEST-001"] = "No unit with 3 or more source files."
    if not any(u["test_files"] for u in ctx.d["units"]):
        res.na.setdefault("TEST-002", "No tests exist (reported under TEST-001).")
    e2e = [f for f in ctx.repo.files if re.search(r"playwright\.config|cypress\.config|cypress\.json|(?:^|/)e2e/|(?:^|/)integration/|\.e2e\.|\.int(?:egration)?\.test\.", f)]
    integ = [f for f in ctx.code_files(JS_EXT + PY_EXT, include_tests=True) if is_test_path(f) and re.search(r"supertest|TestClient\(|AsyncClient\(|testcontainers|request\(app\)|app\.inject\(", ctx.repo.read(f) or "")]
    if e2e or integ:
        res.observe("TEST-005", f"Integration/e2e tests: {', '.join((e2e + integ)[:3])}", (e2e + integ)[0], 1)
    else:
        res.finding("TEST-005", "(repository root)", 1, "No integration or end-to-end tests found", "medium")
    dq = [f for f in ctx.repo.files if re.search(r"great_expectations|soda|(?:^|/)tests?/.*\.sql$|schema\.ya?ml$", f) and re.search(r"(?m)^\s*(?:data_)?tests:|expect_|checks for", ctx.repo.read(f) or "")]
    if dq:
        res.observe("DATA-PIPE-002", f"Data quality tests: {dq[0]}", dq[0], 1)
    elif ctx.has("data_pipeline"):
        res.finding("DATA-PIPE-002", "(repository root)", 1, "No data quality tests found", "medium")
    res.coverage = f"{len(ctx.d['units'])} units"


@detector("test_run")
def d_test_run(ctx: Ctx, res: Result) -> None:
    opt = ctx.options.get("run_tests")
    if not opt:
        res.status, res.reason = "blocked", "Tests were not executed (run the audit with --run-tests, or record a test run with `igc.py record`). Test files existing is not evidence that they pass."
        return
    targets = []
    if isinstance(opt, str) and opt not in ("auto", "1", "true"):
        targets.append((".", opt))
    else:
        targets = [(u["path"], u["commands"]["test"]) for u in ctx.d["units"] if u["commands"].get("test")]
    if not targets:
        res.status, res.reason = "blocked", "No test command discovered; pass --run-tests '<command>'."
        return
    for path, cmd in targets:
        cwd = os.path.join(ctx.repo.root, path)
        try:
            p = subprocess.run(shlex.split(cmd), cwd=cwd, capture_output=True, text=True, timeout=int(ctx.options.get("test_timeout", 900)),
                               env={**os.environ, "CI": "1"})
            tail = redact((p.stdout + p.stderr)[-1500:])
            ref = (path + "/" if path != "." else "") + "(command)"
            if p.returncode == 0:
                res.observe("TEST-003", f"`{cmd}` in {path} exited 0", None, None, satisfies=True, excerpt=tail.splitlines()[-1] if tail.strip() else "")
                res.artifacts.setdefault("test_runs", []).append({"unit": path, "command": cmd, "exit_code": 0, "output_tail": tail})
            else:
                res.finding("TEST-003", ref, 1, f"`{cmd}` in {path} exited {p.returncode}", "high", tail.splitlines()[-1] if tail.strip() else "")
                res.artifacts.setdefault("test_runs", []).append({"unit": path, "command": cmd, "exit_code": p.returncode, "output_tail": tail})
        except (OSError, subprocess.TimeoutExpired) as exc:
            res.finding("TEST-003", path, 1, f"`{cmd}` could not complete: {type(exc).__name__}", "medium")
    res.coverage = f"{len(targets)} test commands executed"
