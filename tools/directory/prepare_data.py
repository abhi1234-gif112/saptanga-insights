#!/usr/bin/env python3
"""Turn the raw downloads into the small files build.py reads.

  python3 -I prepare_data.py RAW_DIR LOK_SABHA_REPO [state-slug ...]

RAW_DIR holds geo/*.parquet (Survey of India / LGD layers), lgd/<slug>.zip and
lgd/man.json (LGD snapshot), and node_modules (mapshaper). Needs geopandas, lxml.
Only this step needs them: build.py uses plain Python.
"""
import csv, difflib, json, re, subprocess, sys, tempfile, zipfile, pathlib, collections
import geopandas as gpd
from shapely.ops import unary_union
from lxml import etree

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "data"
RAW, REPO = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
STATES = sys.argv[3:]
RULES = json.loads((OUT / "rules.json").read_text())
CRS = 7755  # India NSF LCC, metres
SS = "{urn:schemas-microsoft-com:office:spreadsheet}"

def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")

def rows(zf, prefix):
    name = next(n for n in zf.namelist() if n.startswith(prefix))
    with zf.open(name) as f:
        for _, row in etree.iterparse(f, tag=SS + "Row", resolve_entities=False, huge_tree=True):
            yield ["".join(c.itertext()).strip() for c in row.iter(SS + "Cell")]
            row.clear()

def key(n): return re.sub(r"[^A-Z]", "", re.sub(r"\((SC|ST)\)", "", n.upper()))
def num(x): return str(int(float(x)))

def paths(gdf, key, pct, width, box=None):
    """Simplify with shared borders kept together, then write SVG paths."""
    with tempfile.TemporaryDirectory() as t:
        a, b = f"{t}/a.geojson", f"{t}/b.geojson"
        g = gdf[[key, "geometry"]].to_crs(CRS)
        g.to_file(a, driver="GeoJSON", COORDINATE_PRECISION=0)
        subprocess.run([str(RAW / "node_modules/.bin/mapshaper"), a, "-snap", "-simplify", "visvalingam", "weighted", pct, "keep-shapes",
                        "-o", b, "format=geojson"], check=True, capture_output=True)
        fs = json.load(open(b))["features"]
    x0, y0, x1, y1 = g.total_bounds if box is None else box
    k = width / (x1 - x0)
    out = {}
    for f in fs:
        if not f["geometry"]: 
            assert str(f["properties"][key])[0] == "x", f["properties"]  # only a sliver between two states may vanish
            continue
        geom = f["geometry"]; polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        d, xs, ys, best = "", [], [], None
        for p in polys:
            for r in p:
                pts = [(round((x - x0) * k, 1), round((y1 - y) * k, 1)) for x, y in r]
                d += "M" + "L".join(f"{x:g} {y:g}" for x, y in pts[:-1]) + "Z"
                xs += [q[0] for q in pts]; ys += [q[1] for q in pts]
        out[str(f["properties"][key])] = {"d": d, "b": [min(xs), min(ys), max(xs), max(ys)]}
    pt = g.set_index(g[key].astype(str)).representative_point()
    for i, p in pt.items():
        if i in out: out[i]["c"] = [round((p.x - x0) * k, 1), round((y1 - p.y) * k, 1)]
    return {"w": width, "h": round((y1 - y0) * k, 1), "shapes": out}, [float(v) for v in (x0, y0, x1, y1)]

# 1. every winner and runner-up, 1951-2024
cand = collections.defaultdict(list)
for r in csv.DictReader(open(REPO / "data/candidates.csv")):
    if r["party"] != "NOTA": cand[r["year"], r["state"], r["pc_no"], r["pc_name"]].append(r)
