"""Phase 3 tests: full 31-check SEO catalog applicability, modular detectors, and false-positive canaries."""
import json
import os
import tempfile
import unittest

import helpers  # noqa: F401 - puts skills/igotchu/scripts on sys.path

from igc.catalog import catalog_index, in_focus, load_catalog, validate_catalog
from igc.detectors import Ctx
from igc.discover import discover
from igc.util import Repo


def _mkrepo(files: dict) -> str:
    root = tempfile.mkdtemp(prefix="igc-seo-p3-")
    for rel, content in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
    return root


def _seo_scan(files: dict):
    root = _mkrepo(files)
    disc = discover(root)
    ctx = Ctx(Repo(root), disc, {})
    return ctx.result("seo"), disc, root


class Catalog31ChecksTests(unittest.TestCase):
    def test_exact_31_seo_checks_and_no_merged_duplicates(self):
        checks = load_catalog()
        self.assertEqual(validate_catalog(checks), [])
        seo_checks = [c for c in checks if c["domain"] == "content-seo"]
        ids = {c["id"] for c in seo_checks}
        expected = {
            "SEO-META-001", "SEO-CRAWL-001", "SEO-CRAWL-002", "SEO-CANON-001", "SEO-RENDER-001",
            "SEO-SD-001", "SEO-REDIR-001", "SEO-B-001", "SEO-OG-001", "SEO-INDEX-001", "CONTENT-001",
            "SEO-CRAWL-003", "SEO-CRAWL-004", "SEO-INDEX-002", "SEO-URL-001", "SEO-NAV-001",
            "SEO-ONPAGE-001", "SEO-LINK-001", "SEO-ARCH-001", "SEO-SD-002", "SEO-MEDIA-001",
            "SEO-MEDIA-002", "SEO-I18N-001", "SEO-LOCAL-001", "SEO-CONTENT-001", "SEO-EEAT-001",
            "SEO-MOB-001", "SEO-CWV-001", "SEO-AI-001", "SEO-SEC-001", "SEO-B-002",
        }
        self.assertEqual(ids, expected)
        self.assertEqual(len(seo_checks), 31)
        for removed in ("SEO-CRAWL-005", "SEO-REDIR-002", "SEO-RENDER-002"):
            self.assertNotIn(removed, ids)

        cat = catalog_index(checks)
        self.assertEqual(cat["SEO-I18N-001"]["applies"]["all_signals"], ["content_site", "i18n_site"])
        self.assertIn("noindex_app", cat["SEO-I18N-001"]["applies"]["exclude_signals"])
        self.assertEqual(cat["SEO-SD-002"]["applies"]["all_signals"], ["content_site", "structured_data"])
        self.assertEqual(cat["SEO-B-001"]["status"], "implemented")
        self.assertEqual(cat["SEO-B-002"]["status"], "designed")
        self.assertTrue(all(in_focus(c, "seo") for c in seo_checks))


