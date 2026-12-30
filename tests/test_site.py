import json
import os
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")


class SiteSeoTests(unittest.TestCase):
    def test_required_site_files_exist(self):
        required = [
            "index.html",
            "benchmarks.html",
            "security-audit.html",
            "seo-audit.html",
            "architecture.html",
            "solo-devs.html",
            "404.html",
            "styles.css",
            "app.js",
            "robots.txt",
            "sitemap.xml",
            "llms.txt",
            "llms-full.txt",
            "og-cover.png",
            "dashboard-preview.png",
            "findings-preview.png",
            "cli-scan-preview.png",
            "favicon.svg",
        ]
        for rel in required:
            self.assertTrue(os.path.isfile(os.path.join(SITE, rel)), f"missing site/{rel}")

    def test_html_seo_and_jsonld_hygiene(self):
        indexable = {
            "index.html": "https://abhijeeth12.github.io/igotchu/",
            "benchmarks.html": "https://abhijeeth12.github.io/igotchu/benchmarks.html",
            "security-audit.html": "https://abhijeeth12.github.io/igotchu/security-audit.html",
            "seo-audit.html": "https://abhijeeth12.github.io/igotchu/seo-audit.html",
            "architecture.html": "https://abhijeeth12.github.io/igotchu/architecture.html",
            "solo-devs.html": "https://abhijeeth12.github.io/igotchu/solo-devs.html",
        }
        for fname, canonical in indexable.items():
            path = os.path.join(SITE, fname)
            with open(path, encoding="utf-8") as fh:
                html = fh.read()
            self.assertNotIn("—", html, f"{fname} must not contain em-dashes")
            self.assertIn(f'<link rel="canonical" href="{canonical}">', html, fname)
            self.assertIn('<meta name="description"', html, fname)
            self.assertIn("https://abhijeeth12.github.io/igotchu/og-cover.png", html, fname)
            self.assertEqual(len(re.findall(r"<h1\b", html)), 1, f"{fname} should have single h1")
            blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
            self.assertGreaterEqual(len(blocks), 1, f"{fname} missing JSON-LD")
            for raw in blocks:
                self.assertNotIn("<", raw, f"{fname} JSON-LD must escape '<'")
                json.loads(raw)
            for ref in re.findall(r'(?:href|src)="\./([^"#?]+)"', html):
                if ref:
                    self.assertTrue(os.path.exists(os.path.join(SITE, ref)), f"{fname} broken local ref ./{ref}")

        with open(os.path.join(SITE, "404.html"), encoding="utf-8") as fh:
            not_found = fh.read()
        self.assertIn("noindex", not_found)
        self.assertNotIn('rel="canonical"', not_found)

    def test_sitemap_and_robots_valid(self):
        tree = ET.parse(os.path.join(SITE, "sitemap.xml"))
        locs = [el.text for el in tree.getroot().iter() if el.tag.endswith("loc")]
        self.assertEqual(
            locs,
            [
                "https://abhijeeth12.github.io/igotchu/",
                "https://abhijeeth12.github.io/igotchu/benchmarks.html",
                "https://abhijeeth12.github.io/igotchu/security-audit.html",
                "https://abhijeeth12.github.io/igotchu/seo-audit.html",
                "https://abhijeeth12.github.io/igotchu/architecture.html",
                "https://abhijeeth12.github.io/igotchu/solo-devs.html",
            ],
        )
        with open(os.path.join(SITE, "robots.txt"), encoding="utf-8") as fh:
            robots = fh.read()
        self.assertIn("Sitemap: https://abhijeeth12.github.io/igotchu/sitemap.xml", robots)
        self.assertIn("ClaudeBot", robots)
        self.assertIn("OAI-SearchBot", robots)


if __name__ == "__main__":
    unittest.main()
