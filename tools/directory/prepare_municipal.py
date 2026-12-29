#!/usr/bin/env python3
"""Make data/municipal.json: every municipal corporation, its district and a map position.

  python3 -I prepare_municipal.py RAW_DIR CITIES_JSON

Names and districts come from the LGD urban lists in RAW_DIR/lgd, corrected by data/municipal_rules.json.
CITIES_JSON is GeoNames (CC BY 4.0), exported from the npm packages all-the-cities and cities.json as [[name, lon, lat, population], ...].
A position is kept only if it falls inside (or within 3 km of) the corporation's own district.
"""
import collections, json, pathlib, re, subprocess, sys, tempfile, unicodedata, zipfile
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
    D = collections.defaultdict(collections.Counter); W = collections.defaultdict(set)
    for r in rows(st, "uLBWardforStateWithCov"):
        if len(r) > 7 and r[1] in L:
            if r[3].isdigit(): W[r[1]].add(r[3])
            if r[6].isdigit(): D[r[1]][int(r[6])] += 1
    for c, n in L.items(): out.append({"state": st, "lgd": int(c), "wards": len(W[c]) if c in R["wards_checked"] else None, "name": R["names"].get(c, n), "districts": R["districts"].get(c) or [k for k, _ in D[c].most_common()]})
out += [{"state": a["state"], "lgd": None, "wards": None, "name": a["name"], "districts": a["districts"]} for a in R["add"]]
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
    m["_p"] = ok[0][1]
    m["xy"] = [round((ok[0][1].x - x0) * k, 1), round((y1 - ok[0][1].y) * k, 1)]
    if m["state"] in BOX:  # position on the state's own map
        b = BOX[m["state"]]; s = 1000 / (b[2] - b[0]); m["sxy"] = [round((ok[0][1].x - b[0]) * s, 1), round((b[3] - ok[0][1].y) * s, 1)]
out.sort(key=lambda m: (m["state"], m["name"]))

# outlines: real city limits, as SVG paths on the India map and on each open state's map
rd = lambda f: gpd.read_parquet(RAW / f"geo/{f}.parquet").to_crs(7755)
SBM, SBW, LA, WB = rd("SBM_ULBs"), rd("SBM_Wards"), rd("LivingAtlas_Wards"), rd("WB_AMRUT_ULBs")
for g in (SBM, SBW, LA, WB): g["geometry"] = g.buffer(0)
pop = json.loads((H / "municipal_population.json").read_text())["population_2011"]; shared = {n: k for k, v in R["shared"].items() if k != "_note" for n in v}
geo, used = {}, {}
for i, m in enumerate(out):
    o = R["outline"]; src = o[str(m["lgd"])] if str(m["lgd"]) in o else o.get(m["name"], "auto") if not (m["name"] == "Srinagar") else "auto"; p = m.pop("_p"); m["pop"] = pop.get(str(m["lgd"] or m["name"]))
    if m["name"] in shared:
        m["shared"] = shared[m["name"]]; src = "auto" if m["name"] == R["shared"][m["shared"]][0] else None
    if src == "auto":
        hit = SBM[SBM.contains(p)]; codes = hit.ulbcode.unique()
        if len(codes) != 1: print("NO OUTLINE", m["state"], m["name"], list(hit.ulbnm)); continue
        q, tag = SBM[SBM.ulbcode == codes[0]], ("SBM", codes[0])
    elif src is None: continue
    elif src[0] == "WB": q, tag = WB[WB.ULB_Code == str(m["lgd"])], ("WB", m["lgd"])
    else: q, tag = {"SBM": SBM[SBM.ulbcode.isin(src[1:])], "SBMW": SBW[SBW.ulbcode.isin(src[1:])], "LA": LA[LA.layer.isin(src[1:])]}[src[0]], (src[0], src[1])
    assert len(q), m; assert tag not in used, (m["name"], used.get(tag)); used[tag] = m["name"]
    u = q.union_all().buffer(15).buffer(-15); parts = [z for z in getattr(u, "geoms", [u]) if z.area > 2e5 and z.distance(p) < 40000] or [u]
    from shapely.ops import unary_union
    from shapely.geometry import Polygon
    u = unary_union([Polygon(z.exterior, [r for r in z.interiors if Polygon(r).area > 1e6]) for z in parts])
    if u.distance(p) > 8000: print("CHECK far outline", m["name"], round(u.distance(p)))
    geo[i] = u
    if "shared" not in m: m["area"] = round(u.area / 1e6, 1)
