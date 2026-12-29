#!/usr/bin/env python3
"""Make data/municipal.json: every municipal corporation, its district and a map position.

  python3 -I prepare_municipal.py RAW_DIR CITIES_JSON

Names and districts come from the LGD urban lists in RAW_DIR/lgd, corrected by data/municipal_rules.json.
CITIES_JSON is GeoNames (CC BY 4.0), exported from the npm packages all-the-cities and cities.json as [[name, lon, lat, population], ...].
A position is kept only if it falls inside (or within 3 km of) the corporation's own district.
"""
import collections, json, pathlib, re, sys, unicodedata, zipfile
import geopandas as gpd
from lxml import etree
from shapely.geometry import Point
H = pathlib.Path(__file__).resolve().parent / "data"; RAW = pathlib.Path(sys.argv[1]); SS = "{urn:schemas-microsoft-com:office:spreadsheet}"
R = json.loads((H / "municipal_rules.json").read_text()); man = json.load(open(RAW / "lgd/man.json"))
def rows(st, prefix):
    zf = zipfile.ZipFile(RAW / f"lgd/{st}.zip")
    with zf.open(next(n for n in zf.namelist() if n.startswith(prefix))) as f:
        for _, row in etree.iterparse(f, tag=SS + "Row", resolve_entities=False, huge_tree=True):
            yield ["".join(c.itertext()).strip() for c in row.iter(SS + "Cell")]; row.clear()
out = []
for x in man["states"]:
    st = x["slug"]
    try: L = {r[3]: r[5] for r in rows(st, "ulbSpecific") if len(r) > 6 and r[2].upper() in ("MUNICIPAL CORPORATION", "CITY CORPORATION")}
    except (StopIteration, KeyError): L = {}
    L = {c: n for c, n in L.items() if c not in R["drop"]}
    if not L: continue
    D = collections.defaultdict(collections.Counter)
    for r in rows(st, "uLBWardforStateWithCov"):
        if len(r) > 7 and r[1] in L and r[6].isdigit(): D[r[1]][int(r[6])] += 1
    for c, n in L.items(): out.append({"state": st, "lgd": int(c), "name": R["names"].get(c, n), "districts": R["districts"].get(c) or [k for k, _ in D[c].most_common()]})
out += [{"state": a["state"], "lgd": None, "name": a["name"], "districts": a["districts"]} for a in R["add"]]
q = gpd.read_parquet(RAW / "geo/SOI_Districts.parquet"); q = q[q.DISTRICT_L.notna()].copy(); q["id"] = q.DISTRICT_L.astype(float).astype(int); q1 = q[["id", "geometry"]].to_crs(7755).dissolve("id").geometry
q = gpd.read_parquet(RAW / "geo/LGD_Districts.parquet"); q = q[q.dist_lgd.notna()].copy(); q["id"] = q.dist_lgd.astype(int); q2 = q[["id", "geometry"]].to_crs(7755).dissolve("id").geometry
C = collections.defaultdict(list); K = lambda s: re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s).lower())
cities = json.load(open(sys.argv[2]))
P = gpd.GeoSeries([Point(c[1], c[2]) for c in cities], crs=4326).to_crs(7755)
for c, p in zip(cities, P): C[K(c[0])].append((c[3], p, c))
x0, y0, x1, y1 = gpd.read_parquet(RAW / "geo/SOI_States.parquet").to_crs(7755).total_bounds; k = 1000 / (x1 - x0)
BOX = {f.stem[6:]: json.loads(f.read_text())["box"] for f in H.glob("state_*.json")}
for m in out:
    key = str(m["lgd"] or m["name"])
    if key in R["points"]: v = R["points"][key]; best = [(0, gpd.GeoSeries([Point(v[0], v[1])], crs=4326).to_crs(7755).iloc[0], v)]
    else: best = [x for n in [m["name"]] + R["geonames"].get(m["name"], []) for x in C[K(n)]]
    geos = [g[d] for g in (q1, q2) for d in m["districts"] if d in g.index]
    ok = sorted((x for x in best if key in R["points"] or any(g.distance(x[1]) < 3000 for g in geos)), key=lambda x: -x[0])
    if not ok:
        inside = sorted((c for c, p in zip(cities, P) if any(g.distance(p) < 1 for g in geos)), key=lambda c: -c[3])[:6]
        print("NO POINT", m["state"], m["lgd"], m["name"], m["districts"], "| largest places there:", [(c[0], c[3]) for c in inside]); continue
    m["xy"] = [round((ok[0][1].x - x0) * k, 1), round((y1 - ok[0][1].y) * k, 1)]
    if m["state"] in BOX:  # position on the state's own map
        b = BOX[m["state"]]; s = 1000 / (b[2] - b[0]); m["sxy"] = [round((ok[0][1].x - b[0]) * s, 1), round((b[3] - ok[0][1].y) * s, 1)]
out.sort(key=lambda m: (m["state"], m["name"]))
(H / "municipal.json").write_text("[\n" + ",\n".join(json.dumps(m, ensure_ascii=False) for m in out) + "\n]\n")
print(len(out), "corporations,", sum("xy" in m for m in out), "with a position", dict(collections.Counter(m["state"] for m in out)))
need = {d for m in out for d in m["districts"]}; dn = {}
for x in man["states"]:
    if any(m["state"] == x["slug"] for m in out): dn.update({r[1]: r[3] for r in rows(x["slug"], "districtof") if len(r) > 6 and r[1].isdigit() and int(r[1]) in need})
(H / "district_names_lgd.json").write_text(json.dumps({k: dn[k] for k in sorted(dn, key=int)}, ensure_ascii=False, indent=0) + "\n")
assert {int(k) for k in dn} == need, need - {int(k) for k in dn}
