#!/usr/bin/env python3
"""Build the SAPTANGA Political Directory pages from data/. Plain Python, no installs.

  python3 tools/directory/build.py                    build into this repository
  python3 tools/directory/build.py --preview OUT_DIR  build into another folder (sitemap untouched)

Add a state: run prepare_data.py for it, add its names to current_mps.json, then build.
Never edit the generated pages by hand: change data/ or this file and build again.
"""
import csv, datetime, html, json, pathlib, re, shutil, sys
from collections import Counter, defaultdict

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DATA = HERE / "data"
J = lambda n: json.loads((DATA / n).read_text())
SITE, BASE = "https://saptanga.com", "/insights/directory/"
OUT = ROOT / "directory"
E = lambda s: html.escape(str(s), quote=True)

RULES, RES, ELE, STATES, INDIA, CODES, MPS, BYE = (J(n) for n in ("rules.json", "results.json", "elections.json", "states.json",
    "map_india.json", "party_codes.json", "current_mps.json", "byelections.json"))
SNAP = J("snapshot.json")["lgd_snapshot"]
VER = max(v["verified"] for v in MPS.values() if isinstance(v, dict))  # set again for each state in build_state
day = lambda d: (lambda x: f"{x.day} {x:%B %Y}")(datetime.date.fromisoformat(d))
SHORT = {"ADAL": "AD(S)", "ASPKR": "ASP(KR)", "SHSUBT": "SHS(UBT)", "NCPSP": "NCP(SP)"}
COL = {"AITC": "#4E9F6B", "DMK": "#B23A3A", "TDP": "#C9A400", "JD(U)": "#3B7A57", "YSRCP": "#2B6CB0", "SHS": "#C8571B", "SHSUBT": "#8C3B1A", "NCP": "#4C8FA8", "NCPSP": "#2F6F8F", "AAP": "#5E8FC9", "RJD": "#5A8F3C", "CPM": "#A02C2C", "LJPRV": "#6A5ACD", "SAD": "#3D5A98", "JMM": "#4B8B3B", "JKN": "#9C3848", "BJP": "#E08A2E", "SP": "#2F7D5B", "INC": "#3E7CB8", "RLD": "#7C5BA6", "ADAL": "#B5476B", "ASPKR": "#0D254C"}

def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
def inr(n):
    s = str(int(n)); h, t = s[:-3], s[-3:]
    while len(h) > 2: t = h[-2:] + "," + t; h = h[:-2]
    return (h + "," if h else "") + t
def lakh(n): return f"{n/1e7:.2f} crore" if n >= 1e7 else f"{n/1e5:.2f} lakh"
def plural(n, w): return f"{n} {w}" + ("" if n == 1 else "s")
def listing(xs): xs = list(xs); return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]
def key(state, n):
    n = re.sub(r"\s*\((SC|ST)\)\s*", "", n.upper()); n = re.sub(r"[^A-Z]", "", n)
    return RULES["aliases"].get(state, {}).get(n, n)
def nice(n):
    """ECI prints most names in capitals; put them in normal case."""
    n = re.sub(r"\((W|M)\)", "", n).strip()
    if "," in n and n.count(",") == 1: a, b = n.split(","); n = b.strip() + " " + a.strip()
    n = re.sub(r"\s+", " ", re.sub(r"\.(?=[A-Za-z]{2})", ". ", n))
    if n.upper() == n or n.lower() == n:
        n = re.sub(r"[A-Za-z]+", lambda m: m[0].capitalize(), n)
        n = re.sub(r"\b(Alias|Urf)\b", lambda m: m[0].lower(), n)
    return n
def party(year, code):
    n = CODES.get(f"{year}|{code}", code); return RULES["party_names"].get(n, n)
def pany(c):
    if c in RULES["by_party"]: return RULES["by_party"][c]
    ys = [y for y in range(2024, 1950, -1) if f"{y}|{c}" in CODES]
    if not ys: raise SystemExit(f"unknown party code {c}: add it to by_party in rules.json")
    return party(ys[0], c)
def ab(c): return SHORT.get(c, c)

# ---------------------------------------------------------------- page frame, taken from the live blog template
tpl = (ROOT / "what-is-delimitation/index.html").read_text()
HEADER = tpl[tpl.index("<body>"):tpl.index("<main")]
HEADER = HEADER.replace('<a class="nl cur" href="/insights/" aria-current="page">', '<a class="nl" href="/insights/">').replace('<a class="nl" href="/insights/directory/">', '<a class="nl cur" href="/insights/directory/" aria-current="page">')
FOOTER = tpl[tpl.index("</main>") + 7:]
FOOTER = re.sub(r"^\s*<script>.*?</script>", "", FOOTER, count=1, flags=re.S)
BLOGCSS = re.search(r"<style>(.*?)</style>", tpl, re.S)[1]
CSS = BLOGCSS + """
.dwrap{display:flex;flex-direction:column;gap:32px}.dwrap section{display:flex;flex-direction:column;gap:16px}
.dwrap h2{font-size:30px;line-height:36px;font-weight:600;letter-spacing:-.01em;margin:16px 0 0;text-wrap:balance}.dwrap h3{font-size:20px;line-height:28px;font-weight:600;margin:0}
.dwrap p{margin:0;max-width:760px;font-size:17px;line-height:28px;text-wrap:pretty}.dwrap p.sm,.dwrap li.sm{font-size:14px;line-height:22px;color:#5B6475}
.dwrap ul.src{margin:0;padding-left:20px;display:flex;flex-direction:column;gap:6px;font-size:14px;line-height:22px;max-width:860px}
.tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.tiles .stat{padding:18px 20px}.tiles b{font-size:28px;line-height:34px;font-weight:600}
.mp{display:flex;flex-wrap:wrap;gap:8px 32px;align-items:baseline;background:#fff;border:1px solid #DCD6C8;border-radius:8px;padding:24px 28px}
.mp .who{flex:1 1 280px}.mp .who b{display:block;font-size:30px;line-height:36px;font-weight:600}.mp dl{margin:0;display:flex;flex-wrap:wrap;gap:12px 32px}.mp dt{font-size:12px;line-height:16px;color:#5B6475}.mp dd{margin:0;font-weight:600;font-size:17px;line-height:26px}
.two{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:32px;align-items:start}
.mapbox{background:#fff;border:1px solid #DCD6C8;border-radius:12px;padding:12px;display:flex;flex-direction:column;gap:8px}
.mapbox svg{display:block;width:100%;height:auto;max-height:78vh}.mapbox path{stroke:#fff;stroke-width:1.2;vector-effect:non-scaling-stroke;stroke-linejoin:round}
.mapbox a:hover path,.mapbox a:focus path,.mapbox a.on path{fill:#F9C309!important;stroke:#0D254C}.mapbox a{outline:none}.mapbox text{font-family:inherit;font-weight:600;fill:#0D254C;text-anchor:middle;paint-order:stroke;stroke:#fff;stroke-linejoin:round;pointer-events:none}
.read{min-height:52px;display:flex;flex-wrap:wrap;gap:4px 12px;align-items:center;padding:10px 12px;border-radius:6px;background:#F1EEE6;font-size:15px;line-height:22px}.read b{font-weight:600}.read a{margin-left:auto;font-weight:600}
.key{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px;line-height:20px;color:#5B6475;padding:0 4px}.key i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.tw2{overflow-x:auto;background:#fff;border:1px solid #DCD6C8;border-radius:8px}.dt{width:100%;border-collapse:collapse;font-size:15px;line-height:22px}
.dt th{text-align:left;font-size:12px;line-height:16px;font-weight:600;color:#5B6475;padding:12px 14px;border-bottom:1px solid #DCD6C8;white-space:nowrap}.dt td{padding:11px 14px;border-bottom:1px solid #EEE9DD;vertical-align:top}.dt tr:last-child td{border-bottom:0}.dt tr:target td{background:#FDF0C2}
.dt .n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.dt small{display:block;color:#5B6475;font-size:13px;line-height:18px}.dt td.yr{white-space:nowrap;font-weight:600}
.pt{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:7px}.bye{display:inline-block;font-size:11px;line-height:16px;font-weight:600;padding:1px 6px;border-radius:4px;background:#F1EEE6;border:1px solid #DCD6C8;color:#5B6475}
.links{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:8px;list-style:none;margin:0;padding:0}.links a{display:flex;flex-direction:column;justify-content:center;min-height:48px;padding:8px 14px;background:#fff;border:1px solid #DCD6C8;border-radius:6px;text-decoration:none;color:#0D254C;font-weight:600;font-size:15px;line-height:20px}.links a:hover{border-color:#0D254C}.links small{font-weight:400;color:#5B6475;font-size:13px}
.facts{display:grid;grid-template-columns:minmax(150px,auto) minmax(0,1fr);gap:0;margin:0;background:#fff;border:1px solid #DCD6C8;border-radius:8px}.facts dt,.facts dd{margin:0;padding:11px 16px;border-bottom:1px solid #EEE9DD;font-size:15px;line-height:22px}.facts dt{color:#5B6475}.facts dt:last-of-type,.facts dd:last-of-type{border-bottom:0}
.note{background:#fff;border:1px solid #DCD6C8;border-left:4px solid #F9C309;border-radius:8px;padding:18px 22px;max-width:860px}.note p{font-size:16px;line-height:26px}
.only-s{display:none!important}.ver{display:inline-flex;align-items:center;gap:8px;font-size:14px;line-height:20px;color:#5B6475}.ver b{color:#0D254C;font-weight:600}
@media (max-width:880px){.two{grid-template-columns:minmax(0,1fr)}.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:640px){.dwrap h2{font-size:24px;line-height:30px}.dwrap p{font-size:16px;line-height:26px}.mp{padding:18px}.mp .who b{font-size:26px;line-height:32px}.tiles b{font-size:23px;line-height:30px}.tiles .stat{padding:14px}.dt td,.dt th{padding:10px}.hide-s{display:none}.only-s{display:block!important}.dt td,.dt th{padding-left:9px;padding-right:9px}.facts{grid-template-columns:minmax(110px,38%) minmax(0,1fr)}.facts dt,.facts dd{padding:10px 12px}}
"""
MAPJS = """<script>(function(){document.querySelectorAll('.mapbox').forEach(function(b){var r=b.querySelector('.read'),on;function show(a){if(on)on.classList.remove('on');on=a;a.classList.add('on');r.innerHTML='';var n=document.createElement('b');n.textContent=a.getAttribute('data-n');r.appendChild(n);var s=document.createElement('span');s.textContent=a.getAttribute('data-t')||'';r.appendChild(s);var l=document.createElement('a');l.href=a.getAttribute('href');l.textContent=a.getAttribute('data-go')||'Open page \\u2192';r.appendChild(l)}
b.querySelectorAll('svg a').forEach(function(a){var t=0;a.addEventListener('pointerdown',function(e){t=e.pointerType!=='mouse'});a.addEventListener('mouseenter',function(){show(a)});a.addEventListener('focus',function(){show(a)});a.addEventListener('click',function(e){if(t){e.preventDefault();show(a)}})});
b.querySelectorAll('[data-lay]').forEach(function(x){x.addEventListener('click',function(){b.querySelectorAll('[data-lay]').forEach(function(y){var o=y===x;y.classList.toggle('on',o);y.setAttribute('aria-pressed',o);b.querySelector('#'+y.getAttribute('data-lay')).toggleAttribute('hidden',!o);var k=b.querySelector('[data-key='+y.getAttribute('data-lay')+']');if(k)k.hidden=!o})})})});
var q=document.getElementById('q');if(q)q.addEventListener('input',function(){var v=q.value.trim().toLowerCase();document.querySelectorAll('[data-q]').forEach(function(r){r.hidden=v&&r.getAttribute('data-q').indexOf(v)<0})})})();</script>"""