class ModularSeoDetectorsAndCanaryTests(unittest.TestCase):
    def test_crawl_assets_sitemap_lastmod_and_faceted_traps(self):
        res, _, _ = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://shop.test'), title: { template: '%s | Shop', default: 'Shop' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export default function P() { return <main><h1>Shop</h1><a href=\"/catalog?sort=asc&color=red\">Red</a></main>; }\n",
            "src/app/search/page.tsx": "export default function SearchPage() { return <main><h1>Search</h1></main>; }\n",
            "src/app/robots.ts": "export default function robots() { return { rules: [{ userAgent: '*', disallow: ['/_next/static/', '/api/'] }] }; }\n",
            "src/app/sitemap.ts": "export default async function sitemap() { return [{ url: 'https://shop.test/', lastModified: new Date() }]; }\n",
        })
        crawl3_msgs = [f["message"] for f in res.findings if f["check"] == "SEO-CRAWL-003"]
        self.assertTrue(any("/_next/static/" in m for m in crawl3_msgs))
        self.assertFalse(any("/api/" in m for m in crawl3_msgs))
        self.assertTrue(any(f["check"] == "SEO-CRAWL-002" and "new Date()" in f["message"] for f in res.findings))
        crawl4 = [f["message"] for f in res.findings if f["check"] == "SEO-CRAWL-004"]
        self.assertTrue(any("/search" in m.lower() for m in crawl4))
        self.assertTrue(any("multi-parameter" in m.lower() for m in crawl4))

    def test_streaming_soft404_localhost_fallback_url_and_redirects(self):
        res, _, _ = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "next.config.ts": (
                "export default {\n"
                "  trailingSlash: true,\n"
                "  async redirects() {\n"
                "    return [\n"
                "      { source: '/old', destination: '/mid', permanent: false },\n"
                "      { source: '/mid', destination: '/new', permanent: true },\n"
                "      { source: '/account', destination: '/login', permanent: false },\n"
                "    ];\n"
                "  }\n"
                "};\n"
            ),
            "src/app/layout.tsx": (
                "const base = process.env.SITE_URL || 'http://localhost:3000';\n"
                "export const metadata = { metadataBase: new URL(base), title: { template: '%s', default: 'X' } };\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "src/app/blog/[slug]/loading.tsx": "export default function Loading() { return <div />; }\n",
            "src/app/blog/[slug]/page.tsx": "import { notFound } from 'next/navigation';\nexport default function Post() { notFound(); return <main><h1>Post</h1></main>; }\n",
            "public/sitemap.xml": '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://x.test/about</loc></url></urlset>\n',
        })
        self.assertTrue(any(f["check"] == "SEO-INDEX-001" and "streaming SSR flushes HTTP 200" in f["message"] for f in res.findings))
        self.assertTrue(any(f["check"] == "SEO-INDEX-002" and "http://localhost" in f["message"] for f in res.findings))
        self.assertTrue(any(f["check"] == "SEO-URL-001" and "trailingSlash: true" in f["message"] for f in res.findings))
        redir_msgs = [f["message"] for f in res.findings if f["check"] == "SEO-REDIR-001"]
        self.assertTrue(any("Temporary redirect" in m and "/old" in m for m in redir_msgs))
        self.assertTrue(any("Redirect chain" in m for m in redir_msgs))
        self.assertFalse(any("/login" in m for m in redir_msgs))

    def test_rendering_nav_onpage_link_schema_xss_and_xml_namespace_canaries(self):
        # Verify XML namespaces and deprecated HowTo schema do NOT false-positive
        res, _, _ = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://x.test'), title: { template: '%s | X', default: 'X' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/components/Navbar.tsx": "export function Navbar() { return <header><h1>Brand</h1><div onClick={() => router.push('/about')}>About</div></header>; }\n",
            "src/components/Comments.tsx": "export function Comment({url}: any) { return <a href={url}>profile</a>; }\n",
            "src/app/page.tsx": (
                "'use client';\nimport { useEffect } from 'react';\n"
                "export default function Home({data}: any) {\n"
                "  useEffect(() => { fetch('/api/posts'); }, []);\n"
                "  return <main><script type=\"application/ld+json\" dangerouslySetInnerHTML={{ __html: JSON.stringify(data) }} /></main>;\n"
                "}\n"
            ),
            "public/sitemap.xml": '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://x.test/</loc></url></urlset>',
            "public/howto.html": (
                "<!doctype html><html><head><title>How</title><meta name='description' content='Guide'>"
                "<link rel='canonical' href='https://x.test/howto'></head>"
                "<body><main><h1>Guide</h1>"
                '<script type="application/ld+json">{"@context":"http://schema.org","@type":"HowTo","name":"Bake"}</script>'
                "<svg xmlns=\"http://www.w3.org/2000/svg\"></svg></main></body></html>"
            ),
        })
        self.assertTrue(any(f["check"] == "SEO-RENDER-001" and "'use client'" in f["message"] for f in res.findings))
        self.assertTrue(any(f["check"] == "SEO-NAV-001" for f in res.findings))
        self.assertTrue(any(f["check"] == "SEO-ONPAGE-001" and "Navbar" in f["message"] for f in res.findings))
        self.assertTrue(any(f["check"] == "SEO-LINK-001" and "ugc" in f["message"] for f in res.findings))
        self.assertTrue(any(f["check"] == "SEO-SD-002" and "\\u003c" in f["message"] for f in res.findings))
        # XML namespace URIs (http://schema.org, sitemaps.org, w3.org/2000/svg) must NOT trigger SEO-SEC-001
        self.assertFalse(any(f["check"] == "SEO-SEC-001" for f in res.findings))
        # Deprecated HowTo must NOT produce an ISSUE finding under SEO-SD-002
        self.assertFalse(any(f["check"] == "SEO-SD-002" and "HowTo" in f["message"] for f in res.findings))

    def test_media_i18n_mob_cwv_and_ai_without_llms_txt_false_positive(self):
        res, _, root = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0", "next-intl": "3.0.0"}}),
            "next.config.ts": "export default { i18n: { locales: ['en', 'de'], defaultLocale: 'en' } };\n",
            "src/app/[locale]/layout.tsx": (
                "export const metadata = {\n"
                "  metadataBase: new URL('https://glob.test'),\n"
                "  alternates: { canonical: '/', languages: { 'en-UK': '/en', 'de-DE': '/de' } }\n"
                "};\n"
                "export default function L({children}: any) { return <html><head><script src='https://cdn.example/block.js'></script></head><body>{children}</body></html>; }\n"
            ),
            "src/app/[locale]/page.tsx": (
                "export default function P({isMobile}: any) {\n"
                "  return <main><h1>Hi</h1><img src='/hero.jpg' className='hero-img' loading='lazy' alt='hero' />"
                "{!isMobile && <article>Desktop only</article>}"
                "<div className='hidden md:flex'><a href='/docs'>Docs</a></div>"
                "<img src='/gallery/2.jpg' loading='lazy' alt='Gallery item' /></main>;\n"
                "}\n"
            ),
            "public/robots.txt": "User-agent: GPTBot\nDisallow: /\nSitemap: https://glob.test/sitemap.xml\n",
            "public/sitemap.xml": '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://glob.test/</loc></url></urlset>',
        })
        media_msgs = [f["message"] for f in res.findings if f["check"] == "SEO-MEDIA-001"]
        self.assertEqual(len(media_msgs), 1)
        self.assertIn("hero", media_msgs[0].lower())
        i18n_msgs = [f["message"] for f in res.findings if f["check"] == "SEO-I18N-001"]
        self.assertTrue(any("en-GB" in m for m in i18n_msgs))
        self.assertTrue(any("x-default" in m for m in i18n_msgs))
        self.assertTrue(any("canonical" in m.lower() for m in i18n_msgs))
        self.assertTrue(any(f["check"] == "SEO-CWV-001" for f in res.findings))
        self.assertTrue(any(f["check"] == "SEO-MOB-001" for f in res.findings))
        # Missing llms.txt & GPTBot training block must NEVER produce an ISSUE finding under SEO-AI-001
        self.assertFalse(any(f["check"] == "SEO-AI-001" for f in res.findings))

        # Private i18next app keeps all conditional SEO checks N/A
        priv_root = _mkrepo({
            "package.json": json.dumps({"dependencies": {"react": "19.0.0", "i18next": "23.0.0", "react-i18next": "14.0.0"}}),
            "index.html": '<!doctype html><html><head><meta name="robots" content="noindex"></head><body><div id="root"></div></body></html>',
            "src/App.tsx": "import { useTranslation } from 'react-i18next'; export const A = () => <div>{useTranslation().t('a')}</div>;\n",
        })
        ledger = helpers.audit(priv_root, "--focus", "seo")
        for cid in ("SEO-I18N-001", "SEO-META-001", "SEO-MEDIA-001", "SEO-AI-001", "SEO-CWV-001"):
            self.assertEqual(helpers.prov(ledger, cid), "NOT APPLICABLE", cid)

    def test_detector_remediation_regressions(self):
        # 1. Single page with metadata.title + openGraph.title + twitter.title must NOT trigger duplicate-title
        res_og_dup, _, _ = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://og.test'), title: { template: '%s | OG', default: 'OG' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": (
                "export const metadata = {\n"
                "  title: 'About Us',\n"
                "  description: 'About page',\n"
                "  alternates: { canonical: '/' },\n"
                "  openGraph: { title: 'About Us', images: ['/og.png'] },\n"
                "  twitter: { title: 'About Us' },\n"
                "};\n"
                "export default function P() { return <main><h1>About Us</h1></main>; }\n"
            ),
        })
        self.assertFalse(any(f["check"] == "SEO-META-001" and "Duplicate static title" in f["message"] for f in res_og_dup.findings))

        # Two separate public pages with identical static title MUST trigger duplicate-title
        res_real_dup, _, _ = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://dup.test'), title: { template: '%s | Dup', default: 'Dup' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/about/page.tsx": "export const metadata = { title: 'Same Title', alternates: { canonical: '/about' } }; export default function A() { return <main><h1>A</h1></main>; }\n",
            "src/app/pricing/page.tsx": "export const metadata = { title: 'Same Title', alternates: { canonical: '/pricing' } }; export default function P() { return <main><h1>P</h1></main>; }\n",
        })
        self.assertTrue(any(f["check"] == "SEO-META-001" and "Duplicate static title" in f["message"] for f in res_real_dup.findings))

        # 2. Unquoted http:// in sitemap XML & robots.txt Sitemap directive triggers SEO-SEC-001
        res_http, _, _ = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://sec.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export default function P() { return <main><h1>Hi</h1></main>; }\n",
            "public/robots.txt": "User-agent: *\nAllow: /\nSitemap: http://sec.test/sitemap.xml\n",
            "public/sitemap.xml": '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>http://sec.test/blog</loc></url></urlset>',
        })
        sec_msgs = [f["message"] for f in res_http.findings if f["check"] == "SEO-SEC-001"]
        self.assertTrue(any("robots.txt" in m for m in sec_msgs))
        self.assertTrue(any("XML sitemap" in m for m in sec_msgs))

        # 3. Nested JSON.stringify({...} as Record<string, unknown>) with '<' generic triggers SEO-SD-002; escaped does not
        res_sd, _, _ = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://sd.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/unsafe/page.tsx": (
                "export default function U({a}: any) {\n"
                "  return <main><h1>U</h1><script type=\"application/ld+json\" dangerouslySetInnerHTML={{\n"
                "    __html: JSON.stringify({ '@context': 'https://schema.org', author: { name: a }, sameAs: {} } as Record<string, unknown>)\n"
                "  }} /></main>;\n"
                "}\n"
            ),
            "src/app/safe/page.tsx": (
                "export default function S({a}: any) {\n"
                "  return <main><h1>S</h1><script type=\"application/ld+json\" dangerouslySetInnerHTML={{\n"
                "    __html: JSON.stringify({ '@context': 'https://schema.org', author: { name: a } }).replace(/</g, '\\\\u003c')\n"
                "  }} /></main>;\n"
                "}\n"
            ),
        })
        sd_hits = [f for f in res_sd.findings if f["check"] == "SEO-SD-002"]
        self.assertEqual(len(sd_hits), 1)
        self.assertEqual(sd_hits[0]["file"], "src/app/unsafe/page.tsx")

        # 4. Per-page H1 detection: one valid page must not mask another missing H1, while imported Hero component satisfies H1
        res_h1, _, _ = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/components/Hero.tsx": "export function Hero({title}: any) { return <h1>{title}</h1>; }\n",
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://h1.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/about/page.tsx": "import { Hero } from '@/components/Hero'; export default function A() { return <main><Hero title='About' /></main>; }\n",
            "src/app/pricing/page.tsx": "export default function P() { return <main><p>Plans only</p></main>; }\n",
        })
        h1_files = {f["file"] for f in res_h1.findings if f["check"] == "SEO-ONPAGE-001"}
        self.assertIn("src/app/pricing/page.tsx", h1_files)
        self.assertNotIn("src/app/about/page.tsx", h1_files)

        # 5. SEO-URL-001 must not flag unrelated external links inside page.tsx
        res_url, _, _ = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "next.config.ts": "export default { trailingSlash: false };\n",
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://u.test'), alternates: { canonical: 'https://u.test/' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export default function P() { return <main><h1>Home</h1><a href='https://partner.example/docs/'>Docs</a></main>; }\n",
        })
        self.assertFalse(any(f["check"] == "SEO-URL-001" for f in res_url.findings))

        # 6. Dynamic sitemap.ts stays UNVERIFIED (pass_on_clean=false), while clean static sitemap.xml passes
        dyn_root = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://dyn.test'), title: { template: '%s', default: 'D' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', alternates: { canonical: '/' } }; export default function P() { return <main><h1>Hi</h1></main>; }\n",
            "src/app/sitemap.ts": "export const revalidate = 3600;\nexport default function sitemap() { return [{ url: 'https://dyn.test/', lastModified: '2026-01-01' }]; }\n",
        })
        dyn_ledger = helpers.audit(dyn_root, "--focus", "seo")
        self.assertEqual(helpers.prov(dyn_ledger, "SEO-CRAWL-002"), "UNVERIFIED")

    def test_detector_precision_comments_imports_meta_sd_https_and_relative_url(self):
        import shutil

        # 1. SEO-ONPAGE-001 ignores commented H1 and unrelated stem matches, but follows barrel re-exports
        repo_h1, _, r1 = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "apps/other/components/Hero.tsx": "export function Hero() { return <h1>Other Hero</h1>; }\n",
            "src/components/index.ts": "export { Hero } from './Hero';\n",
            "src/components/Hero.tsx": "export function Hero() { return <h1>Real Hero</h1>; }\n",
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://h.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/about/page.tsx": "import { Hero } from '@/components'; export default function About() { return <main><Hero /></main>; }\n",
            "src/app/blog/page.tsx": "export default function Blog() { return <main>{/* <h1>Commented Out</h1> */}<Hero /></main>; }\n",
            "src/app/two/page.tsx": "export default function Two() { return <main>{/* <h1>Old</h1> */}<h1>Active</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, r1, True)
        h1_msgs = [(f["file"], f["message"]) for f in repo_h1.findings if f["check"] == "SEO-ONPAGE-001"]
        self.assertFalse(any(fp == "src/app/about/page.tsx" for fp, _ in h1_msgs))
        self.assertFalse(any(fp == "src/app/two/page.tsx" for fp, _ in h1_msgs))
        self.assertTrue(any(fp == "src/app/blog/page.tsx" and "no <h1>" in msg.lower() for fp, msg in h1_msgs))

        # 2. SEO-META-001 ignores component UI object `title:` literals
        res_meta, _, r2 = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://m.test'), title: { template: '%s | M', default: 'M' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/a/page.tsx": "export const metadata = { title: 'Page A', description: 'A', alternates: { canonical: '/a' } }; export default function A() { const cards = [{ title: 'Get Started' }]; return <main><h1>{cards[0].title}</h1></main>; }\n",
            "src/app/b/page.tsx": "export const metadata = { title: 'Page B', description: 'B', alternates: { canonical: '/b' } }; export default function B() { const cards = [{ title: 'Get Started' }]; return <main><h1>{cards[0].title}</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, r2, True)
        self.assertFalse(any(f["check"] == "SEO-META-001" for f in res_meta.findings))

        # 3. SEO-SEC-001 detects multiline Prettier-wrapped http:// canonicals while allowing NODE_ENV localhost dev fallback
        res_sec, _, r3 = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": (
                "export const metadata = {\n"
                "  metadataBase: new URL(process.env.NODE_ENV === 'development' ? 'http://localhost:3000' : 'https://sec.test'),\n"
                "  alternates: {\n"
                "    canonical:\n"
                "      'http://sec.test/about',\n"
                "  },\n"
                "};\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "src/app/page.tsx": "export default function P() { return <main><h1>Sec</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, r3, True)
        sec_hits = [f for f in res_sec.findings if f["check"] == "SEO-SEC-001"]
        self.assertEqual(len(sec_hits), 1)
        self.assertIn("http://sec.test/about", sec_hits[0]["message"])

        # 4. SEO-SD-002 flags extracted unescaped jsonLd variable and accepts escaped variable
        res_sd, _, r4 = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/bad/page.tsx": (
                "export default function Bad({d}: any) {\n"
                "  const jsonLd = JSON.stringify(d);\n"
                "  return <script type='application/ld+json' dangerouslySetInnerHTML={{ __html: jsonLd }} />;\n"
                "}\n"
            ),
            "src/app/good/page.tsx": (
                "export default function Good({d}: any) {\n"
                "  const safeJson = JSON.stringify(d).replace(/</g, '\\\\u003c');\n"
                "  return <script type='application/ld+json' dangerouslySetInnerHTML={{ __html: safeJson }} />;\n"
                "}\n"
            ),
        })
        self.addCleanup(shutil.rmtree, r4, True)
        sd2_files = {f["file"] for f in res_sd.findings if f["check"] == "SEO-SD-002"}
        self.assertEqual(sd2_files, {"src/app/bad/page.tsx"})

        # 5. SEO-URL-001 catches relative canonical trailing slash mismatch against trailingSlash config
        res_rel_url, _, r5 = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "next.config.ts": "export default { trailingSlash: false };\n",
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://u.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/about/page.tsx": "export const metadata = { title: 'About', alternates: { canonical: '/about/' } }; export default function A() { return <main><h1>About</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, r5, True)
        self.assertTrue(any(f["check"] == "SEO-URL-001" for f in res_rel_url.findings))

    def test_detector_precision_paired_positives_and_negatives(self):
        import shutil

        # 1. generateMetadata({ params }) destructuring + title.template static default fallback
        res_gm, _, rgm = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": (
                "export const metadata = { metadataBase: new URL('https://gm.test'), title: { template: '%s | Site', default: 'Site' } };\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            # Destructured parameter should NOT hide real body title (nor trigger false placeholder dupes)
            "src/app/blog/[slug]/page.tsx": (
                "export async function generateMetadata({ params }: { params: { slug: string } }) {\n"
                "  return { title: 'Post Details', description: 'Unique' };\n"
                "}\nexport default function Post() { return <main><h1>Post</h1></main>; }\n"
            ),
            "src/app/pricing/page.tsx": "export default function Pricing() { return <main><h1>Pricing</h1></main>; }\n",
            "src/app/faq/page.tsx": "export default function Faq() { return <main><h1>FAQ</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, rgm, True)
        meta_msgs = [f["message"] for f in res_gm.findings if f["check"] == "SEO-META-001"]
        self.assertTrue(any("lack route-specific" in m and "src/app/pricing/page.tsx" in m for m in meta_msgs), meta_msgs)
        self.assertFalse(any("Post Details" in m for m in meta_msgs), meta_msgs)

        # 2. Long barrel imports (>160 chars), dynamic imports, multiline JSX ternaries, JSX '//' text, JSON-LD attr order & fake escape
        res_adv, _, radv = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://a.test'), openGraph: { title: 'A' } }; export default function L({children}: any) { return <html lang='en'><body>{children}</body></html>; }\n",
            "src/components/index.ts": "export { Hero } from './Hero';\nexport { Card } from './Card';\n",
            "src/components/Hero.tsx": "export function Hero() { return <section><h1>Main Headline</h1></section>; }\n",
            "src/components/Card.tsx": "export function Card() { return <article><h2>Card</h2></article>; }\n",
            "src/components/DynHero.tsx": "export default function DynHero() { return <section><h1>Dynamic Headline</h1></section>; }\n",
            "src/app/long-good/page.tsx": (
                "import {\n"
                "  UnusedHelperAlpha,\n  UnusedHelperBeta,\n  UnusedHelperGamma,\n  UnusedHelperDelta,\n  UnusedHelperEpsilon,\n"
                "  Hero,\n} from '@/components';\nexport default function LG() { return <main><Hero /></main>; }\n"
            ),
            "src/app/long-bad/page.tsx": (
                "import {\n"
                "  UnusedHelperAlpha,\n  UnusedHelperBeta,\n  UnusedHelperGamma,\n  UnusedHelperDelta,\n  UnusedHelperEpsilon,\n"
                "  Card,\n} from '@/components';\nexport default function LB() { return <main><Card /></main>; }\n"
            ),
            "src/app/dyn/page.tsx": "import dynamic from 'next/dynamic';\nconst DynHero = dynamic(() => import('@/components/DynHero'));\nexport default function D() { return <main><DynHero /></main>; }\n",
            "src/app/ternary/page.tsx": "export default function T({m}: any) { return <main>{m ? (\n  <h1>Mobile</h1>\n) : (\n  <h1>Desktop</h1>\n)}</main>; }\n",
            "src/app/slash/page.tsx": "export default function S() { return <main><p>Use // comments here</p><h1>Slash Title</h1></main>; }\n",
            "src/app/ld-order/page.tsx": "export default function Ldo({d}: any) { return <script dangerouslySetInnerHTML={{ __html: JSON.stringify(d) }} type='application/ld+json' />; }\n",
            "src/app/ld-fake/page.tsx": "export default function Ldf({d}: any) { return <script type='application/ld+json' dangerouslySetInnerHTML={{ __html: JSON.stringify(d).replace(/</g, '\\u003c') }} />; }\n",
            "src/app/docs/getting-started/page.tsx": "export const metadata = { title: 'Docs' }; export default function DocsPage() { return <main><h2>Sub</h2></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, radv, True)
        h1_files = {f["file"] for f in res_adv.findings if f["check"] == "SEO-ONPAGE-001"}
        self.assertIn("src/app/long-bad/page.tsx", h1_files)
        self.assertIn("src/app/docs/getting-started/page.tsx", h1_files)
        self.assertNotIn("src/app/long-good/page.tsx", h1_files)
        self.assertNotIn("src/app/dyn/page.tsx", h1_files)
        self.assertNotIn("src/app/ternary/page.tsx", h1_files)
        self.assertNotIn("src/app/slash/page.tsx", h1_files)
        sd_files = {f["file"] for f in res_adv.findings if f["check"] == "SEO-SD-002"}
        self.assertEqual(sd_files, {"src/app/ld-order/page.tsx", "src/app/ld-fake/page.tsx"})

        # 3. Multiline TypeScript https:// canonical + long openGraph.url http:// + commented robots meta
        res_ml, _, rml = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "next.config.ts": "export default { trailingSlash: false };\n",
            "src/app/layout.tsx": (
                "/* robots: { index: false } */\n"
                "export const metadata = { metadataBase: new URL('https://ml.test') };\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "src/app/about/page.tsx": (
                "// name='robots' content='noindex'\n"
                "export const metadata = {\n"
                "  title: 'About',\n"
                "  openGraph: {\n"
                "    title: 'A very long title exceeding one hundred and twenty characters before url so window check must not truncate it',\n"
                "    url: 'http://ml.test/about',\n"
                "  },\n"
                "  alternates: {\n"
                "    canonical:\n"
                "      'https://ml.test/about/',\n"
                "  },\n"
                "};\nexport default function About() { return <main><h1>About</h1></main>; }\n"
            ),
            "src/app/robots.ts": "export default function robots() { return { rules: [{ userAgent: '*', disallow: '/about' }] }; }\n",
        })
        self.addCleanup(shutil.rmtree, rml, True)
        self.assertTrue(any(f["check"] == "SEO-URL-001" for f in res_ml.findings))
        self.assertTrue(any(f["check"] == "SEO-SEC-001" and "http://ml.test/about" in f["message"] for f in res_ml.findings))
        self.assertFalse(any(f["check"] == "SEO-CRAWL-003" and "noindex" in f["message"] for f in res_ml.findings))

    def test_route_groups_private_sitemap_shared_persistence_and_detector_edge_cases(self):
        import shutil
        from igc.audit import run_audit
        from igc.coverage import analyze_coverage
        from igc.discover import is_path_in_public_seo_scope

        # 1. Next.js route-group (app)/layout.tsx with noindex must not suppress sibling (marketing)/
        rg_root = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://rg.test') }; export default function R({children}: any) { return <html lang='en'><body>{children}</body></html>; }\n",
            "src/app/(marketing)/page.tsx": "export const metadata = { title: 'Home', description: 'M', alternates: { canonical: '/' } }; export default function M() { return <main><h1>Home</h1></main>; }\n",
            "src/app/(app)/layout.tsx": "export const metadata = { robots: { index: false, follow: false } }; export default function A({children}: any) { return <div>{children}</div>; }\n",
            "src/app/(app)/dashboard/page.tsx": "export default function D() { return <main>Dash</main>; }\n",
        })
        self.addCleanup(shutil.rmtree, rg_root, True)
        rg_disc = discover(rg_root)
        self.assertTrue(is_path_in_public_seo_scope("src/app/(marketing)/page.tsx", rg_disc))
        self.assertFalse(is_path_in_public_seo_scope("src/app/(app)/dashboard/page.tsx", rg_disc))

        # 2. Private unit declaring next-sitemap must not leak SEO-CRAWL-002; persisted public_shared_files keeps coverage parity
        mono_root = _mkrepo({
            "package.json": json.dumps({"private": True, "workspaces": ["apps/*", "packages/*"]}),
            "apps/priv/package.json": json.dumps({"name": "priv", "dependencies": {"next": "15.0.0", "react": "19.0.0", "next-sitemap": "4.0.0"}}),
            "apps/priv/src/app/layout.tsx": "export const metadata = { robots: { index: false, follow: false } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "apps/priv/src/app/page.tsx": "export default function P() { return <main>Priv</main>; }\n",
            "apps/web/package.json": json.dumps({"name": "web", "dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "apps/web/tsconfig.json": json.dumps({"compilerOptions": {"paths": {"@ui/*": ["../../packages/ui/src/*"]}}}),
            "apps/web/src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://web.test'), openGraph: { title: 'Web' } }; export default function L({children}: any) { return <html lang='en'><body>{children}</body></html>; }\n",
            "apps/web/src/app/page.tsx": "import { Hero } from '@ui/index'; export const metadata = { title: 'Home', description: 'W' }; export default function W() { return <main><Hero /></main>; }\n",
            "packages/ui/package.json": json.dumps({"name": "@acme/ui", "exports": {".": "./src/index.ts"}}),
            "packages/ui/src/index.ts": "export { Hero } from './barrels/index';\nexport { AdminUnsafe } from './AdminUnsafe';\n",
            "packages/ui/src/barrels/index.ts": "export { Hero } from './Hero';\n",
            "packages/ui/src/barrels/Hero.tsx": "import { Leaf } from './Leaf'; export function Hero() { return <Leaf />; }\n",
            "packages/ui/src/barrels/Leaf.tsx": "export function Leaf() { return <h1>Leaf</h1>; }\n",
            "packages/ui/src/AdminUnsafe.tsx": "export function AdminUnsafe({d}: any) { return <script type='application/ld+json'>{JSON.stringify(d)}</script>; }\n",
        })
        self.addCleanup(shutil.rmtree, mono_root, True)
        mono_disc = discover(mono_root)
        self.assertIn("packages/ui/src/barrels/Leaf.tsx", mono_disc["public_shared_files"])
        self.assertNotIn("packages/ui/src/AdminUnsafe.tsx", mono_disc["public_shared_files"])
        mono_seo = Ctx(Repo(mono_root), mono_disc, {}).result("seo")
        self.assertFalse(any(f["check"] == "SEO-CRAWL-002" and "apps/priv/" in f["file"] for f in mono_seo.findings))
        self.assertFalse(any(f["check"] == "SEO-ONPAGE-001" and f["file"] == "apps/web/src/app/page.tsx" for f in mono_seo.findings))
        led_mono = run_audit(mono_root, focus="seo", depth="standard")
        self.assertIn("public_shared_files", led_mono["discovery"])
        cov_live = analyze_coverage(mono_root)
        cov_led = analyze_coverage(mono_root, led_mono)
        self.assertEqual(cov_live["repository_components"].get("seo_surface"), cov_led["repository_components"].get("seo_surface"))

        # 3. Express + public static HTML renders as static_html; standalone CSR app with useSession is private_csr_app
        exp_root = _mkrepo({
            "package.json": json.dumps({"dependencies": {"express": "4.19.0"}}),
            "server.js": "const express = require('express'); const app = express(); app.use(express.static('public'));\n",
            "public/index.html": "<!doctype html><html><head><title>Site</title><meta name='description' content='Desc'></head><body><h1>Site</h1></body></html>\n",
            "public/robots.txt": "User-agent: *\nAllow: /\n",
        })
        self.addCleanup(shutil.rmtree, exp_root, True)
        self.assertEqual(discover(exp_root)["units"][0]["seo_profile"]["rendering_mode"], "static_html")

        csr_root = _mkrepo({
            "package.json": json.dumps({"dependencies": {"react": "19.0.0", "vite": "6.0.0"}}),
            "index.html": "<html><body><div id='root'></div></body></html>\n",
            "src/App.tsx": "import { useSession } from './auth'; export default function App() { const s = useSession(); return <div>{String(s)}</div>; }\n",
        })
        self.addCleanup(shutil.rmtree, csr_root, True)
        csr_disc = discover(csr_root)
        self.assertEqual(csr_disc["units"][0]["seo_profile"]["unit_role"], "private_csr_app")
        self.assertFalse(is_path_in_public_seo_scope("index.html", csr_disc))
        csr_seo = Ctx(Repo(csr_root), csr_disc, {}).result("seo")
        self.assertEqual(csr_seo.findings, [])

        # 4. Pages Router 404/500, generateMetadata placeholder & guarded Not Found, wrapped ternary H1,
        # regex literal quote, direct JSX JSON-LD, robots.ts process.env, and href-before-rel canonical
        edge_res, _, edge_root = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "next.config.ts": "export default { trailingSlash: false };\n",
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://edge.test') }; export default function L({children}: any) { return <html lang='en'><body>{children}</body></html>; }\n",
            "src/app/blog/page.tsx": "export async function generateMetadata() {\n  return { title: 'Create Next App' };\n}\nexport default function B() { return <main><h1>Blog</h1></main>; }\n",
            "src/app/a/[slug]/page.tsx": "export async function generateMetadata({params}: any) { const p = await get(params.slug); if (!p) return { title: 'Not Found' }; return { title: p.title }; }\nexport default function A() { return <main><h1>A</h1></main>; }\n",
            "src/app/b/[slug]/page.tsx": "export async function generateMetadata({params}: any) { const p = await get(params.slug); if (!p) return { title: 'Not Found' }; return { title: p.title }; }\nexport default function B2() { return <main><h1>B</h1></main>; }\n",
            "src/app/wrapped/page.tsx": "export default function W({m}: any) { return <main>{m ? (<div><h1>A</h1></div>) : (<div><h1>B</h1></div>)}</main>; }\n",
            "src/app/regex/page.tsx": "export default function R({s}: any) { const ok = /'/.test(s); return <main><h1>R</h1><p>{String(ok)}</p></main>; }\n",
            "src/app/direct/page.tsx": "export default function D({d}: any) { return <main><h1>D</h1><script type='application/ld+json'>{JSON.stringify(d)}</script></main>; }\n",
            "src/app/robots.ts": "export default function robots() { const u = process.env.SITE_URL || 'https://edge.test'; return { rules: [{ userAgent: '*', disallow: '/' }, { userAgent: 'Googlebot', allow: '/favicon.ico' }], sitemap: `${u}/sitemap.xml` }; }\n",
            "public/static.html": "<!doctype html><html><head><title>S</title><link href='https://edge.test/about/' rel='canonical'></head><body><h1>S</h1></body></html>\n",
        })
        self.addCleanup(shutil.rmtree, edge_root, True)
        self.assertTrue(any(f["check"] == "SEO-META-001" and "Create Next App" in f["message"] for f in edge_res.findings))
        self.assertFalse(any(f["check"] == "SEO-META-001" and "Not Found" in f["message"] for f in edge_res.findings))
        self.assertFalse(any(f["check"] == "SEO-ONPAGE-001" and f["file"] in ("src/app/wrapped/page.tsx", "src/app/regex/page.tsx") for f in edge_res.findings))
        self.assertTrue(any(f["check"] == "SEO-SD-002" and f["file"] == "src/app/direct/page.tsx" for f in edge_res.findings))
        self.assertTrue(any(f["check"] == "SEO-CRAWL-001" and "unconditionally disallows" in f["message"] for f in edge_res.findings))
        self.assertTrue(any(f["check"] == "SEO-URL-001" and f["file"] == "public/static.html" for f in edge_res.findings))

        err_res, _, err_root = _seo_scan({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "pages/_app.tsx": "export default function App({Component, pageProps}: any) { return <Component {...pageProps} />; }\n",
            "pages/index.tsx": "import Head from 'next/head'; export default function Home() { return <main><Head><title>Home</title></Head><h1>Home</h1></main>; }\n",
            "pages/404.tsx": "export default function NotFound() { return <div>Missing</div>; }\n",
            "pages/500.tsx": "export default function ServerErr() { return <div>Error</div>; }\n",
        })
        self.addCleanup(shutil.rmtree, err_root, True)
        self.assertFalse(any(f["file"] in ("pages/404.tsx", "pages/500.tsx") for f in err_res.findings))


if __name__ == "__main__":
    unittest.main()
