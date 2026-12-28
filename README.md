# SAPTANGA Labs Insights

Blog pages for https://saptanga.com/insights/. Hostinger pulls this repository into `public_html/insights`.
Each article lives in its own folder with an `index.html`. Shared styles and scripts come from the main site (`/assets/`).

## Political Directory (`directory/`)

Pages under https://saptanga.com/insights/directory/ are generated. Do not edit them by hand.

    python3 tools/directory/build.py      # write directory/ and the marked block in sitemap.xml
    python3 tools/directory/verify.py     # links, sources, dates, ECI spot-checks; must pass before publishing
    python3 tools/directory/covers.py     # redraw share images (needs playwright)

See `tools/directory/README.md` for sources, licences and how to add a state.