def svg(u, X0, Y1, k, tol, nd):
    d = ""; s = u.simplify(tol)
    for z in getattr(s, "geoms", [s]):
        for r in [z.exterior, *z.interiors]: d += "M" + "L".join(f"{round((x - X0) * k, nd):g} {round((Y1 - y) * k, nd):g}" for x, y in list(r.coords)[:-1]) + "Z"
    return d
for i, u in geo.items():
    m = out[i]; m["d"] = svg(u, x0, y1, k, 250, 2)
    if m["state"] in BOX: b = BOX[m["state"]]; m["sd"] = svg(u, b[0], b[3], 1000 / (b[2] - b[0]), 120, 1)
# all-India district map under the cities, same frame as map_india.json
q = gpd.read_parquet(RAW / "geo/SOI_Districts.parquet").to_crs(7755).reset_index(drop=True); q["i"] = q.index.astype(int)
with tempfile.TemporaryDirectory() as td:
    q[["i", "geometry"]].to_file(f"{td}/a.geojson", driver="GeoJSON", COORDINATE_PRECISION=0)
    subprocess.run([str(RAW / "node_modules/.bin/mapshaper"), f"{td}/a.geojson", "-snap", "-simplify", "visvalingam", "weighted", "0.22%", "keep-shapes", "-o", f"{td}/b.geojson", "format=geojson"], check=True, capture_output=True)
    fs = json.load(open(f"{td}/b.geojson"))["features"]
dm = {}
for f in fs:
    if not f["geometry"]: continue
    g = f["geometry"]; dm[f["properties"]["i"]] = "".join("M" + "L".join(f"{round((x - x0) * k, 1):g} {round((y1 - y) * k, 1):g}" for x, y in r[:-1]) + "Z" for z in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]) for r in z)
qb = q.buffer(0)
for i, m in enumerate(out):
    pt = geo[i].representative_point() if i in geo else Point(m["xy"][0] / k + x0, y1 - m["xy"][1] / k)
    m["di"] = [int(qb.distance(pt).idxmin())]
    if i in geo: m["di"] = sorted({*m["di"], *(int(n) for n in qb.index[qb.intersects(geo[i])] if qb[n].intersection(geo[i]).area > .3 * qb[n].area)})  # Delhi, Mumbai
(H / "map_india_districts.json").write_text(json.dumps(dm, separators=(",", ":")) + "\n"); print("district map", len(dm), "of", len(q), "shapes,", len({n for m in out for n in m["di"]}), "with a corporation")
print("outlines", len(geo), "| none:", [m["name"] for i, m in enumerate(out) if i not in geo], "| no population:", sum(not m["pop"] for m in out), "| no wards:", [m["name"] for m in out if not m["wards"]])
(H / "municipal.json").write_text("[\n" + ",\n".join(json.dumps(m, ensure_ascii=False) for m in out) + "\n]\n")
print(len(out), "corporations,", sum("xy" in m for m in out), "with a position", dict(collections.Counter(m["state"] for m in out)))
need = {d for m in out for d in m["districts"]}; dn = {}
for x in man["states"]:
    if any(m["state"] == x["slug"] for m in out): dn.update({r[1]: r[3] for r in rows(x["slug"], "districtof") if len(r) > 6 and r[1].isdigit() and int(r[1]) in need})
(H / "district_names_lgd.json").write_text(json.dumps({k: dn[k] for k in sorted(dn, key=int)}, ensure_ascii=False, indent=0) + "\n")
assert {int(k) for k in dn} == need, need - {int(k) for k in dn}