ORG = {"@type": "Organization", "name": "SAPTANGA Labs LLP", "url": SITE + "/"}
def crumbs(trail):
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(trail)]}
    parts = [f'<a href="{u}">{E(n)}</a>' for n, u in trail[:-1]] + [f"<span>{E(trail[-1][0])}</span>"]
    return '<nav class="crumb caption-5" aria-label="Breadcrumb">' + '<span aria-hidden="true">/</span>'.join(parts) + "</nav>", ld

STSRC = []   # extra sources of the state being built
PAGES = []   # (url, indexed)
def page(url, title, desc, kicker, h1, sub, body, trail, ld, img, indexed):
    if len(title) > 70: title = title.split(":")[0]
    assert len(title) <= 90, title
    nav, bc = crumbs([("Home", "/"), ("Insights", "/insights/"), ("Directory", BASE)] + trail)
    robots = "index, follow, max-image-preview:large, max-snippet:-1" if indexed else "noindex, follow"
    full = SITE + url
    lds = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False).replace("</", "<" + chr(92) + "/")}</script>\n' for x in ld + [bc])
    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="tools/directory/build.py">
<meta name="robots" content="{robots}">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{full}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="SAPTANGA Labs LLP">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{full}">
<meta property="og:image" content="{SITE}{BASE}{img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="675">
<meta property="og:locale" content="en_IN">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@saptanga">
<meta name="theme-color" content="#0D254C">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600&amp;display=swap">
<link rel="stylesheet" href="/assets/site.css">
<link rel="stylesheet" href="{BASE}directory.css">
<script src="/assets/site.js" defer></script>
{lds}</head>
{HEADER}<main id="main">
<div class="dark" style="background: transparent"><section aria-label="Opening"><div class="vframe sm" style="min-height: 0">{'<canvas id="hero-cv" data-scene="parliament" aria-hidden="true"></canvas>' if url == BASE else ""}<div class="vtop"><span class="vbadge caption-3">SAPTANGA Directory</span></div><div class="vcontent" style="padding-bottom: 40px"><div class="wrap" style="width: 100%"><div style="display: flex; flex-direction: column; gap: 16px; max-width: 860px"><p class="caption-3 gold kick">{E(kicker)}</p><h1 class="heading-1 grad" style="padding-bottom: 4px">{E(h1)}</h1><p class="title-2 muted" style="font-weight: 400">{E(sub)}</p></div></div></div></div></section></div>
<section class="section" style="padding-top: 40px"><div class="wrap dwrap">
{nav}
{body}
</div></section>
</main>
{MAPJS}
{FOOTER.lstrip()}"""
    p = OUT / url[len(BASE):] / "index.html"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(doc)
    PAGES.append((url, indexed, VER))

def sources(extra=()):
    items = list(extra) + STSRC + [
        ("Election Commission of India: statistical reports of Lok Sabha general elections", "https://www.eci.gov.in/"),
        ("ECI results tables, 1951–2024, compiled by Sameer Umralkar (MIT licence)", "https://github.com/sameerumralkar/india-lok-sabha-results"),
        ("ECI Atlas 2024: Lok Sabha seats by state and category", "https://www.eci.gov.in/EBooks/atlas-2024/files/basic-html/page33.html"),
        (f"Local Government Directory, Ministry of Panchayati Raj, snapshot of {day(SNAP)} (Government Open Data Licence – India), via lgd-india", "https://github.com/ashutoshsinghai/lgd-india"),
        ("Map outlines: Survey of India state and district boundaries, and LGD / Bharatmaps constituency boundaries, via DataMeet community releases", "https://github.com/ramSeraph/indian_admin_boundaries")]
    li = "".join(f'<li><a href="{E(u)}" target="_blank" rel="noopener">{E(n)}</a></li>' for n, u in items)
    return f"""<section><h2>Sources</h2><ul class="src">{li}</ul>
