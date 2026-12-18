# Tenger listing cards

Designed carousel cards for Tenger Immobilier's Meta listing ads, built from her live listings.

- **Data:** the Google Sheet "Tenger — Meta listings feed (auto, do not edit)", filled from Source.Immo (the system behind tengerimmobilier.com). Neighbourhood comes from each listing's page address on her website.
- **`render.py`** draws one 1080x1350 card per listing in the live carousel layout (photo on top, black panel with address, neighbourhood, specs, price, Centris number).
- **`build.py`** reads the sheet, re-renders only listings that changed, removes listings that sold or leased, and writes `site/cards/`, `site/feed.csv` (the Meta feed with `image_link` pointing at the cards) and `site/index.html` (Margad's preview page).
- **Workflow:** `.github/workflows/cards.yml`. The 4-hour schedule is OFF until Margad approves. Run it by hand from the Actions tab.

Status (2026-12-18): built, not live. Meta still uses the plain listing photos.
