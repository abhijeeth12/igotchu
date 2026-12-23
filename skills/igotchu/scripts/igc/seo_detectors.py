"""Modular static SEO detectors backed strictly by Python stdlib.

Correlates framework config, layout metadata inheritance, route boundaries,
rendering entrypoints, JSON-LD serialization, media attributes, i18n routing,
and robots/sitemap artifacts across the repository.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from typing import Dict, List, Optional, Set, Tuple

from .discover import (
    _env_guard_polarity,
    build_workspace_pkg_index,
    is_path_in_public_seo_scope,
    resolve_imported_ui_files as _discover_resolve_ui,
    unit_is_public_seo,
)
from .util import (
    extract_brace_block, is_error_template, is_fixture_path, is_generated_or_doc_html,
    is_test_path, strip_code_and_html_comments, strip_nested_braces,
)

JS_EXT = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")
UI_EXT = (".jsx", ".tsx", ".vue", ".svelte", ".astro", ".html", ".htm")
PY_EXT = (".py",)

PRIVATE_ROUTE_SEG_RE = re.compile(
    r"(?:^|/)(?:admin|dashboard|app|account|settings|billing|auth|login|signin|sign-in|signup|sign-up|portal|internal)(?:/|$)",
    re.I,
)


def _extract_auth_middleware_prefixes(ctx, files: List[str]) -> Tuple[str, ...]:
    """Read middleware/proxy matcher route prefixes shielded by auth middleware."""
    prefixes: List[str] = []
    for rel in files:
        if re.search(r"(?:^|/)(?:src/)?(?:middleware|proxy)\.(?:t|j)sx?$", rel):
            txt = ctx.repo.read(rel) or ""
            if not re.search(r"\bwithAuth\b|\bgetToken\b|\bgetServerSession\b|\bclerkMiddleware\b|\bauth\(", txt):
                continue
            m_mat = re.search(r"\bmatcher\s*:\s*\[([^\]]+)\]", txt, re.S)
            if m_mat:
                for lit in re.findall(r"['\"](/[^'\"]+)['\"]", m_mat.group(1)):
                    clean = re.sub(r"/:path\*?$|/\(\.\*\)$|\*$", "", lit).rstrip("/")
                    if clean and clean != "/" and clean not in prefixes:
                        prefixes.append(clean)
    return tuple(prefixes)


def _is_private_page(ctx, rel: str, auth_prefixes: Tuple[str, ...] = ()) -> bool:
    """True when page path is in private segments, auth middleware matchers, or performs an auth redirect."""
    sub = route_subpath(rel)
    if PRIVATE_ROUTE_SEG_RE.search(sub):
        return True
    norm_route = "/" + re.sub(r"\([^)]+\)/?", "", sub)
    norm_route = re.sub(r"/(?:page|index)\.[^/]+$", "", norm_route) or "/"
    if auth_prefixes and any(norm_route == p or norm_route.startswith(p + "/") for p in auth_prefixes):
        return True
    txt = ctx.repo.read(rel) or ""
    if (
        re.search(r"\b(?:getCurrentUser|getServerSession|currentUser|requireAuth|requireSession)\s*\(", txt)
        and re.search(r"\bredirect\s*\(\s*['\"/]", txt)
    ):
        return True
    return False

PAGE_TEMPLATE_RE = re.compile(
    r"(?:^|/)(?:src/)?app/(?:.+/)?page\.(?:t|j)sx?$|"
    r"(?:^|/)(?:src/)?pages/(?!api/|_app\.|_document\.|_error\.|404\.|500\.|_|.*/_)(?!.+\.(?:png|jpg|jpeg|webp|svg|gif|ico|xml|txt|json|rss)\.(?:t|j)sx?$)(?!robots\.txt\.(?:t|j)s$|sitemap[^/]*\.(?:t|j)s$|rss[^/]*\.(?:t|j)s$).+\.(?:t|j)sx?$|"
    r"(?:^|/)(?:src/)?pages/(?!api/|404\.|500\.|_|.*/_).+\.astro$|"
    r"(?:^|/)(?:src/)?routes/(?!api/|_|.*/_).*\+page\.svelte$|"
    r"(?:^|/)(?:src/)?pages/(?!api/|404\.|500\.|_|.*/_).+\.vue$",
)
LAYOUT_TEMPLATE_RE = re.compile(
    r"(?:^|/)(?:src/)?(?:app|pages)/(?:.+/)?(?:layout|_app|_document)\.(?:t|j)sx?$|"
    r"(?:^|/)(?:src/)?routes/.*\+layout\.svelte$|"
    r"(?:^|/)(?:src/)?layouts/.*\.(?:astro|vue)$",
)
ROBOTS_FILE_RE = re.compile(
    r"(?:^|/)(?:public/|static/)?robots\.txt$|(?:^|/)(?:src/)?app/robots\.(?:t|j)s$|robots\.txt\.(?:t|j)s$",
)
SITEMAP_FILE_RE = re.compile(
    r"(?:^|/)(?:public/|static/)?sitemap[^/]*\.xml$|(?:^|/)(?:src/)?app/sitemap\.(?:t|j)s$|sitemap\.xml\.(?:t|j)s$|next-sitemap\.config",
)
HEADER_CONFIG_RE = re.compile(
    r"(?:^|/)(?:next|nuxt|astro|svelte|remix)\.config\.\w+$|"
    r"(?:^|/)(?:vercel\.json|netlify\.toml|_redirects|_headers|(?:src/)?(?:middleware|proxy)\.(?:t|j)s)$",
)
BAD_HREFLANG_MAP = {
    "en-uk": "Use 'en-GB' instead of non-standard BCP 47 tag 'en-UK'",
    "jp": "Use ISO 639-1 language code 'ja' instead of 'jp'",
    "cz": "Use ISO 639-1 language code 'cs' instead of 'cz'",
}
XML_NS_ALLOW_RE = re.compile(
    r"http://(?:www\.)?(?:sitemaps\.org|w3\.org|schema\.org|purl\.org|ogp\.me|rdfs\.org|localhost|127\.0\.0\.1|0\.0\.0\.0)\b",
    re.I,
)


def route_subpath(rel: str) -> str:
    return re.sub(r"^(?:.*?/)?(?:src/)?(?:app|pages|routes)/", "", rel)


def _add_seo_finding(res, check: str, file: str, line: int, message: str, confidence: str = "medium") -> None:
    """Record a finding cleanly, merging distinct sub-causes on the same file:line instead of dropping them."""
    rank = {"high": 0, "medium": 1, "low": 2}
    for prev in res.findings:
        if prev["check"] == check and prev["file"] == file and prev["line"] == line:
            if message not in prev["message"]:
                prev["message"] = f"{prev['message']}; {message}"
            if rank[confidence] < rank[prev["confidence"]]:
                prev["confidence"] = confidence
            return
    res.finding(check, file, line, message, confidence)


class _SeoHtmlParser(HTMLParser):
    """Lightweight stdlib HTML analyzer for headings, meta tags, canonicals, JSON-LD, scripts, and embeds."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_head = False
        self.in_title = False
        self.in_h1 = False
        self.in_ld = False
        self.in_a = False
        self.title_parts: List[str] = []
        self.h1_count = 0
        self.has_main = False
        self.meta_desc: Optional[str] = None
        self.canonicals: List[str] = []
        self.robots_metas: List[str] = []
        self.og_props: Set[str] = set()
        self.hreflangs: List[Tuple[str, str]] = []
        self.ld_blocks: List[Tuple[int, str]] = []
        self._ld_start_line = 1
        self._ld_buf: List[str] = []
        self.blocking_head_scripts: List[Tuple[int, str]] = []
        self.lazy_hero_imgs: List[Tuple[int, str]] = []
        self.bad_links: List[Tuple[int, str]] = []
        self.unsized_embeds: List[Tuple[int, str]] = []
        self.http_subresources: List[Tuple[int, str, str]] = []
        self._cur_a_line = 1
        self._cur_a_attrs: Dict[str, str] = {}
        self._cur_a_text: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        line, _ = self.getpos()
        if t == "head":
            self.in_head = True
        elif t == "title":
            self.in_title = True
        elif t == "h1":
            self.h1_count += 1
            self.in_h1 = True
        elif t == "main":
            self.has_main = True
        elif t == "meta":
            name = attr_map.get("name", "").lower()
            prop = attr_map.get("property", "").lower()
            content = attr_map.get("content", "")
            if name == "description" and content.strip():
                self.meta_desc = content.strip()
            if name == "robots":
                self.robots_metas.append(content.lower())
            if prop.startswith("og:") or name.startswith("twitter:"):
                self.og_props.add(prop or name)
                if "url" in prop or "image" in prop:
                    if content.startswith("http://") and not XML_NS_ALLOW_RE.match(content):
                        self.http_subresources.append((line, prop, content))
        elif t == "link":
            rel = {x.lower() for x in attr_map.get("rel", "").split()}
            href = attr_map.get("href", "")
            if "canonical" in rel and href:
                self.canonicals.append(href)
                if href.startswith("http://") and not XML_NS_ALLOW_RE.match(href):
                    self.http_subresources.append((line, "canonical", href))
            if "alternate" in rel and "hreflang" in attr_map:
                self.hreflangs.append((attr_map["hreflang"], href))
                if href.startswith("http://") and not XML_NS_ALLOW_RE.match(href):
                    self.http_subresources.append((line, "hreflang", href))
            if "stylesheet" in rel and href.startswith("http://") and not XML_NS_ALLOW_RE.match(href):
                self.http_subresources.append((line, "stylesheet", href))
        elif t == "script":
            stype = attr_map.get("type", "").lower()
            src = attr_map.get("src", "")
            if stype == "application/ld+json":
                self.in_ld = True
                self._ld_start_line = line
                self._ld_buf = []
            elif src:
                if src.startswith("http://") and not XML_NS_ALLOW_RE.match(src):
                    self.http_subresources.append((line, "script", src))
                if self.in_head and "async" not in attr_map and "defer" not in attr_map and stype != "module":
                    self.blocking_head_scripts.append((line, src))
        elif t == "img":
            src = attr_map.get("src", "")
            cls = attr_map.get("class", "").lower()
            if src.startswith("http://") and not XML_NS_ALLOW_RE.match(src):
                self.http_subresources.append((line, "img", src))
            if attr_map.get("loading", "").lower() == "lazy" and ("hero" in cls or "hero" in src.lower() or "lcp" in cls):
                self.lazy_hero_imgs.append((line, src or "<img hero>"))
        elif t in ("iframe", "video"):
            src = attr_map.get("src", "")
            if src.startswith("http://") and not XML_NS_ALLOW_RE.match(src):
                self.http_subresources.append((line, t, src))
            has_dims = ("width" in attr_map and "height" in attr_map) or "aspect-" in attr_map.get("class", "").lower()
            if t == "iframe" and not has_dims:
                self.unsized_embeds.append((line, f"<{t}>"))
        elif t == "a":
            self.in_a = True
            self._cur_a_line = line
            self._cur_a_attrs = attr_map
            self._cur_a_text = []
            href = attr_map.get("href", "").strip()
            if href in ("#", "") or href.lower().startswith("javascript:"):
                self.bad_links.append((line, href or "<empty href>"))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "head":
            self.in_head = False
        elif t == "title":
            self.in_title = False
        elif t == "h1":
            self.in_h1 = False
        elif t == "script" and self.in_ld:
            self.in_ld = False
            self.ld_blocks.append((self._ld_start_line, "".join(self._ld_buf)))
        elif t == "a" and self.in_a:
            self.in_a = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_ld:
            self._ld_buf.append(data)
        if self.in_a:
            self._cur_a_text.append(data)


