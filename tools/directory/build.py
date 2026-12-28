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
VER = MPS["verified"]
day = lambda d: (lambda x: f"{x.day} {x:%B %Y}")(datetime.date.fromisoformat(d))
SHORT = {"ADAL": "AD(S)", "ASPKR": "ASP(KR)", "SHSUBT": "SHS(UBT)", "NCPSP": "NCP(SP)"}
COL = {"BJP": "#E08A2E", "SP": "#2F7D5B", "INC": "#3E7CB8", "RLD": "#7C5BA6", "ADAL": "#B5476B", "ASPKR": "#0D254C"}
STATE_FIX = {"Dadra & Nagar Haveli and Daman & Diu": "The Dadra and Nagar Haveli and Daman and Diu"}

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
def ab(c): return SHORT.get(c, c)

# ---------------------------------------------------------------- page frame, taken from the live blog template
tpl = (ROOT / "what-is-delimitation/index.html").read_text()
HEADER = tpl[tpl.index("<body>"):tpl.index("<main")]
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

PAGES = []   # (url, indexed)
def page(url, title, desc, kicker, h1, sub, body, trail, ld, img, indexed):
    assert len(title) <= 70, title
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
    PAGES.append((url, indexed))

def sources(extra=()):
    items = list(extra) + [
        ("Election Commission of India: statistical reports of Lok Sabha general elections", "https://www.eci.gov.in/"),
        ("ECI results tables, 1951–2024, compiled by Sameer Umralkar (MIT licence)", "https://github.com/sameerumralkar/india-lok-sabha-results"),
        ("ECI Atlas 2024: Lok Sabha seats by state and category", "https://www.eci.gov.in/EBooks/atlas-2024/files/basic-html/page33.html"),
        (f"Local Government Directory, Ministry of Panchayati Raj, snapshot of {day(SNAP)} (Government Open Data Licence – India), via lgd-india", "https://github.com/ashutoshsinghai/lgd-india"),
        ("Map outlines: Survey of India state and district boundaries, and LGD / Bharatmaps constituency boundaries, via DataMeet community releases", "https://github.com/ramSeraph/indian_admin_boundaries")]
    li = "".join(f'<li><a href="{E(u)}" target="_blank" rel="noopener">{E(n)}</a></li>' for n, u in items)
    return f"""<section><h2>Sources</h2><ul class="src">{li}</ul>
<p class="ver">Last verified: <b><time datetime="{VER}">{day(VER)}</time></b></p>
<p class="sm">This page lists public records and takes no position for or against any party or person. Maps are simplified for screens and are not for legal or survey use. Found a mistake? Write to <a href="mailto:info@saptanga.com">info@saptanga.com</a>.</p></section>"""

def shape(url, sh, name, info, fill, go=""):
    g = f' data-go="{E(go)}"' if go else ""
    return f'<a href="{E(url)}" data-n="{E(name)}" data-t="{E(info)}"{g} aria-label="{E(name)}"><path fill="{fill}" d="{sh["d"]}"/></a>'