<p class="ver">Last verified: <b><time datetime="{VER}">{day(VER)}</time></b></p>
<p class="sm">This page lists public records and takes no position for or against any party or person. Maps are simplified for screens and are not for legal or survey use. Found a mistake? Write to <a href="mailto:info@saptanga.com">info@saptanga.com</a>.</p></section>"""

def link(x, small=""):
    return f'<li><a href="{x["url"]}">{E(x["name"])}' + (f"<small>{E(small)}</small>" if small else "") + "</a></li>"
def shape(url, sh, name, info, fill, go=""):
    g = f' data-go="{E(go)}"' if go else ""
    return f'<a href="{E(url)}" data-n="{E(name)}" data-t="{E(info)}"{g} aria-label="{E(name)}"><path fill="{fill}" d="{sh["d"]}"/></a>'

# ---------------------------------------------------------------- one state
def build_state(st):
    global VER, STSRC
    STSRC = [tuple(x) for x in RULES["state_sources"].get(st["name"], [])]
    S = J(f"state_{st['slug']}.json"); K = S["name"]; N = K.replace("The Dadra", "Dadra"); U = f"{BASE}{st['slug']}/"
    mp = MPS[K]; VER = mp["verified"]; breaks = RULES["name_breaks"].get(K, {}); old51 = RULES["old_1951"].get(K, {})
    own = RULES["result_names"].get(K, [K]); nofix = RULES["seat_no_fix"].get(K, {}); resfix = RULES["reserved_fix"].get(K, {})
    rows = [r[:2] + [nofix.get(r[3], r[2])] + r[3:] for r in RES if r[1] in own]
    parents = [r for ps, last in RULES["parents"].get(K, []) for r in RES if r[1] == ps and r[0] <= last]
    latest = {r[2]: r for r in rows if r[0] == 2024}
    for no, v in resfix.items(): latest[int(no)] = latest[int(no)][:4] + [v] + latest[int(no)][5:]
    prev = {r[2]: r[3] for r in rows if r[0] == 2019}; names = RULES["seat_names"].get(K, {})
    canon = {}
    for no, r in sorted(latest.items()):
        a, b = re.sub(r"\s+", " ", r[3]).strip(), re.sub(r"\s+", " ", prev.get(no, "")).strip()
        canon[no] = names.get(str(no)) or nice(b if key(K, a) == key(K, b) else a)
    g, sc, stt = RULES["eci_seats"][K]; have = Counter(r[4] for r in latest.values())
    assert len(canon) == g + sc + stt and (have["SC"], have["ST"]) == (sc, stt), f"{K}: seats {len(canon)}, reserved {have}, ECI {g, sc, stt}"
    total, single = len(canon), len(canon) == 1
    how = RULES["delimitation"].get(K, {"type": "2008"}); redraw = {"2008": 2009, "unchanged": None}.get(how["type"], how.get("first"))
    D = {d["code"]: d for d in S["districts"]}
    for d in D.values():
        d["name"] = RULES["district_names"].get(str(d["code"]), d["name"]); d["former"] = RULES["district_former"].get(K, {}).get(str(d["code"]), "")
        d["url"] = f"{U}{slug(d['name'])}-district/"; d["segs"] = []
    P = {}
    for no, nm in canon.items():
        w = latest[no][7][0]; k = key(K, nm)
        ch = mp["changes"].get(str(no), {})
        P[no] = {"no": no, "name": nm, "k": k, "url": f"{U}{slug(nm)}/", "res": latest[no][4], "segs": [],
                 "won": mp["names"][str(no)], "vacant": ch.get("vacant"), "mp": "Vacant" if ch.get("vacant") else ch.get("mp", mp["names"][str(no)]), "party": ch.get("party", w[1]), "elected_as": w[1], "ch": ch}
    for s in S["segments"]: P[s["pc"]]["segs"].append(s); D[s["district"]]["segs"].append(s)
    noseg = not S["segments"]; sd_ = RULES["seat_districts"].get(K, {})
    for p in P.values(): p["ds"] = [c for c, _ in Counter(s["district"] for s in p["segs"]).most_common()] or sd_.get(str(p["no"])) or (list(D) if single else [])
    for d in D.values(): d["pcs"] = [c for c, _ in Counter(s["pc"] for s in d["segs"]).most_common()] or [p["no"] for p in P.values() if d["code"] in p["ds"]]
    for c, pcs in RULES["district_seats"].get(K, {}).items():
        for n in pcs:
            if n not in D[int(c)]["pcs"]: D[int(c)]["pcs"].append(n)
            if int(c) not in P[n]["ds"]: P[n]["ds"].append(int(c))
    assert all(p["ds"] for p in P.values()) and all(d["pcs"] for d in D.values()), "seat without district or district without seat: " + str([p["name"] for p in P.values() if not p["ds"]] + [d["name"] for d in D.values() if not d["pcs"]])
    drawn = lambda m, i: bool(m) and str(i) in m["shapes"]

    now = {p["k"]: p for p in P.values()}; assert len(now) == total
    lastold = max((r[0] for r in rows + parents if redraw and r[0] < redraw), default=None)
    before = {key(K, r[3]): r for r in rows + parents if r[0] == lastold} if redraw else {}
    if before and not any(r[0] == lastold for r in rows): before = {k: r for k, r in before.items() if k in now}  # parent state: keep our seats only
    broke = {k for k, v in breaks.items() if v[0] == redraw}
    new = [p for p in P.values() if redraw and (p["k"] not in before or p["k"] in broke)]
    gone = sorted(nice(re.sub(r"\((SC|ST)\)", "", r[3]).strip()) for k, r in before.items() if k not in now or k in broke)
    ms, md = S["map_seats"], S["map_districts"]
    label = {"SC": "Reserved for Scheduled Castes (SC)", "ST": "Reserved for Scheduled Tribes (ST)", "GEN": "General (not reserved)"}
    tag = lambda p: "Vacant" if p["vacant"] else f"{ab(p['party'])} · {p['mp']}"
    pn = lambda p: pany(p["party"])
    margin = lambda r: r[7][0][2] - r[8][0][2] if len(r[7]) == 1 and r[8] else None
    col = lambda p: "#DAD5C7" if p["vacant"] else COL.get(p["party"], "#9AA6BA")

    def zoom(m, ids, focus, near, link, fillon):
        b = [m["shapes"][str(i)]["b"] for i in ids]; x0, y0 = min(v[0] for v in b), min(v[1] for v in b); x1, y1 = max(v[2] for v in b), max(v[3] for v in b)
        pad = max(x1 - x0, y1 - y0) * .28 + 6; x0 -= pad; y0 -= pad; w = x1 - x0 + pad; h = y1 - y0 + pad
        if h > w * 1.1: x0 -= (h / 1.1 - w) / 2; w = h / 1.1
        if w > h * 1.6: y0 -= (w / 1.6 - h) / 2; h = w / 1.6
        fs = w * .034; o, t = "", ""
        for i in list(near) + list(focus):
            sh = m["shapes"][str(i)]; u, n, info = link(i); f = i in focus
            o += shape(u, sh, n, info, fillon if f else "#DAD5C7")
            cx, cy = sh["c"]
            if x0 + fs * 2 < cx < x0 + w - fs * 2 and y0 + fs < cy < y0 + h - fs: t += f'<text x="{cx:g}" y="{cy:g}" font-size="{fs * (1.25 if f else .9):.1f}" stroke-width="{fs * .2:.1f}">{E(n.replace(" district", ""))}</text>'
        return f'viewBox="{x0:.1f} {y0:.1f} {w:.1f} {h:.1f}"', o + t

    # ---- seat pages
    hist = defaultdict(list)
    have_years = {(key(K, r[3]), r[0]) for r in rows}
    for r in rows + [r for r in parents if (key(K, r[3]), r[0]) not in have_years]:
        k = key(K, r[3])
        if k in now and r[0] != 1951 and not (k in breaks and r[0] < breaks[k][0]): hist[now[k]["no"]].append(r)
    byes = defaultdict(list)
    for b in BYE.get(K, []): byes[now[key(K, b[0])]["no"]].append(b)
    bysrc = [tuple(x) for x in BYE.get("sources", {}).get(K, [])]
    allrows = []
    for p in P.values():
        no, nm = p["no"], p["name"]; r24 = latest[no]; hs = hist[no]; first = min(r[0] for r in hs)
        dn = [D[c]["name"] for c in p["ds"]]; m = margin(r24)
        items = [(r[0], 0, r) for r in hs] + [(int(b[1]), 1, b) for b in byes[no]]
        tr = ""
        for y, isb, r in sorted(items, key=lambda x: (-x[0], -x[1])):
            if isb:
                pt = pany(r[3])
                note = r[8] if len(r) > 8 else (f"{inr(r[6])} votes" if r[6] is not None else "Margin not confirmed")
                ru = f"{E(r[4])} ({E(ab(r[5]))})" if r[4] else ""
                tr += f'<tr><td class="yr">{y}<br><span class="bye">By-election</span></td><td><b>{E(r[2])}</b><small>{E(pt)}</small></td><td>{E(note)}<small>{ru}</small></td></tr>'
                allrows.append([N, nm, y, "by-election", r[2], pt, "", "" if r[6] is None else r[6], r[4]])
            else:
                who = "".join(f'<b>{E(nice(w[0]) if y < 2024 else mp["names"][str(no)])}</b><small>{E(party(y, w[1]))}' + (f" · {inr(w[2])} votes ({w[3]:.1f}%)" if w[2] else "") + "</small>" for w in r[7])
                g = margin(r)
                mg = f"{inr(g)} votes" if g is not None else "Elected unopposed" if len(r[7]) == 1 else f"{len(r[7])}-member seat"
                ru = f"{E(nice(r[8][0][0]))} ({E(ab(r[8][0][1]))})" if r[8] else ""
                tr += f'<tr><td class="yr">{y}</td><td>{who}</td><td>{mg}<small>{ru}</small></td></tr>'
                for w in r[7]: allrows.append([N, nm, y, "general election", nice(w[0]), party(y, w[1]), w[2], "" if g is None else g, nice(r[8][0][0]) if r[8] else ""])
        toks = old51.get(p["k"], [p["k"]])
        o51 = [r for r in rows + parents if r[0] == 1951 and any(t in re.sub(r"[^A-Z]", "", r[3].upper()) for t in toks)] if p["k"] not in breaks else []
        s51 = ""
        if o51:
            for r in o51:
                for w in r[7]: allrows.append([N, r[3].title() + " (1951-52 seat)", 1951, "general election", nice(w[0]), party(1951, w[1]), w[2], "" if margin(r) is None else margin(r), ""])
            s51 = '<h3>The first election, 1951–52</h3><p>Seat boundaries were very different then, so none of these is an exact match for today\'s seat. These were the seats with this name in them:</p><div class="tw2"><table class="dt"><thead><tr><th>1951–52 seat</th><th>Winner</th></tr></thead><tbody>' + "".join(
                f'<tr><td>{E(re.sub(chr(92) + "bDist[a-z]*" + chr(92) + "b", "District", r[3].title()))}</td><td>' + "".join(f"<b>{E(nice(w[0]))}</b><small>{E(party(1951, w[1]))}</small>" for w in r[7]) + "</td></tr>" for r in o51) + "</tbody></table></div>"
        gaps = [str(e) for e in sorted({r[0] for r in rows + parents} - {1951}) if e > first and e not in {r[0] for r in hs}]
        gapnote = ""
        if gaps:
            gapnote = f'<p class="sm">No seat with this name appears in the ECI report for {listing(gaps)}.</p>'
        # delimitation text
        L = {"SC": "reserved for Scheduled Castes", "ST": "reserved for Scheduled Tribes", "GEN": "a general seat"}
        old = before[p["k"]] if p["k"] in before and p["k"] not in broke else None; yr = how.get("year", 2008)
        if single: dl = f"The whole of {E(N)} is one Lok Sabha seat, so redrawing boundaries inside it does not change who votes here."
        elif not redraw: dl = f"The 2008 redrawing of seats was not applied to {E(N)}. Its Lok Sabha seats still follow the older boundaries fixed in 1976."
        elif old is None: dl = f"<strong>{E(nm)} is a seat name created by the {yr} delimitation.</strong> It was first used in the {redraw} general election." + (" " + E(breaks[p["k"]][1]) if p["k"] in breaks else "")
        else:
            dl = f"<strong>{E(nm)} existed before {yr} and kept its name.</strong> Its boundary was redrawn, so results up to {lastold} and from {redraw} cover areas that are not exactly the same. "
            dl += f"It was {L[old[4]]} in {lastold} and has been {L[p['res']]} since {redraw}." if old[4] != p["res"] else f"It was {L[old[4]]} before the change and still is."
        if how["type"] == "custom": dl += " " + E(how["text"])
        dh = "Seat boundaries" if single or not redraw else f"What the {yr} delimitation changed"
        dfoot = "The 2008 order used the 2001 Census and took effect on 19 February 2008. " if how["type"] == "2008" and not single else ""
        seg = "".join(f'<tr><td class="n">{s["no"]}</td><td><b>{E(s["name"])}</b>{" (" + s["res"] + ")" if s["res"] else ""}</td><td><a href="{D[s["district"]]["url"]}">{E(D[s["district"]]["name"])}</a></td></tr>' for s in sorted(p["segs"], key=lambda s: s["no"]))
        near = [n for n in S["near_seats"].get(str(no), []) if n in P]
        nearby = near or [n for n in P if n != no][:12]
        if drawn(ms, no): vb, inner = zoom(ms, [no], [no], near, lambda i: (P[i]["url"], P[i]["name"], tag(P[i])), "#F9C309")
        ps = Counter(party(r[0], w[1]) for r in hs for w in r[7])
        top, tn = ps.most_common(1)[0]
        ch, w24 = p["ch"], r24[7][0]; w24n = party(2024, w24[1])
        facts = [("Elected", ch.get("elected", "4 June 2024"))] if not p["vacant"] else [("Vacant since", ch["vacant"])]
        if not ch.get("mp") and not p["vacant"]: facts += [("Margin", f"{inr(m)} votes" if m is not None else "Elected unopposed")] + ([("Vote share", f"{w24[3]:.1f}%"), ("Turnout", f"{r24[6]:.1f}%")] if m is not None else [])
        elif ch.get("margin"): facts += [("Margin", f"{inr(ch['margin'])} votes")]
        dl_ = "".join(f"<div><dt>{a}</dt><dd>{E(b)}</dd></div>" for a, b in facts)
        won = f"with {inr(w24[2])} votes, ahead of {E(nice(r24[8][0][0]))} ({E(party(2024, r24[8][0][1]))})" if r24[8] else "without a contest, because no other candidate was left in the race"
        where = f"covers the whole of {E(N)}" if single else "falls in " + (listing(f'<a href="{D[c]["url"]}">{E(D[c]["name"])}</a>' for c in p["ds"]) + (" districts" if len(dn) > 1 else " district"))
        pos = f'{E(nm)} is the only Lok Sabha seat of <a href="{U}">{E(N)}</a>' if single else f'{E(nm)} is {"one of the two" if total == 2 else f"seat number {no} of the {total}"} Lok Sabha seats in <a href="{U}">{E(N)}</a>'
        note = f'<div class="note"><p>{E(ch["note"])}</p></div>' if ch.get("note") else ""
        if drawn(ms, no) and not single: mapsec = f'<section><h2>Where it is</h2><div class="mapbox"><svg {vb} role="group" aria-label="Map of {E(nm)} and neighbouring seats">{inner}</svg><div class="read" aria-live="polite">Tap a neighbouring seat to see its MP</div></div></section>'
        else:
            have_ = [c for c in p["ds"] if drawn(md, c)]
            vb, inner = zoom(md, have_, have_, [], lambda i: (D[i]["url"], D[i]["name"] + " district", listing(P[c]["name"] for c in D[i]["pcs"])), "#F9C309")
            why = "" if single else f'<p class="sm">{E(RULES["no_seat_map"].get(K, ""))} This map shows the districts the seat touches.</p>'
            mapsec = f'<section><h2>Districts it covers</h2><div class="mapbox"><svg {vb} role="group" aria-label="Districts of the {E(nm)} seat">{inner}</svg><div class="read" aria-live="polite">Tap a district to open its page</div></div>{why}</section>'
        segsec = f'<section><h2>Assembly seats inside it</h2><div class="tw2"><table class="dt"><thead><tr><th class="n">No.</th><th>Assembly seat</th><th>District</th></tr></thead><tbody>{seg}</tbody></table></div></section>' if p["segs"] else f'<section><h2>Districts</h2><ul class="links">{"".join(link(D[c]) for c in p["ds"])}</ul></section>'
        nearsec = f'<section><h2>{"Nearby seats" if near else "Other seats in " + E(N)}</h2><ul class="links">{"".join(link(P[n], tag(P[n])) for n in nearby)}</ul></section>' if nearby else ""
        party_line = "" if p["vacant"] else f"<span>{E(pn(p))}</span>"
        body = f"""<section><div class="mp"><div class="who"><span class="caption-5 muted">Member of Parliament</span><b>{E(p['mp'])}</b>{party_line}</div><dl>{dl_}</dl></div>{note}