def _robots_txt_blocks_all(text: str) -> Optional[int]:
    lines = text.lstrip("\ufeff").splitlines()
    agents: List[str] = []
    disallow_line: Optional[int] = None
    allow_all = False
    in_rules = False

    def _flush() -> Optional[int]:
        if "*" in agents and disallow_line is not None and not allow_all:
            return disallow_line
        return None

    for idx, raw in enumerate(lines, 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            hit = _flush()
            if hit is not None:
                return hit
            agents, disallow_line, allow_all, in_rules = [], None, False, False
            continue
        m_ua = re.match(r"^user-agent\s*:\s*(.+)$", line, re.I)
        if m_ua:
            if in_rules:
                hit = _flush()
                if hit is not None:
                    return hit
                agents, disallow_line, allow_all, in_rules = [], None, False, False
            agents.append(m_ua.group(1).strip())
            continue
        in_rules = True
        if re.match(r"^disallow\s*:\s*/\s*$", line, re.I):
            disallow_line = disallow_line or idx
        elif re.match(r"^allow\s*:\s*/\s*$", line, re.I):
            allow_all = True
    return _flush()


def _robots_code_blocks_all(text: str) -> Tuple[Optional[int], bool]:
    saw_uncertain = False
    for m in re.finditer(r"\{[^{}]*?\}", text, re.S):
        blk = m.group(0)
        has_star = re.search(r"userAgent\s*:\s*(?:\[[^\]]*['\"]\*['\"][^\]]*\]|['\"]\*['\"])", blk)
        has_other_ua = re.search(r"userAgent\s*:", blk) and not has_star
        if has_other_ua:
            continue
        m_dis = re.search(r"disallow\s*:\s*(?:\[[^\]]*['\"]/\s*['\"][^\]]*\]|['\"]/\s*['\"])", blk)
        if m_dis and not re.search(r"\ballow\s*:\s*(?:\[[^\]]*['\"]/\s*['\"][^\]]*\]|['\"]/\s*['\"])", blk):
            abs_pos = m.start() + m_dis.start()
            # Handle inline ternary expressions like `isProd ? { allow: '/' } : { disallow: '/' }`
            pre_ctx = text[max(0, m.start() - 220):m.start()]
            pol = _env_guard_polarity(text, abs_pos)
            m_tern = re.search(
                r"((?:VERCEL_ENV|NODE_ENV|CONTEXT|CF_PAGES_BRANCH|APP_ENV)\s*(?:!==?|===?)\s*['\"][^'\"]+['\"]|!\s*(?:isProd|IS_PROD|isProduction)|(?:isProd|IS_PROD|isProduction)|\bisPreview\b)[^;{}\n]{0,40}\?\s*[^{:]*:\s*(?:\.\.\.\s*\(?\s*)?$",
                pre_ctx,
            )
            if m_tern:
                cond = m_tern.group(1)
                if re.search(r"!==?\s*['\"]production['\"]|===?\s*['\"](?:preview|staging|development|deploy-preview)['\"]|^!|\bisPreview\b", cond):
                    pol = "production"
                elif re.search(r"===?\s*['\"]production['\"]|^(?:isProd|IS_PROD|isProduction)$", cond):
                    pol = "preview"
            else:
                m_tern_true = re.search(
                    r"((?:VERCEL_ENV|NODE_ENV|CONTEXT|CF_PAGES_BRANCH|APP_ENV)\s*(?:!==?|===?)\s*['\"][^'\"]+['\"]|!\s*(?:isProd|IS_PROD|isProduction)|(?:isProd|IS_PROD|isProduction)|\bisPreview\b)[^;{}\n]{0,40}\?\s*(?:\.\.\.\s*\(?\s*)?$",
                    pre_ctx,
                )
                if m_tern_true:
                    cond = m_tern_true.group(1)
                    if re.search(r"!==?\s*['\"]production['\"]|===?\s*['\"](?:preview|staging|development|deploy-preview)['\"]|^!|\bisPreview\b", cond):
                        pol = "preview"
                    elif re.search(r"===?\s*['\"]production['\"]|^(?:isProd|IS_PROD|isProduction)$", cond):
                        pol = "production"
            if pol == "preview":
                continue
            if pol == "uncertain":
                saw_uncertain = True
                continue
            return text.count("\n", 0, abs_pos) + 1, False
    if saw_uncertain:
        return None, True
    return None, False


def _parse_robots_disallows(text: str) -> List[Tuple[str, int, str]]:
    """Return list of (user_agent, 1-based line, disallowed_path) from robots.txt or robots.ts/js."""
    text = text.lstrip("\ufeff")
    out: List[Tuple[str, int, str]] = []
    if re.search(r"^user-agent\s*:", text, re.I | re.M):
        cur_agents: List[str] = ["*"]
        seen_rule = False
        for idx, raw in enumerate(text.splitlines(), 1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                cur_agents, seen_rule = ["*"], False
                continue
            m_ua = re.match(r"^user-agent\s*:\s*(.+)$", line, re.I)
            if m_ua:
                if seen_rule:
                    cur_agents, seen_rule = [], False
                cur_agents.append(m_ua.group(1).strip())
                continue
            seen_rule = True
            m_dis = re.match(r"^disallow\s*:\s*(\S+)", line, re.I)
            if m_dis:
                for ua in cur_agents:
                    out.append((ua, idx, m_dis.group(1)))
    else:
        for m in re.finditer(r"\{[^{}]*?\}", text, re.S):
            blk = m.group(0)
            ua_m = re.search(r"userAgent\s*:\s*['\"]([^'\"]+)['\"]", blk)
            ua = ua_m.group(1) if ua_m else "*"
            for dm in re.finditer(r"disallow\s*:\s*(\[[^\]]*\]|['\"][^'\"]+['\"])", blk):
                ln = text.count("\n", 0, dm.start()) + 1
                for path_lit in re.findall(r"['\"]([^'\"]+)['\"]", dm.group(1)):
                    out.append((ua, ln, path_lit))
    return out


def _has_robots_meta_noindex(text: str) -> bool:
    """Detect robots metadata setting index: false cleanly outside comments and nested googleBot objects."""
    clean = _strip_comments_for_seo(text)
    if re.search(r"name\s*=\s*['\"]robots['\"][^>]+noindex|content\s*=\s*['\"][^'\"]*noindex[^>]+name\s*=\s*['\"]robots['\"]", clean, re.I) or re.search(r"\brobots\s*:\s*['\"][^'\"]*noindex", clean, re.I):
        return True
    for m in re.finditer(r"\brobots\s*:\s*\{", clean):
        top_body = strip_nested_braces(extract_brace_block(clean, m.end() - 1))
        if re.search(r"\bindex\s*:\s*false\b", top_body):
            return True
    return False


def _audit_crawl_and_index(
    ctx,
    res,
    files: List[str],
    robots: List[str],
    sitemap_files: List[str],
    cfg_sitemap_files: List[str],
    all_pages: List[str],
    layouts: List[str],
    header_cfgs: List[str],
) -> None:
    sitemap_exists = bool(sitemap_files or cfg_sitemap_files)
    sitemap_refs_in_robots = False
    noindex_routes: Set[str] = set()
    robots_disallows: List[Tuple[str, str, int, str]] = []  # (file, ua, line, path)

    for pf in all_pages:
        pt = ctx.repo.read(pf) or ""
        if _has_robots_meta_noindex(pt):
            sub = "/" + route_subpath(pf)
            seg = re.sub(r"/page\.\w+$|\.(?:t|j)sx?$|\.astro$|\.svelte$|\.vue$", "", sub)
            if seg and seg != "/":
                noindex_routes.add(seg)

    # SEO-CRAWL-001 + SEO-CRAWL-003 + SEO-AI-001 (robots layer)
    if robots:
        blocked_hit: Optional[Tuple[str, int, str]] = None
        env_aware_ref: Optional[str] = None
        ai_blocks: List[Tuple[str, int, str]] = []
        asset_blocks: List[Tuple[str, int, str]] = []
        noindex_disallow_hits: List[Tuple[str, int, str]] = []

        for rf in robots:
            t = ctx.repo.read(rf) or ""
            if len(t.encode("utf-8", errors="ignore")) > 500 * 1024:
                res.finding("SEO-CRAWL-001", rf, 1, "robots configuration exceeds Google's 500 KiB parsing limit", "medium")
            if re.search(r"\bsitemap\s*:", t, re.I):
                sitemap_refs_in_robots = True
            if rf.endswith(".txt"):
                ln = _robots_txt_blocks_all(t)
                if ln is not None:
                    blocked_hit = (rf, ln, "robots.txt disallows crawling the entire site (User-agent: * / Disallow: /)")
            else:
                ln, env_gated = _robots_code_blocks_all(t)
                if env_gated:
                    env_aware_ref = env_aware_ref or rf
                elif ln is not None:
                    blocked_hit = (rf, ln, "robots generator unconditionally disallows all paths (/)")

            for ua, ln, path in _parse_robots_disallows(t):
                robots_disallows.append((rf, ua, ln, path))
                low_p = path.lower()
                # Check critical asset blocking (excluding /api and /_next/data)
                if (
                    any(tok in low_p for tok in ("/_next/static", "/assets/", "*.css", "*.js", ".css", ".js", "/static/js", "/static/css"))
                    and "/api" not in low_p
                    and "/_next/data" not in low_p
                ):
                    asset_blocks.append((rf, ln, f"Disallow '{path}' blocks render-critical CSS/JS static assets"))
                # Check Disallow blocking known noindex routes
                if path != "/" and any(nr == path.rstrip("/") or nr.startswith(path.rstrip("/") + "/") for nr in noindex_routes):
                    noindex_disallow_hits.append((rf, ln, f"Disallow '{path}' blocks a route using meta noindex (prevents bots from reading noindex)"))
                # Track AI crawler rules
                if ua in ("GPTBot", "ClaudeBot", "Google-Extended", "CCBot", "OAI-SearchBot", "ChatGPT-User", "PerplexityBot", "Claude-SearchBot"):
                    ai_blocks.append((ua, ln, rf))

        if blocked_hit:
            res.finding("SEO-CRAWL-001", blocked_hit[0], blocked_hit[1], blocked_hit[2], "high")
        elif sitemap_exists and not sitemap_refs_in_robots and not env_aware_ref:
            res.finding("SEO-CRAWL-001", robots[0], 1, "Sitemap exists in repo but robots configuration does not declare a Sitemap directive", "low")
        elif env_aware_ref:
            res.observe("SEO-CRAWL-001", "Environment-aware robots generator present (confirm production branch allows crawling)", env_aware_ref, 1, satisfies=True)
        else:
            res.observe("SEO-CRAWL-001", "robots configuration present and allows public crawling", robots[0], 1, satisfies=True)

        if asset_blocks:
            for rf, ln, msg in asset_blocks[:3]:
                res.finding("SEO-CRAWL-003", rf, ln, msg, "high")
        elif noindex_disallow_hits:
            for rf, ln, msg in noindex_disallow_hits[:3]:
                res.finding("SEO-CRAWL-003", rf, ln, msg, "medium")
        else:
            res.observe("SEO-CRAWL-003", "Robots rules do not block render-critical static assets or known noindex routes", robots[0], 1)

        if ai_blocks:
            uas = {u for u, _, _ in ai_blocks}
            training = uas & {"GPTBot", "ClaudeBot", "Google-Extended", "CCBot"}
            search_bots = uas & {"OAI-SearchBot", "ChatGPT-User", "PerplexityBot", "Claude-SearchBot"}
            if training and not search_bots:
                res.observe("SEO-AI-001", f"Robots separates AI training bots ({', '.join(sorted(training))}) from search retrieval bots", robots[0], 1)
            elif search_bots:
                res.observe(
                    "SEO-AI-001",
                    f"AI search retrieval bots targeted in robots ({', '.join(sorted(search_bots))}); confirm blocking is intentional business policy",
                    robots[0],
                    1,
                )
    else:
        res.finding("SEO-CRAWL-001", "(repository root)", 1, "No robots.txt or robots generator found", "medium")

    # SEO-CRAWL-002: real sitemap XML/generator validation + fake lastmod + stale cache check
    pub_units = [u for u in ctx.d["units"] if unit_is_public_seo(u)]
    dep_units = pub_units if pub_units else [
        u for u in ctx.d["units"]
        if (u.get("seo_profile") or {}).get("unit_role") not in ("private_noindex", "private_csr_app", "shared_package")
    ]
    sitemap_deps = [
        t for u in dep_units for c in u["technologies"].values() for t in c
        if "sitemap" in t["name"].lower() or t["name"] in ("@nuxtjs/seo", "nuxt-seo-kit")
    ]
    if sitemap_files or cfg_sitemap_files:
        sm_ref = (sitemap_files or cfg_sitemap_files)[0]
        xml_errors: List[Tuple[str, int, str]] = []
        valid_xml_count = 0
        fake_lastmod: Optional[Tuple[str, int]] = None
        dynamic_cache_warn: Optional[Tuple[str, int]] = None

        for sf in sitemap_files:
            st = ctx.repo.read(sf) or ""
            if sf.endswith(".xml"):
                try:
                    root = ET.fromstring(st)
                    tag_l = root.tag.split("}")[-1].lower()
                    url_nodes = [el for el in root.iter() if el.tag.split("}")[-1].lower() in ("url", "sitemap")]
                    if tag_l not in ("urlset", "sitemapindex") or not url_nodes:
                        xml_errors.append((sf, 1, "Static sitemap XML contains no <url> or <sitemap> entries"))
                    else:
                        valid_xml_count += 1
                except ET.ParseError:
                    xml_errors.append((sf, 1, "Malformed XML in static sitemap file"))
            else:
                m_lm = re.search(r"lastModified\s*:\s*(?:new\s+Date\(\s*\)|Date\.now\(\)|datetime\.now\(\s*\))", st)
                if m_lm:
                    fake_lastmod = fake_lastmod or (sf, st.count("\n", 0, m_lm.start()) + 1)
                if (
                    re.search(r"\b(?:fetch|prisma|db|supabase|sanity|contentful|payload)\b", st, re.I)
                    and not re.search(r"\bdynamic\s*=\s*['\"]force-dynamic['\"]|\brevalidate\s*=", st)
                    and re.search(r"export\s+default\s+async\s+function\s+sitemap", st)
                ):
                    dynamic_cache_warn = dynamic_cache_warn or (sf, 1)

        dynamic_sitemap_files = [s for s in sitemap_files if not s.endswith(".xml")] + cfg_sitemap_files
        if xml_errors and valid_xml_count == 0 and not dynamic_sitemap_files:
            res.finding("SEO-CRAWL-002", xml_errors[0][0], xml_errors[0][1], xml_errors[0][2], "medium")
        elif fake_lastmod:
            res.finding("SEO-CRAWL-002", fake_lastmod[0], fake_lastmod[1], "Dynamic sitemap sets lastModified to current request/build time (new Date()), which search engines discount", "medium")
        elif dynamic_cache_warn:
            res.finding("SEO-CRAWL-002", dynamic_cache_warn[0], dynamic_cache_warn[1], "Async CMS/DB sitemap lacks explicit dynamic='force-dynamic' or revalidate segment config (risks build-time frozen sitemap)", "low")
        elif dynamic_sitemap_files and valid_xml_count == 0:
            res.inconclusive["SEO-CRAWL-002"] = (
                "Dynamic sitemap generator present; verify live XML output with `igc.py probe seo` "
                "and confirm published-only CMS/DB filtering and >50k URL sharding."
            )
            res.observe("SEO-CRAWL-002", "Dynamic sitemap generator present (runtime/CMS verification required)", sm_ref, 1, satisfies=False)
        else:
            res.observe("SEO-CRAWL-002", "Static XML sitemap present and non-empty", sm_ref, 1, satisfies=True)
    elif sitemap_deps:
        dep_file = sitemap_deps[0]["evidence"].split(":")[0]
        res.finding(
            "SEO-CRAWL-002",
            dep_file,
            1,
            f"Sitemap package '{sitemap_deps[0]['label']}' is declared, but no sitemap file or generator config was found",
            "medium",
        )
    else:
        res.finding("SEO-CRAWL-002", "(repository root)", 1, "No sitemap or sitemap generator found", "medium")

    # SEO-CRAWL-004: Faceted parameter links & /search indexation check
    search_routes = [f for f in all_pages if re.search(r"(?:^|/)search(?:/page)?\.(?:t|j)sx?$|(?:^|/)search\.(?:astro|vue|svelte)$", route_subpath(f), re.I)]
    for sr in search_routes:
        st = ctx.repo.read(sr) or ""
        if not re.search(r"\bnoindex\b|\bindex\s*:\s*false\b", st, re.I):
            res.finding("SEO-CRAWL-004", sr, 1, "Internal /search route lacks explicit noindex directive (crawl trap/thin index risk)", "medium")
    if search_routes:
        for cf in cfg_sitemap_files:
            ct = ctx.repo.read(cf) or ""
            if "sitemap(" in ct and "search" not in ct.lower():
                res.finding("SEO-CRAWL-004", cf, 1, "Sitemap generator config does not exclude internal /search route", "medium")
    for pf in [p for p in all_pages if not PRIVATE_ROUTE_SEG_RE.search(route_subpath(p))]:
        pt = ctx.repo.read(pf) or ""
        m_fac = re.search(r"<(?:a|Link)\b[^>]*\bhref\s*=\s*\{?\s*[`'\"][^`'\"]*\?(?=[^`'\"]*(?:sort|order|filter|color|size|price|tag)=)(?=[^`'\"]*&)[^`'\"]+[`'\"]", pt)
        if m_fac:
            res.finding("SEO-CRAWL-004", pf, pt.count("\n", 0, m_fac.start()) + 1, "Crawlable <a/Link> builds multi-parameter filter URLs; verify canonical/robots/noindex policy", "low")

    # SEO-INDEX-001: Private routes exposure, 404/not-found hygiene, and streaming SSR Suspense notFound()
    cfg_blobs = [(f, ctx.repo.read(f) or "") for f in header_cfgs]
    for f_404 in [f for f in files if is_error_template(f) and f.endswith((".astro", ".tsx", ".jsx", ".vue", ".svelte"))]:
        t404 = ctx.repo.read(f_404) or ""
        if f_404.endswith(".astro") and not _has_robots_meta_noindex(t404) and not re.search(r"\bnoindex\b", t404, re.I):
            res.finding("SEO-INDEX-001", f_404, 1, f"Custom 404 template '{f_404}' omits explicit noindex directive (inherits layout canonical if soft-200 occurs)", "low")
    if any(re.search(r"(?:^|/)(?:src/)?app/.+layout\.(?:t|j)sx?$", lf) for lf in layouts):
        has_not_found = any(re.search(r"(?:^|/)(?:src/)?app/(?:.*/)?not-found\.(?:t|j)sx?$", f) for f in files)
        if not has_not_found:
            res.finding("SEO-INDEX-001", layouts[0], 1, "Next.js App Router lacks custom not-found.tsx (unknown routes render unbranded default 404 without recovery navigation)", "low")

    # SEO-AI-001: WAF / Bot-protection middleware (e.g. Arcjet detectBot) vs AI search crawlers
    for cf, ct in cfg_blobs:
        m_aj = re.search(r"\bdetectBot\s*\(\s*\{", ct)
        if m_aj:
            aj_blk = extract_brace_block(ct, m_aj.end() - 1)
            if re.search(r"\bmode\s*:\s*['\"]LIVE['\"]", aj_blk) and "CATEGORY:SEARCH_ENGINE" in aj_blk:
                ln = ct.count("\n", 0, m_aj.start()) + 1
                res.finding(
                    "SEO-AI-001",
                    cf,
                    ln,
                    "Arcjet detectBot runs in LIVE mode allowing only broad categories (may return 403 to AI search crawlers like OAI-SearchBot, Claude-SearchBot, or PerplexityBot unless verified)",
                    "medium",
                )
    dir_set = {f.rsplit("/", 1)[0] for f in files if "/" in f}
    for pf in all_pages:
        sub = route_subpath(pf)
        pt = ctx.repo.read(pf) or ""
        if PRIVATE_ROUTE_SEG_RE.search(sub):
            has_local_noindex = bool(_has_robots_meta_noindex(pt) or re.search(r"X-Robots-Tag", pt, re.I))
            seg_prefix = "/" + sub.split("/")[0]
            has_cfg_noindex = any(
                re.search(r"X-Robots-Tag", ct, re.I) and seg_prefix.lower() in ct.lower()
                for _, ct in cfg_blobs
            )
            if not has_local_noindex and not has_cfg_noindex:
                res.observe("SEO-INDEX-001", f"Confirm auth/noindex isolation on non-public route {pf}", pf, 1)
        elif re.search(r"\[[^\]]+\]", pf) and "notFound(" in pt:
            parent_dir = pf.rsplit("/", 1)[0] if "/" in pf else ""
            has_loading = any(
                f"{parent_dir}/loading.{ext}" in files for ext in ("tsx", "ts", "jsx", "js")
            ) or "<Suspense" in pt
            has_gm_notfound = bool(
                re.search(r"function\s+generateMetadata\b", pt)
                and pt.count("notFound(") >= 2
            )
            if has_loading and not has_gm_notfound:
                ln = pt.count("\n", 0, pt.find("notFound(")) + 1
                res.finding(
                    "SEO-INDEX-001",
                    pf,
                    ln,
                    "notFound() invoked under Suspense/loading.tsx without generateMetadata() check: streaming SSR flushes HTTP 200 (with meta noindex) rather than HTTP 404 status",
                    "medium",
                )

    # SEO-INDEX-002: Unguarded localhost/staging fallbacks & preview X-Robots-Tag verification
    local_fb_hits: List[Tuple[str, int, str]] = []
    for f in layouts + [p for p in all_pages if not PRIVATE_ROUTE_SEG_RE.search(route_subpath(p))] + sitemap_files:
        ft = ctx.repo.read(f) or ""
        if "NODE_ENV" in ft and re.search(r"NODE_ENV\s*===?\s*['\"]development['\"]", ft):
            continue
        for m in re.finditer(r"(?:metadataBase\s*:\s*new\s+URL\([^\n)]*|\|\|\s*)['\"`]http://(?:localhost|127\.0\.0\.1)(?::\d+)?[^'\"`]*['\"`]", ft):
            local_fb_hits.append((f, ft.count("\n", 0, m.start()) + 1, "metadataBase or host fallback defaults to http://localhost without NODE_ENV==='development' guard"))
    for f, ln, msg in local_fb_hits[:4]:
        res.finding("SEO-INDEX-002", f, ln, msg, "high")

    has_preview_shield = any(
        re.search(r"\b(?:VERCEL_ENV|CONTEXT|CF_PAGES_BRANCH|APP_ENV)\b", ct) and re.search(r"X-Robots-Tag|noindex", ct, re.I)
        for _, ct in cfg_blobs
    )
    if has_preview_shield:
        res.observe("SEO-INDEX-002", "Preview/staging X-Robots-Tag or noindex environment guard found", cfg_blobs[0][0], 1)

    # CONTENT-001: Draft mode & preview tokens
    for f in files:
        if not f.endswith(JS_EXT + UI_EXT + PY_EXT):
            continue
        ft = ctx.repo.read(f) or ""
        if "draftMode(" in ft or "setPreviewData(" in ft or re.search(r"PREVIEW_SECRET|SANITY_API_READ_TOKEN|CONTENTFUL_PREVIEW_TOKEN", ft):
            ln = ft.count("\n", 0, max(0, ft.find("draftMode("))) + 1
            if "draftMode().enable()" in ft and not re.search(r"secret|token|auth|session|getServerSession|currentUser", ft, re.I):
                res.finding("CONTENT-001", f, ln, "draftMode().enable() without obvious secret or session authorization guard", "medium")
            else:
                res.observe("CONTENT-001", f"Draft/preview workflow present in {f}", f, ln)


def _audit_meta_canon_url_redir(
    ctx,
    res,
    files: List[str],
    public_pages: List[str],
    html_pages: List[str],
    layouts: List[str],
    sitemap_files: List[str],
    header_cfgs: List[str],
) -> None:
    meta_rx = re.compile(
        r"export\s+const\s+metadata\b|export\s+(?:async\s+)?function\s+generateMetadata\b|"
        r"<title\b|<meta\s+[^>]*name\s*=\s*['\"]description['\"]|useHead\(|useSeoMeta\(|"
        r"<svelte:head>|NextSeo|<Head\b|<Helmet\b",
    )
    prop_meta_rx = re.compile(r"<(?:Layout|BaseLayout|Seo|SEO)\b[^>]*(?:\btitle\s*=|\bdescription\s*=)", re.S)
    canon_rx = re.compile(r"rel\s*=\s*['\"]canonical['\"]|\bcanonical\s*:")
    rel_canon_rx = re.compile(r"""canonical\s*:\s*['"`]/(?!/)|canonical\s*:\s*['"`]\$\{""")
    meta_base_rx = re.compile(r"\bmetadataBase\s*:")

    has_metadata_base = any(meta_base_rx.search(ctx.repo.read(lf) or "") for lf in layouts + public_pages[:10])
    pub_units = [u for u in ctx.d["units"] if unit_is_public_seo(u)]
    scope_units = pub_units if pub_units else [
        u for u in ctx.d["units"]
        if (u.get("seo_profile") or {}).get("unit_role") not in ("private_noindex", "private_csr_app", "shared_package")
    ]
    in_next = "next" in " ".join(t["name"] for u in scope_units for c in u["technologies"].values() for t in c)

    layout_has_meta = False
    layout_has_template = False
    layout_has_canon = False
    static_root_canon: Optional[Tuple[str, int]] = None
    first_meta_file: Optional[str] = None
    canon_files: List[str] = []
    og_files: List[str] = []
    rel_canon_hits: List[Tuple[str, int]] = []
    rel_og_img_hits: List[Tuple[str, int]] = []
    seen_titles: Dict[str, List[str]] = {}
    placeholder_titles: List[Tuple[str, int, str]] = []

    def _mask_nested_meta_blocks(txt: str) -> str:
        buf = list(txt)
        for bm in re.finditer(r"\b(?:openGraph|twitter|robots|icons|appleWebApp)\s*:\s*\{", txt):
            brace_start = bm.end() - 1
            block = extract_brace_block(txt, brace_start)
            for idx in range(brace_start, brace_start + len(block)):
                if buf[idx] != "\n":
                    buf[idx] = " "
        return "".join(buf)

    def _extract_meta_title_candidates(txt: str) -> List[Tuple[int, str]]:
        """Extract page title literals only from recognized metadata declarations and <title> elements."""
        clean = _strip_comments_for_seo(txt)
        found: List[Tuple[int, str]] = []
        seen_spans: set = set()

        def _add(pos: int, raw: str) -> None:
            tval = (raw or "").strip()
            if tval and (pos, tval) not in seen_spans:
                seen_spans.add((pos, tval))
                found.append((txt.count("\n", 0, pos) + 1, tval))

        # 1. Explicit HTML/JSX/Svelte/Astro <title> literal text (ignore JSX expressions like {title})
        for tm in re.finditer(r"<title\b[^>]*>([^<{]+)</title>", clean, re.I):
            _add(tm.start(1), tm.group(1))

        # 2. Static Next.js metadata / generateMetadata() / head / useSeoMeta / useHead objects
        for hm in re.finditer(
            r"(?:export\s+(?:const|let)\s+metadata\s*(?::[^=]+)?=\s*|export\s+(?:const|function)\s+head\b[^{=]*(?:=>|=)\s*\(?|\b(?:useSeoMeta|useHead)\s*\(\s*)\{",
            clean,
        ):
            brace_pos = clean.find("{", hm.start())
            if brace_pos < 0:
                continue
            blk = extract_brace_block(clean, brace_pos)
            masked = _mask_nested_meta_blocks(blk)
            for tm in re.finditer(r"\b(?:title|default|absolute)\s*:\s*(['\"])((?:\\.|(?!\1)[^\\\n])+)\1", masked):
                _add(brace_pos + 1 + tm.start(2), tm.group(2))

        for gm in re.finditer(r"export\s+(?:async\s+)?function\s+generateMetadata\b", clean):
            p_open = clean.find("(", gm.end())
            if p_open < 0:
                continue
            # Walk balanced parameter list (...) so parameter destructuring ({ params }) is never mistaken for function body
            depth_p = 0
            in_q: Optional[str] = None
            cur_i = p_open
            while cur_i < len(clean):
                ch = clean[cur_i]
                if in_q:
                    if ch == in_q and clean[cur_i - 1] != "\\":
                        in_q = None
                else:
                    if ch in ("'", '"', "`"):
                        in_q = ch
                    elif ch == "(":
                        depth_p += 1
                    elif ch == ")":
                        depth_p -= 1
                        if depth_p == 0:
                            cur_i += 1
                            break
                cur_i += 1
            if depth_p != 0:
                continue
            # Find the function body `{` after optional TypeScript return annotation (e.g. `: Promise<Metadata>`)
            body_open = -1
            angle_d = 0
            scan_i = cur_i
            while scan_i < len(clean):
                sch = clean[scan_i]
                if sch == "<":
                    angle_d += 1
                elif sch == ">" and angle_d > 0:
                    angle_d -= 1
                elif sch == "{" and angle_d == 0:
                    body_open = scan_i
                    break
                elif sch == ";":
                    break
                scan_i += 1
            if body_open < 0:
                continue
            fn_body = extract_brace_block(clean, body_open)
            ret_matches = list(re.finditer(r"\breturn\s+\{", fn_body))
            for rm in ret_matches:
                r_brace = body_open + rm.end()
                ret_blk = extract_brace_block(clean, r_brace)
                masked = _mask_nested_meta_blocks(ret_blk)
                pre_ret = fn_body[max(0, rm.start() - 80):rm.start()]
                is_guarded_not_found = len(ret_matches) > 1 and bool(re.search(r"\bif\s*\(\s*!", pre_ret))
                for tm in re.finditer(r"\b(?:title|default|absolute)\s*:\s*(['\"])((?:\\.|(?!\1)[^\\\n])+)\1", masked):
                    val = tm.group(2).strip()
                    if is_guarded_not_found and val.lower() in ("not found", "404", "page not found", "error"):
                        continue
                    _add(r_brace + 1 + tm.start(2), val)

        # 3. Framework SEO components (<NextSeo title="...">, <SEO title="...">, <Layout title="...">)
        for cm in re.finditer(r"<(?:NextSeo|DefaultSeo|Seo|SEO|Head|BaseLayout|Layout|PageLayout)\b[^>]*?\btitle\s*=\s*(['\"])([^'\"<{]+)\1", clean):
            _add(cm.start(2), cm.group(2))

        return found

    def _inspect_title_og(path: str, txt: str, record_page_title: bool) -> None:
        clean = _strip_comments_for_seo(txt, is_html=path.endswith((".html", ".htm")))
        if re.search(r"\bopenGraph\s*:|\btwitter\s*:|property\s*=\s*['\"]og:title['\"]", clean):
            og_files.append(path)
            if in_next and not has_metadata_base and re.search(r"images\s*:\s*\[?\s*\{?\s*(?:url\s*:)?\s*['\"]/[^'\"]+['\"]", clean):
                m_ogi = re.search(r"images\s*:\s*\[?\s*\{?\s*(?:url\s*:)?\s*['\"]/[^'\"]+['\"]", clean)
                if m_ogi:
                    rel_og_img_hits.append((path, txt.count("\n", 0, m_ogi.start()) + 1))
        for ln, tval in _extract_meta_title_candidates(txt):
            if re.match(r"^(?:Create Next App|Vite App|React App|Document|Untitled|Next\.js App)$", tval, re.I):
                placeholder_titles.append((path, ln, tval))
            if record_page_title:
                bucket = seen_titles.setdefault(tval, [])
                if path not in bucket:
                    bucket.append(path)

    layout_has_dynamic_meta = False
    layout_has_static_default_title = False
    for lf in layouts:
        lt = ctx.repo.read(lf) or ""
        _inspect_title_og(lf, lt, record_page_title=not public_pages)
        if meta_rx.search(lt) or prop_meta_rx.search(lt):
            layout_has_meta = True
            first_meta_file = first_meta_file or lf
        if re.search(r"template\s*:\s*['\"][^'\"]*%s|titleTemplate\b|generateMetadata\b", lt):
            layout_has_template = True
        if re.search(r"generateMetadata\b", lt):
            layout_has_dynamic_meta = True
        if re.search(r"default\s*:\s*['\"][^'\"]+['\"]", lt):
            layout_has_static_default_title = True
        mc = canon_rx.search(lt)
        if mc:
            layout_has_canon = True
            canon_files.append(lf)
            if not re.search(r"generateMetadata\b", lt) and re.search(r"""canonical\s*:\s*['"][^'"]+['"]""", lt):
                static_root_canon = static_root_canon or (lf, lt.count("\n", 0, mc.start()) + 1)
            if rel_canon_rx.search(lt) and not has_metadata_base and in_next:
                rel_canon_hits.append((lf, lt.count("\n", 0, mc.start()) + 1))

    pages_missing_meta: List[str] = []
    pages_missing_canon: List[str] = []

    for pf in public_pages:
        pt = ctx.repo.read(pf) or ""
        _inspect_title_og(pf, pt, record_page_title=True)
        if meta_rx.search(pt) or prop_meta_rx.search(pt):
            first_meta_file = first_meta_file or pf
        else:
            pages_missing_meta.append(pf)
        mc = canon_rx.search(pt)
        if mc:
            canon_files.append(pf)
            if rel_canon_rx.search(pt) and not has_metadata_base and in_next:
                rel_canon_hits.append((pf, pt.count("\n", 0, mc.start()) + 1))
        else:
            pages_missing_canon.append(pf)

    if public_pages:
        if placeholder_titles:
            res.finding("SEO-META-001", placeholder_titles[0][0], placeholder_titles[0][1], f"Placeholder title '{placeholder_titles[0][2]}' left in public template", "high")
        elif any(len(paths) >= 2 for paths in seen_titles.values()):
            dup_title, dup_paths = next((t, ps) for t, ps in seen_titles.items() if len(ps) >= 2)
            res.finding("SEO-META-001", dup_paths[0], 1, f"Duplicate static title '{dup_title}' reused across {len(dup_paths)} public files", "medium")
        elif not first_meta_file and not layout_has_meta:
            res.finding("SEO-META-001", public_pages[0], 1, "No page title or description metadata found across public templates or layouts", "medium")
        elif (pages_missing_meta and not layout_has_template and (len(public_pages) > 1 or not layout_has_meta)) or (
            layout_has_template and layout_has_static_default_title and not layout_has_dynamic_meta and len(pages_missing_meta) >= 2
        ):
            sample = ", ".join(pages_missing_meta[:3])
            suffix_msg = (
                " and fall back to the same static layout default title"
                if (layout_has_template and layout_has_static_default_title)
                else ""
            )
            res.finding(
                "SEO-META-001",
                pages_missing_meta[0],
                1,
                f"{len(pages_missing_meta)} of {len(public_pages)} public route template(s) lack route-specific title/description metadata{suffix_msg} (e.g. {sample})",
                "medium",
            )
        else:
            res.observe("SEO-META-001", f"Metadata API/tags cover {len(public_pages)} public template(s)", first_meta_file or public_pages[0], 1)

        if rel_canon_hits:
            res.finding("SEO-CANON-001", rel_canon_hits[0][0], rel_canon_hits[0][1], "Relative canonical URL declared without metadataBase in root layout", "high")
        elif static_root_canon and len(public_pages) > 1 and pages_missing_canon:
            res.finding(
                "SEO-CANON-001",
                static_root_canon[0],
                static_root_canon[1],
                f"Root layout declares a static canonical URL inherited by {len(pages_missing_canon)} child route(s) without per-route canonical overrides",
                "high",
            )
        elif not canon_files:
            res.finding("SEO-CANON-001", public_pages[0], 1, "No canonical URL declarations found across public templates", "low")
        elif pages_missing_canon and not layout_has_canon and len(public_pages) > 1:
            sample = ", ".join(pages_missing_canon[:3])
            res.finding(
                "SEO-CANON-001",
                pages_missing_canon[0],
                1,
                f"{len(pages_missing_canon)} of {len(public_pages)} public route template(s) lack canonical declarations (e.g. {sample})",
                "medium",
            )
        else:
            res.observe("SEO-CANON-001", f"Canonical URLs configured across {len(canon_files)} template/layout file(s)", canon_files[0], 1)

        # Broken static icon/asset references against public/ directory
        pub_prefixes = sorted({f[:f.find("public/") + len("public/")] for f in ctx.repo.files if "public/" in f})
        if pub_prefixes:
            for lf in layouts:
                lt = ctx.repo.read(lf) or ""
                for am in re.finditer(r"""<link\b[^>]*rel\s*=\s*['"](?:icon|shortcut icon|apple-touch-icon)['"][^>]*href\s*=\s*(?:\{\s*getAssetPath\(\s*['"]([^'"]+)['"]\s*\)\s*\}|['"](/[^'"${}]+)['"])""", lt, re.I):
                    rel_asset = (am.group(1) or am.group(2) or "").lstrip("/")
                    if rel_asset and not any(ctx.repo.exists(pfx + rel_asset) for pfx in pub_prefixes):
                        res.finding("SEO-META-001", lf, lt.count("\n", 0, am.start()) + 1, f"Head icon link references '/{rel_asset}' which does not exist under public/", "medium")

        # Republished / syndicated markdown content missing canonicalURL override
        for mf in ctx.repo.files:
            if not mf.endswith((".md", ".mdx")) or "/content/" not in ("/" + mf):
                continue
            mt = ctx.repo.read(mf) or ""
            fm_m = re.match(r"^---\s*\n([\s\S]*?)\n---\s*\n([\s\S]*)", mt)
            if not fm_m:
                continue
            fm_txt, body_txt = fm_m.group(1), fm_m.group(2)
            if re.search(r"^\s*draft\s*:\s*true\b", fm_txt, re.M | re.I):
                continue
            if re.search(r"^\s*(?:canonicalURL|canonical)\s*:", fm_txt, re.M | re.I):
                continue
            m_rep = re.search(r"(?:originally\s+(?:from|published)|republished\s+from|cross-?posted\s+from)[^\n]{0,160}https?://[^\s)>'\"]+", body_txt, re.I)
            if m_rep:
                ln = mt.count("\n", 0, fm_m.start(2) + m_rep.start()) + 1
                res.finding("SEO-CANON-001", mf, ln, "Republished/syndicated content credits an external original URL without setting canonicalURL in frontmatter", "medium")
    else:
        meta = canon = None
        for f in [x for x in files if x.endswith(UI_EXT + JS_EXT + PY_EXT)]:
            text = ctx.repo.read(f) or ""
            _inspect_title_og(f, text, record_page_title=True)
            if not meta and meta_rx.search(text):
                meta = f
            if not canon and canon_rx.search(text):
                canon = f
        if meta:
            res.observe("SEO-META-001", "Page metadata API/tags in use", meta, 1)
        else:
            res.finding("SEO-META-001", "(repository root)", 1, "No page title/description metadata found", "medium")
        if canon:
            res.observe("SEO-CANON-001", "Canonical URLs declared", canon, 1)
        else:
            res.finding("SEO-CANON-001", "(repository root)", 1, "No canonical URL declarations found", "low")

    # SEO-OG-001
    if rel_og_img_hits:
        res.finding("SEO-OG-001", rel_og_img_hits[0][0], rel_og_img_hits[0][1], "Relative openGraph.images URL declared without metadataBase (social crawlers require absolute URLs)", "medium")
    elif og_files:
        res.observe("SEO-OG-001", f"Open Graph / Twitter sharing metadata present ({og_files[0]})", og_files[0], 1)
    elif public_pages and not all(p in html_pages for p in public_pages):
        res.finding("SEO-OG-001", layouts[0] if layouts else public_pages[0], 1, "No Open Graph or Twitter sharing metadata found on public framework templates", "low")

    # SEO-URL-001: Cross-file trailingSlash & www/apex consistency
    trailing_true_cfg: Optional[str] = None
    trailing_false_cfg: Optional[str] = None
    for cf in header_cfgs:
        ct = ctx.repo.read(cf) or ""
        if re.search(r"trailingSlash\s*:\s*true\b", ct):
            trailing_true_cfg = trailing_true_cfg or cf
        elif re.search(r"trailingSlash\s*:\s*false\b", ct):
            trailing_false_cfg = trailing_false_cfg or cf

    if trailing_true_cfg or trailing_false_cfg:
        cfg_used = trailing_true_cfg or trailing_false_cfg
        want_slash = bool(trailing_true_cfg)
        sitemap_set = set(sitemap_files)
        for sf in list(dict.fromkeys(sitemap_files + canon_files)):
            st = ctx.repo.read(sf) or ""
            candidate_urls: List[Tuple[int, str]] = []
            if sf in sitemap_set and sf.endswith(".xml"):
                try:
                    root = ET.fromstring(st)
                    for el in root.iter():
                        if el.tag.split("}")[-1].lower() == "loc" and el.text:
                            u = el.text.strip()
                            ln = next((i for i, row in enumerate(st.splitlines(), 1) if u in row), 1)
                            candidate_urls.append((ln, u))
                except ET.ParseError:  # intentional: malformed sitemap XML reported by SEO-CRAWL-002
                    pass
            elif sf in sitemap_set:
                for m in re.finditer(r"https?://[^/\s'\"`<]+(/[^'\"`<)\s?#]*)", st):
                    if not XML_NS_ALLOW_RE.match(m.group(0)):
                        candidate_urls.append((st.count("\n", 0, m.start()) + 1, m.group(0)))
            else:
                # Inspect canonical/metadataBase/alternates/og:url URLs only, supporting multiline TS formatting
                clean_st = _strip_comments_for_seo(st, is_html=sf.endswith((".html", ".htm")))
                for m in re.finditer(r"(?:canonical|metadataBase|alternates|og:url)[^;]{0,220}?(https?://[^/\s'\"`<]+(?:/[^'\"`<)\s?#]*)?)", clean_st, re.I | re.S):
                    if not XML_NS_ALLOW_RE.match(m.group(1)):
                        candidate_urls.append((st.count("\n", 0, m.start(1)) + 1, m.group(1)))
                for m in re.finditer(r"(?:canonical|['\"]canonical['\"])\s*:\s*['\"](/[^'\"\s?#]*)(?:[?#][^'\"]*)?['\"]", clean_st, re.I | re.S):
                    candidate_urls.append((st.count("\n", 0, m.start(1)) + 1, "https://relative.local" + m.group(1)))
                for m in re.finditer(r"<link\b([^>]*)>", clean_st, re.I):
                    attrs = m.group(1)
                    if not re.search(r"\brel\s*=\s*['\"]canonical['\"]", attrs, re.I):
                        continue
                    hm = re.search(r"\bhref\s*=\s*['\"]((?:https?://[^'\"]+|/[^'\"]*))['\"]", attrs, re.I)
                    if not hm:
                        continue
                    u_val = hm.group(1)
                    if u_val.startswith("/"):
                        candidate_urls.append((st.count("\n", 0, m.start() + hm.start(1)) + 1, "https://relative.local" + u_val))
                    elif not XML_NS_ALLOW_RE.match(u_val):
                        candidate_urls.append((st.count("\n", 0, m.start() + hm.start(1)) + 1, u_val))

            for ln, raw_u in candidate_urls:
                m_path = re.match(r"https?://[^/]+(/[^?#]*)", raw_u)
                if not m_path:
                    continue
                path_part = m_path.group(1)
                if "." in path_part.rsplit("/", 1)[-1]:
                    continue  # skip file extensions like sitemap.xml / og.png
                has_end_slash = path_part.endswith("/")
                if want_slash and not has_end_slash:
                    res.finding("SEO-URL-001", sf, ln, f"URL '{path_part}' omits trailing slash while {cfg_used} sets trailingSlash: true", "medium")
                    break
                if (not want_slash) and has_end_slash and path_part != "/":
                    res.finding("SEO-URL-001", sf, ln, f"URL '{path_part}' includes trailing slash while {cfg_used} sets trailingSlash: false", "medium")
                    break

    # Check mixed www vs apex canonical origins across public SEO files
    hosts: Set[str] = set()
    host_ref: Optional[str] = None
    for hf in layouts + public_pages[:15] + sitemap_files:
        ht = ctx.repo.read(hf) or ""
        for m in re.finditer(r"https://(www\.)?([a-z0-9-]+(?:\.[a-z0-9-]+)+)", ht, re.I):
            if XML_NS_ALLOW_RE.match(m.group(0)) or re.search(r"example\.|google|github|nextjs|reactjs|stripe|schema", m.group(0), re.I):
                continue
            if re.search(r"metadataBase|canonical|<loc>|sitemap", ht[max(0, m.start() - 60):m.end() + 20], re.I):
                hosts.add(m.group(0).lower().replace("https://", ""))
                host_ref = host_ref or hf
    www_hosts = {h for h in hosts if h.startswith("www.")}
    if any(h[4:] in hosts for h in www_hosts):
        res.finding("SEO-URL-001", host_ref or "(repository root)", 1, f"Both www and apex canonical/sitemap origins declared ({', '.join(sorted(hosts)[:4])})", "medium")

    # SEO-REDIR-001: Redirect permanent flag & chain analysis
    redirect_edges: List[Tuple[str, int, str, str, Optional[bool]]] = []
    for cf in header_cfgs:
        ct = ctx.repo.read(cf) or ""
        for m in re.finditer(r"\{\s*source\s*:\s*['\"]([^'\"]+)['\"][^}]*?destination\s*:\s*['\"]([^'\"]+)['\"][^}]*?\}", ct, re.S):
            blk = m.group(0)
            src, dst = m.group(1), m.group(2)
            if re.search(r"/(?:login|signin|auth|logout|oauth)", src + dst, re.I):
                continue
            ln = ct.count("\n", 0, m.start()) + 1
            perm: Optional[bool] = None
            if re.search(r"permanent\s*:\s*false\b|statusCode\s*:\s*30[27]\b", blk):
                perm = False
            elif re.search(r"permanent\s*:\s*true\b|statusCode\s*:\s*30[18]\b", blk):
                perm = True
            redirect_edges.append((cf, ln, src, dst, perm))
    if redirect_edges:
        edge_map = {src: (cf, ln, dst) for cf, ln, src, dst, _ in redirect_edges}
        for cf, ln, src, dst, perm in redirect_edges:
            if perm is False:
                _add_seo_finding(res, "SEO-REDIR-001", cf, ln, f"Temporary redirect (permanent: false / 302|307) for route move '{src}' -> '{dst}' (use permanent 301/308)", "medium")
            if dst in edge_map and dst != src:
                _add_seo_finding(res, "SEO-REDIR-001", cf, ln, f"Redirect chain detected: '{src}' -> '{dst}' -> '{edge_map[dst][2]}'", "medium")
        if not any(f["check"] == "SEO-REDIR-001" for f in res.findings):
            res.observe("SEO-REDIR-001", f"Configured {len(redirect_edges)} static redirect rule(s) without temp-code or multi-hop chains", redirect_edges[0][0], redirect_edges[0][1])


def _strip_comments_for_seo(txt: str, is_html: bool = False) -> str:
    """Remove JS/TS/JSX/HTML comments while preserving string literals, URLs, JSX text `//`, and exact line numbers."""
    return strip_code_and_html_comments(txt, is_html=is_html)


def _resolve_imported_ui_files(ctx, importer_path: str, importer_text: str, ui_candidates: List[str]) -> List[str]:
    """Resolve exact relative, tsconfig-alias, dynamic, shared-package (exports), multi-hop barrel, and transitive UI files."""
    ui_set = set(ui_candidates)
    unit_base = ""
    best_len = -1
    for u in ctx.d.get("units", []):
        up = (u.get("path") or ".").strip("./")
        if not up:
            if best_len < 0:
                unit_base = ""
                best_len = 0
        elif (importer_path == up or importer_path.startswith(up + "/")) and len(up) > best_len:
            unit_base = up
            best_len = len(up)
    cache = getattr(ctx, "_ui_res_cache", None)
    if cache is None:
        pkg_by_name, pkg_meta = build_workspace_pkg_index(ctx.repo, ctx.d.get("units"))
        cache = (pkg_by_name, pkg_meta, {})
        ctx._ui_res_cache = cache
    pkg_by_name, pkg_meta, ts_cache = cache
    resolved = _discover_resolve_ui(
        ctx.repo,
        importer_path,
        unit_base,
        pkg_by_name=pkg_by_name,
        pkg_meta=pkg_meta,
        tsconfig_cache=ts_cache,
    )
    return [rf for rf in resolved if rf in ui_set]


def _audit_render_nav_onpage_links(
    ctx,
    res,
    files: List[str],
    public_pages: List[str],
    html_pages: List[str],
    layouts: List[str],
    public_ui: List[str],
) -> None:
    in_csr_only = ctx.strong("csr_spa") and ctx.strong("content_site")
    for hp in html_pages:
        ht = ctx.repo.read(hp) or ""
        if in_csr_only and re.search(r"<div\s+id\s*=\s*['\"](?:root|app|__next)['\"]\s*>\s*</div>", ht, re.I):
            res.finding("SEO-RENDER-001", hp, 1, "Empty client-mount SPA HTML shell without SSR/SSG pre-rendering hides content from non-JS AI/search crawlers", "high")

    navbar_rx = re.compile(r"(?:^|/)(?:navbar|header|topbar|logo)\.(?:t|j)sx?$", re.I)
    non_nav_ui_h1: Set[str] = set()
    navbar_h1_hits: List[Tuple[str, int]] = []
    layout_h1_hits: List[Tuple[str, int]] = []
    main_landmark_seen = False

    non_nav_candidates = [u for u in public_ui if not navbar_rx.search(u) and not PRIVATE_ROUTE_SEG_RE.search(route_subpath(u))]
    layout_imported_ui: Set[str] = set()
    for lf in layouts:
        lt_clean = _strip_comments_for_seo(ctx.repo.read(lf) or "")
        if re.search(r"<h1(?:\s|>)", lt_clean, re.I):
            layout_h1_hits.append((lf, 1))
        for imp in _resolve_imported_ui_files(ctx, lf, lt_clean, public_ui):
            layout_imported_ui.add(imp)

    for uf in public_ui:
        if PRIVATE_ROUTE_SEG_RE.search(route_subpath(uf)):
            continue
        ut = ctx.repo.read(uf) or ""
        ut_clean = _strip_comments_for_seo(ut)
        m_h1 = re.search(r"<h1(?:\s|>)", ut_clean, re.I)
        if m_h1:
            ln_h1 = ut.count("\n", 0, m_h1.start()) + 1
            if navbar_rx.search(uf):
                navbar_h1_hits.append((uf, ln_h1))
            elif uf in layout_imported_ui and re.search(r"<header\b", ut_clean, re.I):
                layout_h1_hits.append((uf, ln_h1))
            else:
                non_nav_ui_h1.add(uf)
        if "<main" in ut_clean.lower():
            main_landmark_seen = True

        # SEO-NAV-001: <div/span/li onClick={router.push}> or href="#" / javascript: (ignore "#" + dynamic suffix)
        for m in re.finditer(r"<(?:div|span|li|p|td)\b[^>]*?\bonClick\s*=\s*\{[^}]*(?:router\.push|navigate\(|window\.location)[^}]*\}", ut, re.S):
            res.finding("SEO-NAV-001", uf, ut.count("\n", 0, m.start()) + 1, "Navigable non-anchor element uses router/location click handler instead of <a href>/<Link>", "medium")
        for m in re.finditer(r"""\bhref\s*=\s*(['"])(#|javascript:[^'"]*)\1(?!\s*\+)""", ut, re.I):
            res.finding("SEO-NAV-001", uf, ut.count("\n", 0, m.start()) + 1, f"Non-crawlable anchor target ({m.group(0)})", "medium")
        for m in re.finditer(r"""createElement\(\s*['"]a['"]\s*\)[\s\S]{0,420}?href\s*=\s*['"]#['"]\s*\+""", ut):
            after_blk = ut[m.start():m.start() + 520]
            if ("ariaHidden" in after_blk or "aria-hidden" in after_blk) and "aria-label" not in after_blk and "ariaLabel" not in after_blk:
                res.finding("SEO-NAV-001", uf, ut.count("\n", 0, m.start()) + 1, "Generated '#' heading anchor sets aria-hidden on icon without aria-label on the <a> link", "medium")

        # SEO-LINK-001: Generic anchors without aria-label/sr-only & UGC/paid outbound links missing rel
        for m in re.finditer(r"<(?:a|Link)\b([^>]*)>\s*(click here|read more|learn more|more info)\s*</(?:a|Link)>", ut, re.I | re.S):
            attrs = m.group(1)
            if not re.search(r"aria-label|title=|sr-only", attrs, re.I):
                res.finding("SEO-LINK-001", uf, ut.count("\n", 0, m.start()) + 1, f"Generic internal anchor text '{m.group(2)}' lacks descriptive text or aria-label", "low")
        for m in re.finditer(r"<a\b[^>]*\bhref\s*=\s*['\"][^'\"]*utm_medium=(?:sponsorship|paid|affiliate|partner)[^'\"]*['\"][^>]*>", ut, re.I):
            if not re.search(r"\brel\s*=\s*['\"][^'\"]*(?:sponsored|nofollow)", m.group(0), re.I):
                res.finding("SEO-LINK-001", uf, ut.count("\n", 0, m.start()) + 1, "Paid/sponsored outbound <a> link omits rel='sponsored' or rel='nofollow'", "medium")
        if re.search(r"(?:^|/)(?:comment|ugc|forum|review|affiliate)", uf, re.I):
            for m in re.finditer(r"<a\b[^>]*\bhref\s*=\s*\{([^}]+)\}[^>]*>", ut):
                expr, tag = m.group(1), m.group(0)
                if expr.strip().startswith(("`#", "'#", '"#', "`/", "'/", '"/')) or re.search(r"\b(?:getPostUrl|getPath|pathname)\b", expr):
                    continue
                if not re.search(r"\brel\s*=", tag, re.I):
                    res.finding("SEO-LINK-001", uf, ut.count("\n", 0, m.start()) + 1, "Dynamic/UGC outbound <a> link omits rel='ugc nofollow' or rel='sponsored'", "medium")

    pages_missing_h1: List[str] = []
    pages_with_h1: List[str] = []
    has_shared_wrapper_h1 = bool(navbar_h1_hits or (layout_h1_hits and len(public_pages) > 1))

    for pf in public_pages:
        pt = ctx.repo.read(pf) or ""
        if pf.endswith((".html", ".htm")):
            parser = _SeoHtmlParser()
            parser.feed(pt)
            if parser.h1_count > 0:
                pages_with_h1.append(pf)
            else:
                pages_missing_h1.append(pf)
            if parser.h1_count > 1:
                res.finding("SEO-ONPAGE-001", pf, 1, f"Static HTML page defines {parser.h1_count} <h1> elements (prefer one primary H1)", "low")
            if parser.has_main:
                main_landmark_seen = True
            for ln, href in parser.bad_links[:3]:
                res.finding("SEO-NAV-001", pf, ln, f"Uncrawlable link href='{href}'", "medium")
            continue

        stripped = pt.lstrip()
        if (stripped.startswith("'use client'") or stripped.startswith('"use client"')) and re.search(r"\buseEffect\(", pt) and re.search(r"\bfetch\(|useQuery\(|useSWR\(", pt):
            res.finding("SEO-RENDER-001", pf, 1, "Public page route is marked 'use client' and fetches data in useEffect rather than server rendering initial HTML", "high")
        m_dom = re.search(r"\buseEffect\([^)]*?(?:document\.title\s*=|name=['\"]robots['\"]|setAttribute\(\s*['\"]content['\"][^)]*noindex)", pt, re.S)
        if m_dom:
            res.finding("SEO-RENDER-001", pf, pt.count("\n", 0, m_dom.start()) + 1, "SEO title or robots meta directive mutated client-side inside useEffect instead of server metadata", "medium")
        if re.search(r"<meta\b[^>]+noindex", pt, re.I) and re.search(r"useEffect|remove\(\)", pt):
            res.finding("SEO-RENDER-001", pf, 1, "Pre-hydration noindex meta modified client-side (Googlebot phase-1 may skip rendering)", "high")

        pt_clean = _strip_comments_for_seo(pt)
        direct_h1_hits = list(re.finditer(r"<h1(?:\s|>)", pt_clean, re.I))
        imported_with_h1 = [
            imp for imp in _resolve_imported_ui_files(ctx, pf, pt_clean, non_nav_candidates)
            if imp in non_nav_ui_h1
        ]
        # Exclude mutually exclusive conditional branches (including multiline ternaries / v-if / separate returns)
        def _in_exclusive_branch(pos_a: int, pos_b: int) -> bool:
            between = pt_clean[pos_a:pos_b]
            opt_open_tags = r"(?:\s*<(?!/)[A-Za-z][\w.-]*(?:\s[^>]*)?>|\s*<>)*\s*$"
            if re.search(r"(?:^|[\s)}\]])\s*:\s*\(?" + opt_open_tags, between):
                return True
            if re.search(r"(?:&&|\?)\s*\(?" + opt_open_tags, between):
                return True
            if re.search(r"\b(?:v-else|v-else-if|:else|else)\b|\breturn\b", between):
                return True
            return False

        unconditional_multi = (
            len(direct_h1_hits) > 1
            and any(not _in_exclusive_branch(direct_h1_hits[i].start(), direct_h1_hits[i + 1].start()) for i in range(len(direct_h1_hits) - 1))
            and not re.search(r"v-if|v-else|\{#if", pt_clean, re.I)
        )
        if unconditional_multi:
            _add_seo_finding(
                res,
                "SEO-ONPAGE-001",
                pf,
                pt.count("\n", 0, direct_h1_hits[1].start()) + 1,
                f"Page template defines {len(direct_h1_hits)} unconditional <h1> elements (prefer one primary H1)",
                "low",
            )
        if has_shared_wrapper_h1 and direct_h1_hits:
            _add_seo_finding(
                res,
                "SEO-ONPAGE-001",
                pf,
                pt.count("\n", 0, direct_h1_hits[0].start()) + 1,
                "Page defines an <h1> alongside shared layout/header <h1> (causes duplicate <h1> elements)",
                "medium",
            )
        if direct_h1_hits or imported_with_h1 or has_shared_wrapper_h1:
            pages_with_h1.append(pf)
        else:
            pages_missing_h1.append(pf)

    if navbar_h1_hits:
        res.finding("SEO-ONPAGE-001", navbar_h1_hits[0][0], navbar_h1_hits[0][1], "<h1> used inside shared Header/Navbar component (reserves H1 away from unique page headlines)", "medium")
    elif layout_h1_hits and len(public_pages) > 1:
        res.finding("SEO-ONPAGE-001", layout_h1_hits[0][0], layout_h1_hits[0][1], "Shared layout/header template renders <h1> across multiple routes (reserves H1 away from unique page headlines)", "medium")
    for mp in pages_missing_h1[:5]:
        _add_seo_finding(
            res,
            "SEO-ONPAGE-001",
            mp,
            1,
            f"Public page template '{mp}' defines no <h1> heading (inline or in imported components)",
            "medium",
        )
    if pages_with_h1 and not navbar_h1_hits and not (layout_h1_hits and len(public_pages) > 1) and not pages_missing_h1:
        res.observe("SEO-ONPAGE-001", f"<h1> semantic headings present across {len(pages_with_h1)} public page(s) (main landmark: {'yes' if main_landmark_seen else 'unconfirmed'})", pages_with_h1[0], 1)


def _audit_schema_and_https(
    ctx,
    res,
    files: List[str],
    public_ui: List[str],
    layouts: List[str],
    sitemap_files: List[str],
    robots: List[str],
) -> None:
    # SEO-SD-002: JSON-LD script escaping & static JSON parsing
    # Note: In JS/TS source literals, safe escaping is `'\\u003c'` (2 backslashes = `\\\\u003c` in raw source regex);
    # single-backslash `'\u003c'` evaluates to literal '<' in JS and offers no XSS protection.
    lt_escape_rx = re.compile(
        r"\\\\u003[cC]|\\\\x3[cC]|"
        r"(?:replace|replaceAll)\(\s*(?:/</[gi]*|['\"]<['\"])\s*,\s*['\"](?:\\\\u003[cC]|\\\\x3[cC]|&lt;)['\"]\s*\)|"
        r"\b(?:escapeHtml|safeJsonLd|serializeJsonLd)\b",
    )
    for f in list(dict.fromkeys(public_ui + layouts)):
        text = ctx.repo.read(f) or ""
        if "application/ld+json" not in text:
            continue
        clean_sd = _strip_comments_for_seo(text, is_html=f.endswith((".html", ".htm")))
        for m in re.finditer(r"dangerouslySetInnerHTML\s*=\s*\{\s*\{", clean_sd):
            tag_open = clean_sd.rfind("<script", max(0, m.start() - 500), m.start())
            if tag_open < 0:
                continue
            inner_blk = extract_brace_block(clean_sd, m.end() - 1)
            after_pos = m.end() - 1 + len(inner_blk)
            tag_close = clean_sd.find(">", after_pos)
            tag_slice = clean_sd[tag_open:(tag_close + 1 if tag_close != -1 else min(len(clean_sd), after_pos + 300))]
            if "application/ld+json" not in tag_slice:
                continue
            ln = text.count("\n", 0, m.start()) + 1
            unsafe_ld = False
            if "JSON.stringify" in inner_blk and not lt_escape_rx.search(inner_blk):
                unsafe_ld = True
            else:
                vm = re.search(r"__html\s*:\s*([A-Za-z_$][A-Za-z0-9_$]*)\b", inner_blk)
                if vm:
                    vname = re.escape(vm.group(1))
                    prefix_txt = clean_sd[max(0, m.start() - 1500):m.start()]
                    decl_matches = list(re.finditer(rf"(?:const|let|var)\s+{vname}\s*=\s*([^;]+)", prefix_txt, re.S))
                    if decl_matches:
                        init_expr = decl_matches[-1].group(1)
                        if "JSON.stringify" in init_expr and not lt_escape_rx.search(init_expr):
                            unsafe_ld = True
            if unsafe_ld:
                res.finding(
                    "SEO-SD-002",
                    f,
                    ln,
                    "JSON-LD dangerouslySetInnerHTML serializes JSON.stringify without escaping '<' as '\\u003c' (script breakout XSS risk)",
                    "high",
                )
        if not f.endswith((".html", ".htm")):
            for sm in re.finditer(r"<script\b([^>]*)>([\s\S]*?)</script>", clean_sd, re.I):
                attrs, body = sm.group(1), sm.group(2)
                if "application/ld+json" not in attrs or "dangerouslySetInnerHTML" in attrs:
                    continue
                if "{" not in body:
                    continue
                ln = text.count("\n", 0, sm.start()) + 1
                unsafe_direct = False
                if "JSON.stringify" in body and not lt_escape_rx.search(body):
                    unsafe_direct = True
                else:
                    vm = re.search(r"^\s*\{\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\}\s*$", body)
                    if vm:
                        vname = re.escape(vm.group(1))
                        prefix_txt = clean_sd[max(0, sm.start() - 1500):sm.start()]
                        decl_matches = list(re.finditer(rf"(?:const|let|var)\s+{vname}\s*=\s*([^;]+)", prefix_txt, re.S))
                        if decl_matches:
                            init_expr = decl_matches[-1].group(1)
                            if "JSON.stringify" in init_expr and not lt_escape_rx.search(init_expr):
                                unsafe_direct = True
                if unsafe_direct:
                    res.finding(
                        "SEO-SD-002",
                        f,
                        ln,
                        "Direct JSX JSON-LD <script> embeds JSON.stringify without escaping '<' as '\\u003c' (script breakout XSS risk)",
                        "high",
                    )
        if f.endswith((".html", ".htm")):
            parser = _SeoHtmlParser()
            parser.feed(text)
            for ln, raw_ld in parser.ld_blocks:
                raw_ld = raw_ld.strip()
                if raw_ld:
                    try:
                        parsed = json.loads(raw_ld)
                        tname = parsed.get("@type") if isinstance(parsed, dict) else None
                        if tname in ("HowTo",):
                            res.observe("SEO-SD-002", f"Deprecated rich-result schema '{tname}' present (non-penalizing; rich result retired by Google)", f, ln)
                        else:
                            res.observe("SEO-SD-002", "Static JSON-LD parses cleanly", f, ln)
                    except ValueError as exc:
                        res.finding("SEO-SD-002", f, ln, f"Malformed static JSON-LD block: {exc}", "high")
        elif "application/ld+json" in text and not any(x["check"] == "SEO-SD-002" and x["file"] == f for x in res.findings):
            res.observe("SEO-SD-002", "JSON-LD markup present with safe serialization/escaping", f, 1)

        # Cross-check BlogPosting/Article JSON-LD author against content schema
        if re.search(r"BlogPosting|NewsArticle", clean_sd) and re.search(r"\bsite\.author\b|\bconfig\.author\b", clean_sd):
            props_blk = ""
            m_props = re.search(r"\btype\s+Props\s*=\s*\{", clean_sd)
            if m_props:
                props_blk = extract_brace_block(clean_sd, m_props.end() - 1)
            schema_files = [cf for cf in ctx.repo.files if cf.endswith(("content.config.ts", "content/config.ts"))]
            if not re.search(r"\bauthor\b", props_blk) and any("author:" in (ctx.repo.read(cf) or "") for cf in schema_files):
                res.finding("SEO-SD-002", f, 1, "Article/BlogPosting JSON-LD hardcodes global site author instead of accepting per-post frontmatter author", "medium")

    # SEO-SEC-001: http:// canonicals, sitemaps, OG tags, and active/passive mixed content
    http_hits: List[Tuple[str, int, str, str]] = []
    for f in list(dict.fromkeys(sitemap_files + robots + layouts + public_ui)):
        if f.endswith((".test.ts", ".test.tsx", ".test.js")):
            continue
        txt = ctx.repo.read(f) or ""
        if f.endswith((".html", ".htm")):
            parser = _SeoHtmlParser()
            parser.feed(txt)
            for ln, kind, url in parser.http_subresources:
                sev_conf = "high" if kind in ("canonical", "script", "iframe", "stylesheet", "hreflang") else "medium"
                http_hits.append((f, ln, f"Plaintext http:// URL in {kind}: {url}", sev_conf))
            continue
        if f.endswith(".xml"):
            try:
                root = ET.fromstring(txt)
                txt_lines = txt.splitlines()
                for el in root.iter():
                    local = el.tag.split("}")[-1].lower()
                    urls_to_check: List[str] = []
                    if local in ("loc", "url") and el.text:
                        urls_to_check.append(el.text.strip())
                    if local == "link" and el.attrib.get("href"):
                        urls_to_check.append(el.attrib["href"].strip())
                    for u in urls_to_check:
                        if u.lower().startswith("http://") and not XML_NS_ALLOW_RE.match(u):
                            ln = next((i for i, l in enumerate(txt_lines, 1) if u in l), 1)
                            http_hits.append((f, ln, f"Plaintext http:// URL in XML sitemap <{local}>: {u[:80]}", "high"))
            except ET.ParseError:  # intentional: invalid XML sitemap structure already reported by SEO-CRAWL-002
                pass
            continue
        if f.endswith("robots.txt"):
            for idx, line in enumerate(txt.splitlines(), 1):
                clean = line.split("#", 1)[0].strip()
                m_sm = re.match(r"^sitemap\s*:\s*(http://\S+)", clean, re.I)
                if m_sm and not XML_NS_ALLOW_RE.match(m_sm.group(1)):
                    http_hits.append((f, idx, f"Plaintext http:// Sitemap directive in robots.txt: {m_sm.group(1)[:80]}", "high"))
            continue
        clean_sec = _strip_comments_for_seo(txt)
        for m in re.finditer(r"""['"`]http://([a-z0-9.-]+[^'"`\s]*)['"`]""", clean_sec, re.I):
            full_url = "http://" + m.group(1)
            if XML_NS_ALLOW_RE.match(full_url):
                continue
            line_start = clean_sec.rfind("\n", 0, m.start()) + 1
            line_end = clean_sec.find("\n", m.end())
            line_txt = clean_sec[line_start:(line_end if line_end != -1 else len(clean_sec))]
            if "NODE_ENV" in line_txt:
                continue
            idx = txt.count("\n", 0, m.start()) + 1
            ctx_slice = clean_sec[max(0, m.start() - 260):m.end() + 60].lower()
            if re.search(r"canonical|sitemap|loc>|metadatabase|opengraph|twitter|alternates|og:|hreflang|<script|<iframe|<link", ctx_slice):
                http_hits.append((f, idx, f"Plaintext http:// URL in SEO metadata or subresource: {full_url[:80]}", "high"))
            elif re.search(r"<img\b|\bsrc\s*=", ctx_slice):
                http_hits.append((f, idx, f"Mixed-content http:// image/media embed: {full_url[:80]}", "medium"))
    for f, ln, msg, conf in http_hits[:5]:
        res.finding("SEO-SEC-001", f, ln, msg, conf)
    if not http_hits and (sitemap_files or layouts or public_ui):
        res.observe("SEO-SEC-001", "No plaintext http:// canonicals, sitemaps, or mixed-content subresources found", (sitemap_files or layouts or public_ui)[0], 1)


def _audit_media_i18n_mob_cwv(
    ctx,
    res,
    files: List[str],
    public_pages: List[str],
    layouts: List[str],
    public_ui: List[str],
    sitemap_files: List[str],
    header_cfgs: List[str],
) -> None:
    has_next_font = any("next/font" in (ctx.repo.read(f) or "") for f in layouts + public_pages[:5])
    for cf in header_cfgs:
        ct = ctx.repo.read(cf) or ""
        if cf.endswith(("astro.config.ts", "astro.config.mjs", "astro.config.js")) and re.search(r"\bfonts\s*:\s*\[", ct):
            m_fonts = re.search(r"\bfonts\s*:\s*\[", ct)
            font_blk = ct[m_fonts.start():m_fonts.start() + 600]
            m_fmt = re.search(r"\bformats\s*:\s*\[([^\]]+)\]", font_blk)
            if m_fmt and "woff2" not in m_fmt.group(1).lower():
                res.finding("SEO-CWV-001", cf, ct.count("\n", 0, m_fonts.start() + m_fmt.start()) + 1, "Web font config specifies explicit formats without woff2 (larger font payload / slower LCP)", "low")

    # SEO-MEDIA-001 & SEO-MOB-001 & SEO-CWV-001
    for f in list(dict.fromkeys(public_pages + public_ui + layouts)):
        if PRIVATE_ROUTE_SEG_RE.search(route_subpath(f)):
            continue
        text = ctx.repo.read(f) or ""
        if f.endswith((".html", ".htm")):
            parser = _SeoHtmlParser()
            parser.feed(text)
            for ln, src in parser.lazy_hero_imgs:
                res.finding("SEO-MEDIA-001", f, ln, f"Above-the-fold/hero image '{src}' uses loading='lazy' (delays LCP discovery)", "high")
            for ln, src in parser.blocking_head_scripts:
                if "display=swap" not in src:
                    res.finding("SEO-CWV-001", f, ln, f"Render-blocking synchronous <script src='{src}'> inside <head> (add defer/async)", "medium")
            for ln, tag in parser.unsized_embeds:
                res.finding("SEO-CWV-001", f, ln, f"Unsized {tag} lacks width/height or CSS aspect ratio (CLS risk)", "low")
            continue

        # JSX/Vue/Astro hero lazy-loading
        is_hero_file = "hero" in f.lower() or "banner" in f.lower()
        for m in re.finditer(r"<(?:img|Image)\b[^>]*?\bloading\s*=\s*['\"]lazy['\"][^>]*>", text, re.S):
            tag = m.group(0)
            ctx_window = text[max(0, m.start() - 180):m.end() + 80].lower()
            if (is_hero_file or "hero" in ctx_window or "lcp" in ctx_window or "above" in ctx_window) and "priority" not in tag:
                res.finding("SEO-MEDIA-001", f, text.count("\n", 0, m.start()) + 1, "Hero/above-the-fold image explicitly sets loading='lazy' (hurts LCP)", "high")

        # SEO-MOB-001: JS viewport conditional omitting content/JSON-LD
        if re.search(r"\b(?:isMobile|useIsMobile|useMediaQuery)\b", text) and re.search(r"!(?:isMobile|mobile)[^&?\n]{0,40}(?:&&|\?)[^;\n]{0,120}(?:ld\+json|<main|<article|<h1)", text, re.S):
            ln = text.count("\n", 0, max(0, text.find("isMobile"))) + 1
            res.finding("SEO-MOB-001", f, ln, "JavaScript mobile viewport guard conditionally omits primary content, heading, or JSON-LD", "medium")

        # SEO-CWV-001: external render-blocking script in layout/head, inline non-passive scroll listeners, & Google Fonts without display=swap
        for m in re.finditer(r"<head\b[^>]*>.*?</head>", text, re.S | re.I):
            head_html = m.group(0)
            for sm in re.finditer(r"<script\b[^>]*\bsrc\s*=\s*['\"](https?://[^'\"]+)['\"][^>]*>", head_html, re.I):
                if not re.search(r"\basync\b|\bdefer\b", sm.group(0), re.I):
                    ln = text.count("\n", 0, m.start() + sm.start()) + 1
                    res.finding("SEO-CWV-001", f, ln, f"Synchronous external <script src='{sm.group(1)}'> inside <head>", "medium")
        for m in re.finditer(r"<script\b[^>]*is:inline[^>]*>([\s\S]*?)</script>", text, re.I):
            sbody = m.group(1)
            sm_scr = re.search(r"addEventListener\(\s*['\"]scroll['\"][^)]+\)", sbody)
            if sm_scr and "passive" not in sm_scr.group(0):
                res.finding("SEO-CWV-001", f, text.count("\n", 0, m.start(1) + sm_scr.start()) + 1, "Inline script registers scroll listener without { passive: true } (hurts INP/scroll responsiveness)", "low")
        if not has_next_font:
            for fm in re.finditer(r"https://fonts\.googleapis\.com/css[^\s'\"`<>]+", text):
                if "display=swap" not in fm.group(0):
                    res.finding("SEO-CWV-001", f, text.count("\n", 0, fm.start()) + 1, "Google Fonts stylesheet lacks display=swap parameter (FOIT/LCP risk)", "low")

        # SEO-AI-001: unintended nosnippet on public routes
        if re.search(r"nosnippet\b|X-Robots-Tag[^\n]*nosnippet", text, re.I):
            res.finding("SEO-AI-001", f, 1, "Public template or config sets nosnippet/data-nosnippet (suppresses search and AI Answer snippets)", "low")

    # SEO-I18N-001: Only when i18n_site & content_site active and not noindex_app
    if ctx.strong("i18n_site") and ctx.strong("content_site") and not ctx.strong("noindex_app"):
        has_locale_routing = any(
            re.search(r"(?:^|/)(?:\[locale\]|\[lang\]|\[\[?\.\.\.locale\]\]?)/", f) for f in files
        ) or any(
            re.search(r"\bi18n\s*:|\blocales\s*:|@nuxtjs/i18n", ctx.repo.read(cf) or "") for cf in header_cfgs
        )
        i18n_blobs = [(f, ctx.repo.read(f) or "") for f in layouts + public_pages + sitemap_files]
        has_hreflang = any(re.search(r"hreflang|hrefLang|alternates\s*:\s*\{[^}]*languages", t, re.S) for _, t in i18n_blobs)
        if not has_locale_routing:
            res.finding("SEO-I18N-001", layouts[0] if layouts else "(repository root)", 1, "i18n dependencies active without distinct locale URL routing (cookie-only localization prevents crawler indexing)", "medium")
        elif not has_hreflang:
            res.finding("SEO-I18N-001", layouts[0] if layouts else public_pages[0], 1, "Multilingual routes configured without hreflang / alternates.languages links", "medium")
        else:
            has_x_default = any("x-default" in t for _, t in i18n_blobs)
            if not has_x_default:
                _add_seo_finding(res, "SEO-I18N-001", layouts[0] if layouts else public_pages[0], 1, "hreflang alternates omit x-default fallback entry", "low")
            for sf in sitemap_files:
                st = ctx.repo.read(sf) or ""
                if "alternates" in st and re.search(r"\.filter\([^)]*!==\s*[^)]*defaultLocale", st):
                    _add_seo_finding(res, "SEO-I18N-001", sf, 1, "Sitemap filters out defaultLocale from alternates.languages (breaks self-referencing hreflang and omits non-default <url> rows)", "high")
            for pf in public_pages:
                if not re.search(r"\[(?:locale|lang)\]/", pf):
                    continue
                pt = ctx.repo.read(pf) or ""
                if not re.search(r"\b(?:getTranslations|useTranslations)\b", pt):
                    continue
                jsx_m = re.search(r"\breturn\s*\(\s*(?:<>|<[A-Za-z])([\s\S]+)$", pt)
                if jsx_m:
                    body_jsx = re.sub(r"\{[^{}]*\}", " ", jsx_m.group(1))
                    body_jsx = re.sub(r"<[^>]+>", " ", body_jsx)
                    plain_words = re.findall(r"\b[A-Za-z]{3,}\b", body_jsx)
                    if len(plain_words) >= 60:
                        _add_seo_finding(res, "SEO-I18N-001", pf, 1, f"Localized [locale] page contains ~{len(plain_words)} words of hardcoded literal prose outside translation calls (broken non-default locale parity)", "high")
            for f, t in i18n_blobs:
                tag_hits: List[Tuple[int, str]] = []
                for hm in re.finditer(r"""href[Ll]ang\s*=\s*(['"][a-zA-Z]{2,3}(?:[-_][a-zA-Z0-9]{2,4})?['"])""", t):
                    tag_hits.append((t.count("\n", 0, hm.start(1)) + 1, hm.group(1)))
                for lm in re.finditer(r"languages\s*:\s*\{([^}]*)\}", t, re.S):
                    blk_start = lm.start(1)
                    for km in re.finditer(r"(['\"][a-zA-Z]{2,3}(?:[-_][a-zA-Z0-9]{2,4})?['\"])\s*:", lm.group(1)):
                        tag_hits.append((t.count("\n", 0, blk_start + km.start(1)) + 1, km.group(1)))
                for ln, raw_tok in tag_hits:
                    tag_raw = raw_tok.strip("'\"").lower().replace("_", "-")
                    if "_" in raw_tok:
                        _add_seo_finding(res, "SEO-I18N-001", f, ln, f"hreflang tag {raw_tok} uses underscore instead of BCP 47 hyphen", "medium")
                    elif tag_raw in BAD_HREFLANG_MAP:
                        _add_seo_finding(res, "SEO-I18N-001", f, ln, BAD_HREFLANG_MAP[tag_raw], "medium")
                if re.search(r"\[(?:locale|lang)\]/", f):
                    mc = re.search(r"""canonical\s*:\s*['"](?:/|https?://[^/'"]+/en/?)['"]""", t)
                    if mc:
                        _add_seo_finding(res, "SEO-I18N-001", f, t.count("\n", 0, mc.start()) + 1, "Localized [locale] template sets canonical to default root/English URL instead of per-locale URL", "high")


_CORPUS_DIR_RE = re.compile(r"^(?:src/)?(?:content|docs|posts|blog|guides|pages)/", re.I)
_LOREM_RE = re.compile(r"\b(?:lorem\s+ipsum|dolor\s+sit\s+amet|consectetur\s+adipiscing|quisque\s+non|vestibulum\s+ante|felis\s+donec|habitant\s+morbi)\b", re.I)
_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?", re.S)
_FENCED_CODE_RE = re.compile(r"```.*?```|~~~.*?~~~", re.S)
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")


def _mdx_route_from_path(rel: str) -> str:
    low = rel.replace("\\", "/")
    low = re.sub(r"^(?:src/)?content/", "", low, flags=re.I)
    low = re.sub(r"\.mdx?$", "", low, flags=re.I)
    low = re.sub(r"/index$", "", low, flags=re.I)
    if low == "index":
        return "/"
    return "/" + low.strip("/")


def _app_static_routes(public_pages: List[str]) -> Set[str]:
    routes: Set[str] = {"/"}
    for p in public_pages:
        sub = route_subpath(p)
        if "[" in sub:
            continue
        segs = [s for s in sub.strip("/").split("/") if s and not (s.startswith("(") and s.endswith(")"))]
        routes.add("/" + "/".join(segs) if segs else "/")
    return routes


def _audit_corpus_ecommerce_and_arch(
    ctx,
    res,
    files: List[str],
    public_pages: List[str],
    layouts: List[str],
    public_ui: List[str],
) -> None:
    """Detect MDX corpus duplication/placeholders/broken doc links, retired API dates, AggregateOffer gaps, OG duplicates, and sidebar heading skips."""
    # 1. MDX / Markdown Content Corpus Inspection (use repo.files because app_files filters /docs/)
    mdx_files = [
        f for f in ctx.repo.files
        if f.lower().endswith((".md", ".mdx"))
        and _CORPUS_DIR_RE.search(f.replace("\\", "/"))
        and not is_test_path(f) and not is_fixture_path(f)
        and not is_generated_or_doc_html(f)
        and is_path_in_public_seo_scope(f, ctx.d)
    ]
    if mdx_files:
        valid_routes: Set[str] = _app_static_routes(public_pages)
        collection_prefixes: Set[str] = set()
        for f in mdx_files:
            r = _mdx_route_from_path(f)
            valid_routes.add(r)
            # Support frontmatter slug overrides and Astro underscore-prefixed subfolders (e.g. _color-schemes/foo.mdx -> /posts/foo)
            norm_no_underscore = re.sub(r"/_[^/]+/", "/", r)
            valid_routes.add(norm_no_underscore)
            raw_hdr = ctx.repo.read(f) or ""
            m_fm_h = _FRONTMATTER_RE.match(raw_hdr)
            parts = [p for p in r.strip("/").split("/") if p]
            if parts:
                collection_prefixes.add("/" + parts[0])
                leaf = parts[-1]
                if len(parts) >= 3 and any(seg.startswith("_") for seg in parts[1:-1]):
                    valid_routes.add("/" + parts[0] + "/" + leaf)
                if m_fm_h:
                    m_slug = re.search(r"(?m)^slug\s*:\s*(.+)$", m_fm_h.group(1))
                    if m_slug:
                        s_val = m_slug.group(1).strip().strip("'\"").strip("/")
                        if s_val:
                            valid_routes.add("/" + s_val)
                            valid_routes.add("/" + parts[0] + "/" + s_val)
                # content/pages/privacy.mdx maps to /privacy cleanly too
                if parts[0] == "pages" and len(parts) > 1:
                    valid_routes.add("/" + "/".join(parts[1:]))

        body_clusters: Dict[str, List[Tuple[str, int]]] = {}
        title_groups: Dict[Tuple[str, str], List[str]] = {}
        locale_dirs = {"en", "fr", "es", "de", "ja", "zh", "pt", "it", "ko", "nl"}

        for f in sorted(mdx_files):
            raw = ctx.repo.read(f) or ""
            fm = ""
            body = raw
            m_fm = _FRONTMATTER_RE.match(raw)
            if m_fm:
                fm = m_fm.group(1)
                body = raw[m_fm.end():]
            if re.search(r"(?m)^(?:draft\s*:\s*true|published\s*:\s*false)\b", fm):
                continue

            # Title uniqueness check per top-level collection
            m_title = re.search(r"(?m)^title\s*:\s*(.+)$", fm)
            if m_title:
                raw_t = m_title.group(1).strip().strip("'\"").strip()
                norm_t = re.sub(r"\s+", " ", raw_t).lower()
                if len(norm_t) >= 4:
                    norm_path = f.replace("\\", "/")
                    parts = [p for p in re.sub(r"^(?:src/)?content/", "", norm_path, flags=re.I).split("/") if p]
                    coll = parts[0].lower() if parts else "root"
                    if not any(seg.lower() in locale_dirs for seg in parts[:-1]):
                        title_groups.setdefault((coll, norm_t), []).append(f)

            # Strip fenced/inline code blocks and HTML/JSX tags before prose checks
            prose = _FENCED_CODE_RE.sub(" ", body)
            prose_no_code = _INLINE_CODE_RE.sub(" ", prose)
            plain_prose = re.sub(r"<[^>]+>", " ", prose_no_code)
            norm_prose = re.sub(r"\s+", " ", plain_prose).strip()
            word_count = len(norm_prose.split())

            # B) Lorem Ipsum placeholder content
            lorem_hits = _LOREM_RE.findall(plain_prose)
            if lorem_hits and ("lorem ipsum" in norm_prose.lower() or len(lorem_hits) >= 2):
                _add_seo_finding(
                    res, "SEO-CONTENT-001", f, 1,
                    f"Published content page contains placeholder Lorem Ipsum text ({word_count} words)",
                    "high",
                )

            # A) Normalized body SHA-256 clustering (>= 80 words)
            if word_count >= 80:
                digest = hashlib.sha256(norm_prose.encode("utf-8")).hexdigest()
                body_clusters.setdefault(digest, []).append((f, word_count))

            # D) Internal doc/collection links & disabled <Card> targets
            for m_card in re.finditer(r"<Card\b([^>]+)>", prose, re.S):
                attrs = m_card.group(1)
                m_href = re.search(r"\bhref\s*=\s*['\"](/[^'\"#?]+)['\"]", attrs)
                if m_href:
                    tgt = "/" + m_href.group(1).strip("/")
                    ln = raw.count("\n", 0, (m_fm.end() if m_fm else 0) + m_card.start()) + 1
                    has_disabled = bool(re.search(r"\bdisabled\b", attrs))
                    if tgt not in valid_routes:
                        note = " (marked disabled)" if has_disabled else ""
                        _add_seo_finding(
                            res, "SEO-ARCH-001", f, ln,
                            f"MDX <Card href={tgt!r}> points to non-existent internal route{note}",
                            "medium",
                        )
            for m_lnk in re.finditer(r"(?<!!)\[[^\]\n]+\]\((/[^)\s#?]+)\)", prose_no_code):
                tgt = "/" + m_lnk.group(1).strip("/")
                if any(tgt == pfx or tgt.startswith(pfx + "/") for pfx in collection_prefixes) and tgt not in valid_routes:
                    ln = raw.count("\n", 0, (m_fm.end() if m_fm else 0) + m_lnk.start()) + 1
                    _add_seo_finding(
                        res, "SEO-ARCH-001", f, ln,
                        f"Internal Markdown link targets unresolved content route {tgt!r}",
                        "medium",
                    )

        for _, cluster in body_clusters.items():
            if len(cluster) >= 2:
                lead_file, wc = cluster[0]
                peers = ", ".join(p for p, _ in cluster[1:4])
                _add_seo_finding(
                    res, "SEO-CONTENT-001", lead_file, 1,
                    f"Duplicate normalized MDX/Markdown body content ({wc} words) shared verbatim across {len(cluster)} files (peers: {peers})",
                    "high",
                )

        for (coll, norm_t), grp in title_groups.items():
            if len(grp) >= 2:
                _add_seo_finding(
                    res, "SEO-CONTENT-001", grp[1], 1,
                    f"Duplicate frontmatter title {norm_t!r} in '{coll}' collection (also used in {grp[0]})",
                    "medium",
                )

    # Disabled DocsPager / flattened sidebar links without disabled filter
    nav_cfgs = [
        f for f in files
        if f.lower().endswith(JS_EXT)
        and re.search(r"(?:^|/)(?:config/[^/]+|(?:config|nav|sidebar|docs)[^/]*)\.(?:t|j)s$", f.lower())
    ]
    has_disabled_nav = any(
        re.search(r"disabled\s*:\s*true", ctx.repo.read(nf) or "") and re.search(r"sidebarNav", ctx.repo.read(nf) or "")
        for nf in nav_cfgs
    )
    if has_disabled_nav:
        for f in public_ui:
            if not re.search(r"pager", f, re.I):
                continue
            txt = ctx.repo.read(f) or ""
            if "flatten(" in txt and "sidebarNav" in txt and not re.search(r"filter\s*\([^)]*disabled", txt):
                _add_seo_finding(
                    res, "SEO-ARCH-001", f, 1,
                    "DocsPager flattens sidebarNav entries without filtering disabled: true items (risks broken prev/next pagination links)",
                    "medium",
                )

    # 2. Hardcoded retired/dated third-party API endpoint paths (> 18 months old)
    now_utc = datetime.now(timezone.utc)
    for f in files:
        if not f.endswith(JS_EXT) or is_generated_or_doc_html(f):
            continue
        low = f.lower()
        if not re.search(r"(?:constants|config|shopify|stripe|client|api|env)", low):
            continue
        txt = ctx.repo.read(f) or ""
        for m in re.finditer(r"(?:/api/|apiVersion\s*[:=]\s*['\"])(20\d\d)-(0[1-9]|1[0-2])(?:/graphql\.json|/['\"]|['\"])", txt):
            yr, mo = int(m.group(1)), int(m.group(2))
            age_months = (now_utc.year - yr) * 12 + (now_utc.month - mo)
            if age_months >= 18:
                ln = txt.count("\n", 0, m.start()) + 1
                _add_seo_finding(
                    res, "SEO-RENDER-001", f, ln,
                    f"Hardcoded API version {yr}-{mo:02d} is {age_months} months old (likely retired/unsupported), risking SSR/ISR rendering failures",
                    "high",
                )

    # 3. E-commerce Product AggregateOffer & maxVariantPrice UI parity
    agg_files: List[Tuple[str, int, str]] = []
    has_max_variant_ui = False
    for f in files:
        if not f.endswith(UI_EXT):
            continue
        txt = ctx.repo.read(f) or ""
        if "AggregateOffer" in txt and "application/ld+json" in txt:
            idx = txt.find("AggregateOffer")
            win = txt[max(0, idx - 60):min(len(txt), idx + 450)]
            ln = txt.count("\n", 0, idx) + 1
            agg_files.append((f, ln, win))
            if "offerCount" not in win:
                _add_seo_finding(
                    res, "SEO-SD-002", f, ln,
                    "Product AggregateOffer JSON-LD omits offerCount required for complete merchant Offer range validation",
                    "medium",
                )
        if re.search(r"<Price\b[^>]*maxVariantPrice", txt) and "minVariantPrice" not in txt:
            has_max_variant_ui = True
    if has_max_variant_ui:
        for f, ln, win in agg_files:
            if "maxVariantPrice" in win and "minVariantPrice" in win:
                _add_seo_finding(
                    res, "SEO-SD-002", f, ln,
                    "Product UI renders maxVariantPrice by default while SSR Product JSON-LD exposes minVariantPrice..maxVariantPrice AggregateOffer without syncing initial variant pricing",
                    "medium",
                )

    # 4. Byte-identical Open Graph image duplication across routes / public/
    og_hashes: Dict[str, List[str]] = {}
    for f in ctx.repo.files:
        low = f.lower().replace("\\", "/")
        if is_test_path(low) or is_fixture_path(low):
            continue
        if not low.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")):
            continue
        if re.search(r"(?:^|/)(?:opengraph-image|twitter-image)\.\w+$|^(?:src/)?public/(?:og|og-image|opengraph[^/]*)\.\w+$", low):
            full_p = os.path.join(ctx.repo.root, f)
            try:
                with open(full_p, "rb") as bf:
                    dig = hashlib.sha256(bf.read()).hexdigest()
                og_hashes.setdefault(dig, []).append(f)
            except OSError:  # Skip unreadable or broken-symlink image files safely.
                pass
    for _, same_imgs in og_hashes.items():
        if len(same_imgs) >= 2:
            _add_seo_finding(
                res, "SEO-OG-001", same_imgs[0], 1,
                f"Identical Open Graph social image bytes duplicated across multiple files ({', '.join(same_imgs[:4])})",
                "medium",
            )

    # 5. Sidebar / navigation component heading level skips (<h4 without <h2/<h3)
    for f in public_ui:
        if not re.search(r"sidebar", f, re.I):
            continue
        txt = ctx.repo.read(f) or ""
        mh4 = re.search(r"<h4\b", txt)
        if mh4 and not re.search(r"<h[123]\b", txt):
            ln = txt.count("\n", 0, mh4.start()) + 1
            _add_seo_finding(
                res, "SEO-ONPAGE-001", f, ln,
                "Sidebar navigation component renders <h4> without preceding <h2>/<h3> heading levels, breaking document outline hierarchy",
                "low",
            )


def run_seo_detectors(ctx, res) -> None:
    units = ctx.d.get("units") or []
    all_non_public = bool(units) and all(
        (u.get("seo_profile") or {}).get("unit_role") in ("private_noindex", "private_csr_app", "shared_package")
        for u in units
    )
    if (ctx.strong("noindex_app") or all_non_public) and not ctx.strong("content_site"):
        msg = "Application is non-public or blocks indexing globally; public SEO checks do not apply."
        for c in (
            "SEO-META-001", "SEO-CRAWL-001", "SEO-CRAWL-002", "SEO-CRAWL-003", "SEO-CRAWL-004",
            "SEO-CANON-001", "SEO-URL-001", "SEO-REDIR-001", "SEO-RENDER-001", "SEO-NAV-001",
            "SEO-ONPAGE-001", "SEO-OG-001", "SEO-LINK-001", "SEO-SD-002", "SEO-SEC-001",
            "SEO-MEDIA-001", "SEO-I18N-001", "SEO-MOB-001", "SEO-CWV-001", "SEO-AI-001",
            "SEO-INDEX-002",
        ):
            res.na[c] = msg
        return

    files = [
        f for f in ctx.app_files()
        if is_path_in_public_seo_scope(f, ctx.d)
    ]
    robots = [f for f in files if ROBOTS_FILE_RE.search(f)]
    sitemap_files = [f for f in files if SITEMAP_FILE_RE.search(f)]
    cfg_sitemap_files = [
        f for f in files
        if (re.search(r"(?:^|/)astro\.config\.\w+$", f) and "@astrojs/sitemap" in (ctx.repo.read(f) or ""))
        or (re.search(r"(?:^|/)nuxt\.config\.\w+$", f) and re.search(r"@nuxtjs/seo|nuxt-simple-sitemap|sitemap", ctx.repo.read(f) or ""))
        or (f.endswith("urls.py") and "django.contrib.sitemaps" in (ctx.repo.read(f) or ""))
    ]
    auth_prefixes = _extract_auth_middleware_prefixes(ctx, files)
    all_pages = [f for f in files if PAGE_TEMPLATE_RE.search(f)]
    html_pages = [
        f for f in files
        if f.endswith((".html", ".htm"))
        and not is_error_template(f)
        and not is_generated_or_doc_html(f)
        and not PRIVATE_ROUTE_SEG_RE.search(route_subpath(f))
    ]
    public_pages = [f for f in all_pages if not _is_private_page(ctx, f, auth_prefixes)] + html_pages
    layouts = [f for f in files if LAYOUT_TEMPLATE_RE.search(f)]
    public_ui = [
        f for f in files
        if f.endswith(UI_EXT) and "/stories/" not in f and not is_generated_or_doc_html(f)
    ]
    header_cfgs = [f for f in files if HEADER_CONFIG_RE.search(f)]

    _audit_crawl_and_index(ctx, res, files, robots, sitemap_files, cfg_sitemap_files, all_pages, layouts, header_cfgs)
    _audit_meta_canon_url_redir(ctx, res, files, public_pages, html_pages, layouts, sitemap_files, header_cfgs)
    _audit_render_nav_onpage_links(ctx, res, files, public_pages, html_pages, layouts, public_ui)
    _audit_schema_and_https(ctx, res, files, public_ui, layouts, sitemap_files, robots)
    _audit_media_i18n_mob_cwv(ctx, res, files, public_pages, layouts, public_ui, sitemap_files, header_cfgs)
    _audit_corpus_ecommerce_and_arch(ctx, res, files, public_pages, layouts, public_ui)

    res.coverage = (
        f"robots ({len(robots)}), sitemap ({len(sitemap_files) + len(cfg_sitemap_files)}), "
        f"{len(public_pages)} public template(s), {len(layouts)} layout(s)"
    )
