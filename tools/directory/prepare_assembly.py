#!/usr/bin/env python3
"""Make data/assembly_<slug>.json from the ECI assembly results.

  python3 -I prepare_assembly.py RESULTS_REPO "State Name" slug FIRST_YEAR

FIRST_YEAR = first election held on today's seat boundaries. Winners are matched by seat number;
every name that differs from the current one is printed, so a renumbered seat cannot slip through.
"""
import collections, csv, difflib, gzip, json, pathlib, re, sqlite3, sys, tempfile
H = pathlib.Path(__file__).resolve().parent / "data"; REPO = pathlib.Path(sys.argv[1]); ST, SLUG, FIRST = sys.argv[2], sys.argv[3], int(sys.argv[4])
with tempfile.NamedTemporaryFile(suffix=".db") as t:
    t.write(gzip.open(REPO / "data/state_assemblies.db.gz").read()); t.flush(); db = sqlite3.connect(t.name)
    names = {f"{y}|{p}": n for y, p, n in db.execute("select year, party_raw, name from ae_parties where (state=? or (state='Andhra Pradesh' and ?='Telangana' and year<=2014)) and year>=?", (ST, ST, FIRST)) if n}
    notes = [n for n, in db.execute("select note from ae_data_notes") if n.startswith(ST + " ") and int(re.search(r"\d{4}", n)[0]) >= FIRST]
cand = collections.defaultdict(list)
def take(r):
    """Seat number today, or None. Up to 2014 Telangana was seats 1-119 of undivided Andhra Pradesh, and today's Andhra Pradesh seats 120-294."""
    y, n = int(r["year"]), int(r["ac_no"])
    if y < FIRST: return None
    if y <= 2014 and r["state"] == "Andhra Pradesh" and ST in ("Andhra Pradesh", "Telangana"): return (n if n <= 119 else None) if ST == "Telangana" else (n - 119 if n > 119 else None)
    return n if r["state"] == ST else None
for r in csv.DictReader(gzip.open(REPO / "data/ae_candidates.csv.gz", "rt")):
    if take(r) and r["party"] != "NOTA": cand[take(r), int(r["year"])].append(r)
con = {(take(r), int(r["year"])): r for r in csv.DictReader(open(REPO / "data/ae_constituencies.csv")) if take(r)}
for k, v in cand.items():  # a second, empty "elected unopposed" row for a seat that was contested is a slip in the results file
    if any(int(r["votes"] or 0) for r in v): cand[k] = [r for r in v if not (r["uncontested"] == "1" and not int(r["votes"] or 0))]
seg = {s["no"]: s["name"] for s in json.loads((H / f"state_{SLUG}.json").read_text())["segments"]}
P = lambda c: {"CPI(M)": "CPM", "AAAP": "AAP", "JnP": "JSP"}.get(c, c)  # the codes the Lok Sabha pages use
names = {f"{k.split('|')[0]}|{P(k.split('|')[1])}": v for k, v in names.items()}
K = lambda s: re.sub(r"[^A-Z]", "", re.sub(r"\((SC|ST|GEN)\)|%.*", "", s.upper()))
seats = {str(n): [] for n in sorted(seg)}
for (no, y), cs in sorted(cand.items(), key=lambda x: (x[0][0], -x[0][1])):
    cs.sort(key=lambda r: -int(r["votes"] or 0)); w = [r for r in cs if r["won"] == "1"]; l = [r for r in cs if r["won"] != "1"][:1]
    assert len(w) == 1, (no, y, len(w)); w = w[0]; c = con[no, y]
    if difflib.SequenceMatcher(None, K(c["ac_name"]), K(seg[no])).ratio() < .75: print("CHECK name", no, y, c["ac_name"], "| today", seg[no])
    seats[str(no)].append([y, w["candidate"], P(w["party_raw"]), int(w["votes"] or 0), round(float(w["vote_share"] or 0), 2), int(w["uncontested"]), [l[0]["candidate"], P(l[0]["party_raw"]), int(l[0]["votes"] or 0)] if l else None, int(c["electors"] or 0), float(c["turnout"] or 0)])
extra = json.loads((H / "rules.json").read_text())["assembly_unopposed"].get(ST, {})  # seats ECI's file leaves out because nobody else stood
for no, (y, who, pt) in extra.items():
    assert not any(h[0] == y for h in seats[no]); seats[no].insert(0, [y, who, pt, 0, 0, 1, None, 0, 0])
years = sorted({y for _, y in cand}, reverse=True)
(H / f"assembly_{SLUG}.json").write_text("{\n" + f'"years": {years},\n"names": {json.dumps(names, ensure_ascii=False)},\n"notes": {json.dumps(notes, ensure_ascii=False)},\n"seats": ' + "{\n" + ",\n".join(f'"{n}": {json.dumps(h, ensure_ascii=False)}' for n, h in seats.items()) + "\n}}\n")
print(ST, len(seats), "seats", years, notes, "missing", [(n, y) for n in seg for y in years if (n, y) not in cand])
print("latest result:", collections.Counter(h[0][2] for h in seats.values()))
