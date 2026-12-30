#!/usr/bin/env python3
"""Give every assembly seat the name and reservation of ECI's latest result file. Run after prepare_data.py.

  python3 -I prepare_names.py RESULTS_REPO slug ...

The outline file cuts long names short and has some reservations wrong. Exceptions: segment_names and
segment_general in rules.json. Two seats with one name in a state get their district in brackets.
"""
import collections, csv, json, pathlib, re, sys
H = pathlib.Path(__file__).resolve().parent / "data"; REPO = pathlib.Path(sys.argv[1]); R = json.loads((H / "rules.json").read_text())
L = collections.defaultdict(lambda: collections.defaultdict(dict))
for r in csv.DictReader(open(REPO / "data/ae_constituencies.csv")): L[r["state"]][int(r["year"])][int(r["ac_no"])] = (r["ac_name"], r["reserved"])
def cased(n):
    n = re.sub(r"\((SC|ST|BL|GEN)\)", "", n).strip(); n = re.sub(r"\s*[-–]\s*", "-", n); n = re.sub(r"\s+", " ", n).strip(" .-"); n = re.sub(r"\.(?=[A-Za-z]{2})", ". ", n)
    if n.upper() == n or n.lower() == n: n = re.sub(r"[A-Za-z']+", lambda m: m[0].capitalize(), n)
    n = re.sub(r"\b([A-Z])\.\s?(?=[A-Z]\b)", r"\1. ", n); n = re.sub(r" ?\((North|South|East|West|Urban|Rural|Station|Jamod)\)", r" \1", n)
    return re.sub(r"\b(Of|And|Ka|Ki|Ke)\b", lambda m: m[0].lower() if m.start() else m[0], n.replace(" & ", " and "))
for slug in sys.argv[2:]:
    p = H / f"state_{slug}.json"; s = json.loads(p.read_text()); st = s["name"]
    if not s["segments"] or st not in L: continue
    ys = sorted(L[st]); new = {**L[st][ys[-2]], **L[st][ys[-1]]}  # the year before fills seats the newest file leaves out
    for x in s["segments"]:
        n, r = new[x["no"]]; x["name"] = R["segment_names"].get(st, {}).get(str(x["no"])) or cased(n)
        x["res"] = "" if r == "GEN" or x["no"] in R["segment_general"].get(st, ()) else r
    dn = {d["code"]: R["district_names"].get(str(d["code"]), d["name"]) for d in s["districts"]}; c = collections.Counter(x["name"].lower() for x in s["segments"])
    for x in s["segments"]:
        if c[x["name"].lower()] > 1: x["name"] += f" ({dn[x['district']]})"
    assert len({x["name"].lower() for x in s["segments"]}) == len(s["segments"]), "two seats still share a name"
    p.write_text(json.dumps(s, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(st, dict(collections.Counter(x["res"] or "GEN" for x in s["segments"])), [x["name"] for x in s["segments"] if "(" in x["name"]])
