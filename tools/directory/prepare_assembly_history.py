#!/usr/bin/env python3
"""Make data/assembly_elections.json: every state assembly election, seats by party.  python3 -I prepare_assembly_history.py RESULTS_REPO"""
import collections, csv, gzip, json, pathlib, sqlite3, sys, tempfile
H = pathlib.Path(__file__).resolve().parent / "data"; D = pathlib.Path(sys.argv[1]) / "data"
SAME = {"Jammu & Kashmir": "Jammu and Kashmir"}; states = {s["name"] for s in json.loads((H / "states.json").read_text())}
FIX = {("Arunachal Pradesh", 2024): ("BJP", 10)}  # ten BJP candidates elected unopposed are missing from ECI's detailed file
with tempfile.NamedTemporaryFile(suffix=".db") as t:
    t.write(gzip.open(D / "state_assemblies.db.gz").read()); t.flush(); db = sqlite3.connect(t.name)
    names = {(s, y, p): n for s, y, p, n in db.execute("select state, year, party, name from ae_parties") if n}
anyname = {}
for (s, y, p), n in sorted(names.items(), key=lambda x: x[0][1]): anyname[p] = n
won = collections.defaultdict(list)
for r in csv.DictReader(open(D / "ae_party_trends.csv")):
    if int(r["won"]): won[r["state"], int(r["year"])].append([r["party"], int(r["won"])])
miss = {(r["state"], int(r["year"])): int(r["missing_acs"] or 0) for r in csv.DictReader(open(D / "ae_load_report.csv"))}
nodata = collections.defaultdict(list)
for r in csv.DictReader(open(D / "ae_load_report.csv")):
    if r["status"] == "NO DATA": nodata[SAME.get(r["state"], r["state"])].append(int(r["year"]))
cand = collections.defaultdict(list)
for r in csv.DictReader(gzip.open(D / "ae_candidates.csv.gz", "rt")):
    if r["won"] == "1": cand[r["state"], int(r["year"]), r["ac_no"]].append(r)
twice = collections.Counter()  # a contested seat listed a second time as "unopposed" is a slip in the results file: count it once
for (s, y, _), v in cand.items():
    if any(int(r["votes"] or 0) for r in v): twice.update((s, y, r["party"]) for r in v if r["uncontested"] == "1" and not int(r["votes"] or 0))
print("counted once:", dict(twice))
out = collections.defaultdict(list); used = {}
for r in csv.DictReader(open(D / "ae_summary.csv")):
    s, y = r["state"], int(r["year"]); n = SAME.get(s, s)
    if n not in states or not won[s, y]: continue
    w = won[s, y]; m = miss[s, y]
    if (s, y) in FIX: p, k = FIX[s, y]; next(z for z in w if z[0] == p)[1] += k; m -= k
    assert sum(k for _, k in w) == int(r["seats"]) + (FIX[s, y][1] if (s, y) in FIX else 0), (s, y)
    w = [[p, k - twice[s, y, p]] for p, k in w]; w = [z for z in w if z[1]]
    w.sort(key=lambda z: (-z[1], z[0]))
    for p, _ in w: used[f"{s if s == n else n}|{y}|{p}"] = names.get((s, y, p)) or anyname.get(p, p)
    out[n].append([y, sum(k for _, k in w), int(r["electors"] or 0), float(r["turnout"] or 0), w, m])
for v in out.values(): v.sort(key=lambda z: -z[0])
(H / "assembly_elections.json").write_text("{\"no_data\": " + json.dumps(nodata) + ",\n\"names\": " + json.dumps(used, ensure_ascii=False) + ",\n\"states\": {\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in sorted(out.items())) + "\n}}\n")
print(len(out), "states", sum(map(len, out.values())), "elections", {k: v[0][:2] for k, v in out.items()})
