# Shared style and script of the Insights pages
- `/insights/assets/site.css` and `/insights/assets/site.js` are used by every page under `/insights/`. The main site (home, about, services...) uses its own copies in `/assets/`, outside this repository.
- `tools/site/site.js` is the readable source. After a change: `npx terser tools/site/site.js -c -m -o assets/site.js`.
- Fonts are in `/insights/fonts/` (Poppins, SIL Open Font License), not loaded from Google.
- After any change run `python3 tools/site/stamp.py`, then `python3 tools/directory/build.py`: browsers keep these files for a year, so pages must get the new `?v=`.
- `stamp.py` also lists pages whose title is over 60 or description over 160 characters.
