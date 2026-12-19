"""Shared engine: fonts, colours, easing, UP map camera/renderer, particles, synthesized audio."""
import functools, math, pathlib, pickle, wave
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 24
FONT = str(ROOT / "fonts" / "NotoSansDevanagari.ttf")
BG1, BG2 = (10, 14, 34), (34, 12, 52)
INK, MUTED, GOLD, CARD = (255, 255, 255), (165, 172, 205), (255, 205, 60), (28, 34, 68)
COS = math.cos(math.radians(27))
# map viewport inside the 1080x1920 frame (kept clear of platform UI zones)
VX, VY, VW, VH = 0, 350, 1080, 750

PARTY_COL = {"BJP": (255, 128, 28), "SP": (232, 40, 52), "BSP": (45, 95, 225), "INC": (30, 165, 225),
             "RLD": (24, 160, 80), "AAP": (30, 120, 200), "AAAP": (30, 120, 200), "ADS": (214, 172, 40),
             "AD(S)": (214, 172, 40), "SBSP": (245, 225, 60), "NISHAD": (150, 80, 210), "NINSHAD": (150, 80, 210),
             "ADAL": (190, 140, 80), "JDL": (90, 200, 200), "IND": (150, 155, 175)}


def party_col(p):
    return PARTY_COL.get(str(p).strip().upper(), (140, 146, 172))


def mix(a, b, t):
    return tuple(int(a[i] * t + b[i] * (1 - t)) for i in range(3))


# ---------- easing ----------
def clamp01(t):
    return max(0.0, min(1.0, t))


def out_cubic(t):
    return 1 - (1 - clamp01(t)) ** 3


def in_out(t):
    t = clamp01(t)
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def out_back(t, k=1.9):
    t = clamp01(t) - 1
    return 1 + (k + 1) * t ** 3 + k * t ** 2


# ---------- fonts / text ----------
@functools.lru_cache(maxsize=None)
def font(size, bold=True):
    f = ImageFont.truetype(FONT, int(size))
    try:
        f.set_variation_by_name("Bold" if bold else "Regular")
    except Exception:
        pass
    return f


def tw(d, s, size, bold=True):
    return d.textlength(s, font=font(size, bold))


def fit_size(d, s, size, maxw, minsize=26, bold=True):
    while size > minsize and tw(d, s, size, bold) > maxw:
        size -= 2
    return size


def text(d, x, y, s, size, fill=INK, anchor="l", bold=True, stroke=0, alpha=1.0, bg=None):
    f = font(size, bold)
    w = d.textlength(s, font=f)
    if alpha <= 0.03:
        return w
    if anchor == "m":
        x = x - w / 2
    elif anchor == "r":
        x = x - w
    if alpha < 1.0:
        fill = mix(fill, bg or BG1, alpha)
    d.text((x, y), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=(6, 8, 20))
    return w


def wrap(d, s, size, maxw, bold=True):
    lines, cur = [], ""
    for w_ in s.split():
        t = (cur + " " + w_).strip()
        if tw(d, t, size, bold) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w_
    if cur:
        lines.append(cur)
    return lines


# ---------- static background ----------
_BG = None


def background():
    global _BG
    if _BG is None:
        im = Image.new("RGB", (W, H))
        px = ImageDraw.Draw(im)
        for y in range(0, H, 4):
            px.rectangle([0, y, W, y + 4], fill=mix(BG1, BG2, 1 - y / H))
        dots = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dd = ImageDraw.Draw(dots)
        for gy in range(30, H, 54):
            for gx in range(30, W, 54):
                dd.ellipse([gx - 1.5, gy - 1.5, gx + 1.5, gy + 1.5], fill=(120, 140, 220, 34))
        im = Image.alpha_composite(im.convert("RGBA"), dots).convert("RGB")
        _BG = im
    return _BG


# ---------- map ----------
class Geo:
    def __init__(self):
        self.d = pickle.load(open(ROOT / "data" / "geo" / "up_seats.pkl", "rb"))
        self.bbox = self.d["bbox"]
        self.cent = self.d["centroid"]

    def bounds(self, seats):
        b = [self.bbox[n] for n in seats]
        return min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b)


def cam_for(bounds, fill=0.82, smax=4200, smin=100):
    x0, y0, x1, y1 = bounds
    bw, bh = max((x1 - x0) * COS, 1e-3), max(y1 - y0, 1e-3)
    s = max(smin, min(smax, fill * VW / bw, fill * VH / bh))
    return ((x0 + x1) / 2, (y0 + y1) / 2, s)


def lerp_cam(c0, c1, u):
    """Smooth zoom: log-interpolated scale; centre moves so the zoom heads straight at the target (van Wijk-style)."""
    u = clamp01(u)
    s = math.exp(math.log(c0[2]) * (1 - u) + math.log(c1[2]) * u)
    if abs(1 / c1[2] - 1 / c0[2]) < 1e-12:
        k = u
    else:
        k = (1 / s - 1 / c0[2]) / (1 / c1[2] - 1 / c0[2])
    return (c0[0] + (c1[0] - c0[0]) * k, c0[1] + (c1[1] - c0[1]) * k, s)


