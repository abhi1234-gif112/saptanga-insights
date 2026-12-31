# Daily run

**Since 30 Dec 2026 every state and union territory is live** (543 Lok Sabha seats, all districts, 4,123 assembly seats). There is no next state to add. The daily job is the section just below. Parts 1 to 4 stay here for rebuilding a state, for example after a new delimitation.

Order of scripts when a state is rebuilt: `prepare_data.py` (one or two states at a time: it needs about 2 GB each) -> `prepare_names.py` -> `prepare_assembly.py` -> `prepare_candidates.py` -> `prepare_municipal.py` -> `build.py` -> `covers.py` -> `build.py` -> `verify.py`.

## The daily job (since 31 Dec 2026)

1. **Changes since the last run.** Look for sitting MPs and MLAs who died, resigned, were disqualified, were reinstated by a court or a Speaker, won a by-election, or whose merger a Speaker accepted. Search the news, then Wikipedia's "2027 elections in India" (vacant seats) and "By-elections to the 18th Lok Sabha". Search the states voting in 2027 one by one: Punjab, Uttar Pradesh, Goa, Uttarakhand, Manipur, then Himachal Pradesh and Gujarat. Then one search for the rest of India.
   - Change `current_mps.json` / `current_mlas.json` only when two independent sources agree, or one official source says so. An announcement is not enough for a resignation: the Speaker must have accepted it.
   - A party change counts only when the Speaker or the assembly has accepted it. Otherwise keep the party that won the seat and add a neutral `note`.
   - "Convicted", "expelled" or "suspended" does not mean the seat is vacant. Look for the assembly secretariat's notice. (Dharwad was wrongly shown vacant until 30 Dec 2026.)
2. **One state checked in full.** Take the first state in `upkeep.order` of `queue.json` whose date in `upkeep.full_check` is missing or oldest. Compare every member, party and vacancy with the assembly's own website, or the CEO's or Assembly's published list; use Wikipedia or Netakaun only as the second source. Only then set that state's `verified` to today and record the date in `upkeep.full_check`. If the assembly's site cannot be read, write that in `upkeep.notes`, do not move the date, and take the next state.
   - Never set `verified` for a state that was not checked in full. A single change does not count as a full check.
3. **One open point**, if time is left: `open_points` in `queue.json`.
4. Build, verify, look at the changed pages, publish (part 4). If nothing changed, publish nothing.

When the ECI announces a state's results, that state needs a rebuild with the new results (`prepare_assembly.py`, `prepare_assembly_history.py`) once the ECI file is in the results repository. Tell Abhi; do not type results in by hand.

Watch now: Dharwad (Karnataka), where a new disqualification notice may come; the two Manipur MLAs and three Uttar Pradesh MLAs who joined the BJP without a recorded Speaker's decision; the 20 Trinamool MPs.

## Party symbols
`data/party_symbols.json` + `symbols/`. Pictures are from Wikimedia Commons: keep author and licence for each. Shown only next to current members. Leave a symbol out while the ECI has frozen it, or when it is not confirmed.

## First set-up of a state (older notes)

Work unattended. Accuracy beats speed: a state that is not right waits, and the live site is never left broken.

## 0. Start
1. Clone or update the repo, check out `main`, `git pull`.
2. If the queue shows a state already went live today, stop.
3. Take the first stage 1 entry with `live: null` (skip one whose `blocked` note still holds). Once a week, check whether the ECI has announced assembly polls; if the order changed, reorder the queue.
4. `sh tools/directory/fetch_raw.sh RAW` where RAW is a folder outside the repo.

