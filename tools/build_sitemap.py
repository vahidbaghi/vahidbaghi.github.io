"""Build /sitemap.xml for vahidbaghi.ir from the HTML pages tracked in git.

Run from anywhere after adding or removing a page:  python tools/build_sitemap.py
(tools/new_posts.py and tools/convert_posts.py run it at the end on their own.)

Left out: pages with a robots noindex meta (404.html, hobby/sizes.html, the iframe pages under blog/posts/files/),
and the old root copy of compare-boxes.html (its canonical is /hobby/compare-boxes.html).
Pages come from git (tracked + untracked, minus .gitignore), so ignored scratch files never reach the sitemap.
No <lastmod>: most pages were last touched by site-wide edits (nav, stats tag), so a git date would mislead Google.
"""
import os
import re
import subprocess
from urllib.parse import quote

SITE = "https://vahidbaghi.ir"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {"compare-boxes.html"}
SKIP_PREFIXES = (".github/", "tools/", "assets/", "images/")
# directory index pages that every link on the site names as index.html: list them the same way, so Google does
# not see the sitemap URL and the linked URL as two copies
INDEX_AS_FILE = {"hobby/iran_schools/index.html"}
# pages that are not files in this repo: served by a Cloudflare Worker route on the same domain
# (/hobby/digikala-price-history/ = worker digikala-product-price, source C:\Projects\digikala-tracker)
EXTRA = ["/hobby/digikala-price-history/"]
META = re.compile(r"<meta\b[^>]*>", re.I)


def noindex(html):
    for tag in META.findall(html):
        low = tag.lower()
        if re.search(r"name\s*=\s*['\"]?robots", low) and "noindex" in low:
            return True
    return False


def sort_key(path):
    # blog/posts/10.html after 9.html
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", path)]


def tracked_html():
    # tracked files plus new ones not yet added (a post new_posts.py just wrote), minus anything .gitignore'd
    out = subprocess.run(["git", "-C", ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                          "--", "*.html"], check=True, capture_output=True).stdout
    paths = sorted(set(p for p in out.decode("utf-8").split("\0") if p))
    return [p for p in paths if os.path.isfile(os.path.join(ROOT, p))]


def pages():
    out = []
    for rel in tracked_html():
        if rel in SKIP or rel.startswith(SKIP_PREFIXES):
            continue
        with open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace") as f:
            if noindex(f.read()):
                continue
        if rel == "index.html":
            url = "/"
        elif rel.endswith("/index.html") and rel not in INDEX_AS_FILE:
            url = "/" + rel[: -len("index.html")]
        else:
            url = "/" + rel
        out.append(url)
    out += [u for u in EXTRA if u not in out]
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