def to_px(pts, cam, ss):
    x = ((pts[:, 0] - cam[0]) * COS * cam[2] + VW / 2) * ss
    y = (-(pts[:, 1] - cam[1]) * cam[2] + VH / 2) * ss
    return np.stack([x, y], 1)


def seat_visible(geo, n, cam, pad=40):
    x0, y0, x1, y1 = geo.bbox[n]
    px0 = (x0 - cam[0]) * COS * cam[2] + VW / 2; px1 = (x1 - cam[0]) * COS * cam[2] + VW / 2
    py1 = -(y0 - cam[1]) * cam[2] + VH / 2; py0 = -(y1 - cam[1]) * cam[2] + VH / 2
    return px1 > -pad and px0 < VW + pad and py1 > -pad and py0 < VH + pad


def draw_map(geo, cam, seat_col, alpha, emph=(), ss=2, state_outline=0.0, wipe=1.0):
    """seat_col: {n: rgb}; alpha: np.array[404] in 0..1; emph: seats drawn last with bright outline.
    wipe<1 reveals seats progressively west->east (intro build-up)."""
    lay = Image.new("RGBA", (VW * ss, VH * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    lod = "near" if cam[2] > 360 else "far"
    order = sorted((n for n in range(1, 404) if seat_visible(geo, n, cam)), key=lambda n: alpha[n])
    x_lo, x_hi = 77.0, 84.7
    for n in order:
        a = alpha[n]
        if wipe < 1.0:
            cx = geo.cent[n][0]
            a *= clamp01((wipe * 1.35 - (cx - x_lo) / (x_hi - x_lo)) * 4)
            if a <= 0.01:
                continue
        base = seat_col[n]
        fill = mix(base, (14, 18, 40), 0.18 + 0.82 * a) + (255,)
        edge = mix((8, 10, 24), base, 0.25 * a) + (255,)
        for ring in geo.d[lod][n]:
            pts = [tuple(p) for p in to_px(ring, cam, ss).tolist()]
            if len(pts) < 3:
                continue
            d.polygon(pts, fill=fill)
            d.line(pts + [pts[0]], fill=edge, width=max(1, int(ss * (1.0 if cam[2] < 700 else 1.6))))
    if state_outline > 0.02:
        for ring in geo.d["state"]:
            pts = [tuple(p) for p in to_px(ring, cam, ss).tolist()]
            d.line(pts + [pts[0]], fill=GOLD + (int(255 * state_outline),), width=int(2.2 * ss))
    img = lay.resize((VW, VH), Image.LANCZOS)
    if emph:
        glow = Image.new("RGB", (VW, VH), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        crisp = ImageDraw.Draw(img)
        for n in emph:
            if not seat_visible(geo, n, cam):
                continue
            for ring in geo.d[lod][n]:
                pts = [tuple(p) for p in to_px(ring, cam, 1).tolist()]
                gd.line(pts + [pts[0]], fill=(255, 215, 90), width=7)
                crisp.line(pts + [pts[0]], fill=(255, 255, 255, 255), width=3)
        glow = glow.filter(ImageFilter.GaussianBlur(7))
        rgb = ImageChops.add(img.convert("RGB"), glow)
        a = img.split()[3]
        a = ImageChops.lighter(a, glow.convert("L").point(lambda v: min(255, v * 2)))
        img = Image.merge("RGBA", (*rgb.split(), a))
    return img


_MASK = None


def viewport_mask():
    global _MASK
    if _MASK is None:
        m = Image.new("L", (VW, VH), 255)
        px = m.load()
        for y in range(VH):
            f = min(1.0, y / 40, (VH - 1 - y) / 40)
            for x in range(0, VW):
                px[x, y] = int(255 * f)
        _MASK = m
    return _MASK


def paste_map(frame, mapimg):
    r = mapimg.copy()
    r.putalpha(ImageChops.multiply(r.split()[3], viewport_mask()))
    frame.paste(r, (VX, VY), r)


def project_pt(lon, lat, cam):
    return (VX + (lon - cam[0]) * COS * cam[2] + VW / 2, VY - (lat - cam[1]) * cam[2] + VH / 2)


# ---------- particles ----------
def confetti(t, seed=7, n=90, origin=(540, 760)):
    """Deterministic confetti: list of (x, y, size, colour, alpha) at time t after burst."""
    rng = np.random.default_rng(seed)
    out = []
    cols = [(255, 205, 60), (255, 255, 255), (255, 128, 28), (232, 40, 52), (45, 150, 255), (60, 200, 120)]
    for i in range(n):
        ang = rng.uniform(-math.pi * 0.95, -math.pi * 0.05)
        v = rng.uniform(420, 1100)
        life = rng.uniform(1.4, 2.6)
        if t < 0 or t > life:
            continue
        x = origin[0] + math.cos(ang) * v * t * 0.8 + rng.uniform(-20, 20)
        y = origin[1] + math.sin(ang) * v * t + 900 * t * t
        out.append((x, y, rng.uniform(8, 17), cols[i % len(cols)], clamp01(1.4 - t / life)))
    return out


def draw_confetti(d, t, **kw):
    for x, y, s, c, a in confetti(t, **kw):
        d.rectangle([x, y, x + s, y + s * 0.55], fill=mix(c, BG1, a))


# ---------- audio ----------
SR = 44100


def _env(n, atk=0.005, dec=8.0):
    t = np.arange(n) / SR
    return np.minimum(1, t / atk) * np.exp(-dec * t)


def sfx_whoosh(dur=1.1):
    n = int(SR * dur); t = np.arange(n) / SR
    noise = np.random.default_rng(3).standard_normal(n)
    k = 28; noise = np.convolve(noise, np.ones(k) / k, "same")
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    sweep = np.sin(2 * np.pi * np.cumsum(260 + 1500 * (t / dur) ** 2) / SR)
    return (noise * 1.6 * env + sweep * 0.16 * env) * 0.5


def sfx_pop(freq=660):
    n = int(SR * 0.16); t = np.arange(n) / SR
    return np.sin(2 * np.pi * freq * (1 + 0.5 * np.exp(-30 * t)) * t) * _env(n, 0.002, 22) * 0.6


def sfx_tick():
    n = int(SR * 0.03); t = np.arange(n) / SR
    return np.sin(2 * np.pi * 2400 * t) * _env(n, 0.0005, 120) * 0.35


def sfx_ding():
    n = int(SR * 1.2); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 1046.5 * t) + 0.7 * np.sin(2 * np.pi * 1568 * t) + 0.4 * np.sin(2 * np.pi * 2093 * t)) * _env(n, 0.003, 3.2) * 0.35


def sfx_blast():
    n = int(SR * 0.5)
    x = np.random.default_rng(5).standard_normal(n)
    x = np.diff(x, prepend=0)
    return x * _env(n, 0.002, 7) * 0.35


def bed(total, bpm=100):
    n = int(SR * total); out = np.zeros(n); beat = 60 / bpm
    kt = np.arange(int(SR * 0.35)) / SR
    kick = np.sin(2 * np.pi * np.cumsum(46 + 120 * np.exp(-40 * kt)) / SR) * np.exp(-9 * kt)
    hat_n = int(SR * 0.05)
    hat = np.diff(np.random.default_rng(11).standard_normal(hat_n), prepend=0) * np.exp(-70 * np.arange(hat_n) / SR) * 0.16
    b = 0
    while b * beat < total - 0.4:
        i = int(b * beat * SR)
        out[i:i + len(kick)] += kick[: n - i] * 0.55
        j = int((b + 0.5) * beat * SR)
        if j + hat_n < n:
            out[j:j + hat_n] += hat
        b += 1
    # soft bass drone for body
    t = np.arange(n) / SR
    out += 0.05 * np.sin(2 * np.pi * 55 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * t / (beat * 4)))
    return out