pname = {(r["year"], r["party"]): r["name"] for r in csv.DictReader(open(REPO / "data/parties.csv"))}
seats, codes = [], {}
for c in csv.DictReader(open(REPO / "data/constituencies.csv")):
    cs = sorted(cand[c["year"], c["state"], c["pc_no"], c["pc_name"]], key=lambda r: -int(r["votes"] or 0))
    win = [r for r in cs if r["won"] == "1"]; lose = [r for r in cs if r["won"] != "1"]
    assert len(win) == int(c["seats"]), c
    for r in win + lose[:1]: codes[r["year"] + "|" + r["party"]] = pname.get((r["year"], r["party"]), r["party"])
    seats.append([int(c["year"]), c["state"], int(c["pc_no"]), c["pc_name"], c["reserved"], int(c["electors"] or 0), float(c["turnout"] or 0),
                  [[r["candidate"], r["party"], int(r["votes"] or 0), round(float(r["vote_share"] or 0), 2), int(r["uncontested"])] for r in win],
                  [[r["candidate"], r["party"], int(r["votes"] or 0)] for r in lose[:1]], c["source"]])
with open(OUT / "results.json", "w") as f:
    f.write("[\n" + ",\n".join(json.dumps(s, ensure_ascii=False, separators=(",", ":")) for s in seats) + "\n]\n")
dump("party_codes.json", codes)
dump("elections.json", list(csv.DictReader(open(REPO / "data/election_summary.csv"))))

# 2. national map and district counts
man = json.load(open(RAW / "lgd/man.json"))
s = gpd.read_parquet(RAW / "geo/SOI_States.parquet")
s["id"] = [str(c) if c else f"x{i}" for i, c in enumerate(s.State_LGD)]
m, _ = paths(s, "id", "0.7%", 1000)
m["disputed"] = {r.id: r.STATE_C for r in s.itertuples() if r.id[0] == "x"}
dump("map_india.json", m)
dump("states.json", [{"lgd": int(x["lgd_state_code"]), "slug": x["slug"], "name": x["name"],
                      "districts": x["reports"]["districts"]["rows"] - 7} for x in man["states"]])  # 7 = header and footer rows
(OUT / "snapshot.json").write_text(json.dumps({"lgd_snapshot": man["generated_at"][:10]}) + "\n")

# 3. each requested state
_parts = []
def PARTS():
    """Tehsil and block outlines, keyed the way LGD numbers them. Read once, only when a new district needs drawing."""
    if not _parts:
        for f, c, k in (("LGD_Subdistricts", "subdt_lgd", "s"), ("LGD_Blocks", "block_lgd", "b")):
            x = gpd.read_parquet(RAW / f"geo/{f}.parquet").to_crs(CRS)
            _parts.extend(((k, str(int(r[c]))), r) for _, r in x[x[c].notna()].iterrows())
    return _parts
