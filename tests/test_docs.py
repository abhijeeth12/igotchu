"""Documentation that is generated from code must stay in sync."""
import os
import sys
import unittest

from helpers import ROOT, read

sys.path.insert(0, os.path.join(ROOT, "tools"))
import gen_checklist  # noqa: E402


class Docs(unittest.TestCase):
    def test_checklist_in_sync(self):
        self.assertEqual(read(os.path.join(ROOT, "docs", "checklist.md")), gen_checklist.render(),
                         "docs/checklist.md is stale: run python3 tools/gen_checklist.py")

    def test_docs_links_resolve(self):
        import re
        for d, _, files in os.walk(os.path.join(ROOT, "docs")):
            for f in files:
                if f.endswith(".md"):
                    text = read(os.path.join(d, f))
                    for link in re.findall(r"\]\((?!https?://|#)([^)#]+)", text):
                        self.assertTrue(os.path.exists(os.path.normpath(os.path.join(d, link))), f"{f}: broken link {link}")


if __name__ == "__main__":
    unittest.main()
