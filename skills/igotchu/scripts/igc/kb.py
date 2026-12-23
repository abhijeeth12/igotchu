"""Deterministic stdlib knowledge-base retriever (local RAG) and pattern promoter.

Indexes local framework guides, dated standards timelines, and distilled SEO/engineering
pattern cards under `skills/igotchu/kb/` using tag, stack, signal, file-trigger, and
pure-Python BM25-style term matching (zero external dependencies).
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from .discover import discover
from .util import Repo, now_iso, read_json, skill_dir, write_json

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_./:-]{1,}")
_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "into", "when", "only",
    "not", "are", "was", "were", "have", "has", "will", "can", "may", "all",
    "any", "use", "using", "check", "checks", "page", "pages", "site", "sites",
})


def _kb_root() -> str:
    return os.path.join(skill_dir(), "kb")


def _tokenize(text: str) -> List[str]:
    return [
        t for t in _TOKEN_RE.findall((text or "").lower())
        if t not in _STOPWORDS and len(t) >= 2
    ]


def _extract_repo_context(
    repo_root: str,
    discovery: Optional[Dict[str, Any]] = None,
    focus_files: Optional[List[str]] = None,
) -> Dict[str, Any]:
    disc = discovery or discover(repo_root)
    stacks: Set[str] = set()
    signals: Set[str] = {
        k for k, v in (disc.get("signals") or {}).items()
        if v == "strong" or (isinstance(v, dict) and v.get("strength") == "strong")
    }
    files: List[str] = list(Repo(repo_root).files[:2000])
    focus_norm = [f.replace("\\", "/").lstrip("./") for f in (focus_files or []) if f]
    for fn in focus_norm:
        if fn not in files:
            files.append(fn)

    def _peek(rel_path: str, limit: int = 8192) -> str:
        try:
            with open(os.path.join(repo_root, rel_path), encoding="utf-8", errors="ignore") as fh:
                return fh.read(limit)
        except OSError:  # Skip unreadable or broken-symlink files safely.
            return ""

    for rel in files:
        low = rel.lower().replace("\\", "/")
        if low.startswith(("content/", "src/content/", "docs/", "posts/", "blog/")) and low.endswith((".mdx", ".md")):
            stacks.add("mdx")
        if "contentlayer.config." in low or "contentlayer" in low:
            stacks.add("contentlayer")
        if "lib/shopify" in low or "/shopify/" in low or low.startswith("shopify"):
            stacks.add("shopify")
        if low.endswith(("proxy.ts", "proxy.js", "middleware.ts", "middleware.js")):
            mw = _peek(rel).lower()
            if "detectbot" in mw or "@arcjet/" in mw or "arcjet" in mw:
                stacks.add("@arcjet/next")
            if "cloudflare" in mw:
                stacks.add("cloudflare")
        if low.endswith((".ts", ".js")) and ("constants" in low or "shopify" in low):
            cfg_txt = _peek(rel).lower()
            if "/api/20" in cfg_txt or "shopify" in cfg_txt:
                stacks.add("shopify")
        if low.endswith((".ts", ".tsx", ".js", ".jsx")):
            head = _peek(rel, 6144)
            if '"use server"' in head or "'use server'" in head:
                stacks.add("use server")
            if "unstable_cache" in head or '"use cache"' in head or "'use cache'" in head or "force-static" in head:
                stacks.add("unstable_cache")
            if "@mcp.tool" in head or "McpServer" in head or "server.tool(" in head or "@modelcontextprotocol" in head:
                stacks.add("mcp")
            if "allowDangerousEmailAccountLinking" in head or "next-auth" in head or "getServerSession" in head or "getToken(" in head:
                stacks.add("next-auth")
            if "saml" in low or "dsync" in low or "scim" in low or "jackson" in head.lower():
                stacks.update({"saml", "scim"})
        if low.startswith(("pages/", "src/pages/")) and low.endswith((".ts", ".tsx", ".js", ".jsx")):
            stacks.add("nextjs-pages-router")
        if low.endswith(".go"):
            stacks.add("go")
            go_txt = _peek(rel, 6144)
            if "mcp.NewServer" in go_txt or "mcp.AddTool" in go_txt or "modelcontextprotocol" in go_txt:
                stacks.add("mcp")
            if "connectrpc.com" in go_txt or "connect.Request" in go_txt or "pb." in go_txt:
                stacks.add("connectrpc")
            if "golang.org/x/oauth2" in go_txt or "saml" in low:
                stacks.add("oauth")
        if low == "go.mod" or low.endswith("/go.mod"):
            stacks.add("go")
            gomod = _peek(rel, 32768).lower()
            for mod_key, tag in (
                ("connectrpc.com/connect", "connectrpc"),
                ("google.golang.org/grpc", "grpc"),
                ("grpc-gateway", "grpc"),
                ("golang-jwt/jwt", "jwt"),
                ("disintegration/imaging", "imaging"),
                ("yuin/goldmark", "goldmark"),
                ("modelcontextprotocol/go-sdk", "mcp"),
                ("labstack/echo", "echo"),
                ("gin-gonic/gin", "gin"),
            ):
                if mod_key in gomod:
                    stacks.add(tag)
        if low.endswith(".py"):
            head = _peek(rel, 4096)
            if "FastMCP" in head or "@mcp.tool" in head or "mcp.server" in head:
                stacks.add("mcp")
            if "torch.load" in head or "pickle.loads" in head or "yaml.load" in head:
                stacks.add("serialization")
        if low.endswith(".sql") or "/supabase/" in low or "/migrations/" in low:
            sql_txt = _peek(rel, 8192).lower()
            if "create policy" in sql_txt or "enable row level security" in sql_txt:
                stacks.update({"rls", "postgres"})
            if "security definer" in sql_txt:
                stacks.update({"rls", "postgres"})
            if "auth.uid()" in sql_txt:
                stacks.add("supabase")
        if low.endswith(".tf"):
            tf_txt = _peek(rel, 12288).lower()
            if "aws_instance" in tf_txt or "aws_launch_template" in tf_txt or "metadata_options" in tf_txt:
                stacks.update({"terraform", "aws"})
            if "aws_eks" in tf_txt or "eks" in low:
                stacks.update({"terraform", "aws", "eks"})
            if "assumerolewithwebidentity" in tf_txt or "irsa" in low or "oidc" in tf_txt:
                stacks.add("irsa")
            if "helm_release" in tf_txt or 'provider "kubernetes"' in tf_txt:
                stacks.update({"kubernetes", "helm"})
        if low.endswith((".yaml", ".yml")):
            ytxt = _peek(rel, 4096)
            if "ValidatingWebhookConfiguration" in ytxt or "MutatingWebhookConfiguration" in ytxt:
                stacks.add("admission-webhook")
        if low.startswith(".github/workflows/") and low.endswith((".yml", ".yaml")):
            stacks.add("github-actions")
            wf_txt = _peek(rel, 8192).lower()
            if "pull_request_target" in wf_txt or "workflow_run" in wf_txt:
                stacks.add("pull_request_target")

    for u in disc.get("units") or []:
        for a in ((u.get("seo_profile") or {}).get("seo_artifacts") or []):
            s = str(a).replace("\\", "/")
            if s not in files:
                files.append(s)
        for ts in (u.get("technologies") or {}).values():
            if not isinstance(ts, list):
                continue
            for t in ts:
                if isinstance(t, dict):
                    name = str(t.get("name") or "").lower()
                    if name:
                        stacks.add(name)
                elif isinstance(t, str):
                    stacks.add(t.split(" (", 1)[0].lower())
        pkg_path = os.path.join(repo_root, u.get("path") or ".", "package.json")
        if os.path.isfile(pkg_path):
            pkg = read_json(pkg_path) or {}
            for sec in ("dependencies", "devDependencies"):
                deps = pkg.get(sec)
                if isinstance(deps, dict):
                    for dep_name in deps:
                        stacks.add(str(dep_name).lower())

    return {"discovery": disc, "stacks": stacks, "signals": signals, "files": files, "focus_files": focus_norm}


def _bm25_like_score(query_tokens: List[str], doc_tokens: List[str], df_map: Dict[str, int], n_docs: int) -> float:
    if not query_tokens or not doc_tokens or n_docs <= 0:
        return 0.0
    tf_map: Dict[str, int] = {}
    for tok in doc_tokens:
        tf_map[tok] = tf_map.get(tok, 0) + 1
    avg_dl = 60.0
    dl = max(1, len(doc_tokens))
    k1 = 1.5
    b = 0.75
    norm_dl = 1.0 - b + b * (dl / avg_dl)
    score = 0.0
    for qt in set(query_tokens):
        tf = tf_map.get(qt, 0)
        if tf <= 0:
            continue
        df = df_map.get(qt, 1)
        # Rational IDF approximation in [0.2, ~4.0] without requiring math.log
        idf = max(0.2, (n_docs - df + 0.5) / (df + 0.5))
        if idf > 4.0:
            idf = 4.0
        tf_sat = (tf * (k1 + 1.0)) / (tf + k1 * norm_dl)
        score += idf * tf_sat
    return round(score, 3)


def _load_pattern_cards(kb_root: str) -> List[Dict[str, Any]]:
    pdir = os.path.join(kb_root, "patterns")
    cards: List[Dict[str, Any]] = []
    if not os.path.isdir(pdir):
        return cards
    for fn in sorted(os.listdir(pdir)):
        if not fn.endswith(".json"):
            continue
        default_domain = "content-seo" if fn == "seo.json" else fn[:-5]
        data = read_json(os.path.join(pdir, fn))
        if isinstance(data, dict):
            for p in data.get("patterns") or []:
                if isinstance(p, dict) and p.get("id"):
                    card = dict(p)
                    card.setdefault("domains", [default_domain])
                    card["_source_file"] = fn[:-5]
                    cards.append(card)
    return cards


def _load_framework_guides(kb_root: str) -> List[Dict[str, Any]]:
    fdir = os.path.join(kb_root, "frameworks")
    guides: List[Dict[str, Any]] = []
    if not os.path.isdir(fdir):
        return guides
    for fn in sorted(os.listdir(fdir)):
        if not fn.endswith(".md"):
            continue
        path = os.path.join(fdir, fn)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        slug = fn[:-3]
        guides.append({
            "id": f"GUIDE-{slug.upper()}",
            "slug": slug,
            "path": os.path.relpath(path, skill_dir()).replace("\\", "/"),
            "title": (text.splitlines()[0].lstrip("# ").strip() if text.splitlines() else slug),
            "content": text,
        })
    return guides


def _load_timeline_rules(kb_root: str) -> List[Dict[str, Any]]:
    sdir = os.path.join(kb_root, "standards")
    rules: List[Dict[str, Any]] = []
    if not os.path.isdir(sdir):
        return rules
    for fn in sorted(os.listdir(sdir)):
        if not fn.endswith(".json"):
            continue
        default_domain = "content-seo" if fn.startswith("seo") else ("security" if fn.startswith("security") else "platform")
        data = read_json(os.path.join(sdir, fn))
        if isinstance(data, dict):
            for r in data.get("rules") or []:
                if isinstance(r, dict) and r.get("id"):
                    rule = dict(r)
                    rule.setdefault("_standard_domain", default_domain)
                    rules.append(rule)
    return rules


_SEC_CHECK_PREFIXES = (
    "SEC-", "SC-", "AI-PI", "AI-TOOL", "AI-RAG", "AI-OUT", "BE-AUTH", "BE-ACT", "BE-WEBHOOK",
    "FS-AUTH", "FE-SEC", "FE-XSS", "FE-CACHE", "INF-CTR", "INF-TF-", "INF-IAM", "INF-IMDS",
    "INF-EGR", "MOB-SEC", "MOB-NET", "MOB-DEEP", "OPS-LOG-002", "PAY-SEC", "PAY-AMOUNT", "PAY-TIME",
)
_RELEASE_DOMAINS = frozenset({"operations", "infrastructure", "data", "backend", "payments", "ai-ml", "universal", "mobile", "supply-chain"})


def _card_matches_focus(card: Dict[str, Any], focus: str, signals: Set[str]) -> bool:
    f = (focus or "all").lower().strip()
    doms = {str(d).lower() for d in (card.get("domains") or [])}
    checks = [str(c).upper() for c in (card.get("checks") or [])]
    if f == "seo":
        return "content-seo" in doms and card.get("_source_file") == "seo"
    if f == "all":
        if "content-seo" in doms and card.get("_source_file") == "seo" and "content_site" not in signals and "noindex_app" in signals:
            return False
        return True
    if f == "security":
        return bool(doms & {"security", "supply-chain"}) or any(c.startswith(_SEC_CHECK_PREFIXES) for c in checks)
    if f == "release":
        return bool(doms & _RELEASE_DOMAINS) or "frontend" in doms and any(c.startswith(("FE-PERF", "FE-HYDR", "FE-CACHE")) for c in checks)
    if f == "content-seo":
        return "content-seo" in doms
    return f in doms


_TRIGGER_BOUNDARY_CACHE: Dict[str, re.Pattern] = {}


def _match_file_trigger(trig: str, files_lower: List[str], file_blob: str) -> bool:
    t = (trig or "").strip().lower()
    if not t:
        return False
    if "/" in t or t.startswith("."):
        return t in file_blob
    pat = _TRIGGER_BOUNDARY_CACHE.get(t)
    if pat is None:
        pat = re.compile(rf"(?:^|[^a-z0-9]){re.escape(t)}(?:$|[^a-z0-9])")
        _TRIGGER_BOUNDARY_CACHE[t] = pat
    return any(pat.search(fp) for fp in files_lower)


def retrieve_kb(
    repo_root: str,
    focus: str = "seo",
    discovery: Optional[Dict[str, Any]] = None,
    query: str = "",
    top_k: Optional[int] = None,
    files: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Retrieve the highest-signal pattern cards, framework guides, and dated standards for repo_root."""
    focus_low_eff = (focus or "all").lower().strip()
    if top_k is None:
        if focus_low_eff == "all":
            top_k = 24
        elif focus_low_eff == "release":
            top_k = 16
        elif focus_low_eff == "security":
            top_k = 10
        else:
            top_k = 8
    kb_root = _kb_root()
    ctx = _extract_repo_context(repo_root, discovery, focus_files=files)
    stacks: Set[str] = ctx["stacks"]
    signals: Set[str] = ctx["signals"]
    repo_files: List[str] = ctx["files"]
    focus_files_norm: List[str] = [f.lower() for f in (ctx.get("focus_files") or [])]

    q_tokens = _tokenize(query)
    ctx_tokens = q_tokens + _tokenize(" ".join(sorted(stacks))) + _tokenize(" ".join(sorted(signals)))
    files_lower = [f.lower().replace("\\", "/") for f in repo_files[:2000]]
    file_blob = " ".join(files_lower)
    focus_blob = " ".join(focus_files_norm)

    # 1. Score Pattern Cards
    cards = [c for c in _load_pattern_cards(kb_root) if _card_matches_focus(c, focus, signals)]
    card_docs = [
        _tokenize(" ".join([
            c.get("title", ""),
            c.get("symptom", ""),
            " ".join(c.get("stacks") or []),
            " ".join(c.get("signals") or []),
            " ".join(c.get("file_triggers") or []),
            " ".join(c.get("checks") or []),
        ]))
        for c in cards
    ]
    df_map: Dict[str, int] = {}
    for dtoks in card_docs:
        for t in set(dtoks):
            df_map[t] = df_map.get(t, 0) + 1

    q_set = set(q_tokens)
    scored_patterns: List[Tuple[float, Dict[str, Any]]] = []
    for card, dtoks in zip(cards, card_docs):
        c_stacks = {s.lower() for s in (card.get("stacks") or [])}
        c_signals = {s.lower() for s in (card.get("signals") or [])}
        c_triggers = [str(t).lower() for t in (card.get("file_triggers") or [])]

        # Enforce strict prerequisite gating so unrelated framework/WAF/i18n cards never leak
        req = card.get("require_any")
        if isinstance(req, dict):
            req_stacks = {str(s).lower() for s in (req.get("stacks") or [])}
            req_signals = {str(s).lower() for s in (req.get("signals") or [])}
            req_trigs = [str(t).lower() for t in (req.get("triggers") or [])]
            req_hit = bool(
                (req_stacks & stacks)
                or (req_signals & signals)
                or any(_match_file_trigger(tr, files_lower, file_blob) for tr in req_trigs)
                or (q_set and (req_stacks & q_set or req_signals & q_set))
            )
            if not req_hit:
                continue

        # Enforce negative exclude gating when configured
        excl = card.get("exclude_any")
        if isinstance(excl, dict):
            ex_stacks = {str(s).lower() for s in (excl.get("stacks") or [])}
            ex_signals = {str(s).lower() for s in (excl.get("signals") or [])}
            ex_trigs = [str(t).lower() for t in (excl.get("triggers") or [])]
            if (ex_stacks & stacks) or (ex_signals & signals) or any(_match_file_trigger(tr, files_lower, file_blob) for tr in ex_trigs):
                continue

        stack_hits = sorted(c_stacks & stacks)
        sig_hits = sorted(c_signals & signals)
        trig_hits = [tr for tr in c_triggers if _match_file_trigger(tr, files_lower, file_blob)]
        focus_hits = [tr for tr in c_triggers if focus_files_norm and _match_file_trigger(tr, focus_files_norm, focus_blob)]

        # Suppress pure i18n cards unless repo actually has i18n_site
        if "i18n_site" in c_signals and "i18n_site" not in signals and not (q_set & {"i18n", "hreflang", "locale", "i18n_site"}):
            continue
        # Suppress ecommerce-only cards when not ecommerce
        if "ecommerce" in c_signals and "ecommerce" not in signals and not stack_hits and not (q_set & {"ecommerce", "shopify", "product", "medusa"}):
            continue

        score = 0.0
        score += len(stack_hits) * 4.0
        score += len(sig_hits) * 2.5
        score += len(trig_hits) * 3.5
        score += len(focus_hits) * 5.0
        score += _bm25_like_score(ctx_tokens, dtoks, df_map, max(1, len(cards)))

        if score > 0 or q_set:
            item = dict(card)
            item["_score"] = round(score, 2)
            item["_matched"] = {
                "stacks": stack_hits,
                "signals": sig_hits,
                "file_triggers": trig_hits,
            }
            scored_patterns.append((score, item))

    scored_patterns.sort(key=lambda x: (-x[0], x[1].get("id", "")))
    if (focus or "").lower() == "all" and len(scored_patterns) > top_k:
        # Round-robin diversify top cards across primary domains with proportional per-domain cap
        # so multi-domain audits do not starve security lifecycle or SEO/content pattern cards.
        selected: List[Dict[str, Any]] = []
        seen_ids: Set[str] = set()
        per_dom: Dict[str, int] = {}
        dom_cap = 4 if top_k >= 20 else (3 if top_k >= 14 else 2)
        for _, item in scored_patterns:
            prim = (item.get("domains") or [item.get("_source_file") or "general"])[0]
            if per_dom.get(prim, 0) < dom_cap:
                selected.append(item)
                seen_ids.add(item["id"])
                per_dom[prim] = per_dom.get(prim, 0) + 1
                if len(selected) >= top_k:
                    break
        if len(selected) < top_k:
            for _, item in scored_patterns:
                if item["id"] not in seen_ids:
                    selected.append(item)
                    seen_ids.add(item["id"])
                    if len(selected) >= top_k:
                        break
        top_patterns = selected
    else:
        top_patterns = [item for _, item in scored_patterns[:top_k]]

    # 2. Score Framework Guides (domain + focus + stack gated)
    guides = _load_framework_guides(kb_root)
    guide_specs: Dict[str, Tuple[Set[str], Tuple[str, ...]]] = {
        "nextjs-app-router": ({"seo", "content-seo", "all"}, ("next",)),
        "astro": ({"seo", "content-seo", "all"}, ("astro",)),
        "contentlayer-mdx": ({"seo", "content-seo", "all"}, ("contentlayer", "contentlayer2", "next-contentlayer", "@next/mdx", "velite", "mdx", "content/docs/", "content/blog/")),
        "waf-and-ai-crawlers": ({"seo", "content-seo", "security", "all"}, ("@arcjet/next", "cloudflare", "detectbot")),
        "ecommerce-and-i18n": ({"seo", "content-seo", "all"}, ("i18n_site", "ecommerce", "shopify", "@shopify/hydrogen", "next-intl", "i18next", "medusa")),
        "nextjs-server-actions-rsc": ({"all", "security", "frontend", "backend", "release"}, ("use server", "unstable_cache")),
        "auth-lifecycle-and-multitenant-saas": ({"all", "security", "backend", "data", "release"}, ("next-auth", "@auth/core", "passport", "@boxyhq/saml-jackson", "@boxyhq/saml20", "multitenant", "cookies_session", "password_auth", "saml", "scim")),
        "go-connectrpc-and-http-servers": ({"all", "security", "backend", "operations", "release"}, ("go", "connectrpc", "grpc", "go.mod")),
        "postgres-rls-and-locking": ({"all", "security", "data", "backend", "release"}, ("pg", "postgres", "psycopg2", "psycopg", "asyncpg", "prisma", "@prisma/client", "drizzle-orm", "sqlalchemy", "alembic", "rls", "supabase", "@supabase/supabase-js")),
        "stripe-webhooks-and-checkout": ({"all", "security", "payments", "backend", "release"}, ("stripe", "@stripe/stripe-js", "payments")),
        "github-actions-and-supply-chain": ({"all", "security", "supply-chain", "infrastructure", "release"}, ("github-actions", "pull_request_target", ".github/workflows/")),
        "llm-rag-and-mcp": ({"all", "security", "ai-ml", "release"}, ("llm", "rag", "llm_tools", "mcp", "openai", "anthropic", "@google/genai", "google-genai", "langchain", "pgvector", "chromadb")),
        "terraform-k8s-and-containers": ({"all", "security", "infrastructure", "release"}, ("terraform", "kubernetes", "docker", "eks", "irsa", "helm", ".tf", "dockerfile")),
        "python-async-and-django": ({"all", "security", "backend", "data", "operations", "release"}, ("fastapi", "starlette", "django", "djangorestframework", "flask", "aiohttp", "pydantic")),
        "mobile-expo-react-native": ({"all", "security", "mobile", "frontend", "release"}, ("react-native", "expo", "flutter", "eas.json", "androidmanifest.xml")),
    }
    focus_low = (focus or "all").lower().strip()
    seo_allowed_in_all = "content_site" in signals or "ecommerce" in signals or "i18n_site" in signals or "noindex_app" not in signals
    selected_guides: List[Dict[str, Any]] = []
    for g in guides:
        doms, trigs = guide_specs.get(g["slug"], ({"all"}, ()))
        if focus_low == "seo" and "seo" not in doms:
            continue
        if focus_low not in ("all", "seo") and focus_low not in doms:
            continue
        if focus_low == "all" and doms <= {"seo", "content-seo", "all"} and not seo_allowed_in_all:
            continue
        if g["slug"] in ("nextjs-app-router", "astro", "contentlayer-mdx", "ecommerce-and-i18n") and focus_low != "seo" and "content_site" not in signals:
            continue
        if g["slug"] == "waf-and-ai-crawlers" and focus_low == "security" and not ({"@arcjet/next", "cloudflare", "detectbot"} & stacks):
            continue
        if g["slug"] == "nextjs-server-actions-rsc" and "use server" not in stacks and "unstable_cache" not in stacks and not any("/app/" in fp or fp.startswith("app/") for fp in files_lower):
            continue
        if g["slug"] == "postgres-rls-and-locking" and "rls" not in stacks and "supabase" not in stacks and "prisma" not in stacks and "sqlalchemy" not in stacks and "pg" not in stacks:
            continue
        matched = [
            tr for tr in trigs
            if tr in stacks or tr in signals or _match_file_trigger(tr, files_lower, file_blob)
        ]
        if g["slug"] == "mobile-expo-react-native" and "mobile" in signals and "mobile" not in matched:
            matched.append("mobile")
        if matched or (query and any(qt in g["content"].lower() for qt in _tokenize(query))):
            g_out = dict(g)
            g_out["_matched"] = matched
            selected_guides.append(g_out)

    # 3. Relevant Dated Standards & Deprecation Guardrails
    timeline = _load_timeline_rules(kb_root)
    active_checks = {c for p in top_patterns for c in (p.get("checks") or [])}
    selected_timeline: List[Dict[str, Any]] = []
    for r in timeline:
        r_dom = r.get("_standard_domain", "platform")
        r_checks = set(r.get("checks") or [])
        if focus_low == "seo" and r_dom != "content-seo":
            continue
        if focus_low == "security" and r_dom == "content-seo":
            continue
        evergreen = (
            (r.get("id") in ("CWV-INP-REPLACES-FID", "SCHEMA-RETIRED-RICH-RESULTS", "LLMS-TXT-NO-RANKING-WEIGHT") and (focus_low == "seo" or "content_site" in signals))
            or (r.get("id") == "OWASP-TOP10-2025" and focus_low in ("all", "security"))
            or (r.get("id") == "OWASP-LLM-VERSIONING-2025-2026" and bool(signals & {"llm", "llm_tools", "rag"}))
            or (r.get("id") == "STRIPE-GLOBAL-APIKEY-AND-PMT-DEPRECATED" and "payments" in signals)
        )
        if not active_checks and r_dom == "content-seo" and focus_low == "seo":
            selected_timeline.append(r)
        elif (r_checks & active_checks) or evergreen:
            selected_timeline.append(r)

    return {
        "repo_root": repo_root,
        "focus": focus,
        "retrieved_at": now_iso(),
        "context": {
            "stacks": sorted(stacks)[:25],
            "signals": sorted(signals),
        },
        "patterns": top_patterns,
        "guides": selected_guides,
        "timeline_rules": selected_timeline,
    }


