"""Branded series intro (~11 s) prepended to every VoteNama video: what the series is, which day, the faces of the last
three terms, and today's topic.   python3 src/series_intro.py --day 1 --topic "बेहट (सीट 1)" --out work/intro_d01.mp4
Photos: assets/people (credits in assets/people/CREDITS.md and in every caption)."""
import argparse, json, pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFilter
from reel_lib import *  # noqa

PEOPLE = ROOT / "assets" / "people"
FAST = True      # 25 Dec: avg watch time ~ intro length -> short intro (map zoom + faces), straight into the hook
T = 6.2 if FAST else 13.8
R = pd.read_csv(ROOT / "data" / "official" / "seat_results.csv", encoding="utf-8-sig")
SEATS = {y: R[R.year == y].winner_party.value_counts() for y in (2012, 2017, 2022)}
TERMS = [(2012, "अखिलेश यादव", "सपा", "SP", "akhilesh_crop.jpg"),
         (2017, "योगी आदित्यनाथ", "भाजपा", "BJP", "yogi_2018.jpg"),
         (2022, "योगी आदित्यनाथ", "भाजपा", "BJP", "yogi_2023.jpg")]
SAFFRON, GREEN = (255, 140, 40), (30, 150, 70)
_cache = {}


def photo(name, w, h, zoom=1.0, focus=0.22, radius=34):
    key = (name, w, h, round(zoom, 3), radius)
    if key in _cache: return _cache[key]
    im = Image.open(PEOPLE / name).convert("RGB")
    s = max(w / im.width, h / im.height) * zoom
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x0 = (im.width - w) // 2
    y0 = int(max(0, min(im.height - h, (im.height - h) * focus)))
    im = im.crop((x0, y0, x0 + w, y0 + h))
    m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], radius * 2, fill=255)
    m = m.resize((w, h), Image.LANCZOS)
    if len(_cache) > 40: _cache.clear()
    _cache[key] = (im, m); return im, m


def paste_photo(frame, name, x, y, w, h, a=1.0, zoom=1.0, border=None, focus=0.22, radius=34):
    if a <= 0.02: return
    im, m = photo(name, w, h, zoom, focus, radius)
    if a < 1: m = m.point(lambda v: int(v * a))
    if border:
        d = ImageDraw.Draw(frame)
        d.rounded_rectangle([x - 5, y - 5, x + w + 4, y + h + 4], radius + 5, outline=mix(border, BG1, a), width=5)
    frame.paste(im, (x, y), m)


def glow(frame, cx, cy, r, col, a):
    g = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(g)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=tuple(int(c * a) for c in col))
    g = g.filter(ImageFilter.GaussianBlur(r / 2.2))
    return Image.fromarray(np.clip(np.asarray(frame, dtype=np.int16) + np.asarray(g, dtype=np.int16), 0, 255).astype(np.uint8))


LEADERS = [("akhilesh", "अखिलेश यादव", "सपा", PARTY_COL["SP"]), ("yogi", "योगी आदित्यनाथ", "भाजपा", PARTY_COL["BJP"]),
           ("mayawati", "मायावती", "बसपा", PARTY_COL["BSP"]), ("rahul", "राहुल गांधी", "कांग्रेस", PARTY_COL["INC"]),
           ("jayant", "जयंत चौधरी", "रालोद", PARTY_COL["RLD"]), ("anupriya", "अनुप्रिया पटेल", "अपना दल (एस)", PARTY_COL["ADS"]),
           ("rajbhar", "ओम प्रकाश राजभर", "सुभासपा", PARTY_COL["SBSP"]), ("azad", "चंद्रशेखर आज़ाद", "आज़ाद समाज पार्टी", (0, 170, 190))]
CLEAN = True   # professional style: no storm / swords
ORBIT_SPEED = 0.40   # rad/s (was 0.95 -- too fast to read the faces)
SC1, SC2, SC3 = 8.4, 8.4, 11.4   # scene boundaries: sangram | orbit | terms | today
_rng = np.random.default_rng(11)
_sw = {}
_MAPS = {}


def bolt(seed, x0, y0, x1, y1, depth=6, jag=0.16):
    r = np.random.default_rng(seed); pts = [(x0, y0), (x1, y1)]
    for _ in range(depth):
        n = []
        for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
            mx, my = (ax + bx) / 2, (ay + by) / 2; L = math.hypot(bx - ax, by - ay)
            n += [(ax, ay), (mx + r.normal(0, jag * L * 0.5), my + r.normal(0, jag * L * 0.25))]
        n.append(pts[-1]); pts = n
    return pts


