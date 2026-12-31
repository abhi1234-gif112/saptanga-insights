# Directory build

| Data | Source | Licence |
|---|---|---|
| Lok Sabha results 1951–2024 | github.com/sameerumralkar/india-lok-sabha-results (from ECI reports) | MIT |
| Districts, tehsils, blocks, panchayats | github.com/ashutoshsinghai/lgd-india, snapshot in `data/snapshot.json` | GODL-India (the LGD portal shows no explicit licence; the repo relies on the government default) |
| State and district outlines | Survey of India, via github.com/ramSeraph/indian_admin_boundaries | CC0, attribution requested |
| Constituency outlines, assembly segments | LGD / Bharatmaps, same repository | CC0, attribution requested |

kamalkavin96/LocalGovDirectoryIndia was checked and not used: it holds no data files.

## Files
- `prepare_data.py` turns raw downloads into `data/*.json`. `build.py` and `verify.py` need only plain Python.
- `seat_finder.js` + `build_finder()` in build.py: the seat finder page. Its data file is written on every build from the same rows as the state pages, so there is nothing to update by hand. Keep it to facts: no ratings, forecasts or labels such as "safe" or "weak" seats.
- `hub_search.js` + `build_search()`: the search box on the India page. `data/old_names.json` holds old and new place names, for search only.
- `tidy()` cleans names; `namesakes()` adds the "Not the same person as" line wherever two sitting members share a name.
- `prepare_candidates.py` -> `data/candidates_<slug>.json`: everyone who stood in the latest assembly election, with votes. Name, party and votes only: no age, sex, category or photos. `data/party_names_minor.json` names the small parties; unknown codes stay codes.
- `data/current_mps.json`: sitting MPs. Put by-election winners, vacancies and party changes in `changes`, and update `verified`.
- `data/byelections.json`: by-elections, which ECI general-election reports leave out.
- `data/rules.json`: spelling aliases, corrections to source errors (each with its reason), ECI seat counts.
- `data/eci_checks.json`: figures read by hand from results.eci.gov.in, compared on every verify run.

## Known source errors, handled
- Results file tags 51 ST seats in 2024; ECI says 47. The India page uses ECI's counts. Fix the four seats (Arunachal East and West, Ladakh, Nagaland) when those states are built.
- Results file leaves the 2009 reservation status blank.
- Surat and Navsari share seat number 24 in the 2024 rows.
- Segment layer: Kheragarh missing, Salon under the wrong district, Noorpur under the wrong Lok Sabha seat.

## Adding a state
1. `sh fetch_raw.sh RAW`, then run `prepare_data.py RAW RAW/results <slug>`.
2. Add its MPs, by-elections, aliases and ECI checks to `data/`. Check for seats that reuse an old name for a different area (`name_breaks`).
3. Follow `DAILY.md`, which covers every check.