def format_kb_markdown(retrieved: Dict[str, Any]) -> str:
    """Render retrieved local KB slices into a compact markdown brief for audit agents."""
    focus = retrieved.get("focus") or "all"
    lines = [
        f"# Retrieved Local Knowledge Brief (RAG: {focus})",
        "",
        f"Context signals: `{', '.join(retrieved['context']['signals']) or 'none'}` | "
        f"Matched packages/tech: `{', '.join(retrieved['context']['stacks'][:12]) or 'standard'}`",
        "",
        "## Applicable Pattern Cards",
        "",
    ]
    for p in retrieved.get("patterns") or []:
        m = p.get("_matched") or {}
        why = ", ".join(filter(None, [
            ("stacks=" + ",".join(m.get("stacks") or [])) if m.get("stacks") else "",
            ("signals=" + ",".join(m.get("signals") or [])) if m.get("signals") else "",
            ("files=" + ",".join(m.get("file_triggers") or [])) if m.get("file_triggers") else "",
        ])) or "keyword match"
        lines.append(f"### [{p['id']}] {p['title']} (`{', '.join(p.get('checks') or [])}`, {p.get('severity', 'minor')})")
        lines.append(f"- **Why retrieved:** {why}")
        lines.append(f"- **Failure pattern:** {p['symptom']}")
        for st in p.get("probe_steps") or []:
            lines.append(f"- **Verify in code:** {st}")
        if p.get("search_queries"):
            lines.append(f"- **Search queries:** " + " | ".join(f"`{q}`" for q in p["search_queries"]))
        if p.get("false_positive_guard"):
            lines.append(f"- **False-positive guard:** {p['false_positive_guard']}")
        lines.append("")

    if retrieved.get("guides"):
        lines.append("## Framework Guides Retrieved")
        lines.append("")
        for g in retrieved["guides"]:
            lines.append(f"### {g['title']} (`{g['path']}`)")
            lines.append(g["content"].strip())
            lines.append("")

    if retrieved.get("timeline_rules"):
        lines.append("## Dated Standards & Deprecation Guardrails")
        lines.append("")
        for r in retrieved["timeline_rules"]:
            lines.append(f"- **{r['id']}** (effective `{r['effective_date']}`): {r['summary']} (`{r['source']}`)")
        lines.append("")

    return "\n".join(lines)


