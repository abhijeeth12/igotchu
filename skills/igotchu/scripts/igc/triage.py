"""Change triage: how much engineering attention does this change deserve?

Classifies changed files into risk categories, runs fast deterministic detectors on
just those files, and tells the agent which references and checks are relevant.
Used by the review workflow and the optional PostToolUse hook.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional

from .detectors import Ctx
from .discover import discover
from .kb import retrieve_kb
from .util import Repo, is_test_path, run

# category -> (path regex, added-line content regex, base risk, references, related checks)
CATEGORIES = {
    "secrets-config": (r"(^|/)\.env|secrets?|credentials", r"(?i)(secret|api_?key|private_?key|password)\s*[:=]", "high",
                       ["topics/security.md"], ["SEC-SECRETS-001", "SEC-SECRETS-002", "SEC-SECRETS-004"]),
    "auth": (r"(?i)auth|login|session|permission|rbac|acl|guard|policy|middleware\.|passport|oauth|jwt", r"(?i)jwt|session|password|role|permission|authori[sz]e|authenticate|cookie",
             "high", ["topics/security.md", "domains/backend.md"], ["BE-AUTH-001", "BE-AUTHZ-001", "BE-AUTHZ-002", "SEC-SESS-001", "SEC-AUTH-001", "SEC-PWD-001"]),
    "payments": (r"(?i)payment|billing|checkout|invoice|subscription|stripe|razorpay|paypal|refund|wallet|ledger|order", r"(?i)stripe|amount|charge|refund|paymentIntent|currency|idempoten",
                 "high", ["domains/payments-commerce.md"], ["PAY-IDEMP-001", "PAY-AMOUNT-001", "PAY-STATE-001", "BE-WEBHOOK-001", "BE-CONC-001"]),
    "webhooks": (r"(?i)webhook", r"(?i)webhook|signature", "high", ["domains/backend.md"], ["BE-WEBHOOK-001", "BE-WEBHOOK-002"]),
    "data-schema": (r"(?i)migration|schema\.prisma|(^|/)models?\.py$|/models/|/entities/|\.sql$|alembic|db/schema|drizzle", r"(?i)\b(ALTER|DROP|CREATE\s+TABLE|RENAME|add_column|drop_column)\b",
                    "high", ["domains/data.md"], ["DATA-MIG-001", "DATA-MIG-002", "DATA-SCHEMA-001", "DATA-SCHEMA-002"]),
    "api-surface": (r"(?i)(^|/)(routes?|controllers?|api|handlers?|endpoints?|resolvers?)(/|\.)|views\.py$|route\.(t|j)s$", r"(?i)app\.(get|post|put|patch|delete)|router\.|@(app|router)\.|@(Get|Post|Put|Delete)|export\s+(async\s+)?function\s+(GET|POST|PUT|PATCH|DELETE)",
                    "medium", ["domains/backend.md", "topics/security.md"], ["BE-AUTH-001", "BE-AUTHZ-001", "BE-VAL-001", "BE-PAGE-001", "BE-ERR-001"]),
    "background-jobs": (r"(?i)(^|/)(jobs?|workers?|queues?|tasks?|cron|consumers?)(/|\.)", r"(?i)bull|celery|queue|cron|schedule|consumer|retry", "medium",
                        ["domains/backend.md"], ["BE-JOB-001", "BE-JOB-002", "BE-IDEMP-001", "BE-RETRY-001"]),
    "llm": (r"(?i)prompt|llm|agent|rag|embedding|completion", r"(?i)openai|anthropic|completions|messages\.create|generateText|system[_ ]?prompt|tool_choice", "medium",
            ["domains/ai-ml.md"], ["AI-PI-001", "AI-OUT-001", "AI-COST-001", "AI-REL-001", "AI-EVAL-001", "AI-TOOL-001"]),
    "infra": (r"(?i)Dockerfile|docker-compose|compose\.ya?ml|\.tf$|(^|/)(k8s|kubernetes|helm|charts|deploy|infra)/|serverless\.ya?ml|vercel\.json|fly\.toml|nginx", None, "medium",
              ["domains/devops-cloud.md"], ["INF-CTR-001", "INF-CTR-003", "INF-K8S-002", "INF-TF-001", "INF-TF-002", "INF-IAM-001"]),
    "ci": (r"^\.github/workflows/|\.gitlab-ci\.yml|\.circleci/|Jenkinsfile", None, "medium", ["domains/devops-cloud.md"], ["SC-CI-001", "SC-CI-002", "SC-CI-003", "SC-CI-004"]),
    "dependencies": (r"(^|/)(package\.json|requirements[^/]*\.txt|pyproject\.toml|go\.mod|Cargo\.toml|Gemfile|composer\.json|pubspec\.yaml)$", None, "medium",
                     ["topics/security.md"], ["SC-DEP-001", "SC-DEP-002", "SC-DEP-003"]),
    "frontend-ui": (r"\.(tsx|jsx|vue|svelte|astro|html)$|(^|/)components/", None, "low", ["domains/frontend.md"], ["FE-XSS-001", "FE-A11Y-001", "FE-A11Y-003", "FE-STATE-001"]),
    "seo": (r"(?:^|/)(?:public/|static/)?(?:robots\.txt|sitemap[^/]*\.xml)$|(?:^|/)(?:src/)?app/(?:robots|sitemap)\.(?:t|j)s$|robots\.txt\.(?:t|j)s$|next-sitemap\.config|(?:^|/)(?:vercel\.json|netlify\.toml|_headers|_redirects)$",
            r"(?i)\b(?:metadataBase|generateMetadata|NextSeo|useSeoMeta|useHead|rel=['\"]canonical|application/ld\+json|X-Robots-Tag|noindex|hreflang|trailingSlash|notFound)\b",
            "medium", ["domains/content-seo.md"], ["SEO-META-001", "SEO-CRAWL-001", "SEO-CRAWL-002", "SEO-CANON-001", "SEO-RENDER-001", "SEO-REDIR-001", "SEO-OG-001", "SEO-INDEX-001", "CONTENT-001"]),
    "mobile": (r"(?i)AndroidManifest\.xml|Info\.plist|(^|/)(ios|android)/|\.dart$|\.swift$|\.kt$", None, "medium", ["domains/mobile.md"], ["MOB-SEC-001", "MOB-NET-001"]),
    "tests": (None, None, "none", ["topics/testing.md"], []),
    "docs": (r"\.(md|mdx|txt|rst)$|(^|/)docs/|LICENSE", None, "none", [], []),
}
RISK_RANK = ["none", "low", "medium", "high", "critical"]
DESTRUCTIVE = re.compile(r"(?i)\bDROP\s+(TABLE|COLUMN)\b|\bTRUNCATE\b|op\.drop_|RemoveField|remove_column")
QUICK_DETECTORS = ["secrets", "code_patterns", "migrations", "payments", "webhooks", "ci_actions", "docker", "llm", "frontend"]


def changed_files(root: str, base: Optional[str] = None, staged: bool = False) -> List[str]:
    if staged:
        out = run(["git", "-C", root, "diff", "--cached", "--name-only"]).stdout
    elif base:
        out = run(["git", "-C", root, "diff", "--name-only", f"{base}...HEAD"]).stdout + run(["git", "-C", root, "diff", "--name-only", "HEAD"]).stdout
    else:
        out = run(["git", "-C", root, "diff", "--name-only", "HEAD"]).stdout + run(["git", "-C", root, "ls-files", "-o", "--exclude-standard"]).stdout
    return sorted({l.strip() for l in out.splitlines() if l.strip()})


def added_lines(root: str, files: List[str], base: Optional[str], staged: bool) -> Dict[str, str]:
    args = ["git", "-C", root, "diff", "-U0"] + (["--cached"] if staged else [f"{base}...HEAD"] if base else ["HEAD"]) + ["--"] + files
    diff = run(args, timeout=60).stdout if files else ""
    out: Dict[str, List[str]] = {}
    cur = None
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            cur = line[6:]
        elif line.startswith("+") and not line.startswith("+++") and cur:
            out.setdefault(cur, []).append(line[1:])
    return {k: "\n".join(v) for k, v in out.items()}


def triage(root: str, files: Optional[List[str]] = None, base: Optional[str] = None, staged: bool = False, run_detectors: bool = True) -> Dict:
    repo = Repo(root)
    files = files if files is not None else (changed_files(root, base, staged) if repo.git.get("is_git") else [])
    files = [f for f in files if f]
    content = added_lines(root, files, base, staged) if repo.git.get("is_git") else {}
    cats: Dict[str, List[str]] = {}
    risk = "none"
    reasons = []
    for f in files:
        text = content.get(f) or (repo.read(f) or "")[:20000]
        matched = False
        if is_test_path(f):
            cats.setdefault("tests", []).append(f)
            continue
        for name, (prx, crx, base_risk, _, _) in CATEGORIES.items():
            if name in ("tests",):
                continue
            if (prx and re.search(prx, f)) or (crx and re.search(crx, text)):
                cats.setdefault(name, []).append(f)
                matched = True
                if RISK_RANK.index(base_risk) > RISK_RANK.index(risk):
                    risk = base_risk
        if not matched:
            cats.setdefault("general-code", []).append(f)
            risk = risk if RISK_RANK.index(risk) >= 1 else "low"
        if DESTRUCTIVE.search(text) and re.search(CATEGORIES["data-schema"][0], f):
            risk = "critical"
            reasons.append(f"destructive schema change in {f}")
    findings = []
    if run_detectors and files:
        sub = Repo(root)
        keep = set(files)
        sub.files = [f for f in sub.files if f in keep]
        disc = discover(root)
        ctx = Ctx(sub, disc, {"changed_files": files})
        for name in QUICK_DETECTORS:
            r = ctx.result(name)
            for x in r.findings:
                if x["file"] in keep and x["confidence"] in ("high", "medium"):
                    findings.append(dict(x, detector=name))
        if "seo" in cats or (disc["signals"].get("content_site", {}).get("strength") == "strong" and "frontend-ui" in cats):
            full_ctx = Ctx(repo, disc, {"changed_files": files})
            seo_res = full_ctx.result("seo")
            for x in seo_res.findings:
                if (x["file"] in keep or x["file"] == "(repository root)") and x["confidence"] in ("high", "medium"):
                    findings.append(dict(x, detector="seo"))
        if any(x["check"].startswith("SEC-SECRETS") and x["confidence"] == "high" for x in findings):
            risk = "critical"
            reasons.append("high-confidence secret in changed files")
    if set(cats) <= {"docs", "tests"} and not findings:
        risk = "none" if "tests" not in cats else "low"
    depth = {"none": "skip", "low": "light", "medium": "standard", "high": "deep", "critical": "deep"}[risk]
    refs = sorted({r for c in cats for r in CATEGORIES.get(c, (None, None, None, [], []))[3]})
    checks = sorted({k for c in cats for k in CATEGORIES.get(c, (None, None, None, [], []))[4]})
    kb_patterns: List[Dict] = []
    kb_guides: List[Dict] = []
    if files and depth != "skip":
        disc = disc if "disc" in locals() else discover(root)
        kb_data = retrieve_kb(root, focus="all", discovery=disc, query=" ".join(sorted(cats)), top_k=4, files=files)
        kb_patterns = [
            {
                "id": p["id"],
                "title": p["title"],
                "checks": p.get("checks") or [],
                "symptom": p.get("symptom", ""),
                "probe_steps": (p.get("probe_steps") or [])[:2],
                "false_positive_guard": p.get("false_positive_guard", ""),
            }
            for p in (kb_data.get("patterns") or [])
        ]
        kb_guides = [
            {"slug": g["slug"], "path": g["path"], "title": g["title"]}
            for g in (kb_data.get("guides") or [])[:3]
        ]
    return {"files": files, "categories": cats, "risk": risk, "reasons": reasons, "review_depth": depth,
            "load_references": refs, "related_checks": checks, "quick_findings": findings,
            "kb_patterns": kb_patterns, "kb_guides": kb_guides}


def summarize(t: Dict) -> str:
    if not t["files"]:
        return "No changed files detected (pass --files or --base)."
    L = [f"Risk: {t['risk'].upper()}  -> review depth: {t['review_depth']}"]
    for r in t["reasons"]:
        L.append(f"  ! {r}")
    for c, fs in sorted(t["categories"].items()):
        L.append(f"  {c}: {', '.join(fs[:6])}{' ...' if len(fs) > 6 else ''}")
    if t["load_references"]:
        L.append("Load references: " + ", ".join(t["load_references"]))
    if t.get("kb_guides"):
        L.append("Local KB guides: " + ", ".join(g["path"] for g in t["kb_guides"]))
    if t["related_checks"]:
        L.append("Related checks: " + ", ".join(t["related_checks"]))
    if t.get("kb_patterns"):
        L.append(f"Local RAG patterns ({len(t['kb_patterns'])}):")
        for p in t["kb_patterns"]:
            L.append(f"  - [{p['id']}] {p['title']}")
            if p.get("false_positive_guard"):
                L.append(f"    Guard: {p['false_positive_guard']}")
    if t["quick_findings"]:
        L.append(f"Deterministic findings in changed files ({len(t['quick_findings'])}):")
        for f in t["quick_findings"][:25]:
            L.append(f"  - {f['check']} {f['file']}:{f['line']} [{f['confidence']}] {f['message']}")
    return "\n".join(L)
