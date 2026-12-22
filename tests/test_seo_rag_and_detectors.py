"""Tests for local SEO RAG retrieval, research query generation, and cross-layer SEO detectors."""
import json
import os
import tempfile
import unittest

import helpers
from igc import kb as kb_mod
from igc import research as research_mod
from igc.detectors import Ctx, d_seo
from igc.discover import discover


def _make_repo(files: dict) -> str:
    root = tempfile.mkdtemp(prefix="igc-seo-rag-")
    for rel, content in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
    return root


class SeoRagAndResearchTests(unittest.TestCase):
    def test_kb_retrieve_matches_nextjs_and_i18n_context(self):
        repo = _make_repo({
            "package.json": json.dumps({
                "dependencies": {"next": "16.5.0", "next-intl": "4.13.4", "@arcjet/next": "1.10.0"},
            }),
            "src/proxy.ts": "import { detectBot } from '@arcjet/next';\nexport const aj = detectBot({ mode: 'LIVE', allow: ['CATEGORY:SEARCH_ENGINE'] });\n",
            "src/app/sitemap.ts": "export default function sitemap() { return []; }\n",
            "src/app/[locale]/(marketing)/page.tsx": "export default function Page() { return <main><h1>Hi</h1></main>; }\n",
        })
        ret = kb_mod.retrieve_kb(repo, focus="seo")
        pat_ids = [p["id"] for p in ret["patterns"]]
        guide_slugs = [g["slug"] for g in ret["guides"]]
        self.assertIn("PAT-NEXT-SITEMAP-ALT-DEFAULT", pat_ids)
        self.assertIn("PAT-WAF-ARCJET-AI-BOT-403", pat_ids)
        self.assertIn("PAT-I18N-CONTENT-PARITY", pat_ids)
        self.assertIn("nextjs-app-router", guide_slugs)
        self.assertIn("waf-and-ai-crawlers", guide_slugs)
        self.assertNotIn("astro", guide_slugs)

        plan = research_mod.generate_research_plan(repo, focus="seo")
        self.assertTrue(any("arcjet" in q["query"].lower() for q in plan["search_queries"]))
        self.assertTrue(any("next-intl" in q["query"].lower() for q in plan["search_queries"]))
        self.assertGreaterEqual(len(plan["cross_layer_probes"]), 5)

        out_dir = tempfile.mkdtemp(prefix="igc-rdir-")
        rdir = research_mod.init_audit_research(out_dir, repo, focus="seo")
        self.assertTrue(os.path.isfile(os.path.join(rdir, "kb-context.md")))
        plan_md = helpers.read(os.path.join(rdir, "research-plan.md"))
        self.assertIn("Targeted External Search Queries", plan_md)
        self.assertIn("Cross-Layer Correlation Probes", plan_md)

    def test_single_locale_astro_does_not_trigger_i18n_and_excludes_non_html_routes(self):
        repo = _make_repo({
            "package.json": json.dumps({"dependencies": {"astro": "7.4.12", "@astrojs/sitemap": "3.0.0"}}),
            "astro.config.ts": (
                "import sitemap from '@astrojs/sitemap';\n"
                "export default { site: 'https://example.com', integrations: [sitemap({ filter: p => !p.includes('/archives') })], "
                "i18n: { locales: ['en'], defaultLocale: 'en' }, fonts: [{ name: 'Sans', formats: ['woff', 'ttf'] }] };\n"
            ),
            "public/favicon.svg": "<svg/>",
            "src/layouts/Layout.astro": "<html><head><link rel='icon' href='/favicon.ico' /><title>{title}</title></head><body><slot/></body></html>",
            "src/layouts/PostLayout.astro": (
                "---\n"
                "type Props = { title?: string };\n"
                "const structuredData = { '@type': 'BlogPosting', author: [{ name: site.author }] };\n"
                "---\n<script type='application/ld+json' set:html={JSON.stringify(structuredData).replace(/</g, '\\\\u003c')}></script>\n"
            ),
            "src/content.config.ts": "export const blog = { schema: { author: 'string' } };\n",
            "src/content/posts/repub.md": "---\ntitle: Demo\ndescription: A post\n---\nOriginally from [my blog](https://example.org/original).\n",
            "src/pages/robots.txt.ts": "export const GET = () => new Response('User-agent: *\\nAllow: /\\nSitemap: https://example.com/sitemap-index.xml');\n",
            "src/pages/rss.xml.ts": "export const GET = () => new Response('<rss/>');\n",
            "src/pages/og.png.ts": "export const GET = () => new Response('');\n",
            "src/pages/archives/_utils/helper.ts": "export const group = () => [];\n",
            "src/pages/index.astro": "---\nimport Layout from '../layouts/Layout.astro';\n---\n<Layout title='Home'><h1>Welcome</h1></Layout>\n",
            "src/pages/search.astro": "---\nimport Layout from '../layouts/Layout.astro';\n---\n<Layout title='Search'><h1>Search</h1></Layout>\n",
            "src/pages/404.astro": "---\nimport Layout from '../layouts/Layout.astro';\n---\n<Layout title='404'><h1>404</h1></Layout>\n",
            "src/pages/posts/[slug]/index.astro": (
                "---\nimport PostLayout from '../../../layouts/PostLayout.astro';\n---\n"
                "<PostLayout title='Post'><h1>Post</h1></PostLayout>\n"
                "<script is:inline>window.addEventListener('scroll', () => {});\n"
                "const a = document.createElement('a'); a.href = '#' + h.id; const s = document.createElement('span'); s.ariaHidden = 'true'; a.appendChild(s);</script>\n"
            ),
        })
        disc = discover(repo)
        self.assertNotIn("i18n_site", disc["signals"])

        from igc.util import Repo
        res = Ctx(Repo(repo), disc, {"focus": "seo"}).result("seo")
        by_check = {}
        for f in res.findings:
            by_check.setdefault(f["check"], []).append(f)

        # False positives eliminated
        self.assertNotIn("SEO-I18N-001", by_check)
        self.assertNotIn("SEO-ONPAGE-001", by_check)
        self.assertNotIn("SEO-LINK-001", by_check)
        self.assertFalse(any("Non-crawlable anchor target" in f["message"] for f in by_check.get("SEO-NAV-001", [])))

        # Real cross-layer issues caught
        self.assertTrue(any("favicon.ico" in f["message"] for f in by_check.get("SEO-META-001", [])))
        self.assertTrue(any("canonicalURL" in f["message"] for f in by_check.get("SEO-CANON-001", [])))
        self.assertTrue(any("author" in f["message"] for f in by_check.get("SEO-SD-002", [])))
        self.assertTrue(any("aria-label" in f["message"] for f in by_check.get("SEO-NAV-001", [])))
        self.assertTrue(any("woff2" in f["message"] for f in by_check.get("SEO-CWV-001", [])))
        self.assertTrue(any("passive" in f["message"] for f in by_check.get("SEO-CWV-001", [])))
        self.assertTrue(any("search" in f["message"].lower() for f in by_check.get("SEO-CRAWL-004", [])))
        self.assertTrue(any("404.astro" in f["file"] for f in by_check.get("SEO-INDEX-001", [])))

    def test_nextjs_cross_layer_i18n_layout_h1_sponsored_and_arcjet(self):
        long_prose = " ".join(["boilerplate feature description word"] * 25)
        repo = _make_repo({
            "package.json": json.dumps({"dependencies": {"next": "16.5.0", "next-intl": "4.13.4", "@arcjet/next": "1.10.0"}}),
            "src/proxy.ts": "import { detectBot } from '@arcjet/next';\nexport const aj = detectBot({ mode: 'LIVE', allow: ['CATEGORY:SEARCH_ENGINE'] });\n",
            "src/app/robots.ts": "export default function robots() { return { rules: { userAgent: '*', allow: '/' }, sitemap: 'https://example.com/sitemap.xml' }; }\n",
            "src/app/sitemap.ts": (
                "const routing = { locales: ['en', 'fr'], defaultLocale: 'en' };\n"
                "export default function sitemap() {\n"
                "  return ['/'].map(r => ({ url: r, alternates: { languages: Object.fromEntries(routing.locales.filter(l => l !== routing.defaultLocale).map(l => [l, r])) } }));\n"
                "}\n"
            ),
            "src/templates/BaseTemplate.tsx": "export function BaseTemplate({ children }: any) { return <header><h1>Brand</h1></header>; }\n",
            "src/app/[locale]/(marketing)/layout.tsx": (
                "import { BaseTemplate } from '../../../templates/BaseTemplate';\n"
                "export const metadata = { title: 'Site' };\n"
                "export default function L({ children }: any) { return <BaseTemplate>{children}</BaseTemplate>; }\n"
            ),
            "src/app/[locale]/(marketing)/page.tsx": (
                "import { getTranslations } from 'next-intl/server';\n"
                "export async function generateMetadata() { return { title: 'Home', description: 'Desc' }; }\n"
                f"export default async function Page() {{ const t = await getTranslations('Index'); return (<><p>{long_prose}</p><a href='https://x.test?utm_medium=sponsorship'>Sponsor</a></>); }}\n"
            ),
            "src/app/[locale]/(marketing)/about/page.tsx": (
                "export async function generateMetadata() { return { title: 'About', description: 'About' }; }\n"
                "export default function About() { return <main><h2>About</h2></main>; }\n"
            ),
        })
        disc = discover(repo)
        from igc.util import Repo
        res = Ctx(Repo(repo), disc, {"focus": "seo"}).result("seo")
        by_check = {}
        for f in res.findings:
            by_check.setdefault(f["check"], []).append(f)

        # Layout-wrapped pages should NOT be falsely reported as missing <h1>
        onpage_msgs = [f["message"] for f in by_check.get("SEO-ONPAGE-001", [])]
        self.assertFalse(any("defines no <h1>" in m for m in onpage_msgs))
        self.assertTrue(any("Shared layout/header" in m for m in onpage_msgs))

        # i18n sitemap filter + hardcoded English prose caught
        i18n_msgs = [f["message"] for f in by_check.get("SEO-I18N-001", [])]
        self.assertTrue(any("defaultLocale" in m for m in i18n_msgs))
        self.assertTrue(any("hardcoded literal prose" in m for m in i18n_msgs))

        # Sponsored link + Arcjet LIVE mode + missing not-found caught
        self.assertTrue(any("sponsored" in f["message"].lower() for f in by_check.get("SEO-LINK-001", [])))
        self.assertTrue(any("Arcjet" in f["message"] for f in by_check.get("SEO-AI-001", [])))
        self.assertTrue(any("not-found" in f["message"] for f in by_check.get("SEO-INDEX-001", [])))

    def test_rag_precision_blocks_irrelevant_leaks_and_inspects_api_and_mdx_corpus(self):
        # Storefront Shopify repo must NOT leak Astro, Arcjet, i18n, or Contentlayer/MDX cards
        ecom = _make_repo({
            "package.json": json.dumps({"dependencies": {"next": "15.1.0", "react": "19.0.0"}}),
            "lib/constants.ts": 'export const SHOPIFY_GRAPHQL_API_ENDPOINT = "/api/2023-01/graphql.json";\n',
            "lib/shopify/index.ts": "export async function getProduct() { return null; }\n",
            "app/layout.tsx": "export const metadata = { metadataBase: new URL('https://shop.test'), title: 'Store' }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "app/product/[handle]/page.tsx": "export default function P() { return <main><h1>Item</h1></main>; }\n",
        })
        ret_e = kb_mod.retrieve_kb(ecom, focus="seo")
        pat_e = [p["id"] for p in ret_e["patterns"]]
        guide_e = [g["slug"] for g in ret_e["guides"]]
        self.assertIn("PAT-THIRD-PARTY-API-VERSION", pat_e)
        self.assertIn("PAT-ECOMM-PRODUCT-SCHEMA-PRICE", pat_e)
        self.assertNotIn("PAT-ASTRO-SITEMAP-SEARCH-LASTMOD-FONT", pat_e)
        self.assertNotIn("PAT-WAF-ARCJET-AI-BOT-403", pat_e)
        self.assertNotIn("PAT-NEXT-SITEMAP-ALT-DEFAULT", pat_e)
        self.assertNotIn("PAT-MDX-CONTENT-CORPUS", pat_e)
        self.assertNotIn("contentlayer-mdx", guide_e)

        plan_e = research_mod.generate_research_plan(ecom, focus="seo")
        q_str = " ".join(q["query"].lower() for q in plan_e["search_queries"])
        p_str = " ".join(plan_e["cross_layer_probes"])
        self.assertIn("2023-01", q_str)
        self.assertIn("lib/constants.ts:1", p_str)
        self.assertNotIn("detectBot", p_str)
        self.assertNotIn("[locale]", p_str)

        # Contentlayer + MDX repo surfaces MDX corpus guide & card cleanly
        mdx_repo = _make_repo({
            "package.json": json.dumps({"dependencies": {"next": "14.2.0", "contentlayer": "0.3.4", "react": "18.3.0"}}),
            "contentlayer.config.ts": "export default {};\n",
            "content/docs/index.mdx": "---\ntitle: Docs\n---\nHello docs\n",
            "app/layout.tsx": "export const metadata = { metadataBase: new URL('https://docs.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "app/page.tsx": "export default function P() { return <main><h1>Docs</h1></main>; }\n",
        })
        ret_m = kb_mod.retrieve_kb(mdx_repo, focus="seo")
        self.assertIn("PAT-MDX-CONTENT-CORPUS", [p["id"] for p in ret_m["patterns"]])
        self.assertIn("contentlayer-mdx", [g["slug"] for g in ret_m["guides"]])

    def test_cli_research_verified_at_and_check_inference_closes_verify_and_binds_queue(self):
        repo = _make_repo({
            "package.json": json.dumps({"dependencies": {"next": "15.1.0", "react": "19.0.0"}}),
            "lib/constants.ts": 'export const SHOPIFY_GRAPHQL_API_ENDPOINT = "/api/2023-01/graphql.json";\n',
            "app/layout.tsx": "export const metadata = { metadataBase: new URL('https://e.test'), title: 'Store' }; export default function L({children}: any) { return <html lang='en'><body>{children}</body></html>; }\n",
            "app/page.tsx": "import Image from 'next/image'; export default function P({item}: any) { return <main><h1>Shop</h1><Image alt={item.title} src='/a.png' width={10} height={10} /></main>; }\n",
            "public/robots.txt": "User-agent: *\nAllow: /\n",
        })
        audit_dir = tempfile.mkdtemp(prefix="igc-cli-res-")
        research_mod.init_audit_research(audit_dir, repo, focus="seo", depth="standard")

        for comp, topic, findings, url in (
            ("crawl_indexability", "Robots & Sitemap", "Checked public/robots.txt and sitemap.ts rules cleanly.", "https://www.rfc-editor.org/rfc/rfc9309.html"),
            ("rendering_metadata", "SSR Metadata & API Version", "Inspected lib/constants.ts dated Shopify Storefront API 2023-01 and metadata.", "https://shopify.dev/docs/api/usage/versioning"),
            ("canonical_urls", "metadataBase Canonical", "Checked metadataBase canonical URL construction in app/layout.tsx.", "https://nextjs.org/docs"),
            ("structured_data", "Product AggregateOffer Schema", "Checked Product AggregateOffer JSON-LD offerCount requirements in app/page.tsx.", "https://developers.google.com/search/docs"),
            ("ecommerce_catalog", "Storefront Faceted URLs", "Checked /search faceted catalog canonicalization and product variant handling.", "https://developers.google.com/search/docs"),
            ("frontend_ui", "Image Alt Fallback & A11y", "Checked altText fallback behavior and keyboard accessibility in UI components.", "https://www.w3.org/WAI/WCAG22/"),
        ):
            p = helpers.igc(
                "research", repo,
                "--component", comp,
                "--topic", topic,
                "--findings", findings,
                "--source-url", url,
                "--type", "seo-standards",
            )
            self.assertEqual(p.returncode, 0, p.stderr)

        vfy = research_mod.verify_research_completeness(audit_dir, repo)
        self.assertEqual(vfy["quality_warnings"], [])
        self.assertEqual(vfy["status"], "COMPLETE", vfy["gaps"])

        led_dir = tempfile.mkdtemp(prefix="igc-cli-led-")
        from igc.audit import run_audit
        ledger = run_audit(repo, focus="seo", out_dir=led_dir)
        # Dynamic alt={item.title} must prevent premature FE-A11Y-001 PASS and bind inferred FE research
        a11y = helpers.check(ledger, "FE-A11Y-001")
        self.assertEqual(a11y["provisional"]["state"], "UNVERIFIED")
        self.assertTrue(a11y["needs_review"])
        q_md = helpers.read(os.path.join(led_dir, "review-queue.md"))
        self.assertIn("Image Alt Fallback & A11y", q_md)

    def test_a11y_depth_catches_placeholders_gallery_map_inputs_and_drawer(self):
        repo = _make_repo({
            "package.json": json.dumps({"dependencies": {"next": "15.1.0", "react": "19.0.0"}}),
            "content/docs/guide.mdx": "---\ntitle: Guide\n---\n<Image src='/x.png' width={10} height={10} alt='Image' />\n",
            "components/ui/input.tsx": "export function Input(props: any) { return <input className='inp' {...props} />; }\n",
            "components/avatar.tsx": "export function Av({u}: any) { return <AvatarImage alt='Picture' src={u.img} />; }\n",
            "components/thumb.tsx": "export function T({img}: any) { return <img alt={img.altText || img.url} src={img.url} width={40} height={40} />; }\n",
            "components/gallery.tsx": (
                "export function Gallery({images}: any) {\n"
                "  return <ul>{images.map((image: any, index: number) => (\n"
                "    <li key={image.src}><button formAction={() => pick(index)} aria-label='Select product image'>pick</button></li>\n"
                "  ))}</ul>;\n"
                "}\n"
            ),
            "components/navbar.tsx": (
                "export function Nav({openMobileMenu, closeMobileMenu}: any) {\n"
                "  return (\n"
                "    <div>\n"
                "      <input type='text' name='q' placeholder='Search products...' />\n"
                "      <label htmlFor='email'>Email</label><input id='email' type='email' />\n"
                "      <button onClick={openMobileMenu} aria-label='Open mobile menu'>Menu</button>\n"
                "      <button onClick={closeMobileMenu} aria-label='Close mobile menu'>X</button>\n"
                "    </div>\n"
                "  );\n"
                "}\n"
            ),
        })
        from igc.util import Repo
        res = Ctx(Repo(repo), discover(repo), {"focus": "seo"}).result("frontend")
        a11y1 = [f for f in res.findings if f["check"] == "FE-A11Y-001"]
        a11y3 = [f for f in res.findings if f["check"] == "FE-A11Y-003"]
        self.assertTrue(any("guide.mdx" in f["file"] for f in a11y1))
        self.assertTrue(any("avatar.tsx" in f["file"] for f in a11y1))
        self.assertTrue(any("thumb.tsx" in f["file"] for f in a11y1))
        self.assertTrue(any("gallery.tsx" in f["file"] and "Select product image" in f["message"] for f in a11y3))
        self.assertTrue(any("navbar.tsx" in f["file"] and "<input>" in f["message"] for f in a11y3))
        self.assertTrue(any("navbar.tsx" in f["file"] and "aria-expanded" in f["message"] for f in a11y3))
        # Input primitive spreading {...props} and properly labeled email input must not false-positive
        self.assertFalse(any("components/ui/input.tsx" in f["file"] for f in a11y3))
        self.assertFalse(any("Close mobile menu" in f.get("snippet", "") for f in a11y3))

    def test_mdx_corpus_links_pager_shopify_api_aggregateoffer_og_dup_and_sidebar(self):
        long_a = " ".join(["documentation architecture deployment rendering pipeline step"] * 20)
        png_bytes = b"\x89PNG\r\n\x1a\nIDENTICAL_OG_PREVIEW_BYTES"
        repo = _make_repo({
            "package.json": json.dumps({"dependencies": {"next": "15.1.0", "react": "19.0.0"}}),
            "lib/constants.ts": (
                'export const OLD_API = "/api/2023-01/graphql.json";\n'
                'export const NEW_API = "/api/2026-10/graphql.json";\n'
            ),
            "config/docs.ts": "export const docsConfig = { sidebarNav: [{ title: 'Docs', items: [{ title: 'WIP', href: '/docs/wip', disabled: true }] }] };\n",
            "components/pager.tsx": (
                "import { docsConfig } from 'config/docs';\n"
                "export function DocsPager({ doc }: any) { const flat = flatten(docsConfig.sidebarNav); return <div>{flat.length}</div>; }\n"
                "export function flatten(items: any[]) { return items; }\n"
            ),
            "components/sidebar-nav.tsx": "export function Sidebar({items}: any) { return <aside><h4>Section</h4></aside>; }\n",
            "components/product-desc.tsx": "export function ProductDesc({product}: any) { return <Price amount={product.priceRange.maxVariantPrice.amount} />; }\n",
            "app/layout.tsx": "export const metadata = { metadataBase: new URL('https://corp.test'), title: 'Corp' }; export default function L({children}: any) { return <html lang='en'><body>{children}</body></html>; }\n",
            "app/product/[handle]/page.tsx": (
                "export default function P({product}: any) {\n"
                "  const ld = { '@type': 'Product', offers: { '@type': 'AggregateOffer', lowPrice: product.priceRange.minVariantPrice.amount, highPrice: product.priceRange.maxVariantPrice.amount } };\n"
                "  return <main><h1>{product.title}</h1><script type='application/ld+json' dangerouslySetInnerHTML={{ __html: JSON.stringify(ld).replace(/</g, '\\\\u003c') }} /></main>;\n"
                "}\n"
            ),
            "content/docs/index.mdx": (
                "---\ntitle: Documentation\ndescription: Docs\n---\n"
                "Read [Overview](/docs/documentation) or [Broken](/docs/documentation/contentlayer).\n"
                "<Card href='/docs/marketing' disabled>Marketing</Card>\n"
            ),
            "content/docs/documentation/index.mdx": "---\ntitle: Documentation\ndescription: Guide\n---\nValid docs overview page content.\n",
            "content/blog/post-one.mdx": f"---\ntitle: Post One\ndescription: One\n---\n{long_a}\n",
            "content/blog/post-two.mdx": f"---\ntitle: Post Two\ndescription: Two\n---\n{long_a}\n",
            "content/pages/privacy.mdx": "---\ntitle: Privacy\ndescription: Priv\n---\nLorem ipsum dolor sit amet, consectetur adipiscing elit.\n",
            "content/docs/code-only.mdx": "---\ntitle: Example\ndescription: Ex\n---\n```txt\nlorem ipsum dolor sit amet\n```\n",
        })
        for og_rel in ("public/og.png", "app/opengraph-image.png"):
            p = os.path.join(repo, og_rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as bf:
                bf.write(png_bytes)

        from igc.util import Repo
        res = Ctx(Repo(repo), discover(repo), {"focus": "seo"}).result("seo")
        content_msgs = [f["message"] for f in res.findings if f["check"] == "SEO-CONTENT-001"]
        arch_msgs = [f["message"] for f in res.findings if f["check"] == "SEO-ARCH-001"]
        render_msgs = [f["message"] for f in res.findings if f["check"] == "SEO-RENDER-001"]
        sd2_msgs = [f["message"] for f in res.findings if f["check"] == "SEO-SD-002"]
        og_msgs = [f["message"] for f in res.findings if f["check"] == "SEO-OG-001"]
        onpage_msgs = [f["message"] for f in res.findings if f["check"] == "SEO-ONPAGE-001"]

        self.assertTrue(any("Duplicate normalized MDX/Markdown body" in m for m in content_msgs))
        self.assertTrue(any("Lorem Ipsum" in m for m in content_msgs))
        self.assertFalse(any("code-only.mdx" in f["file"] for f in res.findings if f["check"] == "SEO-CONTENT-001"))
        self.assertTrue(any("Duplicate frontmatter title 'documentation'" in m for m in content_msgs))
        self.assertTrue(any("/docs/documentation/contentlayer" in m for m in arch_msgs))
        self.assertTrue(any("/docs/marketing" in m for m in arch_msgs))
        self.assertFalse(any("'/docs/documentation'" in m for m in arch_msgs))
        self.assertTrue(any("DocsPager flattens sidebarNav" in m for m in arch_msgs))
        self.assertTrue(any("2023-01" in m for m in render_msgs))
        self.assertFalse(any("2026-10" in m for m in render_msgs))
        self.assertTrue(any("offerCount" in m for m in sd2_msgs))
        self.assertTrue(any("maxVariantPrice" in m for m in sd2_msgs))
        self.assertTrue(any("public/og.png" in m and "app/opengraph-image.png" in m for m in og_msgs))
        self.assertTrue(any("<h4>" in m for m in onpage_msgs))


if __name__ == "__main__":
    unittest.main()