for slug in STATES:
    st = next(x for x in man["states"] if x["slug"] == slug); code, name = int(st["lgd_state_code"]), st["name"]
    fix = RULES["segment_fixes"].get(name, {})
    z = zipfile.ZipFile(RAW / f"lgd/{slug}.zip")
    D = {}
    for r in rows(z, "districtof"):
        if len(r) >= 7 and re.match(r"[\d.]+$", r[0]) and r[1].isdigit():
            D[r[1]] = {"code": int(r[1]), "name": r[3], "c01": num(r[5] or 0), "c11": num(r[6] or 0), "sub": [], "blocks": [], "gp": 0, "seg": []}
    assert len(D) == st["reports"]["districts"]["rows"] - 7
    part = {}
    for r in rows(z, "subDistrict"):
        if len(r) >= 7 and r[1] in D: D[r[1]]["sub"].append(r[5]); part["s", num(r[3])] = r[1]
    for r in rows(z, "blockof"):
        if len(r) >= 6 and r[1] in D: D[r[1]]["blocks"].append(r[5]); part["b", num(r[3])] = r[1]
    up, dz = {}, {}
    byname = {d["name"].upper(): k for k, d in D.items()}
    gp, zn = [], {}
    for r in rows(z, "priLb"):
        if len(r) < 8 or not r[1].isdigit(): continue
        if r[1] == "1": dz[r[3]] = byname.get(r[5].upper()); zn[r[3]] = re.sub(r"\s+(Zil+a|District)\s+(Parishad|Panchayat).*$", "", r[5], flags=re.I); dz[r[3]] = byname.get(zn[r[3]].upper())
        elif r[1] == "2": up[r[3]] = r[7]
        elif r[1] == "3": gp.append(r[7])
    miss = [k for k, v in dz.items() if v is None]
    for k in miss + miss:  # two passes;
        if dz[k]: continue
        # spelling differs: take the closest of the districts still unmatched
        free = [n for n, c in byname.items() if c not in dz.values()]
        hit = difflib.get_close_matches(zn[k].upper(), free, 1, 0.6)
        if not hit and len(free) == 1: hit = free  # e.g. Sant Ravidas Nagar, now called Bhadohi
        if hit: dz[k] = byname[hit[0]]
        print("zilla panchayat", zn[k], "->", hit)
    lost = 0
    for p in gp:
        d = dz.get(up.get(p)) or dz.get(p)
        if d: D[d]["gp"] += 1
        else: lost += 1
    print(name, "gram panchayats", len(gp), "unplaced", lost)
    if lost > .03 * max(len(gp), 1):  # do not print half-counted numbers
        for d in D.values(): d["gp"] = 0
    for d in D.values(): d["sub"].sort(); d["blocks"].sort()

    # districts: take the layer that matches today's LGD list best; newest districts may have no outline yet
    q1 = gpd.read_parquet(RAW / "geo/SOI_Districts.parquet"); q1 = q1[q1.State_LGD.astype(int) == code].copy(); q1["id"] = q1.DISTRICT_L.fillna(0).astype(float).astype(int)
    q2 = gpd.read_parquet(RAW / "geo/LGD_Districts.parquet"); q2 = q2[q2.state_lgd.fillna(0).astype(int) == code].copy(); q2["id"] = q2.dist_lgd.fillna(0).astype(int)
    want = {int(k) for k in D}
    q, layer = (q1, "Survey of India") if len(set(q1.id) ^ want) <= len(set(q2.id) ^ want) else (q2, "LGD")
    print("district outlines:", layer, "| not drawn yet:", [D[str(c)]["name"] for c in sorted(want - set(q.id))], "| outline of no current district:", sorted(set(q.id) - want))
    q = q[q.id.isin(want)][["id", "geometry"]].dissolve("id").reset_index()
    new = [] if name in RULES["no_new_outlines"]["list"] else sorted(want - set(q.id))
    if new:  # a new district is drawn from the tehsils and blocks the LGD now lists under it, and cut out of its old district
        q = q.to_crs(CRS); q["geometry"] = q.buffer(0); land = q.union_all()
        for c in new:
            g = unary_union([x.geometry.buffer(0) for k, x in PARTS() if part.get(k) == str(c)]).buffer(30).intersection(land)
            g = unary_union([y for y in getattr(g, "geoms", [g]) if y.geom_type == "Polygon" and y.area > 3e6])
            q["geometry"] = q.geometry.difference(g); q = gpd.GeoDataFrame({"id": [*q.id, c]}, geometry=[*q.geometry, g], crs=CRS)
            print("new district drawn from its tehsils and blocks:", D[str(c)]["name"], f"{g.area / 1e6:,.0f} sq km")

    # the outline files are older than the LGD list: move every tehsil that the LGD now puts under another district
    moved = []
    if name not in RULES["no_new_outlines"]["list"]:
        if q.crs != CRS: q = q.to_crs(CRS); q["geometry"] = q.buffer(0)
        for k, x in PARTS():
            c = part.get(k)
            if k[0] != "s" or not c or int(c) not in set(q.id): continue
            g = x.geometry.buffer(0); sh = q.geometry.intersection(g).area / g.area
            if g.area > 2e6 and sh.sum() > .7 and sh[q.id == int(c)].sum() < .3:
                g = g.buffer(20).intersection(q.union_all()); q["geometry"] = [z.union(g) if i == int(c) else z.difference(g) for i, z in zip(q.id, q.geometry)]; moved.append(f'{x["sdtname"]} -> {D[c]["name"]}')
        q["geometry"] = [unary_union([y for y in getattr(z, "geoms", [z]) if y.geom_type == "Polygon" and (y.area > 1e6 or z.area < 5e7)]) for z in q.geometry]
    if moved: print("tehsils moved to their present district:", len(moved), moved[:40])

    # assembly segments
    a = gpd.read_parquet(RAW / "geo/LGD_Assembly_Constituencies.parquet")
    mine = a[a.State_LGD == code]; seg = {}; off = RULES["renumber"].get(name, {"pc": 0, "ac": 0})
    if name in RULES["stale_segments"]["list"]: mine = mine.iloc[:0]
    if len(mine):
        a = a[a.st_code.astype(int) == int(mine.st_code.mode()[0])]; a["ac_no"] = a.ac_no.astype(int) - off["ac"]; a["pc_no"] = a.pc_no.astype(int) - off["pc"]; a = a[a.ac_no > 0]
        a = a.assign(sz=a.to_crs(CRS).geometry.area).sort_values("sz", ascending=False)
        nums = sorted(set(a.ac_no.astype(int))); print("segments:", len(nums), "gaps in numbering:", sorted(set(range(nums[0], nums[-1] + 1)) - set(nums))[:20])
        sg = gpd.read_parquet(RAW / "geo/SOI_States.parquet"); sg = sg[sg.State_LGD == code].to_crs(CRS).buffer(0).union_all().buffer(2000)
        qq = q.to_crs(CRS); qq["geometry"] = qq.buffer(0)
        acrow = set()
        for r in a.itertuples():
            no = str(int(r.ac_no)); n = re.sub(r"\s+", " ", r.ac_name).strip()
            if no in seg:
                if key(seg[no]["name"]) == key(re.sub(r"\((SC|ST)\)", "", n)): acrow.add(r.Index)
                if seg[no]["pc"] != int(r.pc_no) or key(seg[no]["name"]) != key(n): print("CHECK segment", no, "appears twice:", seg[no], "and", n, int(r.pc_no))
                continue
            res = re.search(r"\((SC|ST)\)", n); g = gpd.GeoSeries([r.geometry], crs=a.crs).to_crs(CRS).buffer(0).iloc[0]
            if sg.intersection(g).area < .3 * g.area: print("dropped segment", no, n, "(lies in another state)"); continue
            share = (qq.geometry.intersection(g).area / g.area); best = int(qq.id[share.idxmax()]); d = int(r.Dist_LGD or 0)
            mine_share = float(share[qq.id == d].sum())
            if best != d and (best in new or d not in want or not mine_share) and share.max() >= .5 or best != d and mine_share < .35 and share.max() >= .5:
                print("moved segment", no, n, "from", D[str(d)]["name"] if str(d) in D else r.dist_name, "to", D[str(best)]["name"], f"({share.max():.0%} of its area)"); d = best
            elif str(d) not in D: print("CHECK segment", no, n, "listed district", r.dist_name, "is not current; best guess", D[str(best)]["name"], f"({share.max():.0%})"); d = best
            elif best != d and mine_share < .3: print("CHECK segment", no, n, "listed in", D[str(d)]["name"], f"({mine_share:.0%}) but lies mostly in", D[str(best)]["name"], f"({share.max():.0%})")
            acrow.add(r.Index); seg[no] = {"no": int(no), "name": re.sub(r"\s*\((SC|ST)\)", "", n).strip(), "res": res and res[1] or "", "pc": int(r.pc_no), "district": d}
    for no, f in fix.items():
        if f.get("drop"): seg.pop(no, None); continue
        seg.setdefault(no, {"no": int(no), "res": ""}).update({k: v for k, v in f.items() if k != "why"})
    for x in seg.values():
        if x["district"] == 0: x["district"] = next(k["code"] for k in D.values() if k["name"] in x["name"])  # Indore-2 ... are in Indore district
        assert x["district"] is None or str(x["district"]) in D, x
    print("segments per seat:", dict(sorted(collections.Counter(x["pc"] for x in seg.values()).items())))

    p = gpd.read_parquet(RAW / "geo/LGD_Parliament_Constituencies.parquet"); p = p[p.State_LGD == code].copy(); p["pc_no"] = p.pc_no.astype(int) - off["pc"]
    p = p[["pc_no", "geometry"]].dissolve("pc_no").reset_index() if len(p) and name not in RULES["no_seat_map"] else p.iloc[:0]
    box = gpd.GeoSeries(list(p.to_crs(CRS).geometry) + list(q.to_crs(CRS).geometry)).total_bounds
    pct = lambda n, lo: f"{min(60, lo * max(1, (80 / max(n, 1)) ** .8)):.1f}%"
    mp = paths(p, "pc_no", pct(len(p), 4), 1000, box)[0] if len(p) else None
    mq, _ = paths(q, "id", pct(len(q), 3), 1000, box)
    if name in RULES["no_district_map"]["list"]: mq["shapes"] = {}
    ma = None; ar = RULES["ac_map"].get(name, None if name in RULES["no_ac_map"] else {"drop": [], "gap": {}})
    if ar and len(mine):  # assembly seats, tested and allowed in rules.json
        x = a[[z in acrow for z in a.index]].to_crs(CRS); x["n"] = x.ac_no.astype(int); x["geometry"] = x.buffer(0)
        for n, nm in ar["drop"]: x = x[~((x.n == n) & x.ac_name.str.startswith(nm))]
        x = x[["n", "geometry"]].dissolve("n").reset_index(); pcg = p.to_crs(CRS).set_index("pc_no").buffer(0)
        for n, pc in ar["gap"].items():
            g = pcg[pc].difference(x.union_all().buffer(1)); g = max(getattr(g, "geoms", [g]), key=lambda z: z.area); x = gpd.GeoDataFrame({"n": [*x.n, int(n)]}, geometry=[*x.geometry, g], crs=CRS)
        assert set(x.n) <= {s["no"] for s in seg.values()}, set(x.n) - {s["no"] for s in seg.values()}
        if len(x) < len(seg): print("assembly seats with no outline:", sorted({s["no"] for s in seg.values()} - set(x.n)))
        for z in x.itertuples():
            sh = pcg[seg[str(z.n)]["pc"]].intersection(z.geometry).area / z.geometry.area
            if sh < .2:  # the seat outline file puts it in the wrong Lok Sabha seat: move it
                right = seg[str(z.n)]["pc"]; print("moved", seg[str(z.n)]["name"], "into the outline of Lok Sabha seat", right); pcg = pcg.difference(z.geometry.buffer(5)); pcg[right] = pcg[right].buffer(20).union(z.geometry.buffer(20)).buffer(-20)
                pcg = pcg.apply(lambda g: unary_union([y for y in getattr(g, "geoms", [g]) if y.geom_type == "Polygon" and y.area > 2e6]) if g.geom_type != "Polygon" else g)
                p = gpd.GeoDataFrame({"pc_no": pcg.index}, geometry=pcg.values, crs=CRS); mp = paths(p, "pc_no", pct(len(p), 4), 1000, box)[0]
            elif sh < .8: print("CHECK assembly outline", z.n, seg[str(z.n)]["name"], f"only {sh:.0%} inside its Lok Sabha seat")
        ma = paths(x, "n", pct(len(x), 3), 1000, box)[0]
    def near(g, key):
        if len(g) < 2: return {}
        g = g[[key, "geometry"]].to_crs(CRS); g["geometry"] = g.simplify(100).buffer(400)
        j = gpd.sjoin(g, g, predicate="intersects"); o = collections.defaultdict(list)
        geo = g.set_index(key).geometry
        for l, r in zip(j[key + "_left"], j[key + "_right"]):
            if l != r and geo[l].intersection(geo[r]).area > 800 * 2500: o[str(l)].append(int(r))
        return {k: sorted(v) for k, v in o.items()}
    dump(f"state_{slug}.json", {"name": name, "slug": slug, "lgd": code, "districts": sorted(D.values(), key=lambda d: d["name"]),
         "segments": sorted(seg.values(), key=lambda x: x["no"]), "map_seats": mp, "map_districts": mq, **({"map_ac": ma} if ma else {}), "box": [round(float(v)) for v in box],
         "near_seats": near(p, "pc_no"), "near_districts": near(q, "id")})