## 1. Prepare
`python3 -I tools/directory/prepare_data.py RAW RAW/results SLUG` (only the new state; other state files stay as they are). Read everything it prints:
- `moved segment`, `dropped segment`: automatic. Skim for anything odd.
- `CHECK segment`: decide from the district's own site, the state CEO site or two independent sources, then add a `segment_fixes` rule with a `why`.
- `gaps in numbering`, or an uneven `segments per seat`: find the missing or misplaced segment (ECI order, state CEO site, Wikipedia page of the seat) and add a rule.
- `not drawn yet`: a new district. Find which seats it lies in and fill `district_seats` and `why_district_seats`.
Then compare the full segment -> seat list with an independent list (for example IndiaVotes' assembly seat list or Wikipedia's constituency pages).

## 2. Research (web)
- **Sitting MPs today**: every seat, from the 18th Lok Sabha member list, cross-checked with a second source. Search for by-elections, deaths, resignations, disqualifications and party changes since June 2024. A party change is shown only when the Speaker has recognised it or the member sits with the new party; give the date in `note`, in neutral words.
  Fill `current_mps.json`: `names` = 2024 winner in the usual spelling, `changes`, `verified` = today.
- **By-elections since 1952** for `byelections.json` (IndiaVotes bye-elections list plus Wikipedia), with `sources`. Margin only when the source gives it; `null` when missing or when reports disagree. Leave out any whose seat or year is doubtful. Map each to the seat as it was then.
- **Seat names**: build prints `REVIEW ... new names ... dropped names`. Any pair that is only a spelling or official rename (Hardwar/Haridwar, Trivandrum/Thiruvananthapuram) goes into `aliases`, or the history will be cut short and the page will wrongly call the seat new. Do the same for names inherited from a parent state. The opposite trap: an old name reused for a different area goes into `name_breaks`.
- **How the seats were drawn**: check `delimitation` in rules.json is right for the state (2008 order, unchanged since 1976, or a later redraw) from the ECI or an official source.
- **District renames** for `district_former` (LGD code -> earlier name), only with a source.
- **ECI checks**: read at least 8 seats (or all, if fewer) from `results.eci.gov.in/PcResultGenJune2024/candidateswise-<code><no>.htm` and add them to `eci_checks.json`; add the state's party totals.
- Party names print as ECI wrote them; fix typos through `party_names`.
- State facts such as a split go in `state_note`, one short sentence.

## 3. Build and check
`python3 tools/directory/build.py`, then `covers.py`, `build.py`, `verify.py`. All must pass. Then look at the state page, two seat pages and two district pages at 390 px and 1280 px wide: map, tap, tabs, tables, no cut-off text. Read the text as a stranger would.

Rules for every page: neutral facts only, sources and "last verified" on every page, no assets, no criminal cases, no praise or criticism, no predictions. India's outline must stay the Survey of India one. Simple English. Never edit generated pages by hand.

**Do not publish** if a check fails, sitting MPs could not be confirmed, or a seat/district link is a guess. Put a `blocked` note on the state in the queue, commit only that, and do the next state instead.

## 4. Publish
1. Set `live` to today's date in `queue.json`.
2. Commit (`Add <State> to the Political Directory`), `git pull --rebase`, push to `main`. If `index.html`, `sitemap.xml` or a template changed meanwhile, run build and verify again first. A clash in `sitemap.xml` is solved by taking theirs and running build.py.
3. Deploy with the Hostinger connector: operation `hosting_git_deploy-website-repository`, params `{username:"u422155352", domain:"saptanga.com", repository_url:"https://github.com/abhi1234-gif112/saptanga-insights.git", branch:"main", directory:"insights"}`.
4. Open the live state page and one seat page to confirm.

## 5. Keep live states true
Replaced by "The daily job" at the top.

