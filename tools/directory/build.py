#!/usr/bin/env python3
"""Build the SAPTANGA Political Directory pages from data/. Plain Python, no installs.

  python3 tools/directory/build.py                    build into this repository
  python3 tools/directory/build.py --preview OUT_DIR  build into another folder (sitemap untouched)

Add a state: run prepare_data.py for it, add its names to current_mps.json, then build.
Never edit the generated pages by hand: change data/ or this file and build again.
"""
import csv, datetime, functools, html, json, pathlib, re, shutil, sys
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
MLAS, MAYORS, CITY = J("current_mlas.json"), J("mayors.json"), J("municipal.json")
MUNI, AEU, FINDU = BASE + "municipal-corporations/", BASE + "assembly-elections/", BASE + "seat-finder/"
AEH, INDIAD = J("assembly_elections.json"), J("map_india_districts.json")
OLDN = J("old_names.json")["groups"]
MINOR = J("party_names_minor.json")["names"]
SNAP = J("snapshot.json")["lgd_snapshot"]
VER = max(v["verified"] for v in MPS.values() if isinstance(v, dict))  # set again for each state in build_state
day = lambda d: (lambda x: f"{x.day} {x:%B %Y}")(datetime.date.fromisoformat(d))
SHORT = {"LJPRV": "LJP(RV)", "VOTPP": "VPP", "BHRTADVSIP": "BAP", "RLTP": "RLP", "AJSUP": "AJSU", "HAMS": "HAM(S)", "CPM": "CPI(M)", "CPI(ML)(L)": "CPI(ML)L", "JKN": "JKNC", "MAG": "MGP", "RVLTGONP": "RGP", "RSHTLKM": "RLM", "BOPF": "BPF", "RJRD": "Raijor Dal", "RPPRINAT": "RPI(A)", "AMMKMNKZ": "AMMK", "NYMK": "NMK", "RSHYVSWBHM": "RYSP", "CMPKSC": "CMP", "RMPOI": "RMPI", "JSUP": "JSP (Jan Suraaj)", "PWPI": "PWP", "IND": "Independent", "ADAL": "AD(S)", "ASPKR": "ASP(KR)", "SHSUBT": "SHS(UBT)", "NCPSP": "NCP(SP)", "NPEP": "NPP", "NINSHAD": "NISHAD", "JDL": "JSD(L)", "ADMK": "AIADMK", "BHRS": "BRS"}
COL = {"BHRS": "#C2467B", "ADMK": "#3C8D5A", "BJD": "#2E8B6F", "JD(S)": "#5B8C3A", "JSP": "#A63D40", "CPI": "#8C2F39", "BSP": "#3454A4", "AGP": "#3F7FBF", "BOPF": "#7A8B2E", "UPPL": "#A0743B", "UDP": "#4A7C8C", "VOTPP": "#8E5EA2", "MNF": "#2F6FB0", "TMP": "#B08D2F", "IPFT": "#6B8E23", "IUML": "#1F7A4D", "KEC": "#A67C2D", "AIMIM": "#1E7F6E", "BHRTADVSIP": "#7D4F9E", "RLTP": "#5D8A2C", "PMK": "#C9A227", "VCK": "#4B61A6", "HAMS": "#6D7F2B", "RSHTLKM": "#557A46", "AJSUP": "#9C5A2E", "INLD": "#2F7F4F", "MAG": "#B5651D", "GFP": "#357A6B", "JKPDP": "#4C8C4A", "PPA": "#8A6D3B", "CPI(ML)(L)": "#B5493F", "HSPDP": "#7B6A3A", "SBSP": "#D9B310", "NINSHAD": "#8A5A2B", "JDL": "#5F6B7A", "NPEP": "#6E8B1F", "NPF": "#6B4E9B", "KPA": "#A8577E", "TVK": "#8E1F2F", "AINRC": "#C77F1A", "NDPP": "#5D4037", "SKM": "#A33B5E", "ZPM": "#3F6E8C", "AITC": "#4E9F6B", "DMK": "#B23A3A", "TDP": "#C9A400", "JD(U)": "#3B7A57", "YSRCP": "#2B6CB0", "SHS": "#C8571B", "SHSUBT": "#8C3B1A", "NCP": "#4C8FA8", "NCPSP": "#2F6F8F", "AAP": "#5E8FC9", "RJD": "#5A8F3C", "CPM": "#A02C2C", "LJPRV": "#6A5ACD", "SAD": "#3D5A98", "JMM": "#4B8B3B", "JKN": "#9C3848", "BJP": "#E08A2E", "SP": "#2F7D5B", "INC": "#3E7CB8", "RLD": "#7C5BA6", "ADAL": "#B5476B", "ASPKR": "#0D254C"}

SYMS, SYMU = J("party_symbols.json")["parties"], BASE + "party-symbols/"
USED = set()
def sym(c, px=22):
    """The party's election symbol, for current members only."""
    s = SYMS.get(c)
    if not s: return ""
    USED.add(c)
    return f'<img class="sy" src="{BASE}symbols/{s["file"]}" width="{px}" height="{px}" alt="Symbol: {E(s["symbol"])}" title="Symbol: {E(s["symbol"])}" loading="lazy" decoding="async">'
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
    n = html.unescape(n.replace("&QUOT;", "&quot;")); n = re.sub(r"^['\"]{2,}|(?<=\w)''$", "", n) if re.match(r"['\"]{2,}", n) else n; n = re.sub(r"\s*% ?VOTES.*|\s*,?\s+[SW]/O\b.*|['\"]{2,}.*|\s+'E'$|\s+F-late .*", "", n, flags=re.I); n = re.sub(r"^\d+\s+(?=\D)", "", n)  # bits of the table that got stuck to a name in ECI's files
    n = re.sub(r"\((W|M)\)", "", n).strip()
    if "," in n and n.count(",") == 1: a, b = n.split(","); n = b.strip() + " " + a.strip()
    n = re.sub(r"\s+", " ", re.sub(r"\.(?=[A-Za-z]{2})", ". ", n))
    if n.upper() == n or n.lower() == n:
        n = re.sub(r"[A-Za-z]+", lambda m: m[0].capitalize(), n)
        n = re.sub(r"\b(Alias|Urf)\b", lambda m: m[0].lower(), n)
    elif re.search(r"(^|[ .(-])[a-z]", n): n = re.sub(r"(^|[ .(-])([a-z])(?!lias\b|rf\b)", lambda m: m[1] + m[2].upper(), n)
    return tidy(n)
def tidy(n):
    """Clean one person's name: stray capitals, missing spaces and marks left over from ECI's files."""
    n = re.sub(r"[\u200b-\u200d`]", "", n).replace("[", "(").replace("]", ")").replace("Dr:", "Dr.").replace("Md:", "Md.").replace("||", ".").replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'"); n = re.sub(r"^\((Dr|Retd)\.?\)\s*", lambda m: "Dr. " if m[1] == "Dr" else "", n)
    n = re.sub(r"\bA/s\b|\s*@\s*|\bAlias\b", lambda m: " alias " if "@" in m[0] else "alias", n, flags=re.I); n = re.sub(r"\s'(\w+)$", r" '\1'", n); n = re.sub(r"(?<=[A-Za-z.])\(", " (", n); n = re.sub(r"\(\s+", "(", n); n = re.sub(r"\s*-\s*\d+\s*(?=\)|$)", "", n)
    if n.count("(") > n.count(")"): n += ")"
    if re.search(r"\b[A-Z]{4,}\b", n): n = re.sub(r"\b[A-Z]{2,}\b", lambda m: m[0].capitalize(), n)
    n = re.sub(r"(['\"])([a-z])(?=[a-z]+\1)", lambda m: m[1] + m[2].upper(), n)
    n = re.sub(r"(^|\s)(['\"])([a-z])", lambda m: m[1] + m[2] + m[3].upper(), n)
    return re.sub(r"\s+", " ", n).strip()
def party(year, code):
    n = CODES.get(f"{year}|{code}", code); return RULES["party_names"].get(n, n)
def pany(c):
    if c in RULES["by_party"]: return RULES["by_party"][c]
    ys = [y for y in range(2024, 1950, -1) if f"{y}|{c}" in CODES]
    if not ys: raise SystemExit(f"unknown party code {c}: add it to by_party in rules.json")
    return party(ys[0], c)
def ab(c): return SHORT.get(c, c)
def ofp(n): return "as an independent" if n == "Independent" else f"for the {n}"