def load_clip(path):
    """Decode any audio file to mono float32 at SR via ffmpeg."""
    import subprocess
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "s16le", "-ar", str(SR), "-ac", "1", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0


def build_audio(total, events, path, voice=()):
    """events: list of (time_s, kind[, arg]); voice: list of (start_s, mono float array). Music ducks under the voice."""
    n = int(SR * (total + 0.5))
    music = np.zeros(n)
    music[: len(b := bed(total))] += b * 0.5
    fx = {"whoosh": sfx_whoosh, "pop": sfx_pop, "tick": sfx_tick, "ding": sfx_ding, "blast": sfx_blast}
    for ev in events:
        t, kind = ev[0], ev[1]
        s = fx[kind](*ev[2:]) if len(ev) > 2 else fx[kind]()
        i = int(t * SR)
        if i < n:
            e = min(n, i + len(s)); music[i:e] += s[: e - i]
    vox = np.zeros(n)
    for t, clip in voice:
        i = int(t * SR)
        if i < n:
            e = min(n, i + len(clip)); vox[i:e] += clip[: e - i]
    if np.abs(vox).max() > 0:
        act = np.convolve((np.abs(vox) > 0.01).astype(float), np.ones(int(SR * 0.25)) / (SR * 0.25), "same")
        music *= 1 - 0.65 * np.clip(act * 1.5, 0, 1)
        vox /= max(1e-6, np.abs(vox).max()) / 0.9
    mix_ = music / max(1e-6, np.abs(music).max()) * 0.5 + vox
    f = int(SR * 0.6); mix_[-f:] *= np.linspace(1, 0, f)
    mix_ /= max(1.0, np.abs(mix_).max() / 0.9)
    pcm = (mix_ * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(np.repeat(pcm[:, None], 2, 1).tobytes())