def lightning_layer(strikes, t):
    """strikes: list of (t0, seed, x0, x1, y1, [branches]). returns (RGB array to add, flash 0..1)."""
    lay = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(lay); flash = 0.0; any_ = False
    for (t0, seed, x0, x1, y1) in strikes:
        u = t - t0
        if u < 0 or u > 0.55: continue
        a = (1 - u / 0.55) ** 1.5 * (0.75 + 0.25 * math.sin(u * 70))
        if a <= 0.02: continue
        any_ = True; flash = max(flash, a * (0.55 if u < 0.12 else 0.2))
        pts = bolt(seed, x0, -20, x1, y1)
        col = lambda k: tuple(int(c * a * k) for c in (170, 200, 255))
        d.line(pts, fill=col(0.55), width=26); d.line(pts, fill=col(0.8), width=12); d.line(pts, fill=(int(255 * a),) * 3, width=4)
        for b in range(3):   # side branches
            k = int(len(pts) * (0.25 + 0.2 * b)); bx, by = pts[k]; ex = bx + (-1) ** b * (160 + 60 * b); ey = by + 260
            bp = bolt(seed + 7 + b, bx, by, ex, ey, 5, 0.22)
            d.line(bp, fill=col(0.7), width=8); d.line(bp, fill=(int(230 * a),) * 3, width=3)
    if not any_: return None, 0.0
    g = lay.filter(ImageFilter.GaussianBlur(22))
    arr = np.clip(np.asarray(lay, dtype=np.int16) + np.asarray(g, dtype=np.int16) * 2, 0, 255)
    return arr, flash


def sword(length=980, width=120):
    im = Image.new("RGBA", (width * 2, length), (0, 0, 0, 0)); d = ImageDraw.Draw(im); cx = width
    bl = int(length * 0.68)
    d.polygon([(cx - 34, bl), (cx - 20, 30), (cx, 0), (cx + 20, 30), (cx + 34, bl)], fill=(205, 215, 235), outline=(255, 255, 255))
    d.polygon([(cx, 0), (cx + 20, 30), (cx + 34, bl), (cx + 6, bl)], fill=(150, 165, 200))
    d.line([(cx, 24), (cx, bl - 10)], fill=(255, 255, 255), width=3)
    d.rounded_rectangle([cx - 96, bl, cx + 96, bl + 30], 12, fill=(255, 190, 60), outline=(255, 235, 150), width=3)
    d.rounded_rectangle([cx - 15, bl + 30, cx + 15, length - 40], 8, fill=(120, 60, 30), outline=(70, 35, 20), width=2)
    for yy in range(bl + 44, length - 50, 26): d.line([(cx - 15, yy), (cx + 15, yy + 10)], fill=(70, 35, 20), width=3)
    d.ellipse([cx - 28, length - 52, cx + 28, length - 8], fill=(255, 190, 60), outline=(255, 235, 150), width=3)
    return im


def rot_paste(frame, im, cx, cy, ang, a=1.0):
    r = im.rotate(ang, resample=Image.BICUBIC, expand=True)
    if a < 1: r.putalpha(r.getchannel("A").point(lambda v: int(v * a)))
    frame.paste(r, (int(cx - r.width / 2), int(cy - r.height / 2)), r)