<p>{pos}. It is {L[p['res']]}. {E(p['won'])} of the {E(w24n)} won it in 2024 {won}. The seat had {lakh(r24[5])} registered voters. Its area {where}.</p></section>
<div class="two">{mapsec}
{segsec}</div>
<section><h2>Every winner since {first}</h2><p>{plural(len(hs), 'general election')} so far{', plus ' + plural(len(byes[no]), 'by-election') + ' we have on record' if byes[no] else ''}. The {E(top)} has won most often: {tn} of the {sum(ps.values())} general-election wins{", counting both members of a two-member seat" if any(len(r[7]) > 1 for r in hs) else ""}.</p>
<div class="tw2"><table class="dt"><thead><tr><th>Year</th><th>Winner</th><th>Margin over runner-up</th></tr></thead><tbody>{tr}</tbody></table></div><p class="sm">Older names are spelled the way the Election Commission printed them, so one person can appear with different spellings.</p>{gapnote}{s51}</section>
<section><h2>{dh}</h2><p>{dl}</p><p class="sm">Delimitation means redrawing seat boundaries. {dfoot}A new round is due: read <a href="/insights/what-is-delimitation/">what delimitation is and what the 2026 law changes</a>.</p></section>
{nearsec}
{sources((bysrc if byes[no] else []) + [("ECI: 2024 result for this seat", f"https://results.eci.gov.in/PcResultGenJune2024/candidateswise-{RULES['eci_code'][K]}{no}.htm"), ("Members of the 18th Lok Sabha (cross-check of sitting MPs)", "https://en.wikipedia.org/wiki/List_of_members_of_the_18th_Lok_Sabha")])}"""
        ok = (len(hs) >= 3 or len(p["segs"]) >= 4) and bool(p["ds"])
        place = {"@context": "https://schema.org", "@type": "AdministrativeArea", "name": f"{nm} Lok Sabha constituency", "url": SITE + p["url"], "identifier": f"{N} {no}",
                 "containedInPlace": {"@type": "State", "name": N, "url": SITE + U}, "containsPlace": [{"@type": "AdministrativeArea", "name": f"{s['name']} assembly constituency"} for s in p["segs"]]}
        ds = {"@context": "https://schema.org", "@type": "Dataset", "name": f"{nm} Lok Sabha election winners, {first}–2024", "description": f"Winner, party, votes and margin for every general election held in the {nm} Lok Sabha seat of {N} from {first} to 2024, with known by-elections.",
              "url": SITE + p["url"], "temporalCoverage": f"{first}/2024", "spatialCoverage": {"@type": "Place", "name": f"{nm}, {N}, India"}, "creator": ORG, "isBasedOn": "https://github.com/sameerumralkar/india-lok-sabha-results", "dateModified": VER,
              "isAccessibleForFree": True, "variableMeasured": ["Winner", "Party", "Votes", "Vote share", "Margin"], "distribution": {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{SITE}{U}lok-sabha-winners.csv"}}
        t = f"{nm} Lok Sabha Seat: MP, Winners Since {first}, Map"
        page(p["url"], t, f"{nm} Lok Sabha seat, {N}: {'seat vacant' if p['vacant'] else f"current MP {p['mp']} ({ab(p['party'])})"}, every winner since {first} with margins, assembly seats{', districts and the 2008 delimitation change' if redraw else ' and districts'}.",
             f"Lok Sabha seat · {N}", f"{nm} Lok Sabha seat", f"Current MP, every winner since {first}, its assembly seats and districts." if p["segs"] else f"Current MP, every winner since {first} and its districts.", body, [(N, U), (nm, p["url"])], [place, ds], f"{st['slug']}/cover.jpg", ok)

    # ---- district pages
    for d in D.values():
        nm = d["name"]; f = d["former"]; dnote = RULES["district_note"].get(K, {}).get(str(d["code"]), "")
        segrows = "".join(f'<tr><td class="n">{s["no"]}</td><td><b>{E(s["name"])}</b>{" (" + s["res"] + ")" if s["res"] else ""}</td><td><a href="{P[s["pc"]]["url"]}">{E(P[s["pc"]]["name"])}</a><small>{E(tag(P[s["pc"]]))}</small></td></tr>' for s in sorted(d["segs"], key=lambda s: s["no"]))
        near = [n for n in S["near_districts"].get(str(d["code"]), []) if n in D]
        near = [n for n in near if drawn(md, n)]
        if drawn(md, d["code"]): vb, inner = zoom(md, [d["code"]], [d["code"]], near, lambda i: (D[i]["url"], D[i]["name"] + " district", listing(P[c]["name"] for c in D[i]["pcs"])), "#F9C309")
        census = d["c11"] if d["c11"] != "0" else "None: the district was formed after the 2011 Census list"
        gp = f"<dt>Gram panchayats</dt><dd>{inr(d['gp'])}</dd>" if d["gp"] else ""
        seats = listing(f'<a href="{P[c]["url"]}">{E(P[c]["name"])}</a>' for c in d["pcs"])
        only = [c for c in d["pcs"] if P[c]["ds"] == [d["code"]]]
        cross = "" if single else ("A Lok Sabha seat can cross district lines, so some of these also cover neighbouring districts." if len(d["pcs"]) > 1 else "This seat also covers other districts.") if len(only) < len(d["pcs"]) else "No part of these seats lies in another district." if len(only) > 1 else "The seat lies fully inside this district."
        has = f"It has {plural(len(d['segs']), 'assembly seat')} and falls" if d["segs"] else "It falls"
        cards = "".join(f'<li><a href="{P[c]["url"]}">{E(P[c]["name"])}<small>{E(P[c]["mp"])}' + ("" if P[c]["vacant"] else f' · {E(ab(P[c]["party"]))}') + (f'<br>{plural(sum(s["pc"] == c for s in d["segs"]), "assembly seat")} from this district' if d["segs"] else "") + "</small></a></li>" for c in d["pcs"])
        mapsec = f'<section><h2>Where it is</h2><div class="mapbox"><svg {vb} role="group" aria-label="Map of {E(nm)} district and its neighbours">{inner}</svg><div class="read" aria-live="polite">{"Tap a neighbouring district to see its Lok Sabha seats" if near else E(nm) + " district"}</div></div></section>' if drawn(md, d["code"]) else '<section><h2>Where it is</h2><p>This is a new district. The open official map files do not show its outline yet, so there is no map here for now.</p></section>'
        segsec = f'<section><h2>Assembly seats</h2><div class="tw2"><table class="dt"><thead><tr><th class="n">No.</th><th>Assembly seat</th><th>Lok Sabha seat</th></tr></thead><tbody>{segrows}</tbody></table></div></section>' if d["segs"] else ""
        kind = lambda n, w: f"{w} ({n})"
        facts2 = (f"<dt>Tehsils ({len(d['sub'])})</dt><dd>{E(', '.join(d['sub']))}</dd>" if d["sub"] else "") + (f"<dt>Blocks ({len(d['blocks'])})</dt><dd>{E(', '.join(d['blocks']))}</dd>" if d["blocks"] else "")
        others = near or [c for c in D if c != d["code"]][:12]
        nearsec = f'<section><h2>{"Neighbouring" if near else "Other"} districts in {E(N)}</h2><ul class="links">{"".join(link(D[n]) for n in others)}</ul></section>' if others else ""
        body = f"""<section><p>{E(nm)} is {"the only district" if len(D) == 1 else f"one of the {len(D)} districts"} of <a href="{U}">{E(N)}</a>{f" (it was earlier called {E(f)})" if f else ""}. {has} in {plural(len(d['pcs']), 'Lok Sabha seat')}: {seats}. {cross}{" " + E(dnote) if dnote else ""}</p></section>
