#!/usr/bin/env python3
"""Draw the 1200x675 share images from the maps. Needs playwright. Run after build.py."""
import json, pathlib, re
from playwright.sync_api import sync_playwright
H = pathlib.Path(__file__).resolve().parent; R = H.parent.parent / "directory"
def svg(f, i=None):
    t = (R / f / "index.html").read_text(); m = re.search(r'<svg id="lay-s".*?</svg>' if i else r'<svg viewBox="-6.*?</svg>', t, re.S)[0]
    return re.sub(r"</?a\b[^>]*>", "", m)
E = json.loads((H / "data/rules.json").read_text())["eci_seats"]
jobs = [("", "India Political Directory", "543 Lok Sabha seats, 36 states and union territories", svg(""))]
for p in sorted((H / "data").glob("state_*.json")):
    s = json.loads(p.read_text()); n = sum(E[s["name"]]); k = len(s["districts"]); jobs.append((s["slug"], s["name"].replace("The Dadra", "Dadra"), f"{n} Lok Sabha seat{'s' * (n > 1)}, {k} district{'s' * (k > 1)}", svg(s["slug"], 1)))
with sync_playwright() as p:
    b = p.chromium.launch(); g = b.new_page(viewport={"width": 1200, "height": 675})
    for d, t, u, m in jobs:
        g.set_content(f'''<style>body{{margin:0;width:1200px;height:675px;background:#0D254C;color:#F6F3EC;font-family:Poppins,sans-serif;display:grid;grid-template-columns:520px 1fr;align-items:center;box-sizing:border-box;padding:48px 56px;gap:24px}}svg{{width:100%;height:579px;display:block}}path{{stroke:#0D254C;stroke-width:1.2}}h1{{font-size:{62 if len(t) < 28 else 44}px;line-height:{66 if len(t) < 28 else 50}px;margin:0;font-weight:600}}p{{font-size:26px;line-height:36px;color:#C9D3E2;margin:22px 0 0}}i{{display:block;width:72px;height:8px;background:#F9C309;margin-bottom:28px}}b{{display:block;margin-top:56px;font-size:20px;letter-spacing:.14em}}</style><div><i></i><h1>{t}</h1><p>{u}</p><b>SAPTANGA LABS</b></div>{m}''')
        g.wait_for_timeout(300); g.screenshot(path=str(R / d / "cover.jpg"), type="jpeg", quality=84)
    b.close()
