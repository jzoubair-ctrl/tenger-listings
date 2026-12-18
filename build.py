"""Tenger listing cards pipeline.

1. Read the live listings feed (Google Sheet CSV export, filled from Source.Immo).
2. For each listing: find its borough (from tengerimmobilier.com's listing URL),
   download its first photo, render the card (render.py).
3. Write site/cards/<id>.jpg, site/feed.csv (same feed, image_link -> designed card)
   and site/index.html (Margad's always-current preview page).
Cards are only re-rendered when the listing's title, price, description or photo changed.

Usage: python3 build.py <site_dir> <public_base_url>
"""
import csv, hashlib, html, io, json, os, sys, urllib.request, datetime
from render import render

SHEET_CSV = ("https://docs.google.com/spreadsheets/d/"
             "1bfoWjSUw57V6y8K1rkb_cRbDYHIDM_9lAsK8gPPmwVU/export?format=csv")
RENDER_HASH = hashlib.sha1(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "render.py"), "rb").read()).hexdigest()
UA = {"User-Agent": "Mozilla/5.0 (Tenger listing cards)"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(), r.geturl()


def borough_slug(link):
    _, final = get(link)  # /propriete/<id>/ redirects to /proprietes/montreal/<borough>/<deal>/<id>/
    parts = [p for p in final.split("/") if p]
    try:
        return parts[parts.index("proprietes") + 2]
    except (ValueError, IndexError):
        return "montreal"


def main(site, base):
    base = base.rstrip("/")
    os.makedirs(f"{site}/cards", exist_ok=True)
    os.makedirs(f"{site}/.cache/photos", exist_ok=True)
    manifest_path = f"{site}/.cache/manifest.json"
    manifest = json.load(open(manifest_path)) if os.path.exists(manifest_path) else {}

    raw, _ = get(SHEET_CSV)
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    rows = [r for r in rows if r.get("availability") == "in stock"]
    live_ids = set()

    for r in rows:
        lid = r["id"]
        live_ids.add(lid)
        key = hashlib.sha1(json.dumps([r["title"], r["price"], r["description"],
                                       r["image_link"], RENDER_HASH]).encode()).hexdigest()
        card = f"{site}/cards/{lid}.jpg"
        if manifest.get(lid, {}).get("key") == key and os.path.exists(card):
            r["neighbourhood_slug"] = manifest[lid]["slug"]
            continue
        photo = f"{site}/.cache/photos/{lid}.jpg"
        open(photo, "wb").write(get(r["image_link"])[0])
        r["neighbourhood_slug"] = borough_slug(r["link"])
        r["photo_path"] = photo
        render(r, card)
        manifest[lid] = {"key": key, "slug": r["neighbourhood_slug"]}
        print("rendered", lid, r["title"])

    for lid in list(manifest):  # listings that sold or leased drop out
        if lid not in live_ids:
            manifest.pop(lid)
            if os.path.exists(f"{site}/cards/{lid}.jpg"):
                os.remove(f"{site}/cards/{lid}.jpg")
            print("removed", lid)
    json.dump(manifest, open(manifest_path, "w"), indent=1)

    # Feed for Meta: identical to the sheet, but image_link points at the designed card.
    out = io.StringIO()
    fields = [f for f in rows[0].keys() if f not in ("neighbourhood_slug", "photo_path")]
    w = csv.DictWriter(out, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({**r, "image_link": f"{base}/cards/{r['id']}.jpg"})
    open(f"{site}/feed.csv", "w", encoding="utf-8").write(out.getvalue())

    write_page(site, rows)


def write_page(site, rows):
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5)))
    stamp = now.strftime("%Y-%m-%d %H:%M")
    rent = sum(1 for r in rows if r["custom_label_1"] == "rent")
    cards = "\n".join(
        f'<a class="card" href="{html.escape(r["link"])}" target="_blank" rel="noopener">'
        f'<img src="cards/{r["id"]}.jpg?v={stamp.replace(" ", "").replace(":", "")}" loading="lazy" '
        f'alt="{html.escape(r["title"])}"></a>'
        for r in rows)
    page = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>Tenger Immobilier · Annonces dans vos publicités</title>
<style>
body{{margin:0;font-family:"Liberation Sans",Arial,Helvetica,sans-serif;background:#f4f4f2;color:#111}}
header{{padding:40px 6vw 24px;max-width:1200px;margin:auto}}
h1{{font-size:30px;margin:0 0 6px;letter-spacing:-.01em}}
.en{{color:#555;font-size:17px;margin:0 0 18px}}
.meta{{font-size:15px;color:#333;line-height:1.6}}
.meta b{{color:#1e308c}}
main{{max-width:1200px;margin:auto;padding:0 6vw 60px;display:grid;
grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:18px}}
.card img{{width:100%;display:block;border-radius:6px;box-shadow:0 1px 6px rgba(0,0,0,.12)}}
footer{{text-align:center;font-size:13px;color:#777;padding:0 0 40px}}
</style></head><body>
<header>
<h1>Vos annonces dans les publicités Meta</h1>
<p class="en">Your listings in the Meta ads</p>
<p class="meta"><b>{len(rows)}</b> annonces en ce moment ({rent} à louer, {len(rows) - rent} à vendre) · {len(rows)} listings right now<br>
Mis à jour / Updated: {stamp} (heure de Montréal) · Cette page se met à jour automatiquement toutes les 4 heures. This page refreshes on its own every 4 hours.<br>
Cliquez sur une carte pour voir l’annonce sur votre site. Click a card to open the listing on your website.</p>
</header>
<main>
{cards}
</main>
<footer>KINGSIDE pour Tenger Immobilier</footer>
</body></html>"""
    open(f"{site}/index.html", "w", encoding="utf-8").write(page)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
