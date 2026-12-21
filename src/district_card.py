"""District 'X-Ray' opening card (inspired by the owner's reference): dark card, district map coloured by 2022 winner with a party
badge on every seat, big district name, seat-count chips. Usage: python3 src/district_card.py SAHARANPUR out.png"""
import math, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import reel_lib as RL
from reel_lib import *  # noqa
import narration as NA

GEO = Geo()
SM = NA.SM
W_, H_ = 1080, 1920
MAPY, MAPH = 400, 900
ORDER = sorted(SM.district.unique(), key=lambda d: int(SM[SM.district == d].seat_no.min()))
LABEL = {"BJP": "BJP", "SP": "SP", "BSP": "BSP", "INC": "INC", "RLD": "RLD", "AD(S)": "AD(S)", "ADS": "AD(S)", "SBSP": "SBSP", "NISHAD": "NISHAD", "NINSHAD": "NISHAD"}


def bg():
    im = Image.new("RGB", (W_, H_))
    px = ImageDraw.Draw(im)
    for y in range(0, H_, 4):
        px.rectangle([0, y, W_, y + 4], fill=mix((44, 30, 28), (14, 10, 12), 1 - y / H_))
    d = ImageDraw.Draw(im, "RGBA")
    for y in range(0, H_, 46):  # faint brick rows
        d.line([0, y, W_, y], fill=(0, 0, 0, 38), width=2)
        for x in range(((y // 46) % 2) * 60, W_, 120):
            d.line([x, y, x, y + 46], fill=(0, 0, 0, 30), width=2)
    return im


def lotus(d, x, y, r):
    for a in (-60, -30, 0, 30, 60):
        t = math.radians(a - 90)
        cx, cy = x + math.cos(t) * r * 0.42, y + math.sin(t) * r * 0.42
        d.ellipse([cx - r * 0.22, cy - r * 0.42, cx + r * 0.22, cy + r * 0.42], fill=(255, 236, 200), outline=(200, 90, 20)) if a == 0 else \
            d.polygon([(x, y + r * 0.45), (x + math.cos(t) * r * 0.85 - r * 0.18, y + math.sin(t) * r * 0.85), (x + math.cos(t) * r * 0.85 + r * 0.18, y + math.sin(t) * r * 0.85)], fill=(255, 236, 200), outline=(200, 90, 20))
    d.ellipse([x - r * 0.5, y + r * 0.2, x + r * 0.5, y + r * 0.62], fill=(60, 140, 60))


def cycle(d, x, y, r):
    w = r * 0.36
    for cx in (x - r * 0.42, x + r * 0.42):
        d.ellipse([cx - w, y + r * 0.08 - w, cx + w, y + r * 0.08 + w], outline=(255, 255, 255), width=3)
    d.line([x - r * 0.42, y + r * 0.08, x, y - r * 0.22, x + r * 0.42, y + r * 0.08], fill=(255, 255, 255), width=3)
    d.line([x, y - r * 0.22, x + r * 0.2, y - r * 0.4], fill=(255, 255, 255), width=3)
    d.line([x - r * 0.1, y - r * 0.34, x - r * 0.3, y - r * 0.34], fill=(255, 255, 255), width=3)


def badge(d, x, y, party, r=24):
    p = str(party).strip().upper()
    col = party_col(p)
    d.ellipse([x - r - 3, y - r - 3, x + r + 3, y + r + 3], fill=(20, 14, 16))
    d.ellipse([x - r, y - r, x + r, y + r], fill=mix(col, (255, 255, 255), 0.25) if p == "BJP" else col, outline=(255, 255, 255), width=2)
    if p == "BJP": lotus(d, x, y, r)
    elif p == "SP": cycle(d, x, y, r)
    else: text(d, x, y - r * 0.5, LABEL.get(p, p)[:4], 17 if len(p) > 3 else 20, INK, "m", stroke=1)


def chip(d, x, y, s, size, fill, fg=INK, pad=22, outline=None):
    w = tw(d, s, size) + pad * 2
    d.rounded_rectangle([x, y, x + w, y + size + 22], 12, fill=fill, outline=outline, width=2)
    text(d, x + pad, y + 8, s, size, fg)
    return w


def render(district, day=None):
    seats = [int(n) for n in SM[SM.district == district].seat_no]
    win = NA.RY[2022]
    parties = {n: str(win.loc[n].winner_party) for n in seats}
    idx = ORDER.index(district) + 1
    im = bg(); d = ImageDraw.Draw(im, "RGBA")
    # header
    d.rounded_rectangle([60, 120, 150, 210], 22, fill=(250, 250, 250))
    text(d, 105, 128, "व", 72, (30, 20, 20), "m")
    text(d, 175, 118, "VOTENAMA", 54, INK)
    text(d, 175, 176, "X-RAY • यूपी का संग्राम", 30, (255, 205, 60))
    x = 60
    x += chip(d, x, 260, f"DISTRICT : {district}", 28, (60, 44, 40), pad=18) + 14
    chip(d, x, 260, f"{idx} of 75", 28, (255, 205, 60), (30, 20, 20), pad=18)
    chip(d, 60, 336, "ROAD TO UP 2027", 40, (232, 70, 40), pad=26)
    text(d, 62, 410, "2022 Vidhan Sabha result", 28, (225, 215, 215), bold=False)
    # map (temporarily enlarge the viewport)
    old = (RL.VY, RL.VH); RL.VY, RL.VH = MAPY + 40, MAPH; RL._MASK = None
    cam = cam_for(GEO.bounds(seats), fill=0.80, smax=6000)
    a = np.full(404, 0.0); a[seats] = 1.0
    colmap = {n: party_col(parties.get(n, win.loc[n].winner_party)) for n in range(1, 404)}
    m = draw_map(GEO, cam, colmap, a, emph=seats)
    paste_map(im, m)
    d = ImageDraw.Draw(im, "RGBA")
    for n in seats:
        px_, py_ = project_pt(*GEO.cent[n], cam)
        badge(d, px_, py_, parties[n], 25)
    RL.VY, RL.VH = old; RL._MASK = None
    # big name + seat counts
    nm = district.title().upper()
    text(d, 540, 1405, nm, fit_size(d, nm, 150, 980, 70), INK, "m", stroke=3)
    cnt = {}
    for p in parties.values(): cnt[p.upper()] = cnt.get(p.upper(), 0) + 1
    chips = sorted(cnt.items(), key=lambda kv: -kv[1])
    wtot = sum(tw(d, f"{LABEL.get(p, p)} {c}", 54) + 120 + 20 for p, c in chips) - 20
    cx = 540 - wtot / 2
    for p, c in chips:
        s = f"{LABEL.get(p, p)} {c}"; w = tw(d, s, 54) + 120
        d.rounded_rectangle([cx, 1600, cx + w, 1700], 26, fill=mix(party_col(p), (20, 14, 16), 0.55), outline=party_col(p), width=4)
        badge(d, cx + 46, 1650, p, 28)
        text(d, cx + 90, 1618, s, 54, INK, stroke=2)
        cx += w + 20
    text(d, 540, 1745, f"{len(seats)} सीटें • 2022 विधानसभा नतीजा", 34, (225, 215, 215), "m", bold=False)
    if day: text(d, 540, 1795, f"दिन {day} • रोज़ 2 वीडियो", 30, (255, 205, 60), "m")
    return im


if __name__ == "__main__":
    render(sys.argv[1].upper(), 1).save(sys.argv[2]); print("saved", sys.argv[2])
