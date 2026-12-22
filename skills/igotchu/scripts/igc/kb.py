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


def _extract_repo_context(repo_root: str, discovery: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    disc = discovery or discover(repo_root)
    stacks: Set[str] = set()
    signals: Set[str] = {
        k for k, v in (disc.get("signals") or {}).items()
        if v == "strong" or (isinstance(v, dict) and v.get("strength") == "strong")
    }
    files: List[str] = list(Repo(repo_root).files[:2000])
    for rel in files:
        low = rel.lower().replace("\\", "/")
        if low.startswith(("content/", "src/content/", "docs/", "posts/", "blog/")) and low.endswith((".mdx", ".md")):
            stacks.add("mdx")
        if "contentlayer.config." in low or "contentlayer" in low:
            stacks.add("contentlayer")
        if "lib/shopify" in low or "/shopify/" in low or low.startswith("shopify"):
            stacks.add("shopify")
        if low.endswith(("proxy.ts", "proxy.js", "middleware.ts", "middleware.js")):
            try:
                with open(os.path.join(repo_root, rel), encoding="utf-8", errors="ignore") as fh:
                    mw = fh.read(8192).lower()
                if "detectbot" in mw or "@arcjet/" in mw or "arcjet" in mw:
                    stacks.add("@arcjet/next")
                if "cloudflare" in mw:
                    stacks.add("cloudflare")
            except OSError:  # Skip unreadable or broken-symlink middleware files safely.
                pass
        if low.endswith((".ts", ".js")) and ("constants" in low or "shopify" in low):
            try:
                with open(os.path.join(repo_root, rel), encoding="utf-8", errors="ignore") as fh:
                    cfg_txt = fh.read(8192).lower()
                if "/api/20" in cfg_txt or "shopify" in cfg_txt:
                    stacks.add("shopify")
            except OSError:  # Skip unreadable or broken-symlink constant files safely.
                pass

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

    return {"discovery": disc, "stacks": stacks, "signals": signals, "files": files}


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
        data = read_json(os.path.join(pdir, fn))
        if isinstance(data, dict):
            for p in data.get("patterns") or []:
                if isinstance(p, dict) and p.get("id"):
                    cards.append(p)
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
    tpath = os.path.join(kb_root, "standards", "seo-timeline.json")
    if not os.path.isfile(tpath):
        return []
    data = read_json(tpath)
    return list(data.get("rules") or []) if isinstance(data, dict) else []


def retrieve_kb(
    repo_root: str,
    focus: str = "seo",
    discovery: Optional[Dict[str, Any]] = None,
    query: str = "",
    top_k: int = 8,
) -> Dict[str, Any]:
    """Retrieve the highest-signal pattern cards, framework guides, and dated standards for repo_root."""
    kb_root = _kb_root()
    ctx = _extract_repo_context(repo_root, discovery)
    stacks: Set[str] = ctx["stacks"]
    signals: Set[str] = ctx["signals"]
    files: List[str] = ctx["files"]

    q_tokens = _tokenize(query)
    ctx_tokens = q_tokens + _tokenize(" ".join(sorted(stacks))) + _tokenize(" ".join(sorted(signals)))
    file_blob = " ".join(f.lower().replace("\\", "/") for f in files[:2000])

    # 1. Score Pattern Cards
    cards = _load_pattern_cards(kb_root)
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
                or any(tr in file_blob for tr in req_trigs)
                or (q_set and (req_stacks & q_set or req_signals & q_set))
            )
            if not req_hit:
                continue

        stack_hits = sorted(c_stacks & stacks)
        sig_hits = sorted(c_signals & signals)
        trig_hits = [tr for tr in c_triggers if tr in file_blob]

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
    top_patterns = [item for _, item in scored_patterns[:top_k]]

    # 2. Score Framework Guides
    guides = _load_framework_guides(kb_root)
    guide_triggers = {
        "nextjs-app-router": ("next",),
        "astro": ("astro",),
        "contentlayer-mdx": ("contentlayer", "contentlayer2", "next-contentlayer", "@next/mdx", "velite", "mdx", "content/docs/", "content/blog/"),
        "waf-and-ai-crawlers": ("@arcjet/next", "cloudflare", "proxy.ts", "proxy.js", "middleware.ts", "middleware.js", "robots.ts", "robots.txt"),
        "ecommerce-and-i18n": ("i18n_site", "ecommerce", "shopify", "@shopify/hydrogen", "next-intl", "i18next", "medusa"),
    }
    selected_guides: List[Dict[str, Any]] = []
    for g in guides:
        trigs = guide_triggers.get(g["slug"], ())
        matched = [
            tr for tr in trigs
            if tr in stacks or tr in signals or tr in file_blob
        ]
        if matched or (query and any(qt in g["content"].lower() for qt in _tokenize(query))):
            g_out = dict(g)
            g_out["_matched"] = matched
            selected_guides.append(g_out)

    # 3. Relevant Dated Standards & Deprecation Guardrails
    timeline = _load_timeline_rules(kb_root)
    active_checks = {c for p in top_patterns for c in (p.get("checks") or [])}
    selected_timeline = [
        r for r in timeline
        if not active_checks or (set(r.get("checks") or []) & active_checks) or r.get("id") in ("CWV-INP-REPLACES-FID", "SCHEMA-RETIRED-RICH-RESULTS", "LLMS-TXT-NO-RANKING-WEIGHT")
    ]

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
    lines = [
        "# Retrieved Local SEO Knowledge Brief (RAG)",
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
) -> Dict[str, Any]:
    """Persist or update a distilled SEO pattern card in `kb/patterns/seo.json`."""
    path = os.path.join(_kb_root(), "patterns", "seo.json")
    data = read_json(path) if os.path.isfile(path) else {"schema_version": "1", "patterns": []}
    patterns = list(data.get("patterns") or [])
    entry = {
        "id": pattern_id,
        "title": title,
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
