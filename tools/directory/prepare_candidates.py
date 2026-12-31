#!/usr/bin/env python3
"""Make data/candidates_<slug>.json: everyone who stood in a state's latest assembly general election.

  python3 -I prepare_candidates.py RESULTS_REPO "State Name" slug

Only name, party and votes are kept. ECI's file also has age, sex and social category: leave them out.
Stops if a seat is missing, if the votes do not add up to ECI's total, or if the winner differs from assembly_<slug>.json.
"""
import collections, csv, gzip, json, pathlib, sys
H = pathlib.Path(__file__).resolve().parent / "data"; REPO, ST, SLUG = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
A = json.loads((H / f"assembly_{SLUG}.json").read_text()); Y = A["years"][0]
P = lambda c: {"CPI(M)": "CPM", "AAAP": "AAP", "JnP": "JSP"}.get(c, c)  # as in prepare_assembly.py
con = {int(r["ac_no"]): r for r in csv.DictReader(open(REPO / "data/ae_constituencies.csv")) if r["state"] in (ST, ST.replace(" and ", " & ")) and int(r["year"]) == Y}
C = collections.defaultdict(list); nota = {}; src = set()
for r in csv.DictReader(gzip.open(REPO / "data/ae_candidates.csv.gz", "rt")):
    if r["state"] not in (ST, ST.replace(" and ", " & ")) or int(r["year"]) != Y: continue
    n, v = int(r["ac_no"]), int(r["votes"] or 0); src.add(r["source"])
    if r["party"] == "NOTA": nota[n] = v
    else: C[n].append([r["candidate"].strip(), P(r["party_raw"]), v])
seats = {}
for n in map(int, A["seats"]):
    h = A["seats"][str(n)][0]; c = sorted(C[n], key=lambda x: -x[2]) or ([[h[1], h[2], 0]] if h[5] or not h[6] else [])  # ECI leaves some unopposed seats out
    assert c, f"seat {n}: no candidates"
    if h[6] and not h[5]:
        assert sum(x[2] for x in c) == int(con[n]["valid_votes"]), f"seat {n}: votes add up to {sum(x[2] for x in c)}, ECI says {con[n]['valid_votes']}"
        assert (c[0][1], c[0][2]) == (h[2], h[3]) and c[1][2] == h[6][2], f"seat {n}: winner or second place differs"
    seats[str(n)] = {"c": c, "nota": nota.get(n)}
(H / f"candidates_{SLUG}.json").write_text("{\n" + f'"year": {Y},\n"source": {json.dumps(sorted(src))},\n"seats": ' + "{\n" + ",\n".join(f'"{n}": {json.dumps(v, ensure_ascii=False)}' for n, v in seats.items()) + "\n}}\n")
print(ST, Y, len(seats), "seats,", sum(len(v["c"]) for v in seats.values()), "candidates")