# ---------------------------------------------------------------- one state
def build_state(st):
    S = J(f"state_{st['slug']}.json"); N = S["name"]; U = f"{BASE}{st['slug']}/"
    mp = MPS[N]; breaks = RULES["name_breaks"].get(N, {}); old51 = RULES["old_1951"].get(N, {})
    rows = [r for r in RES if r[1] == N]
    latest = {r[2]: r for r in rows if r[0] == 2024}
    canon = {r[2]: re.sub(r"\s+", " ", r[3]) for r in rows if r[0] == 2019}
    assert set(canon) == set(latest) and len(canon) == sum(RULES["eci_seats"][N])
    assert Counter(r[4] for r in latest.values())["SC"] == RULES["eci_seats"][N][1]
    D = {d["code"]: d for d in S["districts"]}
    for d in D.values():
        d["name"] = RULES["district_names"].get(str(d["code"]), d["name"]); d["former"] = RULES["district_former"].get(N, {}).get(str(d["code"]), "")
        d["url"] = f"{U}{slug(d['name'])}-district/"; d["segs"] = []
    P = {}
    for no, nm in canon.items():
        w = latest[no][7][0]; k = key(N, nm)
        ch = mp["changes"].get(str(no), {})
        P[no] = {"no": no, "name": nm, "k": k, "url": f"{U}{slug(nm)}/", "res": latest[no][4], "segs": [],
                 "mp": ch.get("mp", mp["names"][str(no)]), "party": ch.get("party", w[1]), "elected_as": w[1], "ch": ch}
    for s in S["segments"]: P[s["pc"]]["segs"].append(s); D[s["district"]]["segs"].append(s)
    for p in P.values(): p["ds"] = [c for c, _ in Counter(s["district"] for s in p["segs"]).most_common()]
    for d in D.values(): d["pcs"] = [c for c, _ in Counter(s["pc"] for s in d["segs"]).most_common()]

    before = {key(N, r[3]): r for r in rows if r[0] == 2004}
    now = {p["k"]: p for p in P.values()}
    broke = {k for k, v in breaks.items() if v[0] == 2009}
    new = [p for p in P.values() if p["k"] not in before or p["k"] in broke]
    gone = sorted(nice(r[3].replace("(SC)", "").replace("(ST)", "").strip()) for k, r in before.items() if k not in now or k in broke)
    ms, md = S["map_seats"], S["map_districts"]
    label = {"SC": "Reserved for Scheduled Castes (SC)", "ST": "Reserved for Scheduled Tribes (ST)", "GEN": "General (not reserved)"}
    tag = lambda p: f"{ab(p['party'])} · {p['mp']}"
    pn = lambda p: party(2024, p["party"])
    margin = lambda r: r[7][0][2] - r[8][0][2] if len(r[7]) == 1 and r[8] else None
    col = lambda p: COL.get(p["party"], "#9AA6BA")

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
    for r in rows:
        k = key(N, r[3])
        if k in now and r[0] != 1951 and not (k in breaks and r[0] < breaks[k][0]): hist[now[k]["no"]].append(r)
    byes = defaultdict(list)
    for b in BYE.get(N, []): byes[now[key(N, b[0])]["no"]].append(b)
    allrows = []
    for p in P.values():
        no, nm = p["no"], p["name"]; r24 = latest[no]; hs = hist[no]; first = min(r[0] for r in hs)
        dn = [D[c]["name"] for c in p["ds"]]; m = margin(r24)
        items = [(r[0], 0, r) for r in hs] + [(int(b[1]), 1, b) for b in byes[no]]
        tr = ""
        for y, isb, r in sorted(items, key=lambda x: (-x[0], -x[1])):
            if isb:
                pt = RULES["by_party"][r[3]]
                note = r[8] if len(r) > 8 else (f"{inr(r[6])} votes" if r[6] is not None else "Margin not confirmed")
                ru = f"{E(r[4])} ({E(ab(r[5]))})" if r[4] else ""
                tr += f'<tr><td class="yr">{y}<br><span class="bye">By-election</span></td><td><b>{E(r[2])}</b><small>{E(pt)}</small></td><td>{E(note)}<small>{ru}</small></td></tr>'
                allrows.append([N, nm, y, "by-election", r[2], pt, "", "" if r[6] is None else r[6], r[4]])
            else:
                who = "".join(f'<b>{E(nice(w[0]) if y < 2024 else mp["names"][str(no)])}</b><small>{E(party(y, w[1]))} · {inr(w[2])} votes ({w[3]:.1f}%)</small>' for w in r[7])
                g = margin(r)
                mg = f"{inr(g)} votes" if g is not None else "Two-member seat"
                ru = f"{E(nice(r[8][0][0]))} ({E(ab(r[8][0][1]))})" if r[8] else ""
                tr += f'<tr><td class="yr">{y}</td><td>{who}</td><td>{mg}<small>{ru}</small></td></tr>'
                for w in r[7]: allrows.append([N, nm, y, "general election", nice(w[0]), party(y, w[1]), w[2], "" if g is None else g, nice(r[8][0][0]) if r[8] else ""])
        toks = old51.get(p["k"], [p["k"]])
        o51 = [r for r in rows if r[0] == 1951 and any(t in re.sub(r"[^A-Z]", "", r[3].upper()) for t in toks)] if p["k"] not in breaks else []
        s51 = ""
        if o51:
            for r in o51:
                for w in r[7]: allrows.append([N, r[3].title() + " (1951-52 seat)", 1951, "general election", nice(w[0]), party(1951, w[1]), w[2], "" if margin(r) is None else margin(r), ""])
            s51 = '<h3>The first election, 1951–52</h3><p>In the first Lok Sabha election, seats were named after parts of districts, so none is an exact match for today\'s seat. These were the seats with this name in them:</p><div class="tw2"><table class="dt"><thead><tr><th>1951–52 seat</th><th>Winner</th></tr></thead><tbody>' + "".join(
                f'<tr><td>{E(re.sub(chr(92) + "bDist[a-z]*" + chr(92) + "b", "District", r[3].title()))}</td><td>' + "".join(f"<b>{E(nice(w[0]))}</b><small>{E(party(1951, w[1]))}</small>" for w in r[7]) + "</td></tr>" for r in o51) + "</tbody></table></div>"
        gaps = [str(e) for e in (1957, 1962, 1967, 1971, 1977, 1980, 1984, 1989, 1991, 1996, 1998, 1999, 2004) if e > first and e not in {r[0] for r in hs}]
        gapnote = ""
        if gaps:
            gapnote = f'<p class="sm">No seat with this name appears in the ECI report for {listing(gaps)}.</p>'
        # delimitation text
        res04 = before[p["k"]][4] if p["k"] in before and p["k"] not in broke else None
        L = {"SC": "reserved for Scheduled Castes", "ST": "reserved for Scheduled Tribes", "GEN": "a general seat"}
        if res04 is None:
            dl = f"<strong>{E(nm)} is a seat name created by the 2008 delimitation.</strong> It was first used in the 2009 general election, so its list of winners starts there."
            if p["k"] in breaks: dl += " " + E(breaks[p["k"]][1])
        else:
            dl = f"<strong>{E(nm)} existed before 2008 and kept its name.</strong> Its boundary was redrawn, so results up to 2004 and from 2009 cover areas that are not exactly the same. "
            dl += f"It was {L[res04]} in 2004 and has been {L[p['res']]} since 2009." if res04 != p["res"] else f"It was {L[res04]} before the change and still is."
        seg = "".join(f'<tr><td class="n">{s["no"]}</td><td><b>{E(s["name"])}</b>{" (" + s["res"] + ")" if s["res"] else ""}</td><td><a href="{D[s["district"]]["url"]}">{E(D[s["district"]]["name"])}</a></td></tr>' for s in sorted(p["segs"], key=lambda s: s["no"]))
        near = [n for n in S["near_seats"].get(str(no), []) if n in P]
        vb, inner = zoom(ms, [no], [no], near, lambda i: (P[i]["url"], P[i]["name"], tag(P[i])), "#F9C309")
        ps = Counter(party(r[0], w[1]) for r in hs for w in r[7])
        top, tn = ps.most_common(1)[0]
        body = f"""<section><div class="mp"><div class="who"><span class="caption-5 muted">Member of Parliament</span><b>{E(p['mp'])}</b><span>{E(pn(p))}</span></div><dl><div><dt>Elected</dt><dd>4 June 2024</dd></div><div><dt>Margin</dt><dd>{inr(m)} votes</dd></div><div><dt>Vote share</dt><dd>{r24[7][0][3]:.1f}%</dd></div><div><dt>Turnout</dt><dd>{r24[6]:.1f}%</dd></div></dl></div>
<p>{E(nm)} is seat number {no} of the 80 Lok Sabha seats in <a href="{U}">{E(N)}</a>. It is {L[p['res']]}. {E(p['mp'])} of the {E(pn(p))} won it in 2024 with {inr(r24[7][0][2])} votes, ahead of {E(nice(r24[8][0][0]))} ({E(party(2024, r24[8][0][1]))}). The seat had {lakh(r24[5])} registered voters. Its area falls in {listing(f'<a href="{D[c]["url"]}">{E(D[c]["name"])}</a>' for c in p['ds'])} district{'s' if len(dn) > 1 else ''}.</p></section>
<div class="two"><section><h2>Where it is</h2><div class="mapbox"><svg {vb} role="group" aria-label="Map of {E(nm)} and neighbouring seats">{inner}</svg><div class="read" aria-live="polite">Tap a neighbouring seat to see its MP</div></div></section>
<section><h2>Assembly seats inside it</h2><div class="tw2"><table class="dt"><thead><tr><th class="n">No.</th><th>Assembly seat</th><th>District</th></tr></thead><tbody>{seg}</tbody></table></div></section></div>
<section><h2>Every winner since {first}</h2><p>{plural(len(hs), 'general election')} so far{', plus ' + plural(len(byes[no]), 'by-election') + ' we have on record' if byes[no] else ''}. The {E(top)} has won most often: {tn} of the {sum(ps.values())} general-election wins{", counting both members of a two-member seat" if any(len(r[7]) > 1 for r in hs) else ""}.</p>
<div class="tw2"><table class="dt"><thead><tr><th>Year</th><th>Winner</th><th>Margin over runner-up</th></tr></thead><tbody>{tr}</tbody></table></div><p class="sm">Older names are spelled the way the Election Commission printed them, so one person can appear with different spellings.</p>{gapnote}{s51}</section>
<section><h2>What the 2008 delimitation changed</h2><p>{dl}</p><p class="sm">Delimitation means redrawing seat boundaries. The 2008 order used the 2001 Census and took effect on 19 February 2008. A new round is due: read <a href="/insights/what-is-delimitation/">what delimitation is and what the 2026 law changes</a>.</p></section>
<section><h2>Nearby seats</h2><ul class="links">{''.join(f'<li><a href="{P[n]["url"]}">{E(P[n]["name"])}<small>{E(tag(P[n]))}</small></a></li>' for n in near)}</ul></section>
{sources(([("IndiaVotes: list of bye-elections", "https://www.indiavotes.com/bye-elections/"), ("Wikipedia: 2019 general election in Uttar Pradesh (by-election table) and constituency pages", "https://en.wikipedia.org/wiki/2019_Indian_general_election_in_Uttar_Pradesh")] if byes[no] else []) + [("ECI: 2024 result for this seat", f"https://results.eci.gov.in/PcResultGenJune2024/candidateswise-S24{no}.htm"), ("Members of the 18th Lok Sabha (cross-check of sitting MPs)", "https://en.wikipedia.org/wiki/List_of_members_of_the_18th_Lok_Sabha")])}"""
        ok = len(hs) >= 3 and len(p["segs"]) >= 4 and bool(p["mp"])
        place = {"@context": "https://schema.org", "@type": "AdministrativeArea", "name": f"{nm} Lok Sabha constituency", "url": SITE + p["url"], "identifier": f"{N} {no}",
                 "containedInPlace": {"@type": "State", "name": N, "url": SITE + U}, "containsPlace": [{"@type": "AdministrativeArea", "name": f"{s['name']} assembly constituency"} for s in p["segs"]]}
        ds = {"@context": "https://schema.org", "@type": "Dataset", "name": f"{nm} Lok Sabha election winners, {first}–2024", "description": f"Winner, party, votes and margin for every general election held in the {nm} Lok Sabha seat of {N} from {first} to 2024, with known by-elections.",
              "url": SITE + p["url"], "temporalCoverage": f"{first}/2024", "spatialCoverage": {"@type": "Place", "name": f"{nm}, {N}, India"}, "creator": ORG, "isBasedOn": "https://github.com/sameerumralkar/india-lok-sabha-results", "dateModified": VER,
              "isAccessibleForFree": True, "variableMeasured": ["Winner", "Party", "Votes", "Vote share", "Margin"], "distribution": {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{SITE}{U}lok-sabha-winners.csv"}}
        t = f"{nm} Lok Sabha Seat: MP, Winners Since {first}, Map"
        page(p["url"], t, f"{nm} Lok Sabha seat, {N}: current MP {p['mp']} ({ab(p['party'])}), every winner since {first} with margins, assembly seats, districts and the 2008 delimitation change.",
             f"Lok Sabha seat · {N}", f"{nm} Lok Sabha seat", f"Current MP, every winner since {first}, its assembly seats and districts.", body, [(N, U), (nm, p["url"])], [place, ds], f"{st['slug']}/cover.jpg", ok)

    # ---- district pages
    for d in D.values():
        nm = d["name"]; f = d["former"]
        segrows = "".join(f'<tr><td class="n">{s["no"]}</td><td><b>{E(s["name"])}</b>{" (" + s["res"] + ")" if s["res"] else ""}</td><td><a href="{P[s["pc"]]["url"]}">{E(P[s["pc"]]["name"])}</a><small>{E(tag(P[s["pc"]]))}</small></td></tr>' for s in sorted(d["segs"], key=lambda s: s["no"]))
        near = [n for n in S["near_districts"].get(str(d["code"]), []) if n in D]
        vb, inner = zoom(md, [d["code"]], [d["code"]], near, lambda i: (D[i]["url"], D[i]["name"] + " district", listing(P[c]["name"] for c in D[i]["pcs"])), "#F9C309")
        census = d["c11"] if d["c11"] != "0" else "None: the district was formed after the 2011 Census list"
        gp = f"<dt>Gram panchayats</dt><dd>{inr(d['gp'])}</dd>" if d["gp"] else ""
        seats = listing(f'<a href="{P[c]["url"]}">{E(P[c]["name"])}</a>' for c in d["pcs"])
        only = [c for c in d["pcs"] if P[c]["ds"] == [d["code"]]]
        body = f"""<section><p>{E(nm)} is one of the {len(D)} districts of <a href="{U}">{E(N)}</a>{f" (it was earlier called {E(f)})" if f else ""}. It has {plural(len(d['segs']), 'assembly seat')} and falls in {plural(len(d['pcs']), 'Lok Sabha seat')}: {seats}. {'A Lok Sabha seat can cross district lines, so some of these also cover neighbouring districts.' if len(only) < len(d['pcs']) else 'No part of these seats lies in another district.'}</p></section>
<section><h2>Lok Sabha seats and MPs</h2><ul class="links">{''.join(f'<li><a href="{P[c]["url"]}">{E(P[c]["name"])}<small>{E(P[c]["mp"])} · {E(ab(P[c]["party"]))}<br>{plural(sum(s["pc"] == c for s in d["segs"]), "assembly seat")} from this district</small></a></li>' for c in d['pcs'])}</ul></section>
<div class="two"><section><h2>Where it is</h2><div class="mapbox"><svg {vb} role="group" aria-label="Map of {E(nm)} district and its neighbours">{inner}</svg><div class="read" aria-live="polite">Tap a neighbouring district to see its Lok Sabha seats</div></div></section>
<section><h2>Assembly seats</h2><div class="tw2"><table class="dt"><thead><tr><th class="n">No.</th><th>Assembly seat</th><th>Lok Sabha seat</th></tr></thead><tbody>{segrows}</tbody></table></div></section></div>
<section><h2>Basic facts</h2><dl class="facts"><dt>State</dt><dd><a href="{U}">{E(N)}</a></dd><dt>LGD district code</dt><dd>{d['code']}</dd><dt>Census 2011 code</dt><dd>{census}</dd>{f"<dt>Earlier name</dt><dd>{E(f)}</dd>" if f else ""}<dt>Tehsils ({len(d['sub'])})</dt><dd>{E(', '.join(d['sub']))}</dd><dt>Blocks ({len(d['blocks'])})</dt><dd>{E(', '.join(d['blocks']))}</dd>{gp}</dl><p class="sm">LGD is the Local Government Directory, the government's official list of districts, tehsils, blocks and panchayats. Figures are from its {day(SNAP)} snapshot.</p></section>
<section><h2>Neighbouring districts in {E(N)}</h2><ul class="links">{''.join(f'<li><a href="{D[n]["url"]}">{E(D[n]["name"])}</a></li>' for n in near)}</ul></section>
{sources()}"""
        ok = len(d["segs"]) >= 1 and len(d["sub"]) >= 1 and len(d["blocks"]) >= 1
        place = {"@context": "https://schema.org", "@type": "AdministrativeArea", "name": f"{nm} district", "url": SITE + d["url"], "identifier": {"@type": "PropertyValue", "propertyID": "LGD district code", "value": str(d["code"])}, "containedInPlace": {"@type": "State", "name": N, "url": SITE + U}}
        if f: place["alternateName"] = f
        il = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Lok Sabha seats in {nm} district", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": P[c]["name"], "url": SITE + P[c]["url"]} for i, c in enumerate(d["pcs"])]}
        page(d["url"], f"{nm} District: Lok Sabha & Assembly Seats, MPs, Tehsils", f"{nm} district, {N}: its Lok Sabha seats ({', '.join(P[c]['name'] for c in d['pcs'])}) and MPs, {plural(len(d['segs']), 'assembly seat')}, tehsils, blocks and LGD code {d['code']}.",
             f"District · {N}", f"{nm} district", "Its Lok Sabha seats and MPs, assembly seats, tehsils and blocks.", body, [(N, U), (f"{nm} district", d["url"])], [place, il], f"{st['slug']}/cover.jpg", ok)

    # ---- state page
    pc = Counter(p["party"] for p in P.values()); el = Counter(p["elected_as"] for p in P.values())
    sv = "".join(shape(P[int(i)]["url"], sh, P[int(i)]["name"], tag(P[int(i)]), col(P[int(i)])) for i, sh in ms["shapes"].items())
    dv = "".join(shape(D[int(i)]["url"], sh, D[int(i)]["name"] + " district", listing(P[c]["name"] for c in D[int(i)]["pcs"]), "#C9D3E2" if n % 2 else "#B4C2D6") for n, (i, sh) in enumerate(md["shapes"].items()))
    keyh = "".join(f'<span><i style="background:{COL.get(c, "#9AA6BA")}"></i>{E(party(2024, c))} {n}</span>' for c, n in pc.most_common())
    seatrows = "".join(f'<tr data-q="{E((p["name"] + " " + p["mp"] + " " + " ".join(D[c]["name"] for c in p["ds"])).lower())}"><td class="n hide-s">{p["no"]}</td><td><a href="{p["url"]}"><b>{E(p["name"])}</b></a>{" (SC)" if p["res"] == "SC" else " (ST)" if p["res"] == "ST" else ""}</td><td><span class="pt" style="background:{col(p)}"></span>{E(p["mp"])}<small>{E(pn(p))}</small><small class="only-s">Won by {inr(margin(latest[p["no"]]))} votes</small></td><td class="n hide-s">{inr(margin(latest[p["no"]]))}</td></tr>' for p in P.values())
    close = sorted(P.values(), key=lambda p: margin(latest[p["no"]])); big = close[-1]; close = close[0]
    r51 = "".join(f'<tr><td>{E(re.sub(chr(92) + "bDist[a-z]*" + chr(92) + "b", "District", r[3].title()))}</td><td>' + "".join(f"<b>{E(nice(w[0]))}</b><small>{E(party(1951, w[1]))}</small>" for w in r[7]) + "</td></tr>" for r in rows if r[0] == 1951)
    turn = {}
    tot = sum(r[5] for r in latest.values())
    g, sc, stt = RULES["eci_seats"][N]
    body = f"""<section><p>{E(N)} sends {len(P)} members to the Lok Sabha, the most of any state. {sc} of its seats are reserved for Scheduled Castes. In the 2024 general election the {E(party(2024, el.most_common(1)[0][0]))} won {el.most_common(1)[0][1]} seats, the {E(party(2024, el.most_common(2)[1][0]))} {el.most_common(2)[1][1]} and the {E(party(2024, el.most_common(3)[2][0]))} {el.most_common(3)[2][1]}. The state has {len(D)} districts and 403 assembly seats.</p>
<div class="tiles"><div class="stat"><b>{len(P)}</b><span class="body-6 muted">Lok Sabha seats</span></div><div class="stat"><b>{len(D)}</b><span class="body-6 muted">districts</span></div><div class="stat"><b>{sc}</b><span class="body-6 muted">seats reserved for SC</span></div><div class="stat"><b>{lakh(tot)}</b><span class="body-6 muted">registered voters in 2024</span></div></div></section>
<section><h2>Map of {E(N)}</h2><div class="mapbox"><div class="tabs"><button type="button" class="tab on" data-lay="lay-s" aria-pressed="true">Lok Sabha seats</button><button type="button" class="tab" data-lay="lay-d" aria-pressed="false">Districts</button></div>
<svg id="lay-s" viewBox="-4 -4 {ms['w'] + 8} {ms['h'] + 8:g}" role="group" aria-label="Lok Sabha seats of {E(N)}">{sv}</svg><svg id="lay-d" hidden viewBox="-4 -4 {md['w'] + 8} {ms['h'] + 8:g}" role="group" aria-label="Districts of {E(N)}">{dv}</svg>
<div class="read" aria-live="polite">Tap a seat or district on the map</div><div class="key" data-key="lay-s">{keyh}</div></div><p class="sm">On the seats map, colours show the party of the sitting MP as of {day(VER)}.</p></section>
<section id="seats"><h2>All {len(P)} seats and their MPs</h2><p>Closest result in 2024: <a href="{close['url']}">{E(close['name'])}</a>, by {inr(margin(latest[close['no']]))} votes. Largest margin: <a href="{big['url']}">{E(big['name'])}</a>, by {inr(margin(latest[big['no']]))} votes.</p>
<label class="fld" style="max-width:420px"><span class="body-6 muted">Find a seat, MP or district</span><input class="in" id="q" type="search" placeholder="For example, Varanasi" autocomplete="off"></label>
<div class="tw2"><table class="dt"><thead><tr><th class="n hide-s">No.</th><th>Seat</th><th>MP and party</th><th class="n hide-s">2024 margin</th></tr></thead><tbody>{seatrows}</tbody></table></div></section>
<section id="districts"><h2>All {len(D)} districts</h2><ul class="links">{''.join(f'<li data-q="{E((d["name"] + " " + d["former"]).lower())}"><a href="{d["url"]}">{E(d["name"])}<small>{E(listing(P[c]["name"] for c in d["pcs"]))}</small></a></li>' for d in sorted(D.values(), key=lambda d: d["name"]))}</ul></section>
<section><h2>What the 2008 delimitation changed</h2><p>The number of seats stayed at {len(P)}, but the map was redrawn using the 2001 Census. {len(new)} seat names were new in 2009, and {len(gone)} older names were dropped. Seats reserved for Scheduled Castes went from 18 to 17.</p>
<div class="note"><p><strong>New in 2009:</strong> {', '.join(f'<a href="{p["url"]}">{E(p["name"])}</a>' for p in new)}.</p><p style="margin-top:10px"><strong>Dropped after 2004:</strong> {E(', '.join(gone))}.{' The name Akbarpur appears in both lists because it was reused for a different area.' if broke else ''}</p></div>
<p class="sm">In 2000, Uttarakhand was carved out of {E(N)}, which took the state from 85 seats to 80. A new national delimitation is due: <a href="/insights/what-is-delimitation/">read our explainer</a>.</p></section>
<section><h2>The first election, 1951–52</h2><p>Seats were named after parts of districts then, and some elected two members. They do not match today's seats one to one, so they are listed here in full.</p><details><summary style="cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center">Show all {sum(r[0] == 1951 for r in rows)} seats and winners</summary><div class="tw2"><table class="dt"><thead><tr><th>1951–52 seat</th><th>Winner</th></tr></thead><tbody>{r51}</tbody></table></div></details></section>
<section><h2>Get the data</h2><p><a href="{U}lok-sabha-winners.csv" download>Download every winner as a spreadsheet file (CSV)</a>. Please credit the Election Commission of India and SAPTANGA Labs.</p></section>
{sources([("Ministry of External Affairs: state-wise Lok Sabha seats before and after the 2008 delimitation", "https://www.mea.gov.in/Uploads/PublicationDocs/19167_State_wise_seats_in_Lok_Sabha_18-03-2009.pdf"), ("Members of the 18th Lok Sabha (cross-check of sitting MPs)", "https://en.wikipedia.org/wiki/List_of_members_of_the_18th_Lok_Sabha"), ("IndiaVotes: assembly seats by district and Lok Sabha seat (cross-check)", "https://www.indiavotes.com/seat/vidhan-sabha/uttar-pradesh/")])}"""
    sd = [{"@context": "https://schema.org", "@type": "State", "name": N, "url": SITE + U, "containedInPlace": {"@type": "Country", "name": "India"}, "identifier": {"@type": "PropertyValue", "propertyID": "LGD state code", "value": str(st["lgd"])}},
          {"@context": "https://schema.org", "@type": "ItemList", "name": f"Lok Sabha seats in {N}", "numberOfItems": len(P), "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": p["name"], "url": SITE + p["url"]} for i, p in enumerate(P.values())]},
          {"@context": "https://schema.org", "@type": "ItemList", "name": f"Districts of {N}", "numberOfItems": len(D), "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": d["name"] + " district", "url": SITE + d["url"]} for i, d in enumerate(sorted(D.values(), key=lambda d: d["name"]))]},
          {"@context": "https://schema.org", "@type": "Dataset", "name": f"{N} Lok Sabha election winners, 1951–2024", "description": f"Winner, party, votes, margin and runner-up for Lok Sabha elections in {N}, listed under today's {len(P)} seats.", "url": SITE + U, "temporalCoverage": "1951/2024", "spatialCoverage": {"@type": "Place", "name": f"{N}, India"}, "creator": ORG, "dateModified": VER, "isAccessibleForFree": True, "isBasedOn": "https://github.com/sameerumralkar/india-lok-sabha-results", "distribution": {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{SITE}{U}lok-sabha-winners.csv"}}]
    page(U, f"{N} Lok Sabha Seats: Map, All {len(P)} MPs, {len(D)} Districts", f"Clickable map of {N}'s {len(P)} Lok Sabha seats and {len(D)} districts, with every MP, party, 2024 margin and winners since 1951.",
         "State", N, f"All {len(P)} Lok Sabha seats and {len(D)} districts on one map, with every MP and past winner.", body, [(N, U)], sd, f"{st['slug']}/cover.jpg", True)
    with open(OUT / st["slug"] / "lok-sabha-winners.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["state", "seat", "year", "election", "winner", "party", "votes", "margin", "runner_up"])
        seen = set()
        for r in sorted(allrows, key=lambda r: (r[1], -r[2])):
            if tuple(r) not in seen: seen.add(tuple(r)); w.writerow(r)
    return {"seats": len(P), "districts": len(D)}

# ---------------------------------------------------------------- India page
def build_hub(live):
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
    block = "  <!-- directory:start (written by tools/directory/build.py) -->\n" + "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{VER}</lastmod></url>\n" for u, i in PAGES if i) + "  <!-- directory:end -->\n"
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
    live = [s["slug"] for s in STATES if (DATA / f"state_{s['slug']}.json").exists()]
    for s in STATES:
        if s["slug"] in live: print(s["name"], build_state(s))
    build_hub(live)
    if not preview: sitemap()
    print(len(PAGES), "pages,", sum(i for _, i in PAGES), "indexed")

if __name__ == "__main__": main()