## Known traps
- Manipur (live): the open assembly layer is misplaced around Imphal, so all 60 district links come from the CEO's district electoral maps. For any state, test the layer against the CEO's list before trusting it.
- Gujarat: ECI file gives Surat and Navsari the same number (handled). Surat was uncontested in 2024. District Vav-Tharad is new.
- Goa: Kushavati district is new. Nagaland: Meluri, Niuland, Shamator. Haryana: Hansi. Madhya Pradesh: Mauganj, Maihar, Pandhurna. Rajasthan: eight new districts. Arunachal: seven. Mizoram: Saitual. Andhra Pradesh: Markapuram, Polavaram.
- Delhi: districts were reorganised to 13. The open outline files show the old 11, and old and new districts share names, so today's outlines are wrong for Delhi: research each segment's district and do not draw district outlines that are out of date.
- Assam and Jammu and Kashmir: seats redrawn in 2023 and 2022. The seat and segment files are old and are ignored; fill `segment_fixes` or `seat_districts` from the orders. J&K has 5 seats now; Srinagar was listed vacant in Dec 2026.
- Puducherry: Mahe and Yanam lie inside other states and their district links need a decision from LGD's own list.
- Maharashtra: six Shiv Sena (UBT) MPs moved to Shiv Sena in June-July 2026; Nanded had a by-election in Nov 2024.
- West Bengal: a group of TMC MPs asked to merge with another party in 2026; check how the Speaker decided. Basirhat and Tamluk were vacant. Meghalaya: Shillong was vacant.
- ECI tags Arunachal, Nagaland and Ladakh seats as ST in one file; the ECI Atlas says they are not reserved (handled).

## Stage 2: assembly constituencies
When all stage 1 states are live, add one page per assembly constituency, state by state in election order, at `/insights/directory/<state>/assembly/<seat>/`: sitting MLA and party, every winner with party and margin (data: `data/state_assemblies.db.gz` in the results repo), reservation, its Lok Sabha seat and district, map where a current outline exists, sources and "last verified". Extend the generator and verify.py, keep the same design and rules, link the pages from the Lok Sabha seat, district and state pages. Build one state first, publish it, and give Abhi the link. If a state's pages would push one sitemap past 45,000 URLs, split it.

Manipur is the model (live 30 Dec 2026). For each state:
1. `python3 -I tools/directory/prepare_assembly.py RAW/results "State Name" slug FIRST_YEAR`. FIRST_YEAR is the first election on today's boundaries (usually the first after the 2008 order). Explain every `CHECK name` line.
2. Add the state to `data/current_mlas.json`: names, `changes` (deaths, resignations, by-elections, party changes the assembly has recorded), `expect` (seats won by party, from an independent source), `sources`, `verified`.
3. Build, covers, build, verify, look, publish, and record it under `stage2_assembly_seats.live` in the queue.

## Municipal corporations
`prepare_municipal.py RAW CITIES_JSON` writes `data/municipal.json` (run it after `prepare_data.py` for each new state, so its cities appear on the state map). CITIES_JSON is `data/cities_in.json` (GeoNames, CC BY 4.0). Corrections live in `data/municipal_rules.json`. Mayors go in `data/mayors.json`, one whole state at a time and only when two places agree; Wikipedia's all-India mayor list has errors.
City outlines, area and position are written by the same script (sources and exceptions: `outline` in `municipal_rules.json`; `NO OUTLINE` lines are cities still shown as a ring). Populations: `municipal_population.json`. Ward counts show only for codes in `wards_checked`.

## Assembly layer on a state map
Off by default. Before switching it on, test the open outline file: every seat must lie at least 80% inside its own district and Lok Sabha seat, and the Chief Electoral Officer's list must agree. If it passes, add the state to `ac_map` in rules.json (`drop` for rows of another state, `gap` for a missing seat) and read the `moved` and `CHECK assembly outline` lines. If it fails (Manipur), add a sentence to `no_ac_map`.

## Assembly election results
`prepare_assembly_history.py RAW/results` writes `data/assembly_elections.json` for all states. Run it again after each assembly election, once the results repository has the new ECI file. When a state gets its MLA pages, check `reserved` (SC and ST counts) against ECI's latest result file: the outline file's reservations have errors.

## Page layout
Long pages are split into tabs by `panels()` in build.py. The stylesheet address carries a version (`?v=`), so style changes reach phones at once: keep it.
