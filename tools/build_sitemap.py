"""Build /sitemap.xml for vahidbaghi.ir from the HTML pages in this repo.

Run from the repo root after adding or removing a page:  python tools/build_sitemap.py

Left out: pages with <meta name="robots" content="noindex">, the attachment pages under blog/posts/files/
(opened from inside a post), and the old root copy of compare-boxes.html (the linked one is /hobby/compare-boxes.html).
No <lastmod>: most pages were last touched by site-wide edits (nav, stats tag), so a git date would mislead Google.
"""
import os
import re
from urllib.parse import quote

SITE = "https://vahidbaghi.ir"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {"404.html", "compare-boxes.html"}
SKIP_DIRS = {".git", ".github", "tools", "assets", "images", "files"}
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', re.I)


def sort_key(path):
    # blog/posts/10.html after 9.html
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", path)]


def pages():
    out = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if not name.endswith(".html"):
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), ROOT).replace(os.sep, "/")
            if rel in SKIP:
                continue
            with open(os.path.join(dirpath, name), encoding="utf-8", errors="replace") as f:
                if NOINDEX.search(f.read()):
                    continue
            if rel == "index.html":
                url = "/"
            elif rel.endswith("/index.html"):
                url = "/" + rel[: -len("index.html")]
            else:
                url = "/" + rel
            out.append(url)
    out.sort(key=lambda u: (u != "/", sort_key(u)))
    return out


def main():
    urls = pages()
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    lines += ["  <url><loc>%s%s</loc></url>" % (SITE, quote(u)) for u in urls]
    lines.append("</urlset>")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("sitemap.xml: %d urls" % len(urls))


if __name__ == "__main__":
    main()
