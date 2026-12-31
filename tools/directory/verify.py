#!/usr/bin/env python3
"""Checks to run after build.py and before publishing. Exits with an error if any fails."""
import json, pathlib, re, sys
from collections import Counter
H = pathlib.Path(__file__).resolve().parent; R = H.parent.parent; D = R / "directory"
J = lambda n: json.loads((H / "data" / n).read_text())
bad = []
res, chk = J("results.json"), J("eci_checks.json"); RN = J("rules.json")["result_names"]
for st, seats in chk.items():
    if st in ("note", "party_seats"): continue
    for no, (v, m) in seats.items():
        r = next(r for r in res if r[0] == 2024 and r[1] in RN.get(st, [st]) and r[2] == int(no))
        if (v and r[7][0][2] != v) or r[7][0][2] - r[8][0][2] != m: bad.append(f"ECI mismatch {st} {no}")
for st, want in chk["party_seats"].items():
    got = Counter(r[7][0][1] for r in res if r[0] == 2024 and r[1] == st)
    if any(got[p] != n for p, n in want.items()): bad.append(f"party totals {st} {got}")
cities, mlas, mayors = J("municipal.json"), J("current_mlas.json"), J("mayors.json"); slugs = {s["name"]: s["slug"] for s in J("states.json")}
if len(cities) != 279 or any("xy" not in c for c in cities): bad.append(f"municipal corporations: {len(cities)}, expected 279 each with a position")  # change 279 only with a source
if sum("d" in c for c in cities) < 263: bad.append("municipal corporations: some outlines were lost")
up = J("state_uttar-pradesh.json"); gaps = {"gujarat": 20, "madhya-pradesh": 4, "sikkim": 1}  # assembly seats without an open outline
for s in J("states.json"):
    f = H / "data" / f"state_{s['slug']}.json"; d = json.loads(f.read_text()) if f.exists() else None
    if d and d.get("map_ac") and len(d["segments"]) - len(d["map_ac"]["shapes"]) != gaps.get(s["slug"], 0): bad.append(f"assembly map of {s['name']} is incomplete")
if len(up["map_ac"]["shapes"]) != 403: bad.append("Uttar Pradesh assembly map is incomplete")
for st, m in mlas.items():
    if st == "note": continue
    a = J(f"assembly_{slugs[st]}.json")["seats"]; got = Counter(h[0][2] for h in a.values())
    if dict(got) != m["expect"] or not set(m.get("names", a)) <= set(a) or not set(m["changes"]) <= set(a): bad.append(f"assembly winners {st} {got}")
    rv = Counter(s["res"] for s in J(f"state_{slugs[st]}.json")["segments"] if s["res"])
    if dict(rv) != m["reserved"]: bad.append(f"assembly reservations {st} {rv}")
    if not all((D / slugs[st] / "assembly").glob("*/index.html")) or len(list((D / slugs[st] / "assembly").glob("*/index.html"))) != len(a): bad.append(f"assembly pages {st}")
for st, m in mayors.items():
    if st != "note" and set(m["mayors"]) != {c["name"] for c in cities if c["state"] == slugs[st]}: bad.append(f"mayors {st}: names do not match the corporations")
fd = json.loads((D / "seat-finder/seats.json").read_text()); fr = [dict(zip(fd["cols"], r)) for r in fd["rows"]]; al = {"AIADMK": "ADMK", "CPIM": "CPM", "TRS": "BHRS"}
if sum(r["h"] == "L" for r in fr) != 543: bad.append("seat finder: not 543 Lok Sabha seats")
for i, s in enumerate(fd["states"]):
    m = next((m for k, m in mlas.items() if k != "note" and slugs[k] == s["slug"]), None); rs = [r for r in fr if r["h"] == "A" and r["s"] == i]
    if m and Counter(r["wparty"] for r in rs) != Counter({al.get(k, k): v for k, v in m["expect"].items()}): bad.append(f"seat finder: winners by party differ in {s['slug']}")
    if m and {str(r["no"]) for r in rs if r["flag"] == "v"} != {k for k, c in m["changes"].items() if c.get("vacant")}: bad.append(f"seat finder: vacant seats differ in {s['slug']}")
for r in fr:
    if (r["margin"] is not None and not (0 <= r["margin"] <= r["votes"] and 0 < r["share"] <= 100)) or (r["turnout"] or 0) > 100: bad.append(f"seat finder: impossible figures {r['name']} {r['year']}")
    if r["hist"][0] != [r["year"], r["wparty"]]: bad.append(f"seat finder: history of {r['name']} does not start with the last election")
    f = D / fd["states"][r["s"]]["slug"] / ("assembly" if r["h"] == "A" else "") / r["u"] / "index.html"
    if not f.exists(): bad.append(f"seat finder: no page for {r['name']}")
for r in fr:
    for k in ("member", "winner", "runner"):
        if re.search(r"\|\||\b[A-Z]{4,}\b|A/s|[a-z]\(", r[k]) or r[k].count("(") != r[k].count(")"): bad.append(f"garbled name in {r['name']}: {r[k]}")