def glass(frame, box, r, fill_a=0.16, rim=0.55, blur=14):
    """Frosted-glass rounded rectangle/circle: blurred backdrop + white tint + bright rim + top highlight."""
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 4 or y1 - y0 < 4: return frame
    reg = frame.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(blur))
    m = Image.new("L", (x1 - x0, y1 - y0), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, x1 - x0 - 1, y1 - y0 - 1], min(r, (x1 - x0) // 2, (y1 - y0) // 2), fill=255)
    tint = Image.new("RGB", reg.size, (255, 255, 255)); reg = Image.blend(reg, tint, fill_a)
    frame.paste(reg, (x0, y0), m)
    d = ImageDraw.Draw(frame)
    rr = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
    d.rounded_rectangle([x0, y0, x1 - 1, y1 - 1], rr, outline=tuple(int(255 * rim) for _ in range(3)), width=2)
    d.arc([x0 + 6, y0 + 6, x0 + 6 + rr * 2, y0 + 6 + rr * 2], 190, 280, fill=(255, 255, 255), width=3)
    return frame


class Intro:
    def __init__(self, day, topic, total_days=None, district=None):
        self.day, self.topic = day, topic
        self.district = district      # (NAME, index_of_75) or None
        self.dseats = []
        if district:
            import narration as _NA
            self.dseats = [int(n) for n in _NA.SM[_NA.SM.district == district[0]].seat_no]
        self.strikes = [(0.15, 3, 300, 420, 900), (0.55, 8, 820, 700, 1000), (1.25, 21, 540, 540, 1050), (2.2, 33, 160, 330, 820), (2.55, 41, 930, 800, 880)]
        self.events = [(SC1 - 0.05, "whoosh"), (SC1 + 0.5, "pop", 600), (SC1 + 1.0, "pop", 720), (SC1 + 1.5, "pop", 840), (SC2 - 0.05, "whoosh"),
                       (SC2 + 0.4, "pop", 600), (SC2 + 0.9, "pop", 720), (SC2 + 1.4, "pop", 840), (SC3 - 0.05, "whoosh"), (SC3 + 1.6, "ding")]
        if FAST:
            self.events = [(0.45, "whoosh"), (2.2, "ding"), (3.0, "pop", 600), (3.4, "pop", 720), (3.8, "pop", 840)]
        elif CLEAN:
            self.events = [(0.3, "whoosh"), (3.3, "pop", 600), (3.85, "pop", 720), (4.4, "pop", 840), (SC1 - 0.05, "whoosh"), (SC3 - 0.05, "whoosh"), (SC3 + 1.6, "ding")]
        self.total = T
        self.sparks = [(_rng.uniform(0, 6.28), _rng.uniform(250, 900), _rng.uniform(0.5, 1.1)) for _ in range(70)]

    def extra_sfx(self):
        """(clean style) no thunder / sword clash any more -- silent extra bed."""
        n = int(SR * (self.total + 0.5))
        if CLEAN: return np.zeros(n)
        out = np.zeros(n); r = np.random.default_rng(5)
        def thunder(t0, amp):
            m = int(SR * 1.6); noise = r.normal(0, 1, m); env = np.exp(-np.arange(m) / (SR * 0.35))
            lp = np.convolve(noise, np.ones(60) / 60, mode="same") * env
            tt = np.arange(m) / SR; lp += 0.9 * np.sin(2 * np.pi * 52 * tt) * env
            i = int(t0 * SR); out[i:i + m] += amp * lp[: n - i] if i + m <= n else amp * lp[: n - i]
        for t0, a in ((0.15, 0.5), (0.55, 0.4), (1.25, 0.8), (2.2, 0.35), (2.55, 0.4)): thunder(t0, a)
        m = int(SR * 1.4); tt = np.arange(m) / SR   # clash at 1.25
        ring = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * k) for f, k in ((1830, 5), (2740, 7), (4210, 9), (5630, 11), (7300, 14)))
        ring += r.normal(0, 1, m) * np.exp(-tt * 45) * 2.5; i = int(1.25 * SR); out[i:i + m] += 0.16 * ring
        return out

    def tricolor(self, d, y, a=1.0):
        for i, c in enumerate((SAFFRON, (240, 240, 245), GREEN)):
            d.rectangle([60 + i * 320, y, 60 + (i + 1) * 320 - 8, y + 8], fill=mix(c, BG1, a))

    def frame(self, t):
        if FAST: return self.frame_fast(t)
        if t < SC1:
            im = self.s_clean(t) if CLEAN else self.s_sangram(t)
        elif t < SC2:
            im = self.s_orbit(background().copy(), t - SC1)
        elif t < SC3:
            im = background().copy(); self.s_terms(im, ImageDraw.Draw(im), t - SC2)
        else:
            im = background().copy(); self.s_today(im, ImageDraw.Draw(im), t - SC3)
        d = ImageDraw.Draw(im)
        t_h = SC1 - 0.2 if CLEAN else 1.0
        if t >= t_h:
            a_h = out_cubic((t - t_h) / 0.6)
            text(d, 60, 70, "VOTENAMA", 34, GOLD, alpha=a_h)
            d.rounded_rectangle([760, 66, 1020, 116], 25, fill=(40, 46, 90)); text(d, 890, 72, f"दिन {self.day}", 32, INK, "m", alpha=a_h)
            self.tricolor(d, 132, a_h)
            self.ticker(d, t)
        if t > T - 0.35:
            f = (t - (T - 0.35)) / 0.35
            im = Image.blend(im, Image.new("RGB", (W, H), BG1), clamp01(f) * 0.9)
        return im

    def ticker(self, d, t):
        d.rounded_rectangle([50, 1760, 1030, 1830], 35, fill=(22, 27, 58))
        msg = "रोज़ 2 वीडियो  •  सभी 403 सीटें  •  2012 • 2017 • 2022  •  सिर्फ़ आधिकारिक आँकड़े"
        text(d, 540, 1772, msg, fit_size(d, msg, 28, 930), MUTED, "m", bold=False)

    # --- scene 1: storm + swords + title ---
    def s_sangram(self, t):
        im = Image.new("RGB", (W, H)); px = ImageDraw.Draw(im)
        for y in range(0, H, 6): px.rectangle([0, y, W, y + 6], fill=mix((6, 8, 22), (30, 10, 40), 1 - y / H))
        # storm clouds (soft dark blobs) drifting
        cl = Image.new("RGB", (W, H), (0, 0, 0)); cd = ImageDraw.Draw(cl)
        for k in range(7):
            cx = (k * 190 + t * 40) % (W + 300) - 150; cy = 120 + (k % 3) * 120
            cd.ellipse([cx - 260, cy - 90, cx + 260, cy + 90], fill=(26, 30, 60))
        cl = cl.filter(ImageFilter.GaussianBlur(60)); arr = np.asarray(im, dtype=np.int16) + np.asarray(cl, dtype=np.int16)
        lay, flash = lightning_layer(self.strikes, t)
        if lay is not None: arr = arr + lay
        arr = arr + int(flash * 90)
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        # swords slide in, clash at 1.25
        k = in_out(clamp01((t - 0.5) / 0.75))
        sw = _sw.setdefault("s", sword())
        sx = 330 * (1 - k); cy = 640
        shake = (math.sin(t * 90) * 10 * clamp01(1 - (t - 1.25) / 0.5)) if 1.25 <= t < 1.75 else 0
        a_sw = clamp01((t - 0.4) / 0.3)
        rot_paste(im, sw, 540 - sx + shake, cy, -38 + 0, a_sw)
        rot_paste(im, sw.transpose(Image.FLIP_LEFT_RIGHT), 540 + sx + shake, cy, 38, a_sw)
        d = ImageDraw.Draw(im)
        if t >= 1.25:   # clash: ring + sparks
            u = t - 1.25
            for ring_r, wd in ((int(60 + 900 * u), 10), (int(30 + 600 * u), 5)):
                if u < 0.7:
                    c = tuple(int(255 * (1 - u / 0.7)) for _ in range(3)); d.ellipse([540 - ring_r, 690 - ring_r, 540 + ring_r, 690 + ring_r], outline=c, width=wd)
            for ang, sp, life in self.sparks:
                if u < life:
                    x = 540 + math.cos(ang) * sp * u; y = 690 + math.sin(ang) * sp * u + 380 * u * u
                    c = (255, int(210 - 120 * u / life), 60); d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=c)
        # title slam
        if t >= 1.3:
            u = t - 1.3; sc = 1 + 0.9 * max(0, 1 - u / 0.25) ** 2
            sh = (int(math.sin(u * 80) * 12 * max(0, 1 - u / 0.6)), int(math.cos(u * 70) * 8 * max(0, 1 - u / 0.6)))
            s1 = int(190 * sc)
            for dx, dy, col in ((6, 6, (255, 90, 20)), (0, 0, GOLD)):
                text(d, 540 + sh[0] + dx, 1090 + sh[1] + dy - (s1 - 190) // 2, "यूपी का", int(130 * sc), col, "m", stroke=3)
            text(d, 540 + sh[0], 1225 + sh[1], "संग्राम", s1, (255, 235, 150), "m", stroke=4)
            text(d, 540, 1500, "2027 • 403 सीटें • तीन चुनावों का हिसाब", 40, INK, "m", alpha=out_cubic((u - 0.5) / 0.5))
            text(d, 540, 1570, "रोज़ 2 वीडियो • VOTENAMA", 34, GOLD, "m", alpha=out_cubic((u - 0.9) / 0.5))
        return im



    # --- FAST intro (6.2 s): UP map zooms into today's district, then the three faces ---
    def _fmap(self, u):
        import reel_lib as RL
        key = ("f", round(u, 2))
        if key in _MAPS: return _MAPS[key]
        old = (RL.VY, RL.VH); RL.VY, RL.VH = 360, 690; RL._MASK = None
        try:
            if "geo" not in _MAPS:
                _MAPS["geo"] = RL.Geo(); _MAPS["cam0"] = RL.cam_for(_MAPS["geo"].bounds(list(range(1, 404))), fill=0.94, smax=6000)
                w22 = R[R.year == 2022].set_index("seat_no").winner_party
                _MAPS["col"] = {n: party_col(str(w22.get(n, "IND")).upper()) for n in range(1, 404)}
            geo = _MAPS["geo"]
            seats = self.dseats or list(range(1, 404))
            cam1 = RL.cam_for(geo.bounds(seats), fill=0.80, smax=3500) if self.dseats else _MAPS["cam0"]
            cam = RL.lerp_cam(_MAPS["cam0"], cam1, u)
            al = np.full(404, 1.0 - 0.72 * u)
            for n in seats: al[n] = 1.0
            m = RL.draw_map(geo, cam, _MAPS["col"], al, emph=seats if u > 0.02 else ())
            base = Image.new("RGBA", (W, H), (0, 0, 0, 0)); base.paste(m, (RL.VX, RL.VY))
            pts = {n: RL.project_pt(*geo.cent[n], cam) for n in seats}
        finally:
            RL.VY, RL.VH = old; RL._MASK = None
        _MAPS[key] = (base, pts); return _MAPS[key]

    def frame_fast(self, t):
        import narration as _NA
        im = background().copy(); d = ImageDraw.Draw(im)
        a0 = out_cubic(t / 0.35)
        d.rounded_rectangle([60, 60, 140, 140], 20, fill=mix((250, 250, 250), BG1, a0)); text(d, 100, 66, "व", 64, (30, 20, 20), "m", alpha=a0)
        text(d, 160, 58, "VOTENAMA", 46, INK, alpha=a0)
        d.rounded_rectangle([800, 70, 1020, 128], 29, fill=mix((40, 46, 90), BG1, a0)); text(d, 910, 76, f"दिन {self.day}", 38, GOLD, "m", alpha=a0)
        for i, c in enumerate((SAFFRON, (240, 240, 245), GREEN)):
            d.rectangle([60 + i * 320, 160, 60 + (i + 1) * 320 - 8, 168], fill=mix(c, BG1, a0))
        at = out_cubic((t - 0.05) / 0.45); sc = 1 + 0.08 * (1 - at)
        ts = fit_size(d, "यूपी का संग्राम", int(118 * sc), 960)
        text(d, 540, 195, "यूपी का संग्राम", ts, GOLD, "m", alpha=at, stroke=3)
        u = in_out(clamp01((t - 0.5) / 1.7)) if self.dseats else 0.0
        base, pts = self._fmap(min(1.0, round(u * 50) / 50))
        im.paste(base, (0, 0), base); d = ImageDraw.Draw(im)
        if self.district:
            nm, idx = self.district
            a1 = out_cubic((t - 1.9) / 0.5)
            for n, (x, y) in (pts.items() if a1 > 0.03 else ()):
                lab = _NA.SM[_NA.SM.seat_no == n].iloc[0].seat
                w = tw(d, lab, 26) + 24
                d.rounded_rectangle([x - w / 2, y - 18, x + w / 2, y + 20], 19, fill=mix((14, 18, 40), BG1, a1), outline=mix((255, 255, 255), BG1, a1), width=2)
                text(d, x, y - 13, lab, 26, INK, "m", alpha=a1)
            a2 = out_cubic((t - 1.6) / 0.5)
            text(d, 540, 1070, nm, fit_size(d, nm, 130, 980, 60), INK, "m", alpha=a2, stroke=3)
            text(d, 540, 1230, f"आज की {len(self.dseats)} सीटें  •  ज़िला {idx}/75  •  2022 के नतीजे", 34, GOLD, "m", alpha=a2)
        faces = [("yogi_2023.jpg", "योगी आदित्यनाथ", "भाजपा", "BJP"), ("akhilesh_crop.jpg", "अखिलेश यादव", "सपा", "SP"), ("rahul.jpg", "राहुल गांधी", "कांग्रेस", "INC")]
        for i, (f, nm_, pt, pc) in enumerate(faces):
            uu = out_cubic((t - 3.0 - i * 0.4) / 0.5)
            if uu <= 0.02: continue
            x = 60 + i * 330; y = 1310 + int(40 * (1 - uu)); col = party_col(pc)
            paste_photo(im, f, x, y, 300, 290, a=uu, zoom=1.0 + 0.04 * clamp01((t - 3.0) / 3), border=col, radius=28)
            d = ImageDraw.Draw(im)
            text(d, x + 150, y + 302, nm_, fit_size(d, nm_, 34, 300, 22), INK, "m", alpha=uu, stroke=2)
            w = tw(d, pt, 26) + 34
            d.rounded_rectangle([x + 150 - w / 2, y + 346, x + 150 + w / 2, y + 384], 19, fill=mix(col, BG1, uu)); text(d, x + 150, y + 349, pt, 26, INK, "m", alpha=uu)
        if t > T - 0.2:
            im = Image.blend(im, Image.new("RGB", (W, H), BG1), clamp01((t - (T - 0.2)) / 0.2) * 0.9)
        return im

    # --- scene 1 (clean): title + colour-coded UP map (2022 winners) + the three faces ---
    def _map(self, wipe):
        import reel_lib as RL
        key = round(wipe, 2)
        if key in _MAPS: return _MAPS[key]
        old = (RL.VY, RL.VH); RL.VY, RL.VH = 500, 690; RL._MASK = None
        try:
            if "geo" not in _MAPS:
                _MAPS["geo"] = RL.Geo(); _MAPS["cam"] = RL.cam_for(_MAPS["geo"].bounds(list(range(1, 404))), fill=0.94, smax=6000)
                w22 = R[R.year == 2022].set_index("seat_no").winner_party
                _MAPS["col"] = {n: party_col(str(w22.get(n, "IND")).upper()) for n in range(1, 404)}
            geo, cam, col = _MAPS["geo"], _MAPS["cam"], _MAPS["col"]
            seats = [n for n in self.dseats]
            m = RL.draw_map(geo, cam, col, np.full(404, 1.0), emph=seats, wipe=wipe)
            base = Image.new("RGBA", (W, H), (0, 0, 0, 0)); base.paste(m, (RL.VX, RL.VY))
        finally:
            RL.VY, RL.VH = old; RL._MASK = None
        if len(_MAPS) > 60: [_MAPS.pop(k) for k in list(_MAPS) if isinstance(k, float)]
        _MAPS[key] = base; return base

    def s_clean(self, t):
        im = background().copy()
        for k, c in enumerate(((255, 140, 40), (60, 110, 255), (30, 160, 80))):
            im = glow(im, int(300 + 480 * math.sin(t * 0.35 + k * 2.0)), int(900 + 400 * math.cos(t * 0.3 + k * 1.7)), 320, c, 0.22 * out_cubic(t / 0.8))
        d = ImageDraw.Draw(im)
        a0 = out_cubic((t - 0.1) / 0.5)
        d.rounded_rectangle([60, 80, 150, 170], 22, fill=mix((250, 250, 250), BG1, a0)); text(d, 105, 88, "व", 72, (30, 20, 20), "m", alpha=a0)
        text(d, 175, 78, "VOTENAMA", 54, INK, alpha=a0); text(d, 175, 136, "यूपी विधानसभा 2027", 30, GOLD, alpha=a0)
        # title
        a1 = out_cubic((t - 0.35) / 0.7); sc = 1 + 0.10 * (1 - a1)
        ts = fit_size(d, "यूपी का संग्राम", int(150 * sc), 960)
        text(d, 540, 205, "यूपी का संग्राम", ts, GOLD, "m", alpha=a1, stroke=3)
        k = out_cubic((t - 0.9) / 0.8)
        for i, c in enumerate((SAFFRON, (240, 240, 245), GREEN)):
            x0 = 120 + i * 285; d.rectangle([x0, 400, x0 + int(270 * k), 408], fill=c)
        text(d, 540, 425, f"दिन {self.day}  •  रोज़ 2 वीडियो  •  403 सीटें", 34, INK, "m", alpha=out_cubic((t - 1.1) / 0.5))
        # colour-coded map, revealed west -> east
        wp = clamp01((t - 0.9) / 2.2)
        if wp > 0.01:
            mp = self._map(min(1.0, round(wp * 25) / 25))
            im.paste(mp, (0, 0), mp)
            d = ImageDraw.Draw(im)
        if t > 3.0:
            ca = out_cubic((t - 3.0) / 0.5); y = 1195; x = 80
            cnt = SEATS[2022]; shown = [("BJP", "भाजपा"), ("SP", "सपा"), ("BSP", "बसपा"), ("INC", "कांग्रेस")]
            rest = 403 - sum(int(cnt.get(p, 0)) for p, _ in shown)
            items = [(p, h, int(cnt.get(p, 0))) for p, h in shown if int(cnt.get(p, 0)) > 0] + [("IND", "अन्य", rest)]
            tot = sum(tw(d, f"{h} {n}", 28) + 56 for _, h, n in items) + 14 * (len(items) - 1); x = 540 - tot / 2
            for p, h, n in items:
                lab = f"{h} {n}"; w = tw(d, lab, 28) + 56
                d.rounded_rectangle([x, y, x + w, y + 48], 24, fill=mix((26, 32, 66), BG1, ca)); d.ellipse([x + 14, y + 15, x + 32, y + 33], fill=mix(party_col(p), BG1, ca))
                text(d, x + 42, y + 6, lab, 28, INK, alpha=ca); x += w + 14
            text(d, 540, 1250, "2022 विधानसभा नतीजे • रंग = जीतने वाली पार्टी", 26, MUTED, "m", bold=False, alpha=ca)
        if self.district and t > 3.0:
            nm, idx = self.district; a3 = out_cubic((t - 3.0) / 0.5)
            s1 = f"आज: {nm} • ज़िला {idx}/75"; w = tw(d, s1, 30) + 50
            d.rounded_rectangle([540 - w / 2, 505, 540 + w / 2, 561], 28, fill=mix((40, 46, 90), BG1, a3), outline=mix(GOLD, BG1, a3), width=3)
            text(d, 540, 513, s1, 30, INK, "m", alpha=a3)
        # the three faces
        faces = [("yogi_2023.jpg", "योगी आदित्यनाथ", "भाजपा", "BJP"), ("akhilesh_crop.jpg", "अखिलेश यादव", "सपा", "SP"), ("rahul.jpg", "राहुल गांधी", "कांग्रेस", "INC")]
        for i, (f, nm, pt, pc) in enumerate(faces):
            u = out_cubic((t - 3.3 - i * 0.55) / 0.6)
            if u <= 0.02: continue
            x = 60 + i * 330; y = 1320 + int(40 * (1 - u)); col = party_col(pc)
            paste_photo(im, f, x, y, 300, 290, a=u, zoom=1.0 + 0.05 * clamp01((t - 3.3) / 5), border=col, radius=28)
            d = ImageDraw.Draw(im)
            text(d, x + 150, y + 305, nm, fit_size(d, nm, 36, 300, 22), INK, "m", alpha=u, stroke=2)
            w = tw(d, pt, 28) + 36
            d.rounded_rectangle([x + 150 - w / 2, y + 352, x + 150 + w / 2, y + 392], 20, fill=mix(col, BG1, u)); text(d, x + 150, y + 355, pt, 28, INK, "m", alpha=u)
        return im

    # --- scene 2: glass orbit of leaders ---
    def s_orbit(self, im, t):
        # drifting colour orbs behind the glass
        for k, c in enumerate(((255, 120, 30), (60, 110, 255), (232, 40, 52), (30, 160, 80))):
            a = 0.55
            im = glow(im, int(300 + 480 * math.sin(t * 0.6 + k * 1.6)), int(760 + 260 * math.cos(t * 0.5 + k * 2.1)), 260, c, a * 0.6)
        d = ImageDraw.Draw(im)
        text(d, 540, 190, "यूपी की सियासत के बड़े चेहरे", fit_size(d, "यूपी की सियासत के बड़े चेहरे", 54, 960), INK, "m", alpha=out_cubic(t / 0.5))
        cx, cy, rx, ry = 540, 830, 420, 320
        n = len(LEADERS); th0 = t * ORBIT_SPEED - 1.2
        items = []
        for i, (key, nm, party, col) in enumerate(LEADERS):
            th = th0 + 2 * math.pi * i / n
            dep = (math.sin(th) + 1) / 2
            items.append((dep, i, cx + rx * math.cos(th), cy + ry * math.sin(th) + 40 * (dep - 0.5)))
        # centre glass card (behind front items, in front of back items)
        back = [x for x in items if x[0] < 0.5]; front = [x for x in items if x[0] >= 0.5]
        enter = out_cubic(t / 0.9)
        def draw_item(im, dep, i, x, y):
            key, nm, party, col = LEADERS[i]; r = int((54 + 46 * dep) * (0.6 + 0.4 * enter)); a = (0.45 + 0.55 * dep) * enter
            box = (x - r - 10, y - r - 10, x + r + 10, y + r + 10)
            glass(im, box, r + 10, fill_a=0.18, rim=0.7 * a)
            av = Image.open(PEOPLE / "orbit" / f"{key}.jpg").convert("RGB").resize((2 * r, 2 * r), Image.LANCZOS)
            m = Image.new("L", (2 * r * 2, 2 * r * 2), 0); ImageDraw.Draw(m).ellipse([0, 0, 4 * r - 1, 4 * r - 1], fill=int(255 * a)); m = m.resize((2 * r, 2 * r), Image.LANCZOS)
            im.paste(av, (int(x - r), int(y - r)), m)
            d = ImageDraw.Draw(im); d.ellipse([x - r, y - r, x + r, y + r], outline=mix(col, BG1, a), width=4)
            if dep > 0.55:
                aa = clamp01((dep - 0.55) / 0.3) * enter
                text(d, x, y + r + 16, nm, fit_size(d, nm, 30, 300, 20), INK, "m", alpha=aa, stroke=2)
                w = tw(d, party, 24) + 30
                d.rounded_rectangle([x - w / 2, y + r + 56, x + w / 2, y + r + 90], 17, fill=mix(col, BG1, aa)); text(d, x, y + r + 59, party, 24, INK, "m", alpha=aa)
        for it in sorted(back): draw_item(im, *it)
        box = (210, 700, 870, 940)
        glass(im, box, 56, fill_a=0.14, rim=0.8 * enter)
        d = ImageDraw.Draw(im)
        text(d, 540, 705, "वोटनामा", 100, GOLD, "m", stroke=2, alpha=enter)
        text(d, 540, 825, "यूपी का संग्राम", 46, INK, "m", alpha=enter)
        text(d, 540, 886, f"दिन {self.day}  •  रोज़ 2 वीडियो", 32, (255, 230, 160), "m", bold=False, alpha=enter)
        for it in sorted(front): draw_item(im, *it)
        d = ImageDraw.Draw(im)
        text(d, 540, 1400, "2012 • 2017 • 2022", 56, INK, "m", alpha=out_cubic((t - 0.8) / 0.5))
        text(d, 540, 1480, "हर सीट, हर चुनाव, आधिकारिक आँकड़ों में", 38, MUTED, "m", bold=False, alpha=out_cubic((t - 1.2) / 0.5))
        text(d, 540, 1690, "फोटो: Wikimedia Commons (GODL-India / CC BY / CC BY-SA / CC0) • क्रेडिट कैप्शन में", 22, (110, 118, 160), "m", bold=False)
        return im

    # --- scene 3: three terms ---
    def s_terms(self, im, d, t):
        text(d, 540, 190, "तीन चुनाव • तीन जनादेश", 58, INK, "m", alpha=out_cubic(t / 0.5))
        text(d, 540, 268, "कौन सी पार्टी कितनी सीटें जीती (आधिकारिक नतीजे)", 32, MUTED, "m", bold=False, alpha=out_cubic((t - 0.2) / 0.5))
        for i, (yr, cm, ph, pe, f) in enumerate(TERMS):
            st = 0.3 + i * 0.5
            u = out_cubic(clamp01((t - st) / 0.6))
            y = 350 + i * 450
            col = party_col(pe)
            d.rounded_rectangle([50, y, 1030, y + 410], 40, fill=mix(CARD, BG1, u), outline=mix(col, BG1, u), width=4)
            paste_photo(im, f, 80, y + 30, 270, 350, a=u, zoom=1.0 + 0.04 * t / 2.7, radius=26)
            d = ImageDraw.Draw(im)
            text(d, 390, y + 28, str(yr), 96, GOLD, alpha=u)
            n = int(SEATS[yr].get(pe, 0) * clamp01((t - st - 0.3) / 0.8))
            text(d, 390, y + 150, f"{ph}: {n} सीटें", 58, INK, alpha=u)
            bar = 590 * clamp01((t - st - 0.3) / 0.8) * SEATS[yr].get(pe, 0) / 403
            d.rounded_rectangle([390, y + 238, 980, y + 262], 12, fill=mix((14, 18, 40), BG1, u))
            if bar > 2: d.rounded_rectangle([390, y + 238, 390 + bar, y + 262], 12, fill=mix(col, BG1, u))
            text(d, 390, y + 285, f"मुख्यमंत्री: {cm}", 36, MUTED, bold=False, alpha=u)
            text(d, 390, y + 335, "बहुमत के लिए 202 सीटें", 28, (120, 128, 170), bold=False, alpha=u)

    # --- scene 4: today ---
    def s_today(self, im, d, t):
        a = out_cubic(t / 0.5)
        d.rounded_rectangle([50, 520, 1030, 1220], 48, fill=mix(CARD, BG1, a), outline=mix(GOLD, BG1, a), width=5)
        text(d, 540, 570, f"दिन {self.day}", 74, GOLD, "m", alpha=a)
        if self.district:
            s1 = f"{self.district[0]}  •  ज़िला {self.district[1]}/75"; w = tw(d, s1, 30) + 50
            d.rounded_rectangle([540 - w / 2, 1150, 540 + w / 2, 1206], 28, fill=mix((40, 46, 90), BG1, a)); text(d, 540, 1158, s1, 30, INK, "m", alpha=a)
        text(d, 540, 680, "आज का वीडियो", 40, MUTED, "m", bold=False, alpha=a)
        lines = wrap(d, self.topic, 64, 900)[:3]
        for i, ln in enumerate(lines):
            text(d, 540, 780 + i * 90, ln, fit_size(d, ln, 64, 900), INK, "m", alpha=out_cubic((t - 0.2 - i * 0.12) / 0.4))
        text(d, 540, 1060, "आख़िर तक देखिए • कमेंट में बताइए", 34, GOLD, "m", alpha=out_cubic((t - 0.9) / 0.5))




def voice_text(day):
    if FAST: return f"यूपी का संग्राम! दिन {day}."
    return (f"यूपी का संग्राम! वोटनामा में आपका स्वागत है. उत्तर प्रदेश की सभी 403 सीटें, पिछले तीन चुनावों का पूरा हिसाब, "
            f"सिर्फ़ आधिकारिक आँकड़ों से. रोज़ दो वीडियो. आज दिन {day}.")


def render(day, topic, out, pace=None, voice=True, district=None):
    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    it = Intro(day, topic, district=district)
    wav = out.with_suffix(".wav")
    vox = ()
    if voice:
        import tts
        vw = out.with_suffix(".voice.wav"); tts.tts(voice_text(day), vw, pace)
        clip = load_clip(vw); vox = [(0.4 if FAST else 1.5, clip)]; vw.unlink()
        print("voice length", round(len(clip) / SR, 1), "s (scene length", T, ")")
    build_audio(T, it.events, str(wav), voice=vox)
    _mix = load_clip(wav) + 0; ex = it.extra_sfx(); _mix = _mix[: len(ex)] if len(_mix) >= len(ex) else np.pad(_mix, (0, len(ex) - len(_mix)))
    _mix = np.clip(_mix + ex[: len(_mix)], -1, 1)
    import wave as _w
    with _w.open(str(wav), 'wb') as wf: wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes((_mix * 32767).astype('<i2').tobytes())
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", str(wav), "-t", str(T), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
                           "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for i in range(int(T * FPS)): ff.stdin.write(it.frame(i / FPS).tobytes())
    ff.stdin.close(); ff.wait(); wav.unlink(missing_ok=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--day", type=int, required=True); ap.add_argument("--topic", default="")
    ap.add_argument("--out", default="work/intro.mp4"); ap.add_argument("--still", type=float); ap.add_argument("--no-voice", action="store_true"); ap.add_argument("--district"); ap.add_argument("--dist-idx", type=int, default=1)
    a = ap.parse_args(); DIST = (a.district.upper(), a.dist_idx) if a.district else None
    if a.still is not None:
        Intro(a.day, a.topic, district=DIST).frame(a.still).save(a.out); print("saved", a.out)
    else:
        render(a.day, a.topic, a.out, voice=not a.no_voice, district=DIST)