<section><h2>Lok Sabha {"seat and MP" if len(d["pcs"]) == 1 else "seats and MPs"}</h2><ul class="links">{cards}</ul></section>
<div class="two">{mapsec}
{segsec}</div>
<section><h2>Basic facts</h2><dl class="facts"><dt>State</dt><dd><a href="{U}">{E(N)}</a></dd><dt>LGD district code</dt><dd>{d['code']}</dd><dt>Census 2011 code</dt><dd>{census}</dd>{f"<dt>Earlier name</dt><dd>{E(f)}</dd>" if f else ""}{facts2}{gp}</dl><p class="sm">LGD is the Local Government Directory, the government's official list of districts, tehsils, blocks and panchayats. Figures are from its {day(SNAP)} snapshot.</p></section>
{nearsec}
{sources()}"""
        ok = bool(d["segs"] or len(D) <= 8) and bool(d["sub"])
        place = {"@context": "https://schema.org", "@type": "AdministrativeArea", "name": f"{nm} district", "url": SITE + d["url"], "identifier": {"@type": "PropertyValue", "propertyID": "LGD district code", "value": str(d["code"])}, "containedInPlace": {"@type": "State", "name": N, "url": SITE + U}}
        if f: place["alternateName"] = f
        il = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Lok Sabha seats in {nm} district", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": P[c]["name"], "url": SITE + P[c]["url"]} for i, c in enumerate(d["pcs"])]}
        page(d["url"], f"{nm} District: Lok Sabha & Assembly Seats, MPs, Tehsils", f"{nm} district, {N}: its Lok Sabha seats ({', '.join(P[c]['name'] for c in d['pcs'])}) and MPs, {plural(len(d['segs']), 'assembly seat') + ', ' if d['segs'] else ''}tehsils, blocks and LGD code {d['code']}.",
             f"District · {N}", f"{nm} district", "Its Lok Sabha seats and MPs, assembly seats, tehsils and blocks.", body, [(N, U), (f"{nm} district", d["url"])], [place, il], f"{st['slug']}/cover.jpg", ok)

    # ---- state page
    pc = Counter("vacant" if p["vacant"] else p["party"] for p in P.values()); el = Counter(p["elected_as"] for p in P.values())
    sv = "".join(shape(P[int(i)]["url"], sh, P[int(i)]["name"], tag(P[int(i)]), col(P[int(i)])) for i, sh in ms["shapes"].items()) if ms else ""
    dv = "".join(shape(D[int(i)]["url"], sh, D[int(i)]["name"] + " district", listing(P[c]["name"] for c in D[int(i)]["pcs"]), "#C9D3E2" if n % 2 else "#B4C2D6") for n, (i, sh) in enumerate(md["shapes"].items()))
    keyh = "".join(f'<span><i style="background:{COL.get(c, "#9AA6BA")}"></i>{E("Vacant" if c == "vacant" else pany(c))} {n}</span>' for c, n in pc.most_common())
    def mtext(p):
        x = margin(latest[p["no"]])
        return "2024: elected unopposed" if x is None else f"2024 margin: {inr(x)} votes"
    seatrows = "".join(f'<tr data-q="{E((p["name"] + " " + p["mp"] + " " + " ".join(D[c]["name"] for c in p["ds"])).lower())}"><td class="n hide-s">{p["no"]}</td><td><a href="{p["url"]}"><b>{E(p["name"])}</b></a>{" (SC)" if p["res"] == "SC" else " (ST)" if p["res"] == "ST" else ""}</td><td><span class="pt" style="background:{col(p)}"></span>{E(p["mp"])}<small>{"" if p["vacant"] else E(pn(p))}</small><small class="only-s">{mtext(p)}</small></td><td class="n hide-s">{"–" if margin(latest[p["no"]]) is None else inr(margin(latest[p["no"]]))}</td></tr>' for p in P.values())
    close = sorted((p for p in P.values() if margin(latest[p["no"]]) is not None), key=lambda p: margin(latest[p["no"]])); big = close[-1]; close = close[0]
    r51 = "".join(f'<tr><td>{E(re.sub(chr(92) + "bDist[a-z]*" + chr(92) + "b", "District", r[3].title()))}</td><td>' + "".join(f"<b>{E(nice(w[0]))}</b><small>{E(party(1951, w[1]))}</small>" for w in r[7]) + "</td></tr>" for r in rows if r[0] == 1951)
    tot = sum(r[5] for r in latest.values()); ac = len(S["segments"])
    biggest = max(sum(v) for v in RULES["eci_seats"].values()) == total
    rs = [f"{sc} {'is' if sc == 1 else 'are'} reserved for Scheduled Castes"] * (sc > 0) + [f"{stt} {'is' if stt == 1 else 'are'} reserved for Scheduled Tribes"] * (stt > 0)
    rtext = (("Of these seats, " + listing(rs)).replace(", 1 is", ", one is") + "." if rs else "None of them is reserved.") if not single else f"The seat is {'reserved for Scheduled Castes' if sc else 'reserved for Scheduled Tribes' if stt else 'not reserved'}."
    tops = el.most_common(3); wins = listing(f"the {E(party(2024, c))} won {n}" if i == 0 else f"the {E(party(2024, c))} {n}" for i, (c, n) in enumerate(tops)) if "IND" not in dict(tops) else listing(f"{'independents' if c == 'IND' else 'the ' + E(party(2024, c))} won {n}" for c, n in tops)
    p1 = next(iter(P.values()))
    if redraw and not single: print(f"REVIEW {N}: new names {[p['name'] for p in new]} | dropped names {gone} -> any pair that is only a spelling change belongs in aliases (rules.json)")
    wtext = f"In the 2024 general election, {wins}" + (f" of the {total} seats." if len(el) <= 3 else f" of the {total} seats, and smaller parties or independents the rest.") if not single and len(el) > 1 else f"In the 2024 general election, {'independents' if tops[0][0] == 'IND' else 'the ' + E(party(2024, tops[0][0]))} won {'both' if total == 2 else f'all {total}'} seats." if not single else f"{E(p1['won'])} of the {E(party(2024, p1['elected_as']))} won it in 2024."
    undrawn = [d["name"] for d in D.values() if not drawn(md, d["code"])]
    tiles = [(total, "Lok Sabha seat" + "s" * (total > 1)), (len(D), "district" + "s" * (len(D) > 1))] + ([(f"{sc} + {stt}", "reserved for SC and ST")] if sc and stt else [(sc, "reserved for SC")] if sc else [(stt, "reserved for ST")] if stt else [(ac, "assembly seats")] if ac else []) + [(lakh(tot), "registered voters in 2024")]
    if ms and not single:
        mapin = f"""<div class="tabs"><button type="button" class="tab on" data-lay="lay-s" aria-pressed="true">Lok Sabha seats</button><button type="button" class="tab" data-lay="lay-d" aria-pressed="false">Districts</button></div>
