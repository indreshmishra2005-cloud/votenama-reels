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
T = 11.2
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


class Intro:
    def __init__(self, day, topic, total_days=None):
        self.day, self.topic = day, topic
        self.events = [(0.3, "whoosh"), (1.2, "pop", 520), (2.5, "whoosh"), (3.2, "pop", 640), (3.7, "pop", 760),
                       (6.1, "whoosh"), (6.7, "pop", 600), (7.2, "pop", 700), (7.7, "pop", 820), (9.0, "whoosh"), (9.8, "ding")]
        self.total = T

    def tricolor(self, d, y, a=1.0):
        for i, c in enumerate((SAFFRON, (240, 240, 245), GREEN)):
            d.rectangle([60 + i * 320, y, 60 + (i + 1) * 320 - 8, y + 8], fill=mix(c, BG1, a))

    def frame(self, t):
        im = background().copy()
        im = glow(im, 540, 360 + 40 * math.sin(t * 0.8), 520, (70, 40, 10), 0.9 if t < 2.6 else 0.45)
        d = ImageDraw.Draw(im)
        # persistent header strip
        a_h = out_cubic(t / 0.6)
        text(d, 60, 70, "VOTENAMA", 34, GOLD, alpha=a_h)
        d.rounded_rectangle([760, 66, 1020, 116], 25, fill=(40, 46, 90)); text(d, 890, 72, f"दिन {self.day}", 32, INK, "m")
        self.tricolor(d, 132, a_h)
        if t < 2.8:
            self.s_logo(im, d, t)
        elif t < 6.4:
            self.s_faces(im, d, t - 2.8)
        elif t < 9.1:
            self.s_terms(im, d, t - 6.4)
        else:
            self.s_today(im, d, t - 9.1)
        self.ticker(d, t)
        if t > T - 0.35:  # fade to dark for a clean cut
            f = (t - (T - 0.35)) / 0.35
            im = Image.blend(im, Image.new("RGB", (W, H), BG1), clamp01(f) * 0.9)
        return im

    def ticker(self, d, t):
        d.rounded_rectangle([50, 1760, 1030, 1830], 35, fill=(22, 27, 58))
        msg = "रोज़ 2 वीडियो  •  सभी 403 सीटें  •  2012 • 2017 • 2022  •  सिर्फ़ आधिकारिक आँकड़े"
        text(d, 540, 1772, msg, fit_size(d, msg, 28, 930), MUTED, "m", bold=False)

    # --- scene 1: logo ---
    def s_logo(self, im, d, t):
        a = out_cubic(t / 0.7)
        k = out_back(clamp01(t / 0.9))
        s = int(210 * (0.6 + 0.4 * k))
        text(d, 540, 430 - (s - 210) // 2, "वोटनामा", s, GOLD, "m", stroke=3, alpha=a)
        text(d, 540, 700, "यूपी की 403 सीटें", 76, INK, "m", alpha=out_cubic((t - 0.7) / 0.5))
        text(d, 540, 805, "पिछले तीन चुनावों का पूरा हिसाब", 44, MUTED, "m", bold=False, alpha=out_cubic((t - 1.0) / 0.5))
        # day medallion
        kk = out_back(clamp01((t - 1.2) / 0.7))
        r = int(150 * kk)
        if r > 4:
            cx, cy = 540, 1130
            d.ellipse([cx - r - 12, cy - r - 12, cx + r + 12, cy + r + 12], outline=SAFFRON, width=5)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(28, 34, 68), outline=GOLD, width=6)
            text(d, cx, cy - 98 * kk, "दिन", 54, MUTED, "m", bold=False, alpha=kk)
            text(d, cx, cy - 62 * kk, str(self.day), int(170 * kk), GOLD, "m", alpha=kk)
        text(d, 540, 1330, "रोज़ दो वीडियो • हर दिन नई सीटें", 42, INK, "m", alpha=out_cubic((t - 1.8) / 0.5))

    # --- scene 2: the two faces ---
    def s_faces(self, im, d, t):
        text(d, 540, 190, "यूपी की सियासत के दो बड़े चेहरे", fit_size(d, "यूपी की सियासत के दो बड़े चेहरे", 52, 960), INK, "m", alpha=out_cubic(t / 0.5))
        W_, H_ = 470, 880
        for i, (name, role, party, f, col) in enumerate([
                ("अखिलेश यादव", "मुख्यमंत्री 2012–17", "सपा", "akhilesh_crop.jpg", PARTY_COL["SP"]),
                ("योगी आदित्यनाथ", "मुख्यमंत्री 2017 से", "भाजपा", "yogi_2018.jpg", PARTY_COL["BJP"])]):
            st = 0.15 + i * 0.35
            u = out_cubic(clamp01((t - st) / 0.7))
            x = (50 if i == 0 else 560) + int((-1 if i == 0 else 1) * 300 * (1 - u))
            y = 270
            im = im  # noqa
            paste_photo(im, f, x, y, W_, H_, a=u, zoom=1.0 + 0.05 * t / 3.6, border=col)
            d2 = ImageDraw.Draw(im)
            d2.rounded_rectangle([x, y + H_ + 24, x + W_, y + H_ + 24 + 190], 28, fill=mix(CARD, BG1, u), outline=mix(col, BG1, u), width=4)
            text(d2, x + W_ // 2, y + H_ + 38, name, fit_size(d2, name, 46, W_ - 30), INK, "m", alpha=u)
            text(d2, x + W_ // 2, y + H_ + 108, role, 32, MUTED, "m", bold=False, alpha=u)
            d2.rounded_rectangle([x + 150, y + H_ + 150, x + W_ - 150, y + H_ + 196], 23, fill=mix(col, BG1, u))
            text(d2, x + W_ // 2, y + H_ + 152, party, 30, INK, "m", alpha=u)
        text(d, 540, 1450, "पिछली तीन सरकारें: 2012 • 2017 • 2022", 40, INK, "m", alpha=out_cubic((t - 1.0) / 0.5))
        text(d, 540, 1700, "फोटो: Wikimedia Commons • GODL-India / CC BY 3.0 (विवरण कैप्शन में)", 22, (110, 118, 160), "m", bold=False)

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
        text(d, 540, 680, "आज का वीडियो", 40, MUTED, "m", bold=False, alpha=a)
        lines = wrap(d, self.topic, 64, 900)[:3]
        for i, ln in enumerate(lines):
            text(d, 540, 780 + i * 90, ln, fit_size(d, ln, 64, 900), INK, "m", alpha=out_cubic((t - 0.2 - i * 0.12) / 0.4))
        text(d, 540, 1100, "आख़िर तक देखिए • कमेंट में बताइए", 34, GOLD, "m", alpha=out_cubic((t - 0.9) / 0.5))


def voice_text(day):
    return (f"नमस्ते! वोटनामा में आपका स्वागत है. उत्तर प्रदेश की सभी 403 सीटें, पिछले तीन चुनावों का पूरा हिसाब, "
            f"सिर्फ़ आधिकारिक आँकड़ों से. रोज़ दो वीडियो. आज दिन {day}.")


def render(day, topic, out, pace=1.2, voice=True):
    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    it = Intro(day, topic)
    wav = out.with_suffix(".wav")
    vox = ()
    if voice:
        import sarvam_tts
        vw = out.with_suffix(".voice.wav"); sarvam_tts.tts(voice_text(day), vw, "bulbul:v3", "ritu", pace)
        clip = load_clip(vw); vox = [(0.5, clip)]; vw.unlink()
        print("voice length", round(len(clip) / SR, 1), "s (scene length", T, ")")
    build_audio(T, it.events, str(wav), voice=vox)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", str(wav), "-t", str(T), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
                           "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for i in range(int(T * FPS)): ff.stdin.write(it.frame(i / FPS).tobytes())
    ff.stdin.close(); ff.wait(); wav.unlink(missing_ok=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--day", type=int, required=True); ap.add_argument("--topic", default="")
    ap.add_argument("--out", default="work/intro.mp4"); ap.add_argument("--still", type=float); ap.add_argument("--no-voice", action="store_true")
    a = ap.parse_args()
    if a.still is not None:
        Intro(a.day, a.topic).frame(a.still).save(a.out); print("saved", a.out)
    else:
        render(a.day, a.topic, a.out, voice=not a.no_voice)