# ---------------------------------------------------------------- page frame, taken from the live blog template
tpl = (ROOT / "what-is-delimitation/index.html").read_text()
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "site")); import stamp as STAMP  # shared head lines: fonts, site.css, site.js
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
.mapbox svg{display:block;width:100%;height:auto;max-height:78vh}.mapbox path{stroke:#fff;stroke-width:calc(.9px*var(--k,1));vector-effect:non-scaling-stroke;stroke-linejoin:round}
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
.mapbox path.ds{stroke:#fff;stroke-width:calc(0.7px*var(--k,1))}.mapbox path.cty{stroke:#fff;stroke-width:calc(0.7px*var(--k,1));fill:#0D254C}.mapbox path.c0{fill:#D6CDB8}.mapbox path.c1{fill:#CFE0F3}.mapbox path.c2{fill:#A3C4E8}.mapbox path.c3{fill:#6E9FD6}.mapbox path.c4{fill:#3C74B4}.mapbox circle.nd{fill:#fff;stroke:#0D254C;stroke-width:calc(1.2px*var(--k,1));vector-effect:non-scaling-stroke}.mapbox a:hover circle.nd,.mapbox a.on circle.nd{fill:#F9C309}.mapbox .base path{fill:#F1EEE6;stroke:#fff;stroke-width:calc(0.6px*var(--k,1));pointer-events:none}.mapbox .pcl path{fill:none;stroke:#0D254C;stroke-width:calc(1.1px*var(--k,1));pointer-events:none}.mapbox .edge path{fill:none;stroke:#8A93A5;stroke-width:calc(0.8px*var(--k,1));pointer-events:none}
.gh a{color:#0D254C}.tabs-wait .pnl~.pnl{display:none}html:not([class]) .pnav{display:none}.pnav{display:flex;flex-wrap:wrap;gap:8px;position:sticky;top:64px;z-index:5;background:#FBF8F1;padding:10px 0;margin:0 0 -8px}.pnav button{min-height:44px;padding:0 16px;border:1px solid #DCD6C8;border-radius:999px;background:#fff;font:inherit;font-size:15px;font-weight:600;color:#0D254C;cursor:pointer}.pnav button[aria-selected=true]{background:#0D254C;border-color:#0D254C;color:#fff}.pnl{display:flex;flex-direction:column;gap:32px}.pnl[hidden]{display:none!important}.dwrap details{background:#fff;border:1px solid #DCD6C8;border-radius:8px;padding:0 16px}.dwrap details .tw2{margin:0 -16px;border-width:1px 0 0;border-radius:0}.dwrap summary{cursor:pointer;min-height:52px;display:flex;flex-wrap:wrap;gap:2px 10px;align-items:center;font-weight:600;padding:8px 0}.dwrap summary small{font-weight:400;color:#5B6475}
@media (max-width:640px){.pnav{flex-wrap:nowrap;overflow-x:auto;margin:0 -16px -8px;padding:10px 16px;scrollbar-width:none}.pnav button{flex:none;padding:0 14px;font-size:14px}}
.flat .gh{display:none}#ct th{white-space:normal;vertical-align:bottom}@media (max-width:640px){#ct{font-size:14px}#ct td,#ct th{padding:10px 6px}#ct td:first-child,#ct th:first-child{padding-left:12px}}.mapbox .lb text{stroke:#fff;font-weight:600}.ctl{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:end}.ctl label{display:flex;flex-direction:column;gap:4px;font-size:13px;line-height:18px;color:#5B6475}.ctl select{min-height:44px;padding:0 12px;border:1px solid #DCD6C8;border-radius:6px;background:#fff;font:inherit;font-size:15px;color:#0D254C}.ctl button{min-width:44px;min-height:44px;border:1px solid #DCD6C8;border-radius:6px;background:#fff;font:inherit;font-weight:600;color:#0D254C;cursor:pointer}#cm{touch-action:pan-y}#cm.z{cursor:grab;touch-action:none}.dt tr[id]{scroll-margin-top:120px}
.sy{background:#fff;border:1px solid #DCD6C8;border-radius:4px;vertical-align:middle;margin-right:7px;object-fit:contain}.key .sy{margin:0 5px 0 0}.mp .pty{display:flex;align-items:center;gap:4px;margin-top:8px}.only-s{display:none!important}.ver{display:inline-flex;align-items:center;gap:8px;font-size:14px;line-height:20px;color:#5B6475}.ver b{color:#0D254C;font-weight:600}
.mp .same{display:block;margin-top:6px;font-size:14px;line-height:20px;color:#5B6475}.chips{display:flex;flex-wrap:wrap;gap:8px}.chip{min-height:44px;padding:8px 16px;border:1px solid #DCD6C8;border-radius:6px;background:#fff;font:inherit;font-size:15px;line-height:20px;font-weight:600;color:#0D254C;cursor:pointer;text-align:left}.chip:hover{border-color:#0D254C}.chip:disabled{opacity:.5;cursor:default}.chip[hidden]{display:none}
#app{display:flex;flex-direction:column;gap:32px}#app[hidden],#cmp[hidden]{display:none!important}.fnd{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr))}.fnd select,.fnd .in{width:100%;min-width:0;min-height:44px;box-sizing:border-box}#sum{max-width:none}.pk{display:flex;align-items:center;justify-content:center;min-width:28px;min-height:32px}.pk input{width:20px;height:20px;accent-color:#0D254C}#ctab th{white-space:normal;font-size:15px;line-height:20px;vertical-align:top}#ctab td,#ctab th{min-width:130px}#ctab .lab{color:#5B6475;min-width:110px}
@media print{body>:not(main),header,footer,.dark,.crumb,.pnav,.chips,#app>section:not(#cmp),.dwrap>section{display:none!important}#cmp{display:flex!important}.tw2{overflow:visible}}
@media (max-width:640px){.fnd{grid-template-columns:repeat(2,minmax(0,1fr))}.fdt td:first-child,.fdt th:first-child{padding-left:4px;padding-right:0}}
@media (max-width:880px){.two{grid-template-columns:minmax(0,1fr)}.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:640px){.dwrap h2{font-size:24px;line-height:30px}.dwrap p{font-size:16px;line-height:26px}.mp{padding:18px}.mp .who b{font-size:26px;line-height:32px}.tiles b{font-size:23px;line-height:30px}.tiles .stat{padding:14px}.dt td,.dt th{padding:10px}.hide-s{display:none}.only-s{display:block!important}.dt td,.dt th{padding-left:9px;padding-right:9px}.dt th{white-space:normal}.dt td.yr{width:1%}.dt td.yr+td{width:52%}.facts{grid-template-columns:minmax(110px,38%) minmax(0,1fr)}.facts dt,.facts dd{padding:10px 12px}}
"""
import hashlib
CSSV = hashlib.md5(CSS.encode()).hexdigest()[:8]  # new address whenever the styles change, so phones never mix an old style file with a new page
MAPJS = """<script>(function(){var V=window.visualViewport;if(V){var K=function(){document.documentElement.style.setProperty('--k',Math.max(.12,1/V.scale).toFixed(3))};V.addEventListener('resize',K);K()}document.querySelectorAll('.mapbox').forEach(function(b){var r=b.querySelector('.read'),on,r0=r&&r.textContent;function show(a){if(on)on.classList.remove('on');on=a;a.classList.add('on');r.innerHTML='';var n=document.createElement('b');n.textContent=a.getAttribute('data-n');r.appendChild(n);var s=document.createElement('span');s.textContent=a.getAttribute('data-t')||'';r.appendChild(s);var l=document.createElement('a');l.href=a.getAttribute('href');l.textContent=a.getAttribute('data-go')||'Open page \\u2192';r.appendChild(l)}
b.querySelectorAll('svg a').forEach(function(a){var t=0;a.addEventListener('pointerdown',function(e){t=e.pointerType!=='mouse'});a.addEventListener('mouseenter',function(){show(a)});a.addEventListener('focus',function(){show(a)});a.addEventListener('click',function(e){if(t){e.preventDefault();show(a)}})});
b.querySelectorAll('[data-lay]').forEach(function(x){x.addEventListener('click',function(){r.textContent=r0;if(on)on.classList.remove('on');b.querySelectorAll('[data-lay]').forEach(function(y){var o=y===x;y.classList.toggle('on',o);y.setAttribute('aria-pressed',o);b.querySelector('#'+y.getAttribute('data-lay')).toggleAttribute('hidden',!o);var k=b.querySelector('[data-key='+y.getAttribute('data-lay')+']');if(k)k.hidden=!o})})})});
document.querySelectorAll('.pnav').forEach(function(n){var B=[].slice.call(n.querySelectorAll('button')),P=B.map(function(b){return document.getElementById(b.getAttribute('aria-controls'))});function go(i,s){B.forEach(function(b,j){b.setAttribute('aria-selected',j===i);P[j].hidden=j!==i});if(s)n.scrollIntoView({block:'nearest'})}function hash(){var h=location.hash.slice(1),e=h&&document.getElementById(h);if(!e)return;P.forEach(function(p,i){if(p===e||p.contains(e)){go(i);setTimeout(function(){e.scrollIntoView()},30)}})}B.forEach(function(b,i){b.addEventListener('click',function(){go(i,1)})});go(0);hash();window.addEventListener('hashchange',hash)});document.documentElement.classList.replace('tabs-wait','tabs-set');
var q=document.getElementById('q');if(q)q.addEventListener('input',function(){var v=q.value.trim().toLowerCase();document.querySelectorAll('[data-q]').forEach(function(r){r.hidden=v&&r.getAttribute('data-q').indexOf(v)<0})})})();</script>"""

def panels(items):
    """One long page as tabs. Without JavaScript every section simply shows, one after the other."""
    items = [i for i in items if i[2]]
    nav = "".join(f'<button type="button" role="tab" aria-selected="{"true" if n == 0 else "false"}" aria-controls="p-{i}">{E(l)}</button>' for n, (i, l, _) in enumerate(items))
    return f'<div class="pnav" role="tablist" aria-label="Sections">{nav}</div>' + "".join(f'<div class="pnl" id="p-{i}" role="tabpanel">{h}</div>' for i, _, h in items)
ORG = {"@type": "Organization", "name": "SAPTANGA Labs LLP", "url": SITE + "/"}
def crumbs(trail):
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(trail)]}
    parts = [f'<a href="{u}">{E(n)}</a>' for n, u in trail[:-1]] + [f"<span>{E(trail[-1][0])}</span>"]
    return '<nav class="crumb caption-5" aria-label="Breadcrumb">' + '<span aria-hidden="true">/</span>'.join(parts) + "</nav>", ld

STSRC = []   # extra sources of the state being built
PAGES = []   # (url, indexed)
# What to leave out, step by step, when a title or description is longer than Google shows (about 60 and 160 characters).
TITLE_CUTS = [(r": MP, Winners Since \d+, Map$", ": MP and Past Winners"), (r": MP and Past Winners$", ": MP, Winners"), (r": Lok Sabha & Assembly Seats, MPs, Tehsils$", ": Lok Sabha & Assembly Seats, MPs"), (r": Lok Sabha & Assembly Seats, MPs$", ": Seats, MPs, Tehsils"), (r": Seats, MPs, Tehsils$", ": Seats and MPs"),
    (r"Seats: Map, ", "Seats: "), (r": MLA and Past Winners$", ": MLA, Past Winners"), (r": MLA, Past Winners$", ": MLA, Winners"), (r": MLA, Winners$", ": MLA"), (r": MLA$", ""), (r"MLAs and Past Winners$", "MLAs and Winners")]
DESC_CUTS = [(r", districts and the 2008 delimitation change\.$", " and districts."), (r"with margins, assembly seats and districts\.$", "with margins and assembly seats."), (r", its district and Lok Sabha seat\.$", "."), (r"seats \([^)]*\) and MPs", "seats and MPs"), (r" with margins and assembly seats\.$", " with margins."), (r": current MLA ", ": MLA ")]
def fit(s, cuts, n):
    for a, b in cuts:
        if len(s) <= n: break
        s = re.sub(a, b, s)
    return s
def page(url, title, desc, kicker, h1, sub, body, trail, ld, img, indexed):
    title, desc = fit(title, TITLE_CUTS, 60), fit(desc, DESC_CUTS, 160)
    if len(title) > 70: title = title.split(":")[0] + (": MP and Past Winners" if title.split(":")[0].endswith("Lok Sabha Seat") and len(title.split(":")[0]) < 60 else "")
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
{STAMP.HEAD}<link rel="stylesheet" href="{BASE}directory.css?v={CSSV}">
<script>document.documentElement.classList.add("tabs-wait")</script>
{STAMP.JS}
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
    items.append(("Party symbols: pictures from Wikimedia Commons, with authors and licences", SYMU))
    li = "".join(f'<li><a href="{E(u)}" target="_blank" rel="noopener">{E(n)}</a></li>' for n, u in items)
    return f"""<section><h2>Sources</h2><ul class="src">{li}</ul>
<p class="ver">Last verified: <b><time datetime="{VER}">{day(VER)}</time></b></p>
<p class="sm">This page lists public records and takes no position for or against any party or person. Maps are simplified for screens and are not for legal or survey use. Found a mistake? Write to <a href="mailto:info@saptanga.com">info@saptanga.com</a>.</p></section>"""

def link(x, small=""):
    return f'<li><a href="{x["url"]}">{E(x["name"])}' + (f"<small>{E(small)}</small>" if small else "") + "</a></li>"
@functools.lru_cache(None)
def thin(d, tol=.5):
    """The same outline in fewer bytes: steps from point to point, leaving out points closer together than the eye can see at this size."""
    o = ""
    for ring in d.split("M")[1:]:
        pts = [[float(v) for v in q.split()] for q in ring.rstrip("Zz").split("L")]; keep = [pts[0]]
        for q in pts[1:]:
            if abs(q[0] - keep[-1][0]) + abs(q[1] - keep[-1][1]) >= tol: keep.append(q)
        if len(keep) < 3: keep = pts[:1] + pts[len(pts) // 3:len(pts) // 3 + 1] + pts[2 * len(pts) // 3:2 * len(pts) // 3 + 1] if len(pts) >= 3 else pts
        k = [(round(x * 10), round(y * 10)) for x, y in keep]; f = lambda v: (f"{v / 10:g}").replace("0.", ".", 1) if abs(v) < 10 else f"{v / 10:g}"
        o += f"M{f(k[0][0])} {f(k[0][1])}l"; x, y = k[0]; w = ""
        for a, b in k[1:]:
            for v in (a - x, b - y): s = f(v); w += s if s[0] == "-" or not w else " " + s
            x, y = a, b
        o += w + "z"
    return o
def shape(url, sh, name, info, fill, go="", tol=.5):
    g = f' data-go="{E(go)}"' if go else ""
    return f'<a href="{E(url)}" data-n="{E(name)}" data-t="{E(info)}"{g} aria-label="{E(name)}"><path fill="{fill}" d="{thin(sh["d"], tol)}"/></a>'

CLASSES = {"p": ([200000, 500000, 1000000], ["Under 2 lakh", "2 to 5 lakh", "5 to 10 lakh", "Over 10 lakh"]), "a": ([50, 100, 200], ["Under 50 sq km", "50 to 100", "100 to 200", "Over 200"]), "w": ([40, 60, 80], ["Under 40 wards", "40 to 59", "60 to 79", "80 or more"])}
CCOL = ["#CFE0F3", "#A3C4E8", "#6E9FD6", "#3C74B4"]
def cls(k, v): return "c0" if v is None else f"c{1 + sum(v >= z for z in CLASSES[k][0])}"
def area(c): v = c.get("area"); return "–" if not v else inr(round(v)) if v >= 1000 else f"{v:.1f}"
def cinfo(c):
    xs = ([f"{inr(c['pop'])} people in 2011"] if c.get("pop") else []) + ([f"{c['area']:g} sq km"] if c.get("area") else []) + ([f"{c['wards']} wards"] if c.get("wards") else [])
    return " · ".join(xs) or "Municipal corporation"
def cityshapes(cs, dk, pk, shapes, dis, edge="", go="See it in the list \u2192"):
    """District map with every district that has a corporation shaded, and the real city outlines on top."""
    G = defaultdict(list); o = ""; seen = set()
    for c in cs:
        for i in dis(c): G[str(i)].append(c)
    base = "".join(f'<path d="{thin(d)}"/>' for i, d in shapes.items() if str(i) not in G)
    for i, v in G.items():
        if i not in shapes: continue
        tot = {k: sum(c.get(f) or 0 for c in v) for k, f in (("p", "pop"), ("a", "area"), ("w", "wards"))}
        nm = listing(dict.fromkeys(RULES["district_names"].get(str(n), DNAME[n]) for c in v for n in c["districts"][:1])) if any(c["districts"] for c in v) else v[0]["name"]
        info = f"{len(v)} corporation" + "s" * (len(v) > 1) + ": " + ", ".join(c["name"] for c in v) + (f" · {inr(tot['p'])} people in 2011" if tot["p"] else "")
        o += f'<a href="{MUNI}#{cid(v[0])}" data-n="{E(nm)}{"" if v[0]["name"] == nm and not v[0]["districts"] else " district"}" data-t="{E(info)}" data-go="{E(go)}" aria-label="{E(nm)}"' + "".join(f' data-{k}="{z:g}"' for k, z in tot.items() if z) + f'><path class="ds {cls("p", tot["p"] or None)}" fill="{(["#D6CDB8"] + CCOL)[int(cls("p", tot["p"] or None)[1])]}" d="{thin(shapes[i])}"/></a>'
    o = f'<g class="base" fill="#F1EEE6">{base}</g>{o}<g class="edge" fill="none">{edge}</g>'
    for c in sorted(cs, key=lambda c: -(c.get("area") or 9999)):
        n, info = c["name"], cinfo(c)
        if c.get("shared"):
            if c["shared"] in seen: continue
            group = [z for z in CITY if z.get("shared") == c["shared"]]; c = next(z for z in group if z.get("d")); seen.add(c["shared"]); n = c["shared"]; info = f"{len(group)} corporations: " + listing(z["name"].replace(c["shared"] + " ", "") for z in group)
        x, y = c[pk]
        body = f'<path class="cty" fill="#0D254C" d="{c[dk]}"/>' if c.get(dk) else f'<circle class="nd" fill="#fff" stroke="#0D254C" cx="{x:g}" cy="{y:g}" r="2.2"/>'
        o += f'<a href="{MUNI}#{cid(c)}" data-n="{E(n)}" data-t="{E(info)}" data-go="{E(go)}" aria-label="{E(n)}">{body}</a>'
    return o
INDIAEDGE = "".join(f'<path d="{thin(sh["d"])}"/>' for sh in INDIA["shapes"].values())
def indiacities(): return cityshapes(CITY, "d", "xy", INDIAD, lambda c: c["di"], INDIAEDGE)
CNOTE = "Shaded districts have at least one municipal corporation. The dark shapes are the cities themselves."
def ckey(k="p"): return "".join(f'<span><i style="background:{c}"></i>{E(l)}</span>' for c, l in zip(CCOL, CLASSES[k][1])) + '<span><i style="background:#D6CDB8"></i>No figure</span><span><i style="background:#0D254C"></i>City</span>'
def cid(c): return slug(c["name"] + "-" + c["state"])
CITYSRC = [(f"Local Government Directory: urban local bodies, snapshot of {day(SNAP)}", "https://lgdirectory.gov.in/"), ("Wikipedia: list of municipal corporations in India (cross-check)", "https://en.wikipedia.org/wiki/List_of_municipal_corporations_in_India"), ("City positions: GeoNames (CC BY 4.0)", "https://www.geonames.org/")]
DNAME = {int(k): v for k, v in J("district_names_lgd.json").items()}
CITYSRC2 = [("City outlines: Swachh Bharat Mission (Urban), Esri Living Atlas India and West Bengal AMRUT, via DataMeet community releases (CC0)", "https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/urban"), ("Census 2011 city populations, listed by Wikipedia", "https://en.wikipedia.org/wiki/List_of_cities_in_India_by_population")]
CITYJS = """<script>(function(){var s=document.getElementById('cm'),B=s.getAttribute('viewBox').split(' ').map(Number),v=B.slice(),z=document.getElementById('zs'),lb=document.getElementById('lb');
function set(n){v=n;var k=v[2]/B[2],u=Math.max(v[2]/s.clientWidth,v[3]/s.clientHeight);s.setAttribute('viewBox',v.join(' '));lb.toggleAttribute('hidden',k>.45);lb.style.fontSize=12*u+'px';lb.style.strokeWidth=3*u;lb.setAttribute('transform','translate(0 '+(-9*u)+')');if(k<=.45){var K=[];[].forEach.call(lb.children,function(q){var X=+q.getAttribute('x'),Y=+q.getAttribute('y'),w=q.textContent.length*3.7*u,h=7*u,ok=X>v[0]&&X<v[0]+v[2]&&Y>v[1]&&Y<v[1]+v[3]&&!K.some(function(o){return Math.abs(o[0]-X)<o[2]+w&&Math.abs(o[1]-Y)<o[3]+h});q.style.display=ok?'':'none';if(ok)K.push([X,Y,w,h])})}s.classList.toggle('z',k<.99);s.querySelectorAll('circle.nd').forEach(function(c){c.setAttribute('r',2.2*Math.sqrt(k)*(k<.4?.6:1))})}
function by(f){var w=Math.min(B[2],Math.max(10,v[2]*f)),h=w*B[3]/B[2];set(w>=B[2]?B.slice():[v[0]+(v[2]-w)/2,v[1]+(v[3]-h)/2,w,h])}
z.addEventListener('change',function(){if(!z.value)return set(B.slice());var b=z.value.split(' ').map(Number),w=b[2]-b[0],h=b[3]-b[1],r=B[3]/B[2],W=Math.max(w,h/r,24)*1.12,H=W*r;set([(b[0]+b[2]-W)/2,(b[1]+b[3]-H)/2,W,H])});
document.getElementById('zi').onclick=function(){by(.6)};document.getElementById('zo').onclick=function(){by(1/.6)};
var d=null,mv=false;s.addEventListener('pointerdown',function(e){if(v[2]<B[2]*.99){d=[e.clientX,e.clientY,v[0],v[1]];mv=false}});window.addEventListener('pointermove',function(e){if(!d)return;var k=Math.max(v[2]/s.clientWidth,v[3]/s.clientHeight),x=e.clientX-d[0],y=e.clientY-d[1];if(Math.abs(x)+Math.abs(y)>6)mv=true;if(mv)set([d[2]-x*k,d[3]-y*k,v[2],v[3]])});window.addEventListener('pointerup',function(){d=null});s.addEventListener('click',function(e){if(mv){e.preventDefault();e.stopPropagation();mv=false;return}var a=e.target.closest('a');if(!a)return;e.preventDefault();var g=a.firstElementChild.getBBox(),r=B[3]/B[2],W=Math.max(g.width,g.height/r,5)*(a.querySelector('.ds')?1.5:2.4),H=W*r;set([g.x+g.width/2-W/2,g.y+g.height/2-H/2,W,H]);z.value=''},true);
var T=THRESH,c=document.getElementById('cb');c.addEventListener('change',function(){var k=c.value;s.querySelectorAll('a').forEach(function(a){var p=a.querySelector('.ds');if(!p)return;var x=a.getAttribute('data-'+k),n=0;if(x)n=1+T[k].filter(function(t){return +x>=t}).length;p.setAttribute('class','ds c'+n)});document.querySelectorAll('[data-ck]').forEach(function(q){q.hidden=q.getAttribute('data-ck')!==k})});
var t=document.getElementById('ct'),b=t.tBodies[0],R=[].slice.call(b.rows),o=document.getElementById('so');o.addEventListener('change',function(){var k=o.value;t.classList.toggle('flat',k!=='s');var r=k==='s'?R:R.filter(function(x){return !x.classList.contains('gh')}).sort(function(x,y){var p=x.getAttribute('data-'+k),q=y.getAttribute('data-'+k);return k==='m'?p.localeCompare(q):q-p}).concat(R.filter(function(x){return x.classList.contains('gh')}));r.forEach(function(x){b.appendChild(x)})})})();</script>""".replace("THRESH", json.dumps({k: v[0] for k, v in CLASSES.items()}))
CITYDAY = "2026-12-30"  # the day the list of corporations was last checked

def acmap(S, A, D, P, N, ms, md, id_, hidden):
    """Assembly seats, coloured by the sitting MLA's party where we have the MLAs, with Lok Sabha seats as dark lines."""
    seg = {str(s["no"]): s for s in S["segments"]}; n = Counter("vacant" if s["vac"] else s["code"] for s in S["segments"]) if A else Counter(); shade = ["#C9D3E2", "#B4C2D6", "#DAD5C7", "#A9BACF", "#E3DCCB"]; o = ""
    nm = lambda c: RULES["party_names"].get(pany(c), pany(c))
    for i, sh in S["map_ac"]["shapes"].items():
        s = seg[i]; p = P[s["pc"]]
        if A:
            k = "vacant" if s["vac"] else s["code"]; f = "#DAD5C7" if k == "vacant" else COL.get(k, "#9AA6BA")
            o += shape(s["url"], sh, f'{i} {s["name"]}', "Vacant" if s["vac"] else f'{ab(s["code"])} · {s["mla"]}', f)
        else: o += shape(p["url"], sh, f'{i} {s["name"]}', (f'{D[s["district"]]["name"]} district, ' if s["district"] else "") + f'{p["name"]} Lok Sabha seat', shade[s["pc"] % 5], "Open Lok Sabha seat \u2192")
    edge = '<g class="pcl" fill="none">' + "".join(f'<path d="{thin(q["d"])}"/>' for q in ms["shapes"].values()) + "</g>" if ms else ""
    key = "".join(f'<span><i style="background:{"#DAD5C7" if k == "vacant" else COL.get(k, "#9AA6BA")}"></i>{sym(k, 20)}{E("Vacant" if k == "vacant" else nm(k))} {v}</span>' for k, v in sorted(n.items(), key=lambda z: (z[0] == "vacant", -z[1], z[0]))) if A else "Neighbouring shades mark different Lok Sabha seats"
    base = '<g class="base" fill="#F1EEE6">' + "".join(f'<path d="{thin(q["d"])}"/>' for q in (ms or md)["shapes"].values()) + "</g>" if len(S["map_ac"]["shapes"]) < len(seg) else ""
    return f'<svg id="{id_}"{" hidden" if hidden else ""} viewBox="-4 -4 {md["w"] + 8} {(ms or md)["h"] + 8:g}" role="group" aria-label="Assembly seats of {E(N)}">{base}{o}{edge}</svg>', key

def acgap(S):
    m = [s for s in S["segments"] if str(s["no"]) not in S["map_ac"]["shapes"] and s["district"]] if S.get("map_ac") else []
    return "" if not m else f" The open outline file has no shape for {listing(s['name'] for s in m) if len(m) < 4 else f'{len(m)} seats (' + ', '.join(s['name'] for s in m) + ')'}, so the map leaves {'it' if len(m) == 1 else 'them'} blank."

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
        canon[no] = names.get(str(no)) or nice(re.sub(r"\s*\((SC|ST)\)", "", b if key(K, a) == key(K, b) else a))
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
    for s in S["segments"]: P[s["pc"]]["segs"].append(s); s["district"] and D[s["district"]]["segs"].append(s)
    noseg = not S["segments"]; sd_ = RULES["seat_districts"].get(K, {})
    for p in P.values(): p["ds"] = [c for c, _ in Counter(s["district"] for s in p["segs"] if s["district"]).most_common()] or sd_.get(str(p["no"])) or (list(D) if single else [])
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
    before = {k: r for k, r in before.items() if k not in RULES["went_to_new_state"].get(K, [])}
    broke = {k for k, v in breaks.items() if v[0] == redraw}
    new = [p for p in P.values() if redraw and (p["k"] not in before or p["k"] in broke)]
    gone = sorted(nice(re.sub(r"\((SC|ST)\)", "", r[3]).strip()) for k, r in before.items() if k not in now or k in broke)
    ms, md = S["map_seats"], S["map_districts"]
    A = MLAS.get(K); AU = f"{U}assembly/"
    if A:
        X = J(f"assembly_{st['slug']}.json"); A["names"] = {no: tidy(A.get("names", {}).get(no) or nice(h[0][1])) for no, h in X["seats"].items()}
        A = {**A, "mlas": A["names"], **X}
        for s in S["segments"]:
            s["url"] = f"{AU}{slug(s['name'])}/"; c = A["changes"].get(str(s["no"]), {}); s["vac"] = c.get("vacant"); s["code"] = c.get("party", A["seats"][str(s["no"])][0][2]); s["mla"] = "Vacant" if s["vac"] else c.get("mla", A["mlas"][str(s["no"])])
    segl = lambda s: (f'<a href="{s["url"]}"><b>{E(s["name"])}</b></a>' if A else f'<b>{E(s["name"])}</b>') + (f' ({s["res"]})' if s["res"] else "")
    mycity = [c for c in CITY if c["state"] == st["slug"]]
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
            o += shape(u, sh, n, info, fillon if f else "#DAD5C7", tol=round(min(.5, w * (.0015 if f else .003)), 2))
            cx, cy = sh["c"]
            if x0 + fs * 2 < cx < x0 + w - fs * 2 and y0 + fs < cy < y0 + h - fs: t += f'<text x="{cx:g}" y="{cy:g}" font-size="{fs * (1.25 if f else .9):.1f}" stroke-width="{fs * .2:.1f}">{E(n.replace(" district", ""))}</text>'
        return f'viewBox="{x0:.1f} {y0:.1f} {w:.1f} {h:.1f}"', o + t

    # ---- seat pages
    hist = defaultdict(list)  # also feeds the seat finder
    have_years = {(key(K, r[3]), r[0]) for r in rows}
    for r in rows + [r for r in parents if (key(K, r[3]), r[0]) not in have_years]:
        k = key(K, r[3])
        if k in now and r[0] != 1951 and not (k in breaks and r[0] < breaks[k][0]): hist[now[k]["no"]].append(r)
    byes = defaultdict(list)
    for b in BYE.get(K, []): byes[now[key(K, b[0])]["no"]].append(b)
    bysrc = [tuple(x) for x in BYE.get("sources", {}).get(K, [])]
    allrows = []
    for p in P.values():
        r = latest[p["no"]]; w = r[7][0]; ch = p["ch"]
        FIND.append(["L", K, p["no"], p["name"], slug(p["name"]), ", ".join(D[c]["name"] for c in p["ds"]), "", "" if p["res"] == "GEN" else p["res"], p["mp"], "" if p["vacant"] else fcode(2024, p["party"]), fflag(ch, ch.get("mp"), p["elected_as"]),
                     2024, mp["names"][str(p["no"])], fcode(2024, w[1]), w[2], w[3], margin(r), nice(r[8][0][0]) if r[8] else "", fcode(2024, r[8][0][1]) if r[8] else "", r[6] or None, r[5] or None,
                     [[h[0], fcode(h[0], h[7][0][1])] for h in sorted(hist[p["no"]], key=lambda h: -h[0]) if h[0] >= (redraw or 2009)][:4]])
        for c in {p["party"], w[1]} | {z[1] for z in r[8][:1]}: FNAME.setdefault(fcode(2024, c), pany(c))
        no, nm = p["no"], p["name"]; r24 = latest[no]; hs = hist[no]; first = min(r[0] for r in hs)
        dn = [D[c]["name"] for c in p["ds"]]; m = margin(r24)
        items = [(r[0], 0, r) for r in hs] + [(int(b[1]), 1, b) for b in byes[no]]
        tr = ""
        for y, isb, r in sorted(items, key=lambda x: (-x[0], -x[1])):
            if isb:
                pt = pany(r[3])
                note = r[8] if len(r) > 8 else (f"{inr(r[6])} votes" if r[6] is not None else "Margin not listed")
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
        elif old is None and first < redraw and p["k"] not in breaks: dl = f"<strong>{E(nm)} came back as a seat name in the {yr} delimitation.</strong> A seat with this name last voted in {max(r[0] for r in hs if r[0] < redraw)}. Its area was not the same, but its winners are listed here too."
        elif old is None: dl = f"<strong>{E(nm)} is a seat name created by the {yr} delimitation.</strong> It was first used in the {redraw} general election." + (" " + E(breaks[p["k"]][1]) if p["k"] in breaks else "")
        else:
            dl = f"<strong>{E(nm)} existed before {yr} and kept its name.</strong> Its boundary was redrawn, so results up to {lastold} and from {redraw} cover areas that are not exactly the same. "
            dl += f"It was {L[old[4]]} in {lastold} and has been {L[p['res']]} since {redraw}." if old[4] != p["res"] else f"It was {L[old[4]]} before the change and still is."
        if how["type"] == "custom": dl += " " + E(how["text"])
        dh = "Seat boundaries" if single or not redraw else f"What the {yr} delimitation changed"
        dfoot = "The 2008 order used the 2001 Census and took effect on 19 February 2008. " if how["type"] == "2008" and not single else ""
        seg = "".join(f'<tr><td class="n">{s["no"]}</td><td>{segl(s)}</td><td>{f'<a href="{D[s["district"]]["url"]}">{E(D[s["district"]]["name"])}</a>' if s["district"] else "–"}</td></tr>' for s in sorted(p["segs"], key=lambda s: s["no"]))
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
        party_line = "" if p["vacant"] else f'<span class="pty">{sym(p["party"], 44)}{E(pn(p))}</span>'
        body = f"""<section><div class="mp"><div class="who"><span class="caption-5 muted">Member of Parliament</span><b>{E(p['mp'])}</b><!--same:L|{K}|{no}-->{party_line}</div><dl>{dl_}</dl></div>{note}
<p>{pos}. It is {L[p['res']]}. {E(p['won'])} won it in 2024 {E(ofp(w24n))}, {won}. The seat had {lakh(r24[5])} registered voters. Its area {where}.</p></section>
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
        t = f"{nm}{', ' + N if TWICE[slug(nm)] > 1 else ''} Lok Sabha Seat: MP, Winners Since {first}, Map"
        page(p["url"], t, f"{nm} Lok Sabha seat, {N}: {'seat vacant' if p['vacant'] else f"current MP {p['mp']} ({ab(p['party'])})"}, every winner since {first} with margins, assembly seats{', districts and the 2008 delimitation change' if redraw else ' and districts'}.",
             f"Lok Sabha seat · {N}", f"{nm} Lok Sabha seat", f"Current MP, every winner since {first}, its assembly seats and districts." if p["segs"] else f"Current MP, every winner since {first} and its districts.", body, [(N, U), (nm, p["url"])], [place, ds], f"{st['slug']}/cover.jpg", ok)

    # ---- district pages
    for d in D.values():
        nm = d["name"]; f = d["former"]; dnote = RULES["district_note"].get(K, {}).get(str(d["code"]), "")
        segrows = "".join(f'<tr><td class="n">{s["no"]}</td><td>{segl(s)}</td><td><a href="{P[s["pc"]]["url"]}">{E(P[s["pc"]]["name"])}</a><small>{E(tag(P[s["pc"]]))}</small></td></tr>' for s in sorted(d["segs"], key=lambda s: s["no"]))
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
        mapsec = f'<section><h2>Where it is</h2><div class="mapbox"><svg {vb} role="group" aria-label="Map of {E(nm)} district and its neighbours">{inner}</svg><div class="read" aria-live="polite">{"Tap a neighbouring district to see its Lok Sabha seats" if near else E(nm) + " district"}</div></div></section>' if drawn(md, d["code"]) else '<section><h2>Where it is</h2><p>The open official map files do not show this district as it is today, so there is no map here for now.</p></section>'
        segsec = f'<section><h2>Assembly seats</h2><div class="tw2"><table class="dt"><thead><tr><th class="n">No.</th><th>Assembly seat</th><th>Lok Sabha seat</th></tr></thead><tbody>{segrows}</tbody></table></div></section>' if d["segs"] else ""
        kind = lambda n, w: f"{w} ({n})"
        facts2 = (f"<dt>Tehsils ({len(d['sub'])})</dt><dd>{E(', '.join(d['sub']))}</dd>" if d["sub"] else "") + (f"<dt>Blocks ({len(d['blocks'])})</dt><dd>{E(', '.join(d['blocks']))}</dd>" if d["blocks"] else "")
        dc = [c for c in mycity if d["code"] in c["districts"]]
        if dc: gp += f"<dt>Municipal corporation{'s' * (len(dc) > 1)}</dt><dd>" + ", ".join(f'<a href="{MUNI}#{cid(c)}">{E(c["name"])}</a>' for c in dc) + "</dd>"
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
        page(d["url"], f"{nm} District{', ' + N if TWICE[slug(nm) + '-d'] > 1 else ''}: Lok Sabha & Assembly Seats, MPs, Tehsils", f"{nm} district, {N}: its Lok Sabha seats ({', '.join(P[c]['name'] for c in d['pcs'])}) and MPs, {plural(len(d['segs']), 'assembly seat') + ', ' if d['segs'] else ''}tehsils, blocks and LGD code {d['code']}.",
             f"District · {N}", f"{nm} district", "Its Lok Sabha seats and MPs, assembly seats, tehsils and blocks.", body, [(N, U), (f"{nm} district", d["url"])], [place, il], f"{st['slug']}/cover.jpg", ok)

    # ---- state page
    pc = Counter("vacant" if p["vacant"] else p["party"] for p in P.values()); el = Counter(p["elected_as"] for p in P.values())
    sv = "".join(shape(P[int(i)]["url"], sh, P[int(i)]["name"], tag(P[int(i)]), col(P[int(i)])) for i, sh in ms["shapes"].items()) if ms else ""
    dv = "".join(shape(D[int(i)]["url"], sh, D[int(i)]["name"] + " district", listing(P[c]["name"] for c in D[int(i)]["pcs"]), "#C9D3E2" if n % 2 else "#B4C2D6") for n, (i, sh) in enumerate(md["shapes"].items()))
    keyh = "".join(f'<span><i style="background:{COL.get(c, "#9AA6BA")}"></i>{sym(c, 20)}{E("Vacant" if c == "vacant" else pany(c))} {n}</span>' for c, n in pc.most_common())
    def mtext(p):
        x = margin(latest[p["no"]])
        return "2024: elected unopposed" if x is None else f"2024 margin: {inr(x)} votes"
    seatrows = "".join(f'<tr data-q="{E((p["name"] + " " + p["mp"] + " " + " ".join(D[c]["name"] for c in p["ds"])).lower())}"><td class="n hide-s">{p["no"]}</td><td><a href="{p["url"]}"><b>{E(p["name"])}</b></a>{" (SC)" if p["res"] == "SC" else " (ST)" if p["res"] == "ST" else ""}</td><td><span class="pt" style="background:{col(p)}"></span>{E(p["mp"])}<small>{"" if p["vacant"] else sym(p["party"]) + E(pn(p))}</small><small class="only-s">{mtext(p)}</small></td><td class="n hide-s">{"–" if margin(latest[p["no"]]) is None else inr(margin(latest[p["no"]]))}</td></tr>' for p in P.values())
    close = sorted((p for p in P.values() if margin(latest[p["no"]]) is not None), key=lambda p: margin(latest[p["no"]])); big = close[-1]; close = close[0]
    r51 = "".join(f'<tr><td>{E(re.sub(chr(92) + "bDist[a-z]*" + chr(92) + "b", "District", r[3].title()))}</td><td>' + "".join(f"<b>{E(nice(w[0]))}</b><small>{E(party(1951, w[1]))}</small>" for w in r[7]) + "</td></tr>" for r in rows if r[0] == 1951)
    tot = sum(r[5] for r in latest.values()); ac = len(S["segments"])
    biggest = max(sum(v) for v in RULES["eci_seats"].values()) == total
    rs = [f"{sc} {'is' if sc == 1 else 'are'} reserved for Scheduled Castes"] * (sc > 0) + [f"{stt} {'is' if stt == 1 else 'are'} reserved for Scheduled Tribes"] * (stt > 0)
    rtext = (("Of these seats, " + listing(rs)).replace(", 1 is", ", one is") + "." if rs else "None of them is reserved.") if not single else f"The seat is {'reserved for Scheduled Castes' if sc else 'reserved for Scheduled Tribes' if stt else 'not reserved'}."
    tops = el.most_common(3); wins = listing(f"the {E(party(2024, c))} won {n}" if i == 0 else f"the {E(party(2024, c))} {n}" for i, (c, n) in enumerate(tops)) if "IND" not in dict(tops) else listing(f"{'independents' if c == 'IND' else 'the ' + E(party(2024, c))} won {n}" for c, n in tops)
    p1 = next(iter(P.values()))
    if redraw and not single: print(f"REVIEW {N}: new names {[p['name'] for p in new]} | dropped names {gone} -> any pair that is only a spelling change belongs in aliases (rules.json)")
    wtext = f"In the 2024 general election, {wins}" + (f" of the {total} seats." if len(el) <= 3 else f" of the {total} seats, and smaller parties {'' if 'IND' in dict(tops) else 'or independents '}the rest.") if not single and len(el) > 1 else f"In the 2024 general election, {'independents' if tops[0][0] == 'IND' else 'the ' + E(party(2024, tops[0][0]))} won {'both' if total == 2 else f'all {total}'} seats." if not single else f"{E(p1['won'])} won it in 2024 {E(ofp(party(2024, p1['elected_as'])))}."
    undrawn = [d["name"] for d in D.values() if not drawn(md, d["code"])]
    tiles = [(total, "Lok Sabha seat" + "s" * (total > 1)), (len(D), "district" + "s" * (len(D) > 1))] + ([(f"{sc} + {stt}", "reserved for SC and ST")] if sc and stt else [(sc, "reserved for SC")] if sc else [(stt, "reserved for ST")] if stt else [(ac, "assembly seats")] if ac else []) + [(lakh(tot), "registered voters in 2024")]
    cbtn = f'<button type="button" class="tab" data-lay="lay-m" aria-pressed="false">Municipal corporations</button>' if mycity else ""
    csvg = f'<svg id="lay-m" hidden viewBox="-4 -4 {md["w"] + 8} {(ms or md)["h"] + 8:g}" role="group" aria-label="Municipal corporations of {E(N)}">{cityshapes(mycity, "sd", "sxy", {k: v["d"] for k, v in md["shapes"].items()}, lambda c: c["districts"])}</svg>' if mycity else ""
    acm = S.get("map_ac"); abtn = '<button type="button" class="tab" data-lay="lay-a" aria-pressed="false">Assembly seats</button>' if acm else ""
    asvg, akey = acmap(S, A, D, P, N, ms, md, "lay-a", True) if acm else ("", "")
    if ms and not single:
        mapin = f"""<div class="tabs"><button type="button" class="tab on" data-lay="lay-s" aria-pressed="true">Lok Sabha seats</button>{abtn}{'<button type="button" class="tab" data-lay="lay-d" aria-pressed="false">Districts</button>' if md["shapes"] else ""}{cbtn}</div>
<svg id="lay-s" viewBox="-4 -4 {ms['w'] + 8} {ms['h'] + 8:g}" role="group" aria-label="Lok Sabha seats of {E(N)}">{sv}</svg><svg id="lay-d" hidden viewBox="-4 -4 {md['w'] + 8} {ms['h'] + 8:g}" role="group" aria-label="Districts of {E(N)}">{dv}</svg>{asvg}{csvg}
<div class="read" aria-live="polite">Tap {"a seat" if not md["shapes"] else "a seat, district or city" if mycity else "a seat or district"} on the map</div><div class="key" data-key="lay-s">{keyh}</div>{f'<div class="key" data-key="lay-m" hidden>People in the district\'s corporation cities, 2011: {ckey()}</div>' if mycity else ""}{'<div class="key" data-key="lay-a" hidden>' + akey + "</div>" if acm else ""}"""
        mapnote = f"On the Lok Sabha map, colours show the party of the sitting MP as of {day(VER)}." + (f" On the assembly map, they show the party of the sitting MLA as of {day(A['verified'])}, and dark lines mark Lok Sabha seats." if acm and A else "") + E(acgap(S)) + (" On the cities map, shaded districts have a municipal corporation. City outlines can be older than today's limits." if mycity else "") + (" " + E(RULES["no_ac_map"][K]) if K in RULES["no_ac_map"] else "")
    else:
        mapin = f"""<svg id="lay-s" viewBox="-4 -4 {md['w'] + 8} {md['h'] + 8:g}" role="group" aria-label="Districts of {E(N)}">{dv}</svg><div class="read" aria-live="polite">Tap a district on the map</div>"""
        mapnote = "This map shows districts. " + E(RULES["no_seat_map"].get(K, ""))
    if undrawn and md["shapes"] and K not in RULES["district_map_note"]: mapnote += f" Newer districts not yet in the open map files: {E(listing(undrawn))}."
    mapnote += " " + E(RULES["district_map_note"].get(K, ""))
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
    aet = aetable(K); asec = ""
    if A or aet:
        asec = f'<section id="assembly"><h2>Assembly elections</h2><p>{E(N)} has {ac or AEH["states"][K][0][1]} assembly seats. ' + (f'See <a href="{AU}"><strong>all seats and their MLAs</strong></a>, with one page for each seat.' if A else "Pages for each assembly seat are coming.") + f'</p>{aet}<p class="sm">{aenote(K)}</p></section>'
    my = MAYORS.get(K); csec = ""
    if mycity:
        cr = "".join(f'<tr><td><a href="{MUNI}#{cid(c)}"><b>{E(c["name"])}</b></a></td><td class="hide-s">{", ".join(f"""<a href="{D[x]["url"]}">{E(D[x]["name"])}</a>""" for x in c["districts"])}</td><td class="n">{inr(c["pop"]) if c.get("pop") else "–"}</td><td class="n hide-s">{area(c)}</td>' + (f'<td>{E(my["mayors"][c["name"]][0])}<small>{E(pany(my["mayors"][c["name"]][1]))}</small></td>' if my else "") + "</tr>" for c in mycity)
        csec = f'<section id="cities"><h2>Municipal corporation{"s" * (len(mycity) > 1)}</h2><p>{E(N)} has {plural(len(mycity), "municipal corporation")}, the city councils for its biggest cities.' + (f' The mayors below were elected in {E(my["elected"])}. Checked on {day(my["verified"])}.' if my else "") + f' See <a href="{MUNI}">all of India</a>. Area is measured from the outline on the map.</p><div class="tw2"><table class="dt"><thead><tr><th>Corporation</th><th class="hide-s">District</th><th class="n">People, 2011</th><th class="n hide-s">Area, sq km</th>{"<th>Mayor and party</th>" if my else ""}</tr></thead><tbody>{cr}</tbody></table></div></section>'
    s51 = f"""<section><h2>The first election, 1951–52</h2><p>Seats were drawn very differently then, and some elected two members. They do not match today's seats one to one, so they are listed here in full.</p><details><summary style="cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center">Show {"both" if len(n51) == 2 else f"all {len(n51)}"} seats and winners</summary><div class="tw2"><table class="dt"><thead><tr><th>1951–52 seat</th><th>Winner</th></tr></thead><tbody>{r51}</tbody></table></div></details></section>""" if n51 else ""
    snote = E(RULES["state_note"].get(K, "")); snote = snote + " " if snote else ""
    p_ls = f"""<section id="seats"><h2>{"The seat and its MP" if single else "Both seats and their MPs" if total == 2 else f"All {total} seats and their MPs"}</h2>{near_margin}
{find}
<div class="tw2"><table class="dt"><thead><tr><th class="n hide-s">No.</th><th>Seat</th><th>MP and party</th><th class="n hide-s">2024 margin</th></tr></thead><tbody>{seatrows}</tbody></table></div></section>"""
    p_dist = f"""<section id="districts"><h2>{"The district" if len(D) == 1 else f"All {len(D)} districts"}</h2><ul class="links">{''.join(f'<li data-q="{E((d["name"] + " " + d["former"]).lower())}"><a href="{d["url"]}">{E(d["name"])}<small>{E(listing(P[c]["name"] for c in d["pcs"]))}</small></a></li>' for d in sorted(D.values(), key=lambda d: d["name"]))}</ul></section>"""
    p_hist = f"""<section><h2>{dh}</h2><p>{dt_}</p>{f'<div class="note">{box}</div>' if box and not single else ''}
<p class="sm">{snote}A new national delimitation is due: <a href="/insights/what-is-delimitation/">read our explainer</a>.</p></section>
{s51}
<section><h2>Get the data</h2><p><a href="{U}lok-sabha-winners.csv" download>Download every winner as a spreadsheet file (CSV)</a>. Please credit the Election Commission of India and SAPTANGA Labs.</p></section>"""
    body = f"""<section><p>{E(N)} sends {plural(total, 'member')} to the Lok Sabha{', the most of any state' if biggest else ''}. {rtext} {wtext} It has {plural(len(D), 'district')}{f' and {ac} assembly seats' if ac else ''}.</p>
<div class="tiles">{''.join(f'<div class="stat"><b>{a}</b><span class="body-6 muted">{b}</span></div>' for a, b in tiles)}</div></section>
<section><h2>Map of {E(N)}</h2><div class="mapbox">{mapin}</div><p class="sm">{mapnote}</p></section>
{panels([("ls", "Lok Sabha seats" if not single else "Lok Sabha seat", p_ls), ("assembly-tab", "Assembly", asec), ("dist", "Districts", p_dist), ("city", "Cities", csec), ("leaders-tab", "Leaders and Rajya Sabha", house_tab(K)), ("history", "History and data", p_hist)])}
{sources([("Ministry of External Affairs: state-wise Lok Sabha seats before and after the 2008 delimitation", "https://www.mea.gov.in/Uploads/PublicationDocs/19167_State_wise_seats_in_Lok_Sabha_18-03-2009.pdf"), ("Members of the 18th Lok Sabha (cross-check of sitting MPs)", "https://en.wikipedia.org/wiki/List_of_members_of_the_18th_Lok_Sabha"), *bysrc, *(AESRC if aet else []), *([tuple(v) for v in my["sources"]] if my else []), *(CITYSRC + CITYSRC2 if mycity else []), *[tuple(x) for x in RSD["sources"][:1] + HEADS["sources"][:2]]])}"""
    sd = [{"@context": "https://schema.org", "@type": "State", "name": N, "url": SITE + U, "containedInPlace": {"@type": "Country", "name": "India"}, "identifier": {"@type": "PropertyValue", "propertyID": "LGD state code", "value": str(st["lgd"])}},
          {"@context": "https://schema.org", "@type": "ItemList", "name": f"Lok Sabha seats in {N}", "numberOfItems": len(P), "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": p["name"], "url": SITE + p["url"]} for i, p in enumerate(P.values())]},
          {"@context": "https://schema.org", "@type": "ItemList", "name": f"Districts of {N}", "numberOfItems": len(D), "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": d["name"] + " district", "url": SITE + d["url"]} for i, d in enumerate(sorted(D.values(), key=lambda d: d["name"]))]},
          {"@context": "https://schema.org", "@type": "Dataset", "name": f"{N} Lok Sabha election winners to 2024", "description": f"Winner, party, votes, margin and runner-up for Lok Sabha elections in {N}, listed under today's {len(P)} seats.", "url": SITE + U, "temporalCoverage": f"{min(r[0] for r in rows)}/2024", "spatialCoverage": {"@type": "Place", "name": f"{N}, India"}, "creator": ORG, "dateModified": VER, "isAccessibleForFree": True, "isBasedOn": "https://github.com/sameerumralkar/india-lok-sabha-results", "distribution": {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{SITE}{U}lok-sabha-winners.csv"}}]
    page(U, f"{N} Lok Sabha Seats: Map, {"Both" if total == 2 else f"All {total}"} MPs, {len(D)} Districts" if not single else f"{N} Lok Sabha Seat: MP, Past Winners, {plural(len(D), 'District')}" if len(N) < 20 else f"{N}: Lok Sabha Seat, {plural(len(D), 'District')}", f"Clickable map of {N}: {plural(total, 'Lok Sabha seat')} and {plural(len(D), 'district')}, with every MP, party, 2024 margin and winners since 1951.",
         "State", N, f"{plural(total, 'Lok Sabha seat')} and {plural(len(D), 'district')} on one map, with every MP and past winner.", body, [(N, U)], sd, f"{st['slug']}/cover.jpg", True)
    if A: build_assembly(st, S, A, P, D, U, AU, K, N, zoom, pn)
    with open(OUT / st["slug"] / "lok-sabha-winners.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["state", "seat", "year", "election", "winner", "party", "votes", "margin", "runner_up"])
        seen = set()
        for r in sorted(allrows, key=lambda r: (r[1], -r[2])):
            if tuple(r) not in seen: seen.add(tuple(r)); w.writerow(r)
    return {"seats": len(P), "districts": len(D)}

# ---------------------------------------------------------------- assembly elections, every state
AESRC = [("ECI statistical reports of state assembly elections, compiled by Sameer Umralkar (MIT licence)", "https://github.com/sameerumralkar/india-lok-sabha-results")]
def aename(st, y, p):
    n = AEH["names"].get(f"{st}|{y}|{p}", p)
    if n == p: n = RULES["by_party"].get(p, p)
    n = RULES["party_names"].get(n, n); n = re.sub("'S\\b", "'s", n); n = n.replace("Janta Party", "Janata Party").replace("Bhartiya", "Bharatiya").replace(" Of ", " of ")
    return "Independents" if n in ("Independent", "Independents") else "Manipur Peoples Party" if p == "MPP" and st == "Manipur" else n
def aetable(st, cap=5):
    tr = ""
    for y, n, el, tu, w, m in AEH["states"].get(st, []):
        first = w[0][1]; lead = [z for z in w if z[1] == first]; rest = w[len(lead):]
        a = " and ".join(E(aename(st, y, p)) for p, _ in lead); b = ", ".join(f"{E(ab(p)) if p != 'IND' else 'Independents'} {k}" for p, k in rest[:cap]); r = sum(k for _, k in rest[cap:])
        tr += f'<tr><td class="yr">{y}</td><td><b>{a}</b><small>{first}{" each" if len(lead) > 1 else ""} of {n} seats</small></td><td>{b}{f", others {r}" if r else ""}{f"<small>{plural(m, 'seat')} missing in the ECI file</small>" if m else ""}</td><td class="n hide-s">{f"{tu:.1f}%" if tu else "–"}</td></tr>'
    return f'<div class="tw2"><table class="dt"><thead><tr><th>Year</th><th>Largest party</th><th>Other seats won</th><th class="n hide-s">Turnout</th></tr></thead><tbody>{tr}</tbody></table></div>' if tr else ""
def aenote(st):
    nd = AEH["no_data"].get(st, []); o = "Seats are as won on result day." 
    return o + (f" The Election Commission's report for {listing(map(str, nd))} is a scanned image we could not read, so that election is missing here." if nd else "")
def latesttable(live):
    tr = ""
    for s in sorted(STATES, key=lambda s: s["name"]):
        v = AEH["states"].get(s["name"])
        if not v: continue
        y, n, el, tu, w, m = v[0]; rest = ", ".join(f"{E(ab(p)) if p != 'IND' else 'Independents'} {k}" for p, k in w[1:4]); r = n - sum(k for _, k in w[:4])
        tr += f'<tr><td><a href="{AEU}#{s["slug"]}"><b>{E(s["name"])}</b></a><small>{y}, {n} seats</small></td><td><span class="pt" style="background:{COL.get(w[0][0], "#9AA6BA")}"></span>{E(aename(s["name"], y, w[0][0]))}<small>{w[0][1]} seats</small></td><td class="hide-s">{rest}{f", others {r}" if r else ""}</td><td class="n hide-s">{f"{tu:.1f}%" if tu else "–"}</td></tr>'
    return f'<div class="tw2"><table class="dt"><thead><tr><th>State and year</th><th>Largest party</th><th class="hide-s">Next parties</th><th class="n hide-s">Turnout</th></tr></thead><tbody>{tr}</tbody></table></div>'
def build_assembly_elections(live):
    global VER, STSRC
    VER = CITYDAY; STSRC = []; A = AEH["states"]; n = sum(map(len, A.values())); first = min(z[0] for v in A.values() for z in v)
    ds = "".join(f'<details id="{s["slug"]}"><summary>{E(s["name"])}<small>{len(A[s["name"]])} elections, latest {A[s["name"]][0][0]}: {E(aename(s["name"], A[s["name"]][0][0], A[s["name"]][0][4][0][0]))} {A[s["name"]][0][4][0][1]} of {A[s["name"]][0][1]}</small></summary>{aetable(s["name"])}<p class="sm" style="padding:12px 0">{aenote(s["name"])}' + (f' <a href="{BASE}{s["slug"]}/assembly/">See every seat in {E(s["name"])}</a>.' if s["name"] in MLAS else "") + "</p></details>" for s in sorted(STATES, key=lambda s: s["name"]) if s["name"] in A)
    body = f"""<section><p>India has {len(A)} elected state and union territory assemblies. This page shows who won how many seats in each of them, for {n} elections since {first}. It covers the states under their present names.</p></section>
<section><h2>Latest result in every state</h2>{latesttable(live)}</section>
<section><h2>Every election, state by state</h2><p>Open a state to see all its assembly elections.</p>{ds}</section>
{sources(AESRC + [("Wikipedia: 2024 Arunachal Pradesh election (ten seats won unopposed)", "https://en.wikipedia.org/wiki/2024_Arunachal_Pradesh_Legislative_Assembly_election")])}
<script>(function(){{function o(){{var e=location.hash&&document.getElementById(location.hash.slice(1));if(e&&e.tagName==='DETAILS'){{e.open=true;e.scrollIntoView()}}}}o();window.addEventListener('hashchange',o)}})()</script>"""
    page(AEU, "State Assembly Elections in India: Results Since 1951", f"Seats won by each party in {n} state assembly elections since {first}, for all {len(A)} assemblies, from Election Commission reports.", "Directory", "State assembly elections", "Who won how many seats, in every state, since 1951.", body, [("Assembly elections", AEU)], [], "cover.jpg", True)

# ---------------------------------------------------------------- assembly seats of one state
def build_assembly(st, S, A, P, D, U, AU, K, N, zoom, pn):
    global VER
    keep, VER = VER, A["verified"]; Y = A["years"][0]; md = S["map_districts"]; asrc = [tuple(v) for v in A["sources"]]
    eci = [("ECI statistical reports of assembly elections, compiled by Sameer Umralkar (MIT licence)", "https://github.com/sameerumralkar/india-lok-sabha-results")]
    def ap(y, c):
        n = A["party_fix"].get(f"{y}|{c}", [None])[0] or RULES["by_party"].get(c) or A["names"].get(f"{y}|{c}") or pany(c)
        n = re.sub(r"\((\w)", lambda m: "(" + m[1].upper(), RULES["party_names"].get(n, n).replace("’", "'")); n = re.sub("'S\\b", "'s", n).replace(" Of ", " of ")
        return n.replace("Janta Party", "Janata Party").replace("Bhartiya", "Bharatiya")
    L = {"SC": "reserved for Scheduled Castes", "ST": "reserved for Scheduled Tribes", "": "a general seat"}
    segs = sorted(S["segments"], key=lambda s: s["no"]); csvrows = []
    for s in segs:
        c = A["changes"].get(str(s["no"]), {}); h = A["seats"][str(s["no"])]
        s["won"] = MLAS[K]["names"][str(s["no"])]
        s["code"] = c.get("party", h[0][2]); s["vac"] = c.get("vacant"); s["mla"] = "Vacant" if s["vac"] else c.get("mla", s["won"]); s["ch"] = c
    for s in segs:
        c, h = s["ch"], A["seats"][str(s["no"])]; y, _, w, v, sh, un, ru, el, tu = h[0]; opp = ru and not un
        FIND.append(["A", K, s["no"], s["name"], slug(s["name"]), D[s["district"]]["name"] if s["district"] else "", P[s["pc"]]["name"], s["res"], s["mla"], "" if s["vac"] else fcode(Y, s["code"]), fflag(c, c.get("mla"), w),
                     y, s["won"], fcode(y, w), v if opp else 0, sh if opp else 0, v - ru[2] if opp else None, nice(ru[0]) if opp else "", fcode(y, ru[1]) if opp else "", tu or None, el or None, [[x[0], fcode(x[0], x[2])] for x in h if x[0] >= 2007][:4]])
        for x in h[:4]: FNAME.setdefault(fcode(x[0], x[2]), ap(x[0], x[2]))
        for z in [s["code"]] + ([ru[1]] if opp else []): FNAME.setdefault(fcode(y, z), ap(Y, z))
    f_ = DATA / f"candidates_{st['slug']}.json"; CA = json.loads(f_.read_text()) if f_.exists() else None; cancsv = []
    if CA: assert CA["year"] == Y; eci += [(f"ECI: {N} legislative assembly election {Y}, statistical report", CA["source"][0])]
    def fullname(c):
        """Name of a candidate's party. Unknown small parties keep ECI's code: never guess."""
        n = A["names"].get(f"{Y}|{c}"); n = MINOR[c] if c == "CPIM" else ap(Y, c) if (n and n != c) or c in RULES["by_party"] else MINOR.get(c, c)
        if n == c and " " not in n: codeonly.add(c)
        return n.title().replace(" Of ", " of ") if n.upper() == n and " " in n else n
    codeonly = set()
    def everyone(s):
        """All candidates of the last general election, with votes. Name, party and votes only."""
        if not CA: return ""
        q = CA["seats"][str(s["no"])]; tot = sum(x[2] for x in q["c"]); tr = []
        for i, (w, c, v) in enumerate(q["c"]):
            who = s["won"] if i == 0 else nice(w); tr.append(f'<tr><td class="n">{i + 1}</td><td><b>{E(who)}</b><small>{E(fullname(c))}</small></td><td class="n">{inr(v)}<small>{v / tot * 100:.1f}%</small></td></tr>' if tot else f'<tr><td class="n">1</td><td><b>{E(who)}</b><small>{E(fullname(c))}</small></td><td class="n">Unopposed</td></tr>')
            cancsv.append([N, s["no"], s["name"], Y, i + 1, who, fullname(c), v, f"{v / tot * 100:.2f}" if tot else ""])
        if q["nota"] is not None: cancsv.append([N, s["no"], s["name"], Y, "", "None of the above (NOTA)", "", q["nota"], ""])
        hd = '<thead><tr><th class="n">Place</th><th>Candidate and party</th><th class="n">Votes</th></tr></thead>'; cut = 6 if len(tr) > 8 else len(tr)
        more = f'<details><summary>Show the other {len(tr) - cut} candidates</summary><div class="tw2"><table class="dt">{hd}<tbody>{"".join(tr[cut:])}</tbody></table></div></details>' if tr[cut:] else ""
        nt = f" Another {inr(q['nota'])} {'voter' if q['nota'] == 1 else 'voters'} chose \"none of the above\" (NOTA)." if q["nota"] else ""
        return f'<section id="candidates"><h2>Everyone who stood in {Y}</h2><p>{plural(len(tr), "candidate")} stood for this seat in the {Y} general election.{nt}</p><div class="tw2"><table class="dt">{hd}<tbody>{"".join(tr[:cut])}</tbody></table></div>{more}<p class="sm">Percentages are shares of the votes given to candidates, without NOTA.{" A party shown only by a short code has no full name in the election report we used." if any(fullname(x[1]) in codeonly for x in q["c"]) else ""}{" This list is from the general election, not the later by-election." if s["ch"].get("mla") else ""}</p></section>'
    tag = lambda s: "Vacant" if s["vac"] else f"{ab(s['code'])} · {s['mla']}"
    for s in segs:
        no, nm = s["no"], s["name"]; h = A["seats"][str(no)]; d = D.get(s["district"]); p = P[s["pc"]]; top = h[0]; opp = top[6] and not top[5]; c = s["ch"]; first = h[-1][0]
        tr = ""
        byr = A.get("byes", {}).get(str(no)) or ([[c.get("poll") or re.search(r"\d{4}", c["elected"])[0], c["mla"], c["party"], c.get("runner", ""), c.get("rparty", ""), c.get("margin")]] if c.get("mla") else [])
        for y, w, pc_, r_, rp, mg in reversed(byr):
            tr += f'<tr><td class="yr">{y}<br><span class="bye">By-election</span></td><td><b>{E(w)}</b><small>{E(ap(Y, pc_))}</small></td><td>{f"{inr(mg)} votes" if mg else "Margin not listed"}<small>{f"{E(r_)} ({E(ab(rp))})" if r_ else ""}</small></td></tr>'; csvrows.append([N, no, nm, y, w, ap(Y, pc_) + " (by-election)", "", mg or "", r_])
        for y, w, code, v, sh, un, r, el, tu in h:
            who = s["won"] if y == Y else nice(w); g = "Elected unopposed" if un or not r else f"{inr(v - r[2])} votes"; ru = f"{E(nice(r[0]))} ({E(ab(r[1]))})" if r and not un else ""
            tr += f'<tr><td class="yr">{y}</td><td><b>{E(who)}</b><small>{E(ap(y, code))}' + (f" · {inr(v)} votes ({sh:.1f}%)" if v else "") + f"</small></td><td>{g}<small>{ru}</small></td></tr>"
            csvrows.append([N, no, nm, y, who, ap(y, code), v, "" if un or not r else v - r[2], nice(r[0]) if r else ""])
        gone = [str(y) for y in A["years"] if y > first and y not in {x[0] for x in h}]
        facts = ([("Vacant since", s["vac"])] if s["vac"] else [("Elected", A.get("seat_days", {}).get(str(no), A["result_day"]))]) + ([("Margin", f"{inr(top[3] - top[6][2])} votes"), ("Vote share", f"{top[4]:.1f}%"), ("Turnout", f"{top[8]:.1f}%")] if opp else [("Margin", "Elected unopposed")]) * (not s["vac"] and not c.get("mla"))
        if c.get("mla"): facts = [("Elected", c["elected"])] + [("Margin", f"{inr(c.get('margin') or 0)} votes")] * bool(c.get("margin"))
        wins = Counter(ap(x[0], x[2]) for x in h).most_common(2); tie = len(wins) > 1 and wins[0][1] == wins[1][1]
        most = "" if tie or wins[0][1] < 3 or wins[0][0] == "Independent" else f" The {E(wins[0][0])} has won most often: {wins[0][1]} of {len(h)}."
        if d and str(d["code"]) in md["shapes"]: vb, inner = zoom(md, [d["code"]], [d["code"]], [n for n in S["near_districts"].get(str(d["code"]), []) if n in D and str(n) in md["shapes"]], lambda i: (D[i]["url"], D[i]["name"] + " district", listing(P[q]["name"] for q in D[i]["pcs"])), "#F9C309")
        ma = S.get("map_ac"); mhead, mnote = "Its district", E(A.get("no_map", ""))
        if ma and str(no) not in ma["shapes"]: ma = None; mnote = "The open outline file has no shape for this seat, so the map shows its district."
        if ma:
            by_no = {q["no"]: q for q in segs}; b = ma["shapes"][str(no)]["b"]; w_ = max(b[2] - b[0], b[3] - b[1]) * .8 + 6
            nr = [int(i) for i, z in ma["shapes"].items() if int(i) != no and z["b"][0] < b[2] + w_ and z["b"][2] > b[0] - w_ and z["b"][1] < b[3] + w_ and z["b"][3] > b[1] - w_]
            vb, inner = zoom(ma, [no], [no], nr, lambda i: (by_no[i]["url"], by_no[i]["name"], tag(by_no[i])), "#F9C309"); mhead, mnote = "Where it is", ""
        hasmap = ma or (d and str(d["code"]) in md["shapes"])
        sib = [q for q in (d or p)["segs"] if q["no"] != no][:60] or [q for q in p["segs"] if q["no"] != no][:12]
        wonby = f"{E(s['won'])}, " + ("an independent," if top[2] == "IND" else f"of the {E(ap(Y, top[2]))},")
        body = f"""<section><div class="mp"><div class="who"><span class="caption-5 muted">Member of the Legislative Assembly (MLA)</span><b>{E(s['mla'])}</b>{"" if s["vac"] else f"""<!--same:A|{K}|{no}--><span class="pty">{sym(s['code'], 44)}{E(ap(Y, s['code']))}</span>"""}</div><dl>{"".join(f"<div><dt>{a}</dt><dd>{E(b)}</dd></div>" for a, b in facts)}</dl></div>{f'<div class="note"><p>{E(c["note"])}</p></div>' if c.get("note") else ""}
<p>{E(nm)} is assembly seat number {no} of the {len(segs)} in <a href="{AU}">{E(N)}</a>. It is {L[s['res']]}. {wonby} won it in {top[0]} {f"with {inr(top[3])} votes, ahead of {E(nice(top[6][0]))} ({E(ap(Y, top[6][1]))})" if opp else "without a contest, because no other candidate was left in the race"}.{f" The seat had {inr(top[7])} registered voters." if top[7] else ""} It {f"""is in <a href="{d['url']}">{E(d['name'])} district</a> and""" if d else E(A.get("no_district", "")) + " It"} is part of the <a href="{p['url']}">{E(p['name'])}</a> Lok Sabha seat, whose MP is {E(p['mp'])}{"" if p["vacant"] else f" ({E(ab(p['party']))})"}.</p></section>
<div class="two"><section><h2>Every winner since {first}</h2><p>{plural(len(h), "general election")}.{most}</p><div class="tw2"><table class="dt"><thead><tr><th>Year</th><th>Winner</th><th>Margin over runner-up</th></tr></thead><tbody>{tr}</tbody></table></div><p class="sm">{E(A["bye_note"])} {E(A["start_note"]) if A.get("start_note") else f"The list starts in {first} because that was the first assembly election on today's seat boundaries."} Older names are spelled the way the Election Commission printed them.{f" The Election Commission's report has no detailed result for this seat in {listing(gone)}." if gone else ""}</p></section>
{f"""<section><h2>{mhead}</h2><div class="mapbox"><svg {vb} role="group" aria-label="Map of {E(nm) if ma else E(d['name']) + ' district'}">{inner}</svg><div class="read" aria-live="polite">{"Tap a neighbouring seat to see its MLA" if ma else "Tap a district to open its page"}</div></div>{f'<p class="sm">{mnote}</p>' if mnote else ""}</section>""" if hasmap else ""}</div>
{everyone(s)}
<section><h2>{"Other assembly seats in " + E(d['name']) + " district" if d and len(d["segs"]) > 1 else "Other assembly seats in " + E(p["name"])}</h2><ul class="links">{"".join(link(q, tag(q)) for q in sib)}</ul></section>
{sources(asrc + eci)}"""
        ld = {"@context": "https://schema.org", "@type": "AdministrativeArea", "name": f"{nm} assembly constituency", "url": SITE + s["url"], "identifier": f"{N} assembly {no}", "containedInPlace": [{"@type": "AdministrativeArea", "name": f"{p['name']} Lok Sabha constituency", "url": SITE + p["url"]}, {"@type": "State", "name": N, "url": SITE + U}]}
        page(s["url"], f"{nm} Assembly Seat, {N}: MLA and Past Winners", f"{nm} assembly seat, {N}: {'seat vacant' if s['vac'] else f'current MLA {s["mla"]} ({ab(s["code"])})'}, every winner since {first} with votes and margins, its district and Lok Sabha seat.",
             f"Assembly seat · {N}", f"{nm} assembly seat", f"Current MLA and every winner since {first}.", body, [(N, U), ("Assembly", AU), (nm, s["url"])], [ld], f"{st['slug']}/cover.jpg", True)
    now = Counter("vacant" if s["vac"] else s["code"] for s in segs); then = Counter(A["seats"][str(s["no"])][0][2] for s in segs)
    dot = lambda q: "#DAD5C7" if q == "vacant" else COL.get(q, "#9AA6BA")
    tally = "".join(f'<tr><td><span class="pt" style="background:{dot(q)}"></span>{sym(q)}<b>{"Vacant" if q == "vacant" else E(ap(Y, q))}</b></td><td class="n">{then.get(q, 0) or "–"}</td><td class="n">{now.get(q, 0) or "–"}</td></tr>' for q in sorted(set(now) | set(then), key=lambda q: (q == "vacant", -now[q], -then[q], q)))
    rows = "".join(f'<tr data-q="{E((s["name"] + " " + s["mla"] + " " + (D[s["district"]]["name"] if s["district"] else "")).lower())}"><td class="n hide-s">{s["no"]}</td><td><a href="{s["url"]}"><b>{E(s["name"])}</b></a>{f" ({s['res']})" if s["res"] else ""}<small>{E(D[s["district"]]["name"]) if s["district"] else ""}</small></td><td><span class="pt" style="background:{dot("vacant" if s["vac"] else s["code"])}"></span>{E(s["mla"])}<small>{"" if s["vac"] else sym(s["code"]) + E(ap(Y, s["code"]))}</small></td><td class="n hide-s">{(lambda h: "Unopposed" if h[5] or not h[6] else inr(h[3] - h[6][2]))(A["seats"][str(s["no"])][0])}</td></tr>' for s in segs)
    r = Counter(s["res"] for s in segs); vac = [s for s in segs if s["vac"]]
    amap = ""
    if S.get("map_ac"):
        sv_, key_ = acmap(S, A, D, P, N, S["map_seats"], md, "am", False)
        amap = f'<section><h2>Assembly map of {E(N)}</h2><div class="mapbox">{sv_}<div class="read" aria-live="polite">Tap a seat to see its MLA</div><div class="key">{key_}</div></div><p class="sm">Colours show the party of the sitting MLA as of {day(VER)}. Dark lines mark Lok Sabha seats.{E(acgap(S))}</p></section>'
    p_party = f"""<section><h2>Seats by party</h2><div class="tw2"><table class="dt"><thead><tr><th>Party</th><th class="n">Won in {Y}</th><th class="n">Now</th></tr></thead><tbody>{tally}</tbody></table></div><p class="sm">"Now" is as of {day(VER)}. A change of party counts only when it is confirmed by the assembly or by both our sources. Each seat's page has the details.</p></section>"""
    p_seats = f"""<section id="seats"><h2>All {len(segs)} seats and MLAs</h2><label class="fld" style="max-width:420px"><span class="body-6 muted">Find a seat, MLA or district</span><input class="in" id="q" type="search" placeholder="Type a name" autocomplete="off"></label><div class="tw2"><table class="dt"><thead><tr><th class="n hide-s">No.</th><th>Seat and district</th><th>MLA and party</th><th class="n hide-s">{Y} margin</th></tr></thead><tbody>{rows}</tbody></table></div></section>"""
    p_data = f"""<section><h2>Get the data</h2><p><a href="{FINDU}#s={st["slug"]}">Open {E(N)} in the seat finder</a> to filter by party, margin or district and compare seats.</p><p><a href="{AU}assembly-winners.csv" download>Download every winner since {A['years'][-1]} as a spreadsheet file (CSV)</a>. Please credit the Election Commission of India and SAPTANGA Labs.</p>{f'<p><a href="{AU}candidates-{Y}.csv" download>Download every candidate of {Y} with votes (CSV)</a>: {inr(sum(len(q["c"]) for q in CA["seats"].values()))} people in {len(segs)} seats.</p>' if CA else ""}</section>"""
    p_hist = f'<section><h2>Every assembly election in {E(N)}</h2>{aetable(K)}<p class="sm">{aenote(K)}</p></section>'
    body = f"""<section><p>The {E(A['assembly'])} has {len(segs)} seats. {("Of these, " + listing([f"{'one is' if r[z] == 1 else f'{r[z]} are'} reserved for Scheduled {w}" for z, w in (("SC", "Castes"), ("ST", "Tribes")) if r[z]]) + ".") if r['SC'] or r['ST'] else "None of them is reserved."}{" " + E(A["extra"]) if A.get("extra") else ""} The last general election was in {Y}.{f" {len(vac)} seats are vacant today: " + listing(f'<a href="{s["url"]}">{E(s["name"])}</a>' for s in vac) + "." if len(vac) > 1 else ""}</p></section>
{amap}
{panels([("seats-mlas", "Seats and MLAs", p_seats), ("party", "Seats by party", p_party), ("elections", "Every election", p_hist), ("data", "Get the data", p_data)])}
{sources(asrc + eci)}"""
    il = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Assembly seats in {N}", "numberOfItems": len(segs), "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": s["name"], "url": SITE + s["url"]} for i, s in enumerate(segs)]}
    page(AU, f"{N} Assembly Seats: All {len(segs)} MLAs and Past Winners", f"{N} Legislative Assembly: all {len(segs)} seats with the current MLA, party, {Y} margin, district and every winner since {A['years'][-1]}.", f"Assembly · {N}", f"{N} assembly seats", f"All {len(segs)} seats, their MLAs and past winners.", body, [(N, U), ("Assembly", AU)], [il], f"{st['slug']}/cover.jpg", True)
    with open(OUT / st["slug"] / "assembly/assembly-winners.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["state", "seat_no", "seat", "year", "winner", "party", "votes", "margin", "runner_up"]); w.writerows(csvrows)
    if CA:
        with open(OUT / st["slug"] / f"assembly/candidates-{Y}.csv", "w", newline="") as f:
            w = csv.writer(f); w.writerow(["state", "seat_no", "seat", "year", "place", "candidate", "party", "votes", "share_pct"]); w.writerows(cancsv)
    print(N, "assembly:", dict(now)); VER = keep

# ---------------------------------------------------------------- municipal corporations
def build_cities(live):
    global VER, STSRC
    VER = CITYDAY; STSRC = []; nm = {s["slug"]: s["name"].replace("The Dadra", "Dadra") for s in STATES}; by = defaultdict(list)
    for c in CITY: by[c["state"]].append(c)
    dn = {}
    for sl in live:
        for d in J(f"state_{sl}.json")["districts"]: n = RULES["district_names"].get(str(d["code"]), d["name"]); dn[d["code"]] = f'<a href="{BASE}{sl}/{slug(n)}-district/">{E(n)}</a>'
    order = sorted(by, key=lambda s: nm[s]); rows = ""; ids = {s["slug"]: str(s["lgd"]) for s in STATES}
    att = lambda c: f' data-s="{E(nm[c["state"]])}" data-m="{E(c["name"])}" data-p="{c.get("pop") or -1}" data-a="{c.get("area") or -1}" data-w="{c.get("wards") or -1}"'
    for s in order:
        head = f'<a href="{BASE}{s}/#cities">{E(nm[s])}</a>' if s in live else E(nm[s])
        rows += f'<tr class="gh" id="{s}" data-q="{E(" ".join([nm[s]] + [c["name"] for c in by[s]]).lower())}"><td colspan="4" style="background:#F1EEE6"><b>{head}</b> ({len(by[s])})</td></tr>'
        for c in by[s]: rows += f'<tr id="{cid(c)}" data-q="{E((c["name"] + " " + nm[s]).lower())}"{att(c)}><td><b>{E(c["name"])}</b><small>{" and ".join(dn.get(x) or E(RULES["district_names"].get(str(x), DNAME[x])) for x in c["districts"]) or "All districts" if s == "delhi" else " and ".join(dn.get(x) or E(RULES["district_names"].get(str(x), DNAME[x])) for x in c["districts"]) or "Hyderabad area"}, {E(nm[s])}</small></td><td class="n">{inr(c["pop"]) if c.get("pop") else "–"}</td><td class="n">{area(c)}</td><td class="n">{c.get("wards") or "–"}</td></tr>'
    big = sorted(order, key=lambda s: -len(by[s]))[:3]
    zopt = "".join(f'<option value="{" ".join(f"{v:g}" for v in INDIA["shapes"][ids[s]]["b"])}">{E(nm[s])}</option>' for s in order)
    pb = max(CITY, key=lambda c: c.get("pop") or 0); ab_ = max(CITY, key=lambda c: c.get("area") or 0); np, na, nw = (sum(bool(c.get(k)) for c in CITY) for k in ("pop", "area", "wards"))
    labels = ""; done = set()
    for c in sorted(CITY, key=lambda c: -(c.get("pop") or (9e6 if c.get("shared") else 0))):
        n = c.get("shared") or c["name"].replace(" (Brihanmumbai)", "").replace(" (S.A.S. Nagar)", "")
        if (n, c["state"]) in done: continue
        done.add((n, c["state"])); labels += f'<text x="{c["xy"][0]:g}" y="{c["xy"][1]:g}">{E(n)}</text>'
    ring = [c["name"] for c in CITY if not c.get("d") and not c.get("shared")]
    none = [nm[s["slug"]] for s in sorted(STATES, key=lambda s: nm[s["slug"]]) if s["slug"] not in by]
    body = f"""<section><p>A municipal corporation is the elected council that runs a big city. India has {len(CITY)} of them, in {len(by)} states and union territories. {E(nm[big[0]])} has the most ({len(by[big[0]])}), then {E(nm[big[1]])} ({len(by[big[1]])}) and {E(nm[big[2]])} ({len(by[big[2]])}).</p></section>
<section><h2>Map of municipal corporations</h2><div class="mapbox"><div class="ctl"><label>Zoom to<select id="zs"><option value="">All of India</option>{zopt}</select></label><label>Colour by<select id="cb"><option value="p">Population</option><option value="a">Area</option><option value="w">Wards</option></select></label><button type="button" id="zi" aria-label="Zoom in">+</button><button type="button" id="zo" aria-label="Zoom out">−</button></div>
<svg id="cm" viewBox="-6 -6 {INDIA['w'] + 12} {INDIA['h'] + 12:g}" role="group" aria-label="Municipal corporations of India">{indiacities()}<g class="lb" id="lb" hidden>{labels}</g></svg><div class="read" aria-live="polite">Pick a state, or tap a shaded district</div>{"".join(f'<div class="key" data-ck="{k}"{" hidden" if k != "p" else ""}>{ckey(k)}</div>' for k in "paw")}</div><p class="sm">{CNOTE} Each dark shape is the real outline of the city. Small rings mark {len(ring)} cities with no open outline yet: {E(listing(ring))}. Boundaries follow the Survey of India; districts created very recently are not drawn yet.</p></section>
<section id="list"><h2>All {len(CITY)} corporations</h2><p>By population, {E(pb["name"])} is the largest, with {inr(pb["pop"])} people in 2011. By mapped area, {E(ab_["name"])} is the largest, with {inr(ab_["area"])} sq km.</p><div class="ctl"><label>Find a city or state<input class="in" id="q" type="search" placeholder="Type a name" autocomplete="off"></label><label>Sort by<select id="so"><option value="s">State</option><option value="m">Name</option><option value="p">Population, largest first</option><option value="a">Area, largest first</option><option value="w">Wards, most first</option></select></label></div><div class="tw2"><table class="dt" id="ct"><thead><tr><th>Corporation</th><th class="n">People, 2011</th><th class="n">Area, sq km</th><th class="n">Wards</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="sm">People: Census 2011, inside the city limits of that time ({np} cities). Area: measured from the outline on the map ({na} cities). Many cities have grown since, so their limits today can be bigger. Wards: shown only where two sources agree ({nw} cities). A dash means we have no figure we trust. Bengaluru and Hyderabad were each split into several corporations after these outlines and the census, so their parts have no separate figures.</p>
<p class="sm">No municipal corporation is listed for {E(listing(none))}.</p></section>
<section><h2>About this list</h2><p>The list starts from the government's Local Government Directory. We corrected it where it is out of date: the three Delhi corporations are now one, three corporations near Hyderabad became part of Greater Hyderabad in December 2025, and nine newer corporations are added. Mayors and parties are being added state by state, once each one is confirmed in two places. {"Open now: " + listing(f'<a href="{BASE}{s["slug"]}/#cities">{E(s["name"])}</a>' for s in STATES if s["name"] in MAYORS) + "."}</p></section>
{sources(CITYSRC + CITYSRC2)}
{CITYJS}"""
    il = {"@context": "https://schema.org", "@type": "ItemList", "name": "Municipal corporations of India", "numberOfItems": len(CITY), "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": f'{c["name"]}, {nm[c["state"]]}'} for i, c in enumerate(CITY)]}
    page(MUNI, f"Municipal Corporations in India: Map and List of All {len(CITY)}", f"Map and full list of India's {len(CITY)} municipal corporations by state, with the district each city is in and official sources.", "Directory", "Municipal corporations of India", f"All {len(CITY)} on one map, listed by state and district.", body, [("Municipal corporations", MUNI)], [il], "cover.jpg", True)

# ---------------------------------------------------------------- seat finder
FIND, FNAME = [], {}   # one row per seat, filled while the states are built
FCOLS = "h s no name u district ls res member party flag year winner wparty votes share margin runner rparty turnout electors hist".split()
def fcode(y, c):
    """One code for a party that ECI's files list under two codes or that was only renamed."""
    return {"AIADMK": "ADMK", "CPIM": "CPM", "TRS": "BHRS"}.get(c) or ("NPEP" if c == "NPP" and y >= 2013 else c)
def fflag(ch, by, elected): return "v" if ch.get("vacant") else "b" if by else "p" if ch.get("party", elected) != elected else ""
def build_finder(live):
    global VER, STSRC
    STSRC = []; VER = min([MPS[s["name"]]["verified"] for s in STATES] + [v["verified"] for v in MLAS.values() if isinstance(v, dict)])
    due = {q["slug"] for q in J("queue.json")["stage1_lok_sabha_and_districts"] if "2027" in q["next_assembly_election"]}
    nm = lambda s: s["name"].replace("The Dadra", "Dadra"); sts = sorted((s for s in STATES if s["slug"] in live), key=nm); ix = {s["name"]: i for i, s in enumerate(sts)}
    rows = sorted([r[:1] + [ix[r[1]]] + r[2:] for r in FIND], key=lambda r: (r[0], r[1], r[2])); na, nl = (sum(r[0] == h for r in rows) for h in "AL")
    used = {r[i] for r in rows for i in (9, 13, 18)} | {z[1] for r in rows for z in r[21]}
    data = json.dumps({"alt": OLDN, "cols": FCOLS, "states": [{"name": nm(s), "slug": s["slug"], "due": s["slug"] in due} for s in sts], "parties": {c: [FNAME.get(c) or pany(c), ab(c)] for c in sorted(used - {""})}, "rows": rows}, ensure_ascii=False, separators=(",", ":"))
    d = OUT / "seat-finder"; d.mkdir(parents=True, exist_ok=True); (d / "seats.json").write_text(data)
    js = (HERE / "seat_finder.js").read_text(); (d / "finder.js").write_text(js); h = lambda t: hashlib.md5(t.encode()).hexdigest()[:8]
    sel = lambda i, l, o: f'<label>{l}<select id="f-{i}">' + "".join(f'<option value="{E(a)}">{E(b)}</option>' for a, b in o) + "</select></label>"
    chip = lambda l, o: f"<button type=\"button\" class=\"chip\" data-set='{json.dumps(o)}'>{l}</button>"
    body = f"""<section><p>Search all {inr(na)} assembly seats and {nl} Lok Sabha seats in one place. Filter by state, party, reservation or margin, compare seats side by side, and download the list for your own work.</p></section>
<p id="wait" class="sm" role="status" style="min-height: 100vh">Loading the seat list. This page needs JavaScript; without it, open a <a href="{BASE}">state page</a> instead.</p>
<div id="app" data-src="{FINDU}seats.json?v={h(data)}" hidden>
<section><h2>Quick searches</h2><div class="chips">{chip("Won by under 2%, states voting in 2027", {"s": "due", "m": "0-2"})}{chip("Party changed at the last election", {"w": "chg"})}{chip("Same party three times in a row", {"w": "3", "o": "M"})}{chip("Vacant assembly seats", {"k": "v", "o": "n"})}{chip("Lok Sabha seats won by under 2%", {"h": "L", "m": "0-2"})}{chip("Lowest turnout", {"o": "t"})}</div></section>
<section><h2>Find seats</h2><div class="ctl fnd">
{sel("h", "House", [("A", "Assembly (MLA)"), ("L", "Lok Sabha (MP)")])}
{sel("s", "State", [("", "All states"), ("due", "States voting in 2027")] + [(s["slug"], nm(s)) for s in sts])}
{sel("dt", "District", [("", "Pick one state first")])}
{sel("p", "Party", [("", "All parties")])}
{sel("as", "Show the party as", [("now", "Holding the seat now"), ("won", "Winner of the last election"), ("second", "Second in the last election")])}
{sel("m", "Winning margin", [("", "Any margin"), ("0-1", "Under 1% of votes"), ("0-2", "Under 2%"), ("0-5", "Under 5%"), ("5-10", "5% to 10%"), ("10-20", "10% to 20%"), ("20-101", "20% or more")])}
{sel("w", "Past winners", [("", "Any"), ("chg", "Party changed last time"), ("2", "Same party, last 2 or more"), ("3", "Same party, last 3 or more")])}
{sel("r", "Reservation", [("", "All seats"), ("G", "General"), ("SC", "Scheduled Castes (SC)"), ("ST", "Scheduled Tribes (ST)")])}
{sel("k", "Since the election", [("", "Any"), ("v", "Seat is vacant"), ("b", "By-election held"), ("p", "Member changed party")])}
{sel("o", "Sort by", [("m", "Smallest margin first"), ("M", "Largest margin first"), ("t", "Lowest turnout first"), ("T", "Highest turnout first"), ("e", "Most registered voters first"), ("n", "State and seat number")])}
<label>Name<input class="in" id="f-q" type="search" placeholder="Seat, person or district" autocomplete="off"></label></div>
<div class="note" id="sum" aria-live="polite"></div>
<div class="chips"><button type="button" class="chip" id="csv">Download this list (CSV)</button><button type="button" class="chip" id="cp">Copy link to this search</button><button type="button" class="chip" id="clr">Clear all filters</button></div>
<p class="sm" id="pmsg" aria-live="polite">Tick up to 4 seats to compare them side by side.</p>
<div class="tw2"><table class="dt fdt"><thead><tr><th scope="col"><span class="caption-5">Compare</span></th><th>Seat</th><th>Member now</th><th class="n">Margin, last election</th><th class="hide-s">Result then</th><th class="n hide-s">Turnout</th></tr></thead><tbody id="rows"></tbody></table></div>
<div class="chips"><button type="button" class="chip" id="more" hidden>Show 100 more</button></div></section>
<section id="cmp" hidden><h2>Compare seats</h2><div class="tw2"><table class="dt" id="ctab"></table></div><p class="sm">Source: Election Commission of India results, compiled in the SAPTANGA Political Directory (saptanga.com/insights/directory). Members last verified: {day(VER)}. Past results only, not a forecast.</p><div class="chips"><button type="button" class="chip" id="prt">Print or save as PDF</button><button type="button" class="chip" id="cclr">Clear comparison</button></div></section></div>
<section><h2>How to read these figures</h2><ul class="src">
<li><b>Margin, votes and turnout</b> are from the last general election to that house, not from later by-elections. The margin percentage is the lead over second place as a share of votes.</li>
<li><b>Member now</b> includes by-elections and party changes confirmed by the Speaker or the assembly. Open a seat to see its notes and sources.</li>
<li><b>Past winners</b> count general elections on today's boundaries only. Assam and Jammu and Kashmir have had one assembly and one Lok Sabha election on their present boundaries, so they do not appear in "party changed" or "same party" searches. For Gujarat we have the assembly elections of 2017 and 2022 only, because the 2012 report is a scanned image we could not read, so its seats never show three wins in a row. Wins by independents are left out of both searches.</li>
<li><b>Party splits:</b> the Shiv Sena and the Nationalist Congress Party each split after 2019. The Election Commission lists the two sides as separate parties, and so do we. Older wins stay with the original name.</li>
<li><b>States voting in 2027</b> are Goa, Gujarat, Himachal Pradesh, Manipur, Punjab, Uttar Pradesh and Uttarakhand, where assembly polls are due that year. The Election Commission sets the dates.</li>
<li>These are past results. They do not say who will win next time.</li></ul></section>
{sources([(f"ECI statistical reports of assembly elections, compiled by Sameer Umralkar (MIT licence)", "https://github.com/sameerumralkar/india-lok-sabha-results")])}
<script src="{FINDU}finder.js?v={h(js)}" defer></script>"""
    assert {s["slug"] for s in STATES if s["slug"] in due} == {"goa", "gujarat", "himachal-pradesh", "manipur", "punjab", "uttar-pradesh", "uttarakhand"}, "states voting in 2027 changed: update the text"
    ld = {"@context": "https://schema.org", "@type": "Dataset", "name": "Assembly and Lok Sabha seats of India: members, margins and past winners", "description": f"Current member, party, last result, margin and turnout for {inr(na)} assembly seats and {nl} Lok Sabha seats.", "url": SITE + FINDU, "creator": ORG, "dateModified": VER, "isAccessibleForFree": True}
    page(FINDU, "Seat Finder: Compare Assembly and Lok Sabha Seats in India", f"Filter {inr(na)} assembly and {nl} Lok Sabha seats by state, party, margin and turnout. Compare seats side by side and download the list free.", "Directory", "Seat finder", "For candidates, party workers, consultants and reporters: every seat, ready to filter, compare and download.", body, [("Seat finder", FINDU)], [ld], "cover.jpg", True)
    print("seat finder:", na, "assembly,", nl, "Lok Sabha"); return na, nl

# ---------------------------------------------------------------- people with the same name
def namesakes():
    """Nobody can sit for two seats, so two seats with one name are two people: say so on both pages."""
    same = defaultdict(list); url = lambda r: f"{BASE}{slugof[r[1]]}/{'assembly/' if r[0] == 'A' else ''}{r[4]}/"; slugof = {s["name"]: s["slug"] for s in STATES}
    for r in FIND:
        if r[10] != "v": same[re.sub(r"\W", "", re.sub(r"^(Dr|Shri|Smt|Prof|Adv)\b\.?", "", r[8]).lower())].append(r)
    n = 0
    for r in FIND:
        p = OUT / url(r)[len(BASE):] / "index.html"; t = p.read_text(); mark = f"<!--same:{r[0]}|{r[1]}|{r[2]}-->"
        o = [x for x in same.get(re.sub(r"\W", "", re.sub(r"^(Dr|Shri|Smt|Prof|Adv)\b\.?", "", r[8]).lower()), []) if x is not r] if r[10] != "v" else []
        assert t.count(mark) == (0 if r[0] == "A" and r[10] == "v" else 1), (r[:4], t.count(mark))
        who = listing(f'the {"MLA" if x[0] == "A" else "MP"} for <a href="{url(x)}">{E(x[3])}</a> ({E(x[1].replace("The Dadra", "Dadra"))}, {E(ab(x[9]))})' for x in o) if o else ""
        p.write_text(t.replace(mark, f'<span class="same">Not the same person as {who}, who {"has" if len(o) == 1 else "have"} the same name.</span>' if o else "")); n += bool(o)
    print("same-name notes:", n)

# ---------------------------------------------------------------- search on the India page
def build_search(live):
    slugof = {s["name"]: s["slug"] for s in STATES}; nm = lambda n: n.replace("The Dadra", "Dadra"); rows = []
    for s in STATES: rows.append([nm(s["name"]), 0, s["slug"] + "/", ""])
    for r in sorted(FIND, key=lambda r: r[0] != "L"): rows.append([r[3], 1 if r[0] == "L" else 2, f"{slugof[r[1]]}/{'assembly/' if r[0] == 'A' else ''}{r[4]}/", ", ".join(x for x in (r[8] + (f" ({ab(r[9])})" if r[9] else ""), nm(r[1])) if x)])
    for s in STATES:
        for d in J(f"state_{s['slug']}.json")["districts"]:
            n = RULES["district_names"].get(str(d["code"]), d["name"]); f = RULES["district_former"].get(s["name"], {}).get(str(d["code"]))
            rows.append([n, 3, f"{s['slug']}/{slug(n)}-district/", nm(s["name"]) + (f", earlier {f}" if f else "")])
    for c in CITY: rows.append([c["name"], 4, f"municipal-corporations/#{cid(c)}", next(nm(s["name"]) for s in STATES if s["slug"] == c["state"])])
    rows += house_search()
    data = json.dumps({"kinds": ["State or union territory", "Lok Sabha seat", "Assembly seat", "District", "City corporation", "Rajya Sabha member", "Union minister", "Chief Minister", "Governor or equivalent", "Member of the Legislative Council (MLC)"], "alt": OLDN, "rows": rows}, ensure_ascii=False, separators=(",", ":"))
    (OUT / "search.json").write_text(data); js = (HERE / "hub_search.js").read_text(); (OUT / "search.js").write_text(js); h = lambda t: hashlib.md5(t.encode()).hexdigest()[:8]
    print("search list:", len(rows)); return f"{BASE}search.json?v={h(data)}", f"{BASE}search.js?v={h(js)}"

# ---------------------------------------------------------------- party symbols
def build_symbols():
    global VER, STSRC
    VER = CITYDAY; STSRC = []
    rows = "".join(f'<tr id="{slug(c)}"><td>{sym(c, 56)}</td><td><b>{E(pany(c))}</b><small>{E(ab(c)) + " · " if ab(c) != pany(c) else ""}{E(s["symbol"])}</small><small>Picture: <a href="{E(s["src"])}" target="_blank" rel="noopener">{E(s["by"])}</a>, ' + (f'<a href="{E(s["lurl"])}" target="_blank" rel="noopener">{E(s["lic"])}</a>' if s["lurl"] else E(s["lic"])) + "</small></td></tr>" for c, s in sorted(SYMS.items(), key=lambda z: pany(z[0])))
    body = f"""<section><p>An election symbol is the picture printed next to a candidate's name on the voting machine. The Election Commission gives each recognised party its own symbol. This page lists the {len(SYMS)} party symbols used in this directory.</p><p>Symbols are shown only next to current members, because a party's symbol can change over time. Two parties can have the same symbol in different states.</p></section>
<section><h2>All symbols</h2><div class="tw2"><table class="dt"><thead><tr><th>Symbol</th><th>Party, symbol name and picture credit</th></tr></thead><tbody>{rows}</tbody></table></div></section>
<section><h2>What is left out</h2><p>The All India Trinamool Congress has no symbol here, because the Election Commission froze it on 17 September 2026 while it decides between two groups of the party. Independents have no fixed symbol. A few smaller parties are left out because we could not confirm the symbol or find a picture we may use.</p></section>
<section><h2>About the pictures</h2><p>The pictures are from Wikimedia Commons. We turned them to black and white and made them all one size, so that no party stands out. Each picture stays under the licence named beside it. The symbols belong to the Election Commission and the parties. Showing one here is not support for any party.</p></section>
{sources([("Chandigarh State Election Commission: symbols order listing national and state party symbols, November 2026", "https://chandigarh.gov.in/cadmin//uploads/1795430214_571cf49c5074127132b5.pdf")])}"""
    page(SYMU, "Party Symbols in India: Names, Pictures and Licences", f"Election symbols of {len(SYMS)} Indian parties with sitting MPs or MLAs, with the name of each symbol and picture credits.", "Directory", "Party symbols", "The election symbols used in this directory, and who made the pictures.", body, [("Party symbols", SYMU)], [], "cover.jpg", True)

# ---------------------------------------------------------------- Rajya Sabha, Union ministers, heads of states, Legislative Councils (data/houses.json)
HOU = J("houses.json"); RSD, MIN, HEADS, COU = HOU["rajya_sabha"], HOU["ministers"], HOU["heads"], HOU["councils"]
RSU, MINU, HEADU, COUU = BASE + "rajya-sabha/", BASE + "union-ministers/", BASE + "governors-chief-ministers/", BASE + "legislative-councils/"
SNAME = lambda n: n.replace("The Dadra", "Dadra"); SSLUG = {s["name"]: s["slug"] for s in STATES}
CTYPE = {"MLA": ("Elected by MLAs", "the state's MLAs"), "LOC": ("Local bodies", "members of local bodies, such as panchayats and city councils"), "GRA": ("Graduates", "registered graduates"), "TEA": ("Teachers", "registered teachers"), "NOM": ("Nominated", "nomination by the Governor")}
def pcell(c): return f'{sym(c)}{E(pany(c))}' if c else "No party"
def finder(label): return f'<label class="fld" style="max-width:420px"><span class="body-6 muted">{label}</span><input class="in" id="q" type="search" placeholder="Type a name" autocomplete="off"></label>'
def dtable(heads, rows): return f'<div class="tw2"><table class="dt"><thead><tr>{"".join(f"<th{c}>{h}</th>" for h, c in heads)}</tr></thead><tbody>{rows}</tbody></table></div>'
def tallytable(C, vac=0): return dtable([("Party", ""), ("Members", ' class="n"')], "".join(f'<tr><td>{pcell(c) if c else "Nominated, no party"}</td><td class="n">{n}</td></tr>' for c, n in C.most_common()) + (f'<tr><td>Not filled</td><td class="n">{vac}</td></tr>' if vac else ""))
def rs_of(N): return RSD["members"].get(N, []), RSD["vacant"].get(N, [])
def council_url(N): return f"{BASE}{SSLUG[N]}/legislative-council/"
def house_tab(N):
    """State page: Governor, Chief Minister, Rajya Sabha members and the Legislative Council."""
    h = HEADS["list"][N]; g = h["governor"]; m, v = rs_of(N); rows = f'<dt>{g[0]}</dt><dd><b>{E(g[1])}</b></dd>' + (f'<dt>Chief Minister</dt><dd><b>{E(h["cm"][0])}</b>, {E(pany(h["cm"][1]))}</dd>' if "cm" in h else "")
    o = f'<section id="leaders"><h2>{g[0]}{" and Chief Minister" if "cm" in h else ""}</h2><dl class="facts">{rows}</dl><p class="sm">Checked on {day(HEADS["verified"])}. See <a href="{HEADU}">all states</a>.</p></section>'
    if m or v:
        k = len(m) + len(v)
        o += f'<section id="rajya-sabha"><h2>Rajya Sabha</h2><p>{E(SNAME(N))} has {plural(k, "seat")} in the Rajya Sabha, the upper house of Parliament. {"Its member is" if k == 1 else "Its members are"} elected by the state\'s MLAs, not directly by voters.</p>' + dtable([("Member", ""), ("Party", "")], "".join(f'<tr><td><b>{E(n)}</b></td><td>{pcell(c)}</td></tr>' for n, c in m) + "".join(f'<tr><td><b>Vacant</b> since {x["since"]}<small>{E(x["note"])}</small></td><td>–</td></tr>' for x in v)) + f'<p class="sm">Checked on {day(RSD["verified"])}. See <a href="{RSU}">all Rajya Sabha members</a>.</p></section>'
    else: o += f'<section id="rajya-sabha"><h2>Rajya Sabha</h2><p>{E(SNAME(N))} has no seat in the Rajya Sabha.</p></section>'
    if N in COU["total"]:
        o += f'<section id="council"><h2>Legislative Council</h2><p>{E(N)} is one of {len(COU["total"])} states with a second house, the Legislative Council. It has {COU["total"][N]} seats. ' + (f'See <a href="{council_url(N)}"><b>all its members (MLCs)</b></a>.' if N in COU["live"] else "Its list of members (MLCs) is being checked and will be added here.") + "</p></section>"
    return o
def build_houses(live):
    global VER, STSRC
    STSRC = []; order = sorted(RSD["members"], key=SNAME)
    # Rajya Sabha
    VER = RSD["verified"]; C = Counter(c for v in RSD["members"].values() for _, c in v) + Counter(c for _, c in RSD["nominated"]); vac = sum(map(len, RSD["vacant"].values())); tot = sum(C.values()) + vac; el = tot - len(RSD["nominated"])
    rows = ""
    for N in order:
        m, v = rs_of(N)
        rows += f'<tr class="gh" id="{SSLUG[N]}" data-q="{E(" ".join([SNAME(N)] + [n for n, _ in m]).lower())}"><td colspan="2" style="background:#F1EEE6"><a href="{BASE}{SSLUG[N]}/"><b>{E(SNAME(N))}</b></a> ({plural(len(m) + len(v), "seat")})</td></tr>'
        rows += "".join(f'<tr data-q="{E(f"{n} {SNAME(N)} {pany(c)} {ab(c)}".lower())}"><td><b>{E(n)}</b></td><td>{pcell(c)}</td></tr>' for n, c in m) + "".join(f'<tr data-q="{E(SNAME(N).lower())} vacant"><td><b>Vacant</b> since {x["since"]}<small>{E(x["note"])}</small></td><td>–</td></tr>' for x in v)
    rows += f'<tr class="gh" id="nominated" data-q="{E(" ".join(["nominated"] + [n for n, _ in RSD["nominated"]]).lower())}"><td colspan="2" style="background:#F1EEE6"><b>Nominated by the President</b> ({len(RSD["nominated"])})</td></tr>' + "".join(f'<tr data-q="{E(n.lower())} nominated"><td><b>{E(n)}</b></td><td>{pcell(c) if c else "Nominated, no party"}</td></tr>' for n, c in RSD["nominated"])
    nos = [s["name"] for s in STATES if s["name"] not in RSD["members"]]
    body = f"""<section><p>The Rajya Sabha is the upper house of Parliament. It has {tot} members: {el} elected by the MLAs of the states, and {len(RSD["nominated"])} nominated by the President. {f"{plural(vac, 'seat')} {'is' if vac == 1 else 'are'} vacant." if vac else ""} Members serve for six years, and about a third of them retire every two years.</p>
<div class="tiles"><div class="stat"><b>{tot}</b><span class="body-6 muted">seats</span></div><div class="stat"><b>{el}</b><span class="body-6 muted">elected by MLAs</span></div><div class="stat"><b>{len(RSD["nominated"])}</b><span class="body-6 muted">nominated</span></div><div class="stat"><b>{len(order)}</b><span class="body-6 muted">states and territories with seats</span></div></div></section>
{panels([("members", "Members by state", f'<section><h2>All members, state by state</h2>{finder("Find a member, state or party")}{dtable([("Member", ""), ("Party", "")], rows)}<p class="sm">{E(listing(sorted(SNAME(n) for n in nos)))} have no seat in the Rajya Sabha.</p></section>'), ("parties", "Members by party", f'<section><h2>Members by party</h2>{tallytable(C, vac)}<p class="sm">Nominated members who have joined a party are counted with that party.</p></section>')])}
{sources([tuple(x) for x in RSD["sources"]])}"""
    page(RSU, "Rajya Sabha Members: All MPs by State and Party", f"All {tot} Rajya Sabha seats: every sitting member by state and party, the {len(RSD['nominated'])} nominated members and vacant seats, with sources.", "Parliament", "Rajya Sabha members", "Every member of the upper house, by state and party.", body, [("Rajya Sabha", RSU)], [{"@context": "https://schema.org", "@type": "ItemList", "name": "Members of the Rajya Sabha", "numberOfItems": sum(C.values())}], "cover.jpg", True)
    # Union ministers
    VER = MIN["verified"]; seat = {(r[1], str(r[2])): (r[3], f"{BASE}{SSLUG[r[1]]}/{r[4]}/", r[9]) for r in FIND if r[0] == "L"}; secs = ""
    for k, t, d in (("P", "Prime Minister", ""), ("C", "Cabinet Ministers", "Cabinet Ministers head the main ministries and sit in the Cabinet, which takes the biggest decisions."), ("I", "Ministers of State (Independent Charge)", "They run a smaller ministry on their own, without a Cabinet Minister above them."), ("S", "Ministers of State", "They help a Cabinet Minister in the ministries listed.")):
        rs = ""
        for m in (x for x in MIN["list"] if x["rank"] == k):
            if m["house"] == "L": nm, u, pc = seat[(m["state"], m["seat"])]; where = f'Lok Sabha, <a href="{u}">{E(nm)}</a>'
            else: pc = next(c for n, c in RSD["members"][m["state"]] if n == m["rs"]); where = f'Rajya Sabha, <a href="{RSU}#{SSLUG[m["state"]]}">{E(SNAME(m["state"]))}</a>'
            m["pc"] = pc; rs += f'<tr id="{slug(m["name"])}" data-q="{E((m["name"] + " " + m["portfolios"] + " " + pany(pc) + " " + ab(pc)).lower())}"><td><b>{E(m["name"])}</b><small>{sym(pc)}{E(pany(pc))}</small><small>{where}</small></td><td>{E(m["portfolios"])}</td></tr>'
        secs += f'<section><h2>{t}</h2>{f"<p>{d}</p>" if d else ""}{dtable([("Minister", ""), ("Ministries", "")], rs)}</section>'
    n = Counter(x["rank"] for x in MIN["list"]); pt = Counter(x["pc"] for x in MIN["list"])
    body = f"""<section><p>The Union Council of Ministers runs the Government of India. It has {len(MIN["list"])} members today: the Prime Minister, {n["C"]} Cabinet Ministers, {n["I"]} Ministers of State with independent charge and {n["S"]} Ministers of State. Every minister must be a member of the Lok Sabha or the Rajya Sabha, or become one within six months.</p>{finder("Find a minister or ministry")}</section>
{secs}
<section><h2>Ministers by party</h2>{tallytable(pt)}</section>
<section><h2>Recent changes</h2><p>{E(MIN["left"])}</p></section>
{sources([tuple(x) for x in MIN["sources"]])}"""
    page(MINU, "Union Ministers of India: Full List With Ministries", f"All {len(MIN['list'])} members of the Union Council of Ministers: ministries, rank, party and the seat each minister holds in Parliament, with sources.", "Government of India", "Union ministers", "Who runs which ministry, and which seat they hold in Parliament.", body, [("Union ministers", MINU)], [], "cover.jpg", True)
    # Governors and Chief Ministers
    VER = HEADS["verified"]; rows = ""
    for N in sorted(HEADS["list"], key=SNAME):
        h = HEADS["list"][N]; g = h["governor"]
        rows += f'<tr data-q="{E(" ".join([SNAME(N), g[1]] + ([h["cm"][0], pany(h["cm"][1])] if "cm" in h else [])).lower())}"><td><a href="{BASE}{SSLUG[N]}/"><b>{E(SNAME(N))}</b></a></td><td>' + (f'<b>{E(h["cm"][0])}</b><small>{sym(h["cm"][1])}{E(pany(h["cm"][1]))}</small>' if "cm" in h else "No assembly") + f'</td><td>{E(g[1])}{f"<small>{g[0]}</small>" if g[0] != "Governor" else ""}</td></tr>'
    cmc = Counter(h["cm"][1] for h in HEADS["list"].values() if "cm" in h)
    body = f"""<section><p>The Chief Minister leads a state's government. The Governor is the head of the state, appointed by the President. Union territories have a Lieutenant Governor or an Administrator instead. {sum(cmc.values())} states and union territories have an elected assembly and a Chief Minister.</p></section>
<section><h2>All states and union territories</h2>{finder("Find a state or a person")}{dtable([("State", ""), ("Chief Minister", ""), ("Governor or equivalent", "")], rows)}</section>
<section><h2>Chief Ministers by party</h2>{tallytable(cmc)}<p class="sm">This is the Chief Minister's own party. Many state governments are alliances of several parties.</p></section>
{sources([tuple(x) for x in HEADS["sources"]])}"""
    page(HEADU, "Chief Ministers and Governors of India: Full List", "Chief Minister, party and Governor of every state, and the Lieutenant Governor or Administrator of every union territory, with sources.", "States", "Chief Ministers and Governors", "Who leads each state and union territory today.", body, [("Chief Ministers and Governors", HEADU)], [], "cover.jpg", True)
    # Legislative Councils
    for N, c in COU["live"].items():
        VER = c["verified"]; T = COU["total"][N]; M = c["members"]; U = council_url(N); C = Counter(m["party"] for m in M); gap = T - len(M); secs = []
        for k, q in c["split"].items():
            mm = sorted((m for m in M if m["type"] == k), key=lambda m: (m.get("seat", ""), m["name"])); area = k in ("LOC", "GRA", "TEA")
            secs.append((f"t-{k.lower()}", CTYPE[k][0], f'<section><h2>{CTYPE[k][0]}: {plural(q, "seat")}</h2><p>{"These members are chosen by " + CTYPE[k][1] if k == "NOM" else "These members are elected by " + CTYPE[k][1]}.</p>' + dtable(([("Area", "")] if area else []) + [("Member", ""), ("Party", "")], "".join("<tr>" + (f'<td>{E(m["seat"])}</td>' if area else "") + f'<td><b>{E(m["name"])}</b>' + (f'<small>{E(m["note"])}</small>' if m.get("note") else "") + f'</td><td>{pcell(m["party"])}</td></tr>' for m in mm) + (f'<tr><td colspan="{3 if area else 2}">{plural(q - len(mm), "seat")} not filled</td></tr>' if q > len(mm) else "")) + "</section>"))
        secs.append(("party", "By party", f'<section><h2>Members by party</h2>{tallytable(C, gap)}</section>'))
        body = f"""<section><p>The {E(N)} Legislative Council is the upper house of the state. It has {T} seats{f", of which {len(M)} are filled" if gap else ", all filled"}. Members are called MLCs. They serve for six years, and the house is never fully dissolved.</p>{f'<div class="note"><p>{E(c["note"])}</p></div>' if c.get("note") else ""}
<p>An MLC does not represent an assembly or Lok Sabha seat. For those, see <a href="{BASE}{SSLUG[N]}/assembly/">the MLAs of {E(N)}</a>.</p></section>
{panels(secs)}
{sources([tuple(x) for x in c["sources"]])}"""
        page(U, f"{N} Legislative Council: All MLCs and Their Parties", f"All {len(M)} sitting members of the {N} Legislative Council (MLCs), by type of seat, area and party, {c.get('from', "from the council's own list")}.", f"Legislative Council · {N}", f"{N} Legislative Council", f"Every MLC, how they were chosen, and their party.", body, [(SNAME(N), f"{BASE}{SSLUG[N]}/"), ("Legislative Council", U)], [], f"{SSLUG[N]}/cover.jpg", True)
    VER = max(c["verified"] for c in COU["live"].values())
    rows = "".join(f'<tr><td>' + (f'<a href="{council_url(N)}"><b>{E(N)}</b></a>' if N in COU["live"] else f'<b>{E(N)}</b>') + f'</td><td class="n">{t}</td><td>{"All members listed" if N in COU["live"] else "Being checked"}</td></tr>' for N, t in COU["total"].items())
    body = f"""<section><p>Six states have two houses: the Legislative Assembly, elected directly by voters, and the Legislative Council. Members of the Council are called MLCs. They are elected by MLAs, local bodies, graduates and teachers, and some are nominated by the Governor.</p></section>
<section><h2>States with a Legislative Council</h2>{dtable([("State", ""), ("Seats", ' class="n"'), ("In this directory", "")], rows)}<p class="sm">We open a council's page only when its full list of members is confirmed. The others will follow.</p></section>
{sources([("PRS Legislative Research: how MLCs are elected", "https://prsindia.org/articles-by-prs-team/how-are-mlcs-elected-the-intricate-voting-system-explained"), ("Wikipedia: state legislative councils of India", "https://en.wikipedia.org/wiki/State_legislative_councils_of_India")])}"""
    page(COUU, "Legislative Councils in India: States, Seats and MLCs", f"The {len(COU['total'])} states with a Legislative Council, how many seats each has, and lists of members (MLCs).", "States", "Legislative Councils", "The second house in six states, and its members.", body, [("Legislative Councils", COUU)], [], "cover.jpg", True)
def house_search():
    r = [[n, 5, f"rajya-sabha/#{SSLUG[N]}", f"{ab(c)}, {SNAME(N)}"] for N, v in RSD["members"].items() for n, c in v] + [[n, 5, "rajya-sabha/#nominated", "nominated"] for n, _ in RSD["nominated"]]
    r += [[m["name"], 6, f"union-ministers/#{slug(m['name'])}", m["portfolios"].split(". Minister of State")[0]] for m in MIN["list"]]
    r += [[h["cm"][0], 7, "governors-chief-ministers/", SNAME(N)] for N, h in HEADS["list"].items() if "cm" in h] + [[h["governor"][1], 8, "governors-chief-ministers/", SNAME(N)] for N, h in HEADS["list"].items()]
    return r + [[m["name"], 9, f"{SSLUG[N]}/legislative-council/", f"{ab(m['party'])}, {N}"] for N, c in COU["live"].items() for m in c["members"]]

# ---------------------------------------------------------------- India page
def build_hub(live):
    global VER, STSRC
    STSRC = []; sdata, sjs = build_search(live)
    VER = max(MPS[s["name"]]["verified"] for s in STATES if s["slug"] in live)
    sts = sorted(STATES, key=lambda s: s["name"].replace("The ", ""))
    for s in sts: s["show"] = {"The Dadra and Nagar Haveli and Daman and Diu": "Dadra and Nagar Haveli and Daman and Diu"}.get(s["name"], s["name"]); s["n"] = RULES["eci_seats"][s["name"]]; s["url"] = f"{BASE}{s['slug']}/" if s["slug"] in live else f"{BASE}#{s['slug']}"
    by = {str(s["lgd"]): s for s in sts}
    total = sum(sum(s["n"]) for s in sts); nd = sum(s["districts"] for s in sts); assert total == 543 and sum(s["n"][1] for s in sts) == 84 and sum(s["n"][2] for s in sts) == 47
    full = len(live) == len(sts); fill = lambda s: "#F9C309" if s["slug"] in live and not full else "#8FA3C0" if sum(s["n"]) >= 25 else "#B3C1D6" if sum(s["n"]) >= 10 else "#CFD8E5"
    sv = ""
    for i, sh in INDIA["shapes"].items():
        if i in by:
            s = by[i]; on = s["slug"] in live
            sv += shape(s["url"], sh, s["show"], f"{plural(sum(s['n']), 'Lok Sabha seat')}, {plural(s['districts'], 'district')}", fill(s), "Open page \u2192" if on else "Pages coming next")
        else: sv = f'<path fill="#CFD8E5" d="{thin(sh["d"])}"/>' + sv
    rows = "".join(f'<tr id="{s["slug"]}"><td>' + (f'<a href="{s["url"]}"><b>{E(s["show"])}</b></a>' if s["slug"] in live else f'{E(s["show"])}') + f'</td><td class="n"><b>{sum(s["n"])}</b></td><td class="n">{s["n"][1]}</td><td class="n">{s["n"][2]}</td><td class="n">{s["districts"]}</td></tr>' for s in sts)
    w24 = Counter(w[1] for r in RES if r[0] == 2024 for w in r[7]); assert sum(w24.values()) == 543
    top = [x for x in w24.most_common() if x[1] >= 5]; rest = 543 - sum(n for _, n in top)
    small = len(w24) - len(top) - (1 if "IND" in w24 and w24["IND"] < 5 else 0)
    pr = "".join(f'<tr><td>{sym(c)}<b>{E(party(2024, c))}</b></td><td class="n">{n}</td></tr>' for c, n in top) + f'<tr><td>Others and independents</td><td class="n">{rest}</td></tr>'
    cyc = {1985: 1984, 1992: 1991}; W = defaultdict(Counter)
    for r in RES:
        for w in r[7]: W[cyc.get(r[0], r[0])][w[1]] += 1
    er = ""
    for e in reversed(ELE):
        y = int(e["year"]); c, n = W[y].most_common(1)[0]; assert sum(W[y].values()) == int(e["seats"]), (y, sum(W[y].values()), e["seats"])
        nm = party(y, c)
        er += f'<tr><td class="yr">{"1951–52" if y == 1951 else y}</td><td>{E(nm)}<small>{n} of {e["seats"]} seats</small></td><td class="n">{lakh(int(e["electors"]))}</td><td class="n">{float(e["turnout"]):.1f}%</td></tr>'
    en = Counter(); eo = ""; un = "".join(f'<path fill="#E9E5DB" d="{thin(sh["d"])}"/>' for i, sh in INDIA["shapes"].items() if i not in by or by[i]["name"] not in AEH["states"])
    for i, sh in INDIA["shapes"].items():
        if i in by and by[i]["name"] in AEH["states"]:
            y, n_, _, _, w, _ = AEH["states"][by[i]["name"]][0]; en[w[0][0]] += 1
            eo += shape(f"{AEU}#{by[i]['slug']}", sh, by[i]["show"], f"{y}: {ab(w[0][0])} {w[0][1]} of {n_} seats", COL.get(w[0][0], "#9AA6BA"), "All elections \u2192")
    esvg = f'<svg id="lay-e" hidden viewBox="-6 -6 {INDIA["w"] + 12} {INDIA["h"] + 12:g}" role="group" aria-label="Largest party in each assembly">{un}{eo}</svg>'
    ekey = "".join(f'<span><i style="background:{COL.get(k, "#9AA6BA")}"></i>{E(ab(k))} {v}</span>' for k, v in en.most_common()) + '<span><i style="background:#E9E5DB"></i>No assembly</span>'
    p_st = f"""<section id="states"><h2>Seats and districts by state</h2><p>SC and ST columns show seats reserved for Scheduled Castes and Scheduled Tribes. District counts come from the government's Local Government Directory.</p><div class="tw2"><table class="dt"><thead><tr><th>State or union territory</th><th class="n">Seats</th><th class="n">SC</th><th class="n">ST</th><th class="n">Districts</th></tr></thead><tbody>{rows}<tr><td><b>All India</b></td><td class="n"><b>543</b></td><td class="n"><b>84</b></td><td class="n"><b>47</b></td><td class="n"><b>{nd}</b></td></tr></tbody></table></div></section>"""
    p_lse = f"""<div class="two"><section><h2>Every general election</h2><div class="tw2"><table class="dt"><thead><tr><th>Year</th><th>Largest party</th><th class="n">Voters on roll</th><th class="n">Turnout</th></tr></thead><tbody>{er}</tbody></table></div><p class="sm">1984 includes the 1985 polls in Assam and Punjab. 1991 includes the 1992 poll in Punjab.</p></section>
<section><h2>Seats won in 2024</h2><div class="tw2"><table class="dt"><thead><tr><th>Party</th><th class="n">Seats</th></tr></thead><tbody>{pr}</tbody></table></div><p class="sm">Seats as elected in June 2024. By-elections and party changes since then are shown on each seat's page.</p></section></div>"""
    p_why = f"""<section><h2>Why seat maps change</h2><p>Seats are redrawn through delimitation. Today's boundaries mostly come from the 2008 order, which used the 2001 Census. Parliament passed a new delimitation law in December 2026, so these seats will change again. Read <a href="/insights/what-is-delimitation/">what is delimitation</a> and <a href="/insights/delimitation-commission/">how the Delimitation Commission works</a>.</p></section>"""
    p_ase = f'<section><h2>Latest assembly election in every state</h2>{latesttable(live)}<p class="sm">See <a href="{AEU}">every assembly election since 1951</a>, state by state.</p></section>'
    body = f"""<section><p>India elects 543 members to the Lok Sabha, the lower house of Parliament, from 28 states and 8 union territories. This directory shows who represents each seat today, who won it before, and which districts it covers. Search below, or pick a state on the map.</p>
<label class="fld" for="gs" style="max-width:560px"><span class="body-6 muted">Search a seat, MP, MLA, minister, district or city</span><input class="in" id="gs" type="search" placeholder="For example Baramati, Trivandrum or a person's name" autocomplete="off" data-src="{sdata}"></label><div id="gr" aria-live="polite"></div>
<p><a href="{FINDU}"><b>Open the seat finder</b></a> to filter, compare and download every assembly and Lok Sabha seat.</p>
<div class="tiles"><div class="stat"><b>543</b><span class="body-6 muted">Lok Sabha seats</span></div><div class="stat"><b>84 + 47</b><span class="body-6 muted">reserved for SC and ST</span></div><div class="stat"><b>{nd}</b><span class="body-6 muted">districts</span></div><div class="stat"><b>36</b><span class="body-6 muted">states and union territories</span></div></div></section>
<section><h2>Map of India</h2><div class="mapbox"><div class="tabs"><button type="button" class="tab on" data-lay="lay-i" aria-pressed="true">States</button><button type="button" class="tab" data-lay="lay-e" aria-pressed="false">Assembly winners</button><button type="button" class="tab" data-lay="lay-m" aria-pressed="false">Municipal corporations</button></div>{esvg}<svg viewBox="-6 -6 {INDIA['w'] + 12} {INDIA['h'] + 12:g}" id="lay-i" role="group" aria-label="States and union territories of India">{sv}</svg><svg id="lay-m" hidden viewBox="-6 -6 {INDIA['w'] + 12} {INDIA['h'] + 12:g}" role="group" aria-label="Municipal corporations of India">{indiacities()}</svg><div class="read" aria-live="polite">Tap a state on the map</div>
<div class="key" data-key="lay-i">{'<span><i style="background:#F9C309"></i>Pages open now</span>' if not full else "Lok Sabha seats:"}<span><i style="background:#8FA3C0"></i>25 seats or more</span><span><i style="background:#B3C1D6"></i>10 to 24</span><span><i style="background:#CFD8E5"></i>Under 10</span></div><div class="key" data-key="lay-m" hidden>People in the district's corporation cities, 2011: {ckey()}</div><div class="key" data-key="lay-e" hidden>Largest party in the latest assembly election: {ekey}</div></div><p class="sm">Boundaries follow the Survey of India. "Assembly winners" shows the party that won the most seats, which is not always the party in government. To zoom in on cities, open the <a href="{MUNI}">municipal corporations map</a>.</p></section>
<section><h2>Parliament, ministers and states</h2><ul class="links"><li><a href="{RSU}">Rajya Sabha members<small>All seats, by state and party</small></a></li><li><a href="{MINU}">Union ministers<small>{len(MIN["list"])} ministers and their ministries</small></a></li><li><a href="{HEADU}">Chief Ministers and Governors<small>Every state and union territory</small></a></li><li><a href="{COUU}">Legislative Councils (MLCs)<small>{len(COU["total"])} states, {len(COU["live"])} with full lists</small></a></li></ul></section>
<section><h2>{"All states and union territories" if full else "Open now"}</h2><ul class="links">{''.join(f'<li><a href="{s["url"]}">{E(s["show"])}<small>{plural(sum(s["n"]), "seat")}, {plural(s["districts"], "district")}</small></a></li>' for s in sts if s['slug'] in live)}<li><a href="{MUNI}">Municipal corporations<small>All {len(CITY)}, on a map and by state</small></a></li><li><a href="{AEU}">Assembly elections<small>Every state, since 1951</small></a></li><li><a href="{FINDU}">Seat finder<small>Filter, compare and download</small></a></li><li><a href="{SYMU}">Party symbols<small>{len(SYMS)} parties</small></a></li></ul></section>
{panels([("st", "States", p_st), ("lse", "Lok Sabha elections", p_lse), ("ase", "Assembly elections", p_ase), ("maps", "Why maps change", p_why)])}
{sources(AESRC)}
<script src="{sjs}" defer></script>"""
    sd = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": "India Political Directory", "url": SITE + BASE, "publisher": ORG, "dateModified": VER, "about": {"@type": "Country", "name": "India"}},
          {"@context": "https://schema.org", "@type": "ItemList", "name": "States and union territories in the directory", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": s["show"], "url": SITE + s["url"]} for i, s in enumerate(x for x in sts if x["slug"] in live)]}]
    page(BASE, "India Political Directory: Lok Sabha Seats, MPs, Districts", "Clickable map of India's 543 Lok Sabha seats by state, with sitting MPs, every past winner, linked districts and official sources.",
         "Directory", "India Political Directory", "Every Lok Sabha seat, its MP, its past winners and its districts, from official records.", body, [], sd, "cover.jpg", True)

def sitemap():
    p = ROOT / "sitemap.xml"; t = p.read_text()
    block = "  <!-- directory:start (written by tools/directory/build.py) -->\n" + "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{v}</lastmod></url>\n" for u, i, v in PAGES if i) + "  <!-- directory:end -->\n"
    t = re.sub(r"  <!-- directory:start.*?directory:end -->\n", "", t, flags=re.S)
    p.write_text(t.replace("</urlset>", block + "</urlset>"))

def main():
    global OUT, TWICE
    preview = pathlib.Path(sys.argv[2]).resolve() if len(sys.argv) > 2 and sys.argv[1] == "--preview" else None
    if preview: OUT = preview
    keep = {}
    if OUT.exists():
        keep = {p.relative_to(OUT): p.read_bytes() for p in OUT.rglob("cover.jpg")}; shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    for k, v in keep.items(): (OUT / k).parent.mkdir(parents=True, exist_ok=True); (OUT / k).write_bytes(v)
    (OUT / "directory.css").write_text(CSS); shutil.copytree(HERE / "symbols", OUT / "symbols")
    live = [s["slug"] for s in STATES if (DATA / f"state_{s['slug']}.json").exists() and s["name"] in MPS]
    TWICE = Counter()  # names used in more than one state get the state in the page title
    for r in RES:
        if r[0] == 2024: TWICE[slug(re.sub(r"\((SC|ST)\)", "", r[3]).strip())] += 1
    for sl in live: TWICE.update(slug(RULES["district_names"].get(str(d["code"]), d["name"])) + "-d" for d in J(f"state_{sl}.json")["districts"])
    for s in STATES:
        if s["slug"] in live: print(s["name"], build_state(s))
    build_cities(live); build_assembly_elections(live); build_symbols(); build_finder(live); build_houses(live); build_hub(live); namesakes()
    if not preview: sitemap()
    print(len(PAGES), "pages,", sum(i for _, i, _ in PAGES), "indexed")

if __name__ == "__main__": main()