def promote_pattern(
    pattern_id: str,
    title: str,
    checks: List[str],
    stacks: List[str],
    signals: List[str],
    file_triggers: List[str],
    symptom: str,
    probe_steps: List[str],
    search_queries: List[str],
    false_positive_guard: str,
    sources: List[str],
    severity: str = "minor",
    domain: str = "seo",
    domains: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Persist or update a distilled domain pattern card in `kb/patterns/<domain>.json`."""
    safe_domain = re.sub(r"[^a-z0-9-]+", "-", (domain or "seo").lower()).strip("-") or "seo"
    path = os.path.join(_kb_root(), "patterns", f"{safe_domain}.json")
    data = read_json(path) if os.path.isfile(path) else {"schema_version": "1", "patterns": []}
    patterns = list(data.get("patterns") or [])
    entry = {
        "id": pattern_id,
        "title": title,
        "domains": domains or (["content-seo"] if safe_domain == "seo" else [safe_domain]),
        "checks": checks,
        "stacks": stacks,
        "signals": signals,
        "file_triggers": file_triggers,
        "severity": severity,
        "symptom": symptom,
        "probe_steps": probe_steps,
        "search_queries": search_queries,
        "false_positive_guard": false_positive_guard,
        "verified_at": now_iso()[:10],
        "sources": sources,
    }
    idx = next((i for i, p in enumerate(patterns) if p.get("id") == pattern_id), None)
    if idx is not None:
        patterns[idx] = entry
    else:
        patterns.append(entry)
    data["patterns"] = patterns
    write_json(path, data)
    return entry
