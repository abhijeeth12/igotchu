#!/usr/bin/env python3
"""Check that every https reference in the catalog and knowledge base resolves (network required).
Usage: python3 tools/check_links.py [--json]"""
import concurrent.futures
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "engineering-guardian")


def collect():
    urls = {}
    for f in glob.glob(os.path.join(SKILL, "checks", "*.json")):
        for c in json.load(open(f))["checks"]:
            for u in c["references"]:
                urls.setdefault(u, set()).add(c["id"])
    for f in glob.glob(os.path.join(SKILL, "references", "**", "*.md"), recursive=True):
        for u in re.findall(r"https://[^\s)>\]`\"']+", open(f).read()):
            urls.setdefault(u.rstrip(".,;"), set()).add(os.path.relpath(f, SKILL))
    return urls


def probe(url):
    req = urllib.request.Request(url.split("#")[0], headers={"User-Agent": "Mozilla/5.0 (engineering-guardian link check)"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return url, r.status
    except urllib.error.HTTPError as e:
        return url, e.code
    except Exception as e:  # network errors are reported, not hidden
        return url, type(e).__name__


if __name__ == "__main__":
    urls = collect()
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        results = dict(ex.map(probe, sorted(urls)))
    bad = {u: s for u, s in results.items() if not (isinstance(s, int) and s < 400)}
    blocked = {u: s for u, s in bad.items() if s in (401, 403, 429)}
    broken = {u: s for u, s in bad.items() if u not in blocked}
    print(f"{len(urls)} URLs: {len(urls) - len(bad)} OK, {len(blocked)} refused automated access (401/403/429), {len(broken)} broken/unreachable")
    for u, s in sorted(broken.items()):
        print(f"  BROKEN {s} {u}  <- {', '.join(sorted(urls[u]))[:120]}")
    for u, s in sorted(blocked.items()):
        print(f"  REFUSED {s} {u}")
    sys.exit(1 if broken else 0)
