"""Render Tenger listing carousel cards (1080x1350) matching the live Meta ad cards.

Layout copied from the live card "6580, av. Papineau, app. 2" (Meta image v3_apt2.jpg):
photo on top (1080x840), black panel below with address, neighbourhood,
specs, price and Centris number.

Usage: python3 render.py listings.json out_dir
listings.json: list of {id, title, description, price, custom_label_0, custom_label_1,
                        neighbourhood_slug, photo_path}
"""
import json, re, sys, os
from PIL import Image, ImageDraw, ImageFont

W, H, PHOTO_H = 1080, 1350, 840
X = 80
BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
WHITE = (255, 255, 255)
LAVENDER = (185, 190, 232)
BLACK = (3, 3, 3)
MAX_TEXT_W = W - 2 * X

BOROUGHS = {
    "rosemont-la-petite-patrie": "Rosemont–La Petite-Patrie",
    "le-sud-ouest": "Le Sud-Ouest",
    "le-plateau-mont-royal": "Le Plateau-Mont-Royal",
    "ville-marie": "Ville-Marie",
    "verdun": "Verdun",
    "villeray-saint-michel-parc-extension": "Villeray–Saint-Michel–Parc-Extension",
    "mercier-hochelaga-maisonneuve": "Mercier–Hochelaga-Maisonneuve",
    "outremont": "Outremont",
    "ahuntsic-cartierville": "Ahuntsic-Cartierville",
    "cote-des-neiges-notre-dame-de-grace": "Côte-des-Neiges–Notre-Dame-de-Grâce",
    "saint-laurent": "Saint-Laurent",
    "lachine": "Lachine",
    "lasalle": "LaSalle",
    "verdun-ile-des-soeurs": "Verdun",
    "saint-leonard": "Saint-Léonard",
    "anjou": "Anjou",
    "montreal-nord": "Montréal-Nord",
    "riviere-des-prairies-pointe-aux-trembles": "Rivière-des-Prairies–Pointe-aux-Trembles",
    "l-ile-bizard-sainte-genevieve": "L’Île-Bizard–Sainte-Geneviève",
    "pierrefonds-roxboro": "Pierrefonds-Roxboro",
}


def neighbourhood(slug):
    s = slug.removeprefix("montreal-")
    return BOROUGHS.get(s, " ".join(w.capitalize() for w in s.split("-")))


def fmt_num(n):
    return f"{int(round(n)):,}".replace(",", "\u00a0")


def address_lines(title, category):
    # "À louer · 6580 Av. Papineau, #2 · 1 395 $/mois" -> ["6580, av. Papineau", "app. 2"]
    addr = title.split("·")[1].strip()
    unit = None
    m = re.search(r",\s*#\s*(\S+)$", addr)
    if m:
        unit = m.group(1)
        addr = addr[: m.start()]
    addr = re.sub(r"^(\d[\d\-]*)\s+", r"\1, ", addr)
    for a, b in [("Av.", "av."), ("Rue", "rue"), ("Boul.", "boul."), ("Ch.", "ch."), ("Place", "place")]:
        addr = re.sub(rf"\b{re.escape(a)}(?=\s)", b, addr)
    lines = [addr]
    if unit:
        lines.append(("app. " if category == "RESIDENTIAL" else "local ") + unit)
    return lines


def price_line(price, deal, title):
    amount = float(price.split()[0])
    if "pi²" in title:
        return f"{fmt_num(amount)} $/pi² (sq ft)"
    if deal == "rent":
        return f"{fmt_num(amount)} $/mois (month)"
    return f"{fmt_num(amount)} $"


def specs_line(desc):
    parts = []
    words = {"une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5}
    m = re.search(r"(\d+|une|deux|trois|quatre|cinq)\s+chambres?\b", desc, re.I)
    if m:
        n = m.group(1).lower()
        n = words.get(n, n)
        n = int(n)
        parts.append(f"{n} chambre{'s' if n > 1 else ''} / bedroom{'s' if n > 1 else ''}")
    m = re.search(r"(\d[\d\s\u00a0]*)\s*(pi²|pc)\b", desc)
    if m:
        n = int(re.sub(r"\D", "", m.group(1)))
        parts.append(f"{fmt_num(n)} pi² / sq ft")
    return " · ".join(parts) or None


def wrap(draw, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= max_w:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    # never leave a single word alone on the last line
    if len(lines) > 1 and len(lines[-1].split()) == 1:
        prev = lines[-2].split()
        lines[-2], lines[-1] = " ".join(prev[:-1]), prev[-1] + " " + lines[-1]
    return lines


def cover(img, w, h):
    r = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * r), round(img.height * r)), Image.LANCZOS)
    l, t = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((l, t, l + w, t + h))


def render(item, out):
    card = Image.new("RGB", (W, H), BLACK)
    card.paste(cover(Image.open(item["photo_path"]).convert("RGB"), W, PHOTO_H), (0, 0))
    d = ImageDraw.Draw(card)
    f_addr = ImageFont.truetype(BOLD, 54)
    f_hood = ImageFont.truetype(REG, 33)
    f_spec = ImageFont.truetype(REG, 37)
    f_price = ImageFont.truetype(BOLD, 38)
    f_small = ImageFont.truetype(REG, 25)

    blocks = []  # (lines, font, colour, line_height, gap_after)
    addr = []
    for ln in address_lines(item["title"], item["custom_label_0"]):
        addr += wrap(d, ln, f_addr, MAX_TEXT_W)
    blocks.append((addr, f_addr, WHITE, 60, 20))
    blocks.append(([neighbourhood(item["neighbourhood_slug"])], f_hood, LAVENDER, 40, 18))
    spec = specs_line(item["description"])
    if spec:
        blocks.append((wrap(d, spec, f_spec, MAX_TEXT_W), f_spec, WHITE, 44, 12))
    blocks.append(([price_line(item["price"], item["custom_label_1"], item["title"])], f_price, WHITE, 46, 34))
    blocks.append(([f"Centris n° {item['id']}"], f_small, LAVENDER, 30, 0))

    total = sum(len(b[0]) * b[3] + b[4] for b in blocks)
    y = PHOTO_H + (H - PHOTO_H - total) // 2
    for lines, font, col, lh, gap in blocks:
        for ln in lines:
            d.text((X, y), ln, font=font, fill=col)
            y += lh
        y += gap
    card.save(out, quality=92)


if __name__ == "__main__":
    items = json.load(open(sys.argv[1]))
    os.makedirs(sys.argv[2], exist_ok=True)
    for it in items:
        render(it, os.path.join(sys.argv[2], f"{it['id']}.jpg"))
        print("rendered", it["id"])