<svg id="lay-s" viewBox="-4 -4 {ms['w'] + 8} {ms['h'] + 8:g}" role="group" aria-label="Lok Sabha seats of {E(N)}">{sv}</svg><svg id="lay-d" hidden viewBox="-4 -4 {md['w'] + 8} {ms['h'] + 8:g}" role="group" aria-label="Districts of {E(N)}">{dv}</svg>
<div class="read" aria-live="polite">Tap a seat or district on the map</div><div class="key" data-key="lay-s">{keyh}</div>"""
        mapnote = f"On the seats map, colours show the party of the sitting MP as of {day(VER)}."
    else:
        mapin = f"""<svg id="lay-s" viewBox="-4 -4 {md['w'] + 8} {md['h'] + 8:g}" role="group" aria-label="Districts of {E(N)}">{dv}</svg><div class="read" aria-live="polite">Tap a district on the map</div>"""
        mapnote = "This map shows districts. " + E(RULES["no_seat_map"].get(K, ""))
    if undrawn: mapnote += f" Newer districts not yet in the open map files: {E(listing(undrawn))}."
    near_margin = f"<p>Closest result in 2024: <a href=\"{close['url']}\">{E(close['name'])}</a>, by {inr(margin(latest[close['no']]))} votes. Largest margin: <a href=\"{big['url']}\">{E(big['name'])}</a>, by {inr(margin(latest[big['no']]))} votes.</p>" if total > 2 else ""
    find = '<label class="fld" style="max-width:420px"><span class="body-6 muted">Find a seat, MP or district</span><input class="in" id="q" type="search" placeholder="Type a name" autocomplete="off"></label>' if total > 8 or len(D) > 15 else ""
    yr = how.get("year", 2008)
    if single: dh, dt_ = "Seat boundaries", f"The whole of {E(N)} is one Lok Sabha seat, so there are no seat lines to redraw inside it for now."
    elif not redraw: dh, dt_ = "The 2008 delimitation", f"Most of India's seats were redrawn in 2008, but the change was not applied to {E(N)}. Its Lok Sabha seats still follow the boundaries fixed in 1976."
    else:
        o = Counter(r[4] for r in before.values()); full = any(r[0] == lastold for r in rows)
        dh = f"What the {yr} delimitation changed"
        dt_ = (E(how["text"]) + " " if how["type"] == "custom" else "The map was redrawn using the 2001 Census. ") + (f"{len(new)} seat {'name is' if len(new) == 1 else 'names are'} new" if new else "No seat name is new") + f" since {redraw}" + (f", and {len(gone)} older {'name was' if len(gone) == 1 else 'names were'} dropped." if gone else "." )
        if full and len(before) == total:
            for c, w, v in (("SC", "Scheduled Castes", sc), ("ST", "Scheduled Tribes", stt)):
                if o[c] != v: dt_ += f" Seats reserved for {w} went from {o[c]} to {v}."
    box = "".join([f'<p><strong>New names since {redraw}:</strong> ' + ", ".join(f'<a href="{p["url"]}">{E(p["name"])}</a>' for p in new) + ".</p>"] * bool(new) + [f'<p style="margin-top:10px"><strong>Dropped after {lastold}:</strong> {E(", ".join(gone))}.' + (" A name in both lists was reused for a different area." if broke else "") + "</p>"] * bool(gone))
    n51 = [r for r in rows if r[0] == 1951]
    s51 = f"""<section><h2>The first election, 1951–52</h2><p>Seats were drawn very differently then, and some elected two members. They do not match today's seats one to one, so they are listed here in full.</p><details><summary style="cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center">Show {"both" if len(n51) == 2 else f"all {len(n51)}"} seats and winners</summary><div class="tw2"><table class="dt"><thead><tr><th>1951–52 seat</th><th>Winner</th></tr></thead><tbody>{r51}</tbody></table></div></details></section>""" if n51 else ""
    snote = E(RULES["state_note"].get(K, "")); snote = snote + " " if snote else ""
    body = f"""<section><p>{E(N)} sends {plural(total, 'member')} to the Lok Sabha{', the most of any state' if biggest else ''}. {rtext} {wtext} It has {plural(len(D), 'district')}{f' and {ac} assembly seats' if ac else ''}.</p>
<div class="tiles">{''.join(f'<div class="stat"><b>{a}</b><span class="body-6 muted">{b}</span></div>' for a, b in tiles)}</div></section>
<section><h2>Map of {E(N)}</h2><div class="mapbox">{mapin}</div><p class="sm">{mapnote}</p></section>
<section id="seats"><h2>{"The seat and its MP" if single else "Both seats and their MPs" if total == 2 else f"All {total} seats and their MPs"}</h2>{near_margin}
{find}
<div class="tw2"><table class="dt"><thead><tr><th class="n hide-s">No.</th><th>Seat</th><th>MP and party</th><th class="n hide-s">2024 margin</th></tr></thead><tbody>{seatrows}</tbody></table></div></section>
<section id="districts"><h2>{"The district" if len(D) == 1 else f"All {len(D)} districts"}</h2><ul class="links">{''.join(f'<li data-q="{E((d["name"] + " " + d["former"]).lower())}"><a href="{d["url"]}">{E(d["name"])}<small>{E(listing(P[c]["name"] for c in d["pcs"]))}</small></a></li>' for d in sorted(D.values(), key=lambda d: d["name"]))}</ul></section>
<section><h2>{dh}</h2><p>{dt_}</p>{f'<div class="note">{box}</div>' if box and not single else ''}
<p class="sm">{snote}A new national delimitation is due: <a href="/insights/what-is-delimitation/">read our explainer</a>.</p></section>
{s51}
<section><h2>Get the data</h2><p><a href="{U}lok-sabha-winners.csv" download>Download every winner as a spreadsheet file (CSV)</a>. Please credit the Election Commission of India and SAPTANGA Labs.</p></section>
{sources([("Ministry of External Affairs: state-wise Lok Sabha seats before and after the 2008 delimitation", "https://www.mea.gov.in/Uploads/PublicationDocs/19167_State_wise_seats_in_Lok_Sabha_18-03-2009.pdf"), ("Members of the 18th Lok Sabha (cross-check of sitting MPs)", "https://en.wikipedia.org/wiki/List_of_members_of_the_18th_Lok_Sabha"), *bysrc])}"""
    sd = [{"@context": "https://schema.org", "@type": "State", "name": N, "url": SITE + U, "containedInPlace": {"@type": "Country", "name": "India"}, "identifier": {"@type": "PropertyValue", "propertyID": "LGD state code", "value": str(st["lgd"])}},
          {"@context": "https://schema.org", "@type": "ItemList", "name": f"Lok Sabha seats in {N}", "numberOfItems": len(P), "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": p["name"], "url": SITE + p["url"]} for i, p in enumerate(P.values())]},
          {"@context": "https://schema.org", "@type": "ItemList", "name": f"Districts of {N}", "numberOfItems": len(D), "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": d["name"] + " district", "url": SITE + d["url"]} for i, d in enumerate(sorted(D.values(), key=lambda d: d["name"]))]},
          {"@context": "https://schema.org", "@type": "Dataset", "name": f"{N} Lok Sabha election winners to 2024", "description": f"Winner, party, votes, margin and runner-up for Lok Sabha elections in {N}, listed under today's {len(P)} seats.", "url": SITE + U, "temporalCoverage": f"{min(r[0] for r in rows)}/2024", "spatialCoverage": {"@type": "Place", "name": f"{N}, India"}, "creator": ORG, "dateModified": VER, "isAccessibleForFree": True, "isBasedOn": "https://github.com/sameerumralkar/india-lok-sabha-results", "distribution": {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{SITE}{U}lok-sabha-winners.csv"}}]
    page(U, f"{N} Lok Sabha Seats: Map, {"Both" if total == 2 else f"All {total}"} MPs, {len(D)} Districts" if not single else f"{N} Lok Sabha Seat: MP, Past Winners, {plural(len(D), 'District')}", f"Clickable map of {N}: {plural(total, 'Lok Sabha seat')} and {plural(len(D), 'district')}, with every MP, party, 2024 margin and winners since 1951.",
         "State", N, f"{plural(total, 'Lok Sabha seat')} and {plural(len(D), 'district')} on one map, with every MP and past winner.", body, [(N, U)], sd, f"{st['slug']}/cover.jpg", True)
    with open(OUT / st["slug"] / "lok-sabha-winners.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["state", "seat", "year", "election", "winner", "party", "votes", "margin", "runner_up"])
        seen = set()
        for r in sorted(allrows, key=lambda r: (r[1], -r[2])):
            if tuple(r) not in seen: seen.add(tuple(r)); w.writerow(r)
    return {"seats": len(P), "districts": len(D)}

# ---------------------------------------------------------------- India page
def build_hub(live):
    global VER, STSRC
    STSRC = []
    VER = max(MPS[s["name"]]["verified"] for s in STATES if s["slug"] in live)
    sts = sorted(STATES, key=lambda s: s["name"].replace("The ", ""))
    for s in sts: s["show"] = {"The Dadra and Nagar Haveli and Daman and Diu": "Dadra and Nagar Haveli and Daman and Diu"}.get(s["name"], s["name"]); s["n"] = RULES["eci_seats"][s["name"]]; s["url"] = f"{BASE}{s['slug']}/" if s["slug"] in live else f"{BASE}#{s['slug']}"
    by = {str(s["lgd"]): s for s in sts}
    total = sum(sum(s["n"]) for s in sts); nd = sum(s["districts"] for s in sts); assert total == 543 and sum(s["n"][1] for s in sts) == 84 and sum(s["n"][2] for s in sts) == 47
    fill = lambda s: "#F9C309" if s["slug"] in live else "#8FA3C0" if sum(s["n"]) >= 25 else "#B3C1D6" if sum(s["n"]) >= 10 else "#CFD8E5"
    sv = ""
    for i, sh in INDIA["shapes"].items():
        if i in by:
            s = by[i]; on = s["slug"] in live
            sv += shape(s["url"], sh, s["show"], f"{plural(sum(s['n']), 'Lok Sabha seat')}, {plural(s['districts'], 'district')}", fill(s), "Open page \u2192" if on else "Pages coming next")
        else: sv = f'<path fill="#CFD8E5" d="{sh["d"]}"/>' + sv
    rows = "".join(f'<tr id="{s["slug"]}"><td>' + (f'<a href="{s["url"]}"><b>{E(s["show"])}</b></a>' if s["slug"] in live else f'{E(s["show"])}') + f'</td><td class="n"><b>{sum(s["n"])}</b></td><td class="n">{s["n"][1]}</td><td class="n">{s["n"][2]}</td><td class="n">{s["districts"]}</td></tr>' for s in sts)
    w24 = Counter(w[1] for r in RES if r[0] == 2024 for w in r[7]); assert sum(w24.values()) == 543
    top = [x for x in w24.most_common() if x[1] >= 5]; rest = 543 - sum(n for _, n in top)
    small = len(w24) - len(top) - (1 if "IND" in w24 and w24["IND"] < 5 else 0)
    pr = "".join(f'<tr><td><b>{E(party(2024, c))}</b></td><td class="n">{n}</td></tr>' for c, n in top) + f'<tr><td>Others and independents</td><td class="n">{rest}</td></tr>'
    cyc = {1985: 1984, 1992: 1991}; W = defaultdict(Counter)
    for r in RES:
        for w in r[7]: W[cyc.get(r[0], r[0])][w[1]] += 1
    er = ""
    for e in reversed(ELE):
        y = int(e["year"]); c, n = W[y].most_common(1)[0]; assert sum(W[y].values()) == int(e["seats"]), (y, sum(W[y].values()), e["seats"])
        nm = party(y, c)
        er += f'<tr><td class="yr">{"1951–52" if y == 1951 else y}</td><td>{E(nm)}<small>{n} of {e["seats"]} seats</small></td><td class="n">{lakh(int(e["electors"]))}</td><td class="n">{float(e["turnout"]):.1f}%</td></tr>'
    body = f"""<section><p>India elects 543 members to the Lok Sabha, the lower house of Parliament, from 28 states and 8 union territories. This directory shows who represents each seat today, who won it before, and which districts it covers. Pick a state on the map to start.</p>
<div class="tiles"><div class="stat"><b>543</b><span class="body-6 muted">Lok Sabha seats</span></div><div class="stat"><b>84 + 47</b><span class="body-6 muted">reserved for SC and ST</span></div><div class="stat"><b>{nd}</b><span class="body-6 muted">districts</span></div><div class="stat"><b>36</b><span class="body-6 muted">states and union territories</span></div></div></section>
<section><h2>Map of India</h2><div class="mapbox"><svg viewBox="-6 -6 {INDIA['w'] + 12} {INDIA['h'] + 12:g}" role="group" aria-label="States and union territories of India">{sv}</svg><div class="read" aria-live="polite">Tap a state on the map</div>
<div class="key"><span><i style="background:#F9C309"></i>Pages open now</span><span><i style="background:#8FA3C0"></i>25 seats or more</span><span><i style="background:#B3C1D6"></i>10 to 24</span><span><i style="background:#CFD8E5"></i>Under 10</span></div></div><p class="sm">Boundaries follow the Survey of India.</p></section>
<section><h2>Open now</h2><ul class="links">{''.join(f'<li><a href="{s["url"]}">{E(s["show"])}<small>{sum(s["n"])} seats, {s["districts"]} districts</small></a></li>' for s in sts if s['slug'] in live)}</ul></section>
<section id="states"><h2>Seats and districts by state</h2><p>SC and ST columns show seats reserved for Scheduled Castes and Scheduled Tribes. District counts come from the government's Local Government Directory.</p><div class="tw2"><table class="dt"><thead><tr><th>State or union territory</th><th class="n">Seats</th><th class="n">SC</th><th class="n">ST</th><th class="n">Districts</th></tr></thead><tbody>{rows}<tr><td><b>All India</b></td><td class="n"><b>543</b></td><td class="n"><b>84</b></td><td class="n"><b>47</b></td><td class="n"><b>{nd}</b></td></tr></tbody></table></div></section>
<div class="two"><section><h2>Every general election</h2><div class="tw2"><table class="dt"><thead><tr><th>Year</th><th>Largest party</th><th class="n">Voters on roll</th><th class="n">Turnout</th></tr></thead><tbody>{er}</tbody></table></div><p class="sm">1984 includes the 1985 polls in Assam and Punjab. 1991 includes the 1992 poll in Punjab.</p></section>
<section><h2>Seats won in 2024</h2><div class="tw2"><table class="dt"><thead><tr><th>Party</th><th class="n">Seats</th></tr></thead><tbody>{pr}</tbody></table></div><p class="sm">Seats as elected in June 2024. By-elections and party changes since then are shown on each seat's page.</p></section></div>
<section><h2>Why seat maps change</h2><p>Seats are redrawn through delimitation. Today's boundaries mostly come from the 2008 order, which used the 2001 Census. Parliament passed a new delimitation law in December 2026, so these seats will change again. Read <a href="/insights/what-is-delimitation/">what is delimitation</a> and <a href="/insights/delimitation-commission/">how the Delimitation Commission works</a>.</p></section>
{sources()}"""
    sd = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": "India Political Directory", "url": SITE + BASE, "publisher": ORG, "dateModified": VER, "about": {"@type": "Country", "name": "India"}},
          {"@context": "https://schema.org", "@type": "ItemList", "name": "States and union territories in the directory", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": s["show"], "url": SITE + s["url"]} for i, s in enumerate(x for x in sts if x["slug"] in live)]}]
    page(BASE, "India Political Directory: Lok Sabha Seats, MPs and Districts", "Clickable map of India's 543 Lok Sabha seats by state, with sitting MPs, every past winner, linked districts and official sources.",
         "Directory", "India Political Directory", "Every Lok Sabha seat, its MP, its past winners and its districts, from official records.", body, [], sd, "cover.jpg", True)

def sitemap():
    p = ROOT / "sitemap.xml"; t = p.read_text()
    block = "  <!-- directory:start (written by tools/directory/build.py) -->\n" + "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{v}</lastmod></url>\n" for u, i, v in PAGES if i) + "  <!-- directory:end -->\n"
    t = re.sub(r"  <!-- directory:start.*?directory:end -->\n", "", t, flags=re.S)
    p.write_text(t.replace("</urlset>", block + "</urlset>"))

def main():
    global OUT
    preview = pathlib.Path(sys.argv[2]).resolve() if len(sys.argv) > 2 and sys.argv[1] == "--preview" else None
    if preview: OUT = preview
    keep = {}
    if OUT.exists():
        keep = {p.relative_to(OUT): p.read_bytes() for p in OUT.rglob("cover.jpg")}; shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    for k, v in keep.items(): (OUT / k).parent.mkdir(parents=True, exist_ok=True); (OUT / k).write_bytes(v)
    (OUT / "directory.css").write_text(CSS)
    live = [s["slug"] for s in STATES if (DATA / f"state_{s['slug']}.json").exists() and s["name"] in MPS]
    for s in STATES:
        if s["slug"] in live: print(s["name"], build_state(s))
    build_hub(live)
    if not preview: sitemap()
    print(len(PAGES), "pages,", sum(i for _, i, _ in PAGES), "indexed")

if __name__ == "__main__": main()
