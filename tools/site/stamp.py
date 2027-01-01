#!/usr/bin/env python3
"""Puts the current version of /insights/assets/site.css and site.js, and the font lines, in the head of every hand-written page. Lists long titles and descriptions."""
import hashlib, html, pathlib, re
H = pathlib.Path(__file__).resolve().parent; R = H.parent.parent
v = lambda n: hashlib.md5((R / "assets" / n).read_bytes()).hexdigest()[:8]
HEAD = "".join(f'<link rel="preload" href="/insights/fonts/poppins-latin-{w}-normal.woff2" as="font" type="font/woff2" crossorigin>\n' for w in (400, 500, 600)) + f'<link rel="stylesheet" href="/insights/assets/site.css?v={v("site.css")}">\n'
JS = f'<script src="/insights/assets/site.js?v={v("site.js")}" defer></script>'
def stamp(t):
    t = re.sub(r'<link rel="preconnect" href="https://fonts\.[^>]*>\n|<link rel="stylesheet" href="https://fonts\.googleapis[^>]*>\n|<link rel="preload" href="/insights/fonts/[^>]*>\n', "", t)
    t, n = re.subn(r'<link rel="stylesheet" href="(?:/insights)?/assets/site\.css[^>]*>\n', lambda m: HEAD, t); assert n == 1, n
    t, n = re.subn(r'<script src="(?:/insights)?/assets/site\.js[^>]*></script>', lambda m: JS, t); assert n == 1, n
    return t.replace('SAPTANGA</span><span class="caption-5 muted"', 'SAPTANGA</span> <span class="caption-5 muted"')
if __name__ == "__main__":
    for p in [R / "index.html", *sorted(R.glob("*/index.html"))]:
        if p.parent.name == "directory": continue
        t = p.read_text(); n = stamp(t)
        if n != t: p.write_text(n); print("updated", p.relative_to(R))
        ti = html.unescape(re.search("<title>(.*?)</title>", n)[1]); d = html.unescape(re.search('name="description" content="([^"]*)', n)[1])
        if len(ti) > 60 or len(d) > 160: print(f"LONG {p.relative_to(R)}: title {len(ti)}, description {len(d)}")