sl_ = json.loads((D / "search.json").read_text())
if len(sl_["rows"]) < 5700: bad.append(f"search list is short: {len(sl_['rows'])}")
for r in sl_["rows"]:
    if not (D / r[2].split("#")[0] / "index.html").exists(): bad.append(f"search list: no page for {r[0]} {r[2]}")
for s in slugs.values():  # the first year on today's boundaries must be explained when an older report is missing
    f = H / "data" / f"assembly_{s}.json"; y = json.loads(f.read_text()) if f.exists() else None
    if y and any("not in the database" in n and str(y["years"][-1]) > n.split(":")[0][-4:] for n in y["notes"]) and not mlas[next(k for k, v in slugs.items() if v == s)].get("start_note"): bad.append(f"{s}: an older election is missing but the pages do not say so")
if len(list((H / "data").glob("candidates_*.json"))) != len(mlas) - 1: bad.append("candidate lists: a state is missing")
for f in D.glob("*/assembly/candidates-*.csv"):
    import csv
    for r in csv.DictReader(open(f)):
        if r["place"] and (len(r["candidate"]) < 3 or not r["party"]): bad.append(f"candidate without a name or party: {f.parent.parent.name} {r['seat']} {r['place']}")
for f in (H / "data").glob("candidates_*.json"):
    sl = f.stem[11:]; c = json.loads(f.read_text()); a = J(f"assembly_{sl}.json")["seats"]
    if set(c["seats"]) != set(a): bad.append(f"candidates {sl}: seats missing")
    for n, q in c["seats"].items():
        if any(len(x) != 3 for x in q["c"]): bad.append(f"candidates {sl} {n}: more than name, party and votes")
        if (q["c"][0][1], q["c"][0][2]) != (a[n][0][2], a[n][0][3]) or [x[2] for x in q["c"]] != sorted((x[2] for x in q["c"]), reverse=True): bad.append(f"candidates {sl} {n}: order or winner is wrong")
    if sum('id="candidates"' in p.read_text() for p in (D / sl / "assembly").glob("*/index.html")) != len(a): bad.append(f"candidates {sl}: pages without the list")
pages = {p: p.read_text() for p in D.rglob("index.html")}
titles, descs = Counter(), Counter()
ids = {p: set(re.findall(r'\bid="([^"]+)"', t)) for p, t in pages.items()}
linked = set()
for p, t in pages.items():
    n = str(p.relative_to(R))
    titles[re.search("<title>(.*?)</title>", t)[1]] += 1; descs[re.search('name="description" content="(.*?)"', t)[1]] += 1
    for u in re.findall(r'href="(/insights/[^"]*)"', t):
        path, _, frag = u.partition("#"); path = path.split("?")[0]; f = R / path[len("/insights/"):]; f = f / "index.html" if path.endswith("/") else f
        if not f.exists(): bad.append(f"{n}: broken link {u}")
        elif path == "/insights/directory/seat-finder/" and frag:  # a saved search, not an anchor
            if frag.removeprefix("s=") not in slugs.values(): bad.append(f"{n}: unknown state in seat finder link {u}")
        elif frag and f in ids and frag not in ids[f]: bad.append(f"{n}: missing anchor {u}")
        if f in pages and f != p: linked.add(f)
    for u in re.findall(r'<img[^>]* src="/insights/([^"?]*)"', t):
        if not (R / u).exists(): bad.append(f"{n}: missing picture {u}")
    for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t): json.loads(x)
    if "<!--same:" in t: bad.append(f"{n}: same-name mark left in the page")
    if "/assembly/" in n and 'content="noindex' in t: bad.append(f"{n}: hidden from search engines")
    if "Last verified" not in t or "<h2>Sources" not in t: bad.append(f"{n}: no sources or date")
    if re.search(r"\bcrorepati|criminal case|net worth|declared assets", t, re.I): bad.append(f"{n}: assets or cases text")
    if re.search(r"\bNone\b(?!:| of them)|\bnan\b|\{[a-z]+\}", re.sub(r"<(script|style).*?</\1>", "", t, flags=re.S)): bad.append(f"{n}: stray placeholder")
bad += [f"duplicate title {k}" for k, v in titles.items() if v > 1] + [f"duplicate description {k}" for k, v in descs.items() if v > 1]
bad += [f"orphan page {p}" for p in pages if p not in linked]
sm = (R / "sitemap.xml").read_text(); import xml.dom.minidom; xml.dom.minidom.parseString(sm)
idx = {p for p, t in pages.items() if 'content="index' in t}
want = {f"https://saptanga.com/insights/{p.parent.relative_to(R)}/" for p in idx}
got = {u for u in re.findall("<loc>(.*?)</loc>", sm) if "/directory/" in u}
if want != got: bad.append(f"sitemap differs: {len(want ^ got)}")
print(len(pages), "pages checked,", len(idx), "indexed,", sum(len(v) for k, v in chk.items() if k not in ("note", "party_seats")), "seats match ECI")
print("\n".join(bad[:40]) or "all checks passed"); sys.exit(bool(bad))
