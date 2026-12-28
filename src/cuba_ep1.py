"""World-affairs series 'ग्लोबल नामा: क्यूबा' - Episode 1: what happened on 28 Dec 2026 (US strike in Havana).
Only facts reported by CBS News / NBC News / AP (via PBS NewsHour) on 28 Dec 2026, attributed to who said them.
Usage: python3 src/cuba_ep1.py --out DIR [--still T] [--no-voice]
Map: Natural Earth 1:50m countries (public domain). Voice: Piper male (src/tts.py)."""
import argparse, json, math, pathlib, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import shape, box

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from reel_lib import *  # noqa
import tts as TTS
import cta

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLIP = box(-108, 12, -62, 40)
COSL = math.cos(math.radians(24))
KEY_WEST, HAVANA = (-81.78, 24.55), (-82.36, 23.14)
C_WATER, C_LAND, C_US, C_CUBA = (14, 22, 52), (46, 56, 96), (60, 84, 150), (226, 150, 36)


def load_world():
    g = json.load(open(ROOT / "data" / "world" / "ne50.geojson"))
    out = {}
    for f in g["features"]:
        a = f["properties"].get("ADMIN")
        geom = shape(f["geometry"]).intersection(CLIP)
        if geom.is_empty: continue
        polys = [geom] if geom.geom_type == "Polygon" else [p for p in getattr(geom, "geoms", []) if p.geom_type == "Polygon"]
        out[a] = [np.array(p.exterior.coords) for p in polys if p.area > 0.002]
    return out


WORLD = load_world()
LABELS = {"United States of America": "यूएसए", "Cuba": "क्यूबा", "Mexico": "मेक्सिको", "The Bahamas": "बहामास"}

# ---------- voice (Hindi words only, so the TTS reads numbers correctly) ----------
VOICE = {
    "hook": "अट्ठाईस दिसंबर. अमेरिका ने क्यूबा में सैन्य कार्रवाई की घोषणा की. प्रकाशित रिपोर्टों के अनुसार, क्या हुआ?",
    "s0": ("फ़्लोरिडा और क्यूबा के बीच की दूरी, क़रीब नब्बे मील, यानी लगभग एक सौ पैंतालीस किलोमीटर है. "
           "एपी के अनुसार, उन्नीस सौ इकसठ के बे ऑफ़ पिग्स के बाद, यह दोनों देशों का सबसे सीधा टकराव है."),
    "s1": ("अमेरिकी राष्ट्रपति ट्रंप के अनुसार, हवाना बंदरगाह के सैन्य ठिकाने और नौसैनिक शिपयार्ड को निशाना बनाया गया. "
           "अमेरिका का कहना है कि वहाँ हमलावर ड्रोन बन रहे थे. कार्रवाई एफ़ पैंतीस विमानों से हुई, और अधिकारियों ने इसे सीमित बताया."),
    "s2": ("क्यूबा के संचार मंत्रालय ने कहा, हम क्यूबा की संप्रभुता के सम्मान की माँग करते हैं. मंत्रालय ने इसे अंतरराष्ट्रीय क़ानून का उल्लंघन बताया. "
           "क्यूबा की सरकार पहले कह चुकी है कि वह अमेरिका के लिए ख़तरा नहीं है."),
    "s3": ("अब, क्या स्पष्ट नहीं है? एपी के अनुसार, यह साफ़ नहीं कि क्यूबा में ऐसा कोई कार्यक्रम है या नहीं. "
           "एनबीसी के अनुसार, जारी की गई तस्वीरों की स्वतंत्र पुष्टि नहीं हो सकी."),
    "outro": f"अगले वीडियो में: उन्नीस सौ उनसठ से आज तक, अमेरिका और क्यूबा के तनाव की पूरी कहानी. {cta.CTA_VOICE}",
}

# English subtitles (one entry per spoken sentence, same order as the Hindi voice text)
SUBS = {
    "hook": ["28 December.", "The US has announced military action in Cuba.", "What happened, according to published reports?"],
    "s0": ["Florida and Cuba are about 90 miles, roughly 145 km, apart.",
           "According to AP, it is the most direct US-Cuba confrontation since the 1961 Bay of Pigs."],
    "s1": ["According to US President Trump, a military facility and a naval shipyard in Havana's port were targeted.",
           "The US says attack drones were being built there.",
           "The strike used F-35 jets, and officials described it as limited."],
    "s2": ["Cuba's communications ministry said: \"We demand respect for Cuban sovereignty.\"",
           "The ministry called the strike a violation of international law.",
           "Cuba's government has said it is not a threat to the US."],
    "s3": ["What is still unclear?",
           "According to AP, it is not clear whether Cuba has such a program.",
           "According to NBC, the photos released could not be independently verified."],
    "outro": ["Next video: the story of US-Cuba tensions, from 1959 to today.", "Follow, share, and never miss an update."],
}


def sentence_windows(clip, weights, dur):
    """Split a voice clip into len(weights) sentence windows: expected cut points from sentence lengths,
    snapped to the nearest real pause in the audio. Returns [(start, end)] in seconds."""
    n = len(weights)
    if n <= 1: return [(0.0, dur)]
    win = int(SR * 0.02); k = len(clip) // win
    rms = np.sqrt((clip[: k * win].reshape(k, win) ** 2).mean(1)); thr = max(rms.max() * 0.03, 1e-4)
    sil = rms < thr; runs = []; i = 0
    while i < k:
        if sil[i]:
            j = i
            while j < k and sil[j]: j += 1
            if i > 3 and j < k - 3 and (j - i) >= 4: runs.append(((i + j) / 2 * 0.02, (j - i) * 0.02))
            i = j
        else: i += 1
    tot = float(sum(weights)); cum = 0.0; cuts = []
    for q in range(n - 1):
        cum += weights[q]; exp = dur * cum / tot
        cand = [(abs(t - exp) - 0.6 * ln, t) for t, ln in runs if abs(t - exp) < 0.22 * dur and (not cuts or t > cuts[-1] + 0.3)]
        cuts.append(min(cand)[1] if cand else exp)
    b = [0.0] + cuts + [dur]
    return [(b[q], b[q + 1]) for q in range(n)]


# camera per scene: (centre lon, centre lat, width in degrees of longitude)
CAMS = {"hook": (-86.0, 25.5, 34.0), "s0": (-82.0, 23.9, 5.2), "s1": (-82.3, 23.15, 1.5),
        "s2": (-79.4, 21.8, 13.0), "s3": (-79.4, 21.8, 13.0), "outro": (-86.0, 25.5, 34.0)}
KEYS = ["hook", "s0", "s1", "s2", "s3", "outro"]


def proj(lon, lat, cam):
    c0, c1, w = cam
    s = VW / (w * COSL)
    return VW / 2 + (lon - c0) * s * COSL, VH / 2 - (lat - c1) * s


def lerp(a, b, u):
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * u))


def draw_map_img(cam, hi_cuba, hi_us, ss=2):
    im = Image.new("RGB", (VW * ss, VH * ss), C_WATER); d = ImageDraw.Draw(im)
    for name, rings in WORLD.items():
        fill = C_CUBA if (name == "Cuba" and hi_cuba) else C_US if (name == "United States of America" and hi_us) else C_LAND
        if name == "Cuba" and not hi_cuba: fill = (96, 84, 70)
        for r in rings:
            x, y = proj(r[:, 0], r[:, 1], cam)
            pts = list(zip((x * ss).tolist(), (y * ss).tolist()))
            if max(p[0] for p in pts) < -50 or min(p[0] for p in pts) > VW * ss + 50 or max(p[1] for p in pts) < -50 or min(p[1] for p in pts) > VH * ss + 50: continue
            d.polygon(pts, fill=fill, outline=mix((255, 255, 255), fill, 0.35), width=ss)
    return im.resize((VW, VH), Image.LANCZOS)


def paste_viewport(frame, m):
    mask = Image.new("L", (VW, VH), 255); md = ImageDraw.Draw(mask)
    for i in range(40):
        a = int(255 * i / 40); md.line([(0, i), (VW, i)], fill=a); md.line([(0, VH - 1 - i), (VW, VH - 1 - i)], fill=a)
    frame.paste(m, (VX, VY), mask)


class Ep:
    def __init__(self, durs=None, clips=None):
        durs = durs or {}; self.clips = clips or {}
        self.len = {"hook": max(6.0, 0.4 + durs.get("hook", 0) + 0.6)}
        for k in ("s0", "s1", "s2", "s3"): self.len[k] = max(7.0, 0.5 + durs.get(k, 0) + 1.2)
        self.len["outro"] = max(7.0, 0.3 + durs.get("outro", 0) + 0.8)
        self.cta_t = max(1.6, 0.5 + durs.get("outro", 0) - 3.0) if durs else 2.5
        t = 0; self.t0 = {}
        for k in KEYS: self.t0[k] = t; t += self.len[k]
        self.total = t
        ev = [(0.2, "whoosh")]
        for k in KEYS[1:]: ev += [(self.t0[k] + 0.05, "whoosh"), (self.t0[k] + 0.9, "pop", 600)]
        ev += [(self.t0["s1"] + 1.4, "tick")] + cta.events(self.t0["outro"] + self.cta_t)
        self.events = ev
        self.sub_t = []  # (start, end, text) absolute seconds
        for k in KEYS:
            if k not in self.clips: continue
            v0 = self.t0[k] + (0.4 if k == "hook" else 0.5); dur = len(self.clips[k]) / SR
            for (a, b), txt in zip(sentence_windows(self.clips[k], [len(x) for x in re.split(r"(?<=[.?])\s+", VOICE[k])], dur), SUBS[k]):
                self.sub_t.append((v0 + a, v0 + b + (0.25 if txt is SUBS[k][-1] else 0.0), txt))

    def idx(self, t):
        for k in reversed(KEYS):
            if t >= self.t0[k]: return k
        return "hook"

    def camera(self, t):
        k = self.idx(t); i = KEYS.index(k)
        cur = CAMS[k]
        if i == 0: return lerp(CAMS["hook"], (-84.5, 24.8, 22.0), in_out((t - 1.5) / (self.len["hook"] - 1.5))) if t > 1.5 else CAMS["hook"]
        prev = (-84.5, 24.8, 22.0) if i == 1 else CAMS[KEYS[i - 1]]
        return lerp(prev, cur, in_out((t - self.t0[k]) / 1.6))

    def frame(self, t):
        im = background().copy(); d = ImageDraw.Draw(im)
        k = self.idx(t); s = t - self.t0[k]
        cam = self.camera(t)
        m = draw_map_img(cam, hi_cuba=True, hi_us=True)
        paste_viewport(im, m); d = ImageDraw.Draw(im)
        # header
        d.rounded_rectangle([50, 52, 126, 128], 18, fill=(250, 250, 250)); text(d, 88, 56, "व", 60, (30, 20, 20), "m")
        text(d, 146, 56, "VOTENAMA", 44, INK)
        text(d, 540, 160, "ग्लोबल नामा: क्यूबा  •  भाग 1/5", fit_size(d, "ग्लोबल नामा: क्यूबा  •  भाग 1/5", 56, 980, 34), GOLD, "m", stroke=3)
        text(d, 540, 238, "28 दिसंबर 2026  |  प्रकाशित समाचार रिपोर्टों के अनुसार", 28, MUTED, "m", bold=False)
        self.map_labels(d, cam, k, s)
        self.subtitle(im, t)
        getattr(self, "p_" + k)(d, s)
        return im

    def map_labels(self, d, cam, k, s):
        def P(lonlat):
            x, y = proj(lonlat[0], lonlat[1], cam); return x + VX, y + VY
        wide = cam[2] > 9
        if wide:
            for lab, ll in (("यूएसए", (-92.5, 33.2)), ("क्यूबा", (-79.2, 19.9)), ("मेक्सिको", (-101.5, 24.0))):
                x, y = P(ll)
                if 60 < x < VW - 60 and VY + 50 < y < VY + VH - 90: text(d, x, y, lab, 30, INK, "m", stroke=3, alpha=0.9)
        if k in ("hook", "s0", "s1"):
            kw, hv = P(KEY_WEST), P(HAVANA)
            a = out_cubic((s - 0.4) / 0.6) if k != "hook" else out_cubic((s - 2.5) / 0.8)
            if a > 0.05 and k != "s1":
                n = 14
                for j in range(n):
                    if j % 2 == 0:
                        u0, u1 = j / n, (j + 1) / n
                        d.line([(kw[0] + (hv[0] - kw[0]) * u0, kw[1] + (hv[1] - kw[1]) * u0), (kw[0] + (hv[0] - kw[0]) * u1, kw[1] + (hv[1] - kw[1]) * u1)], fill=GOLD, width=5)
            for nm, pt, off in (("की वेस्ट, फ़्लोरिडा", kw, (-16, -52)), ("हवाना", hv, (16, 12))):
                if k == "hook" and s < 2.5: continue
                r = 10 if k != "s1" else 16
                d.ellipse([pt[0] - r, pt[1] - r, pt[0] + r, pt[1] + r], fill=GOLD, outline=INK, width=3)
                if cam[2] < 9 and not (k == "s1" and nm.startswith("की")):
                    anchor = "r" if off[0] < 0 else "l"
                    text(d, pt[0] + off[0], pt[1] + off[1], nm, 34, INK, anchor, stroke=3)
            if k == "s0" and a > 0.1:
                mx, my = (kw[0] + hv[0]) / 2, (kw[1] + hv[1]) / 2
                text(d, mx + 40, my - 20, "लगभग 145 किमी", 44, GOLD, "l", stroke=4, alpha=a)
        if k == "s1":  # pulsing marker at the port of Havana
            hv = P(HAVANA); pul = (s * 1.3) % 1.0
            rr = 20 + 60 * pul
            d.ellipse([hv[0] - rr, hv[1] - rr, hv[0] + rr, hv[1] + rr], outline=mix((255, 90, 70), BG1, 1 - pul * 0.9), width=4)

    def subtitle(self, im, t):
        cur = [x for x in self.sub_t if x[0] <= t < x[1]]
        if not cur: return
        txt = cur[0][2]; d0 = ImageDraw.Draw(im)
        lines = wrap(d0, txt, 34, 920, bold=True)[:3]
        h = 24 + len(lines) * 46
        y1 = VY + VH - 14; y0 = y1 - h
        ov = Image.new("RGBA", im.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        od.rounded_rectangle([60, y0, 1020, y1], 22, fill=(4, 6, 18, 205))
        im.paste(Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB"))
        d1 = ImageDraw.Draw(im)
        for i, ln in enumerate(lines):
            text(d1, 540, y0 + 12 + i * 46, ln, 34, INK, "m")

    # ----- bottom panels -----
    def card(self, d, y0, h=560):
        d.rounded_rectangle([50, y0, 1030, y0 + h], 44, fill=(20, 26, 56), outline=(60, 70, 130), width=3)

    def chip(self, d, y0, label, col=GOLD, al=1.0):
        w = tw(d, label, 38) + 60
        d.rounded_rectangle([80, y0 + 26, 80 + w, y0 + 92], 33, fill=mix(col, BG1, al))
        text(d, 80 + 30, y0 + 34, label, 38, (30, 20, 20), alpha=al)

    def lines(self, d, y, items, s, t0=0.9, step=0.9, size=42):
        for i, (txt, col) in enumerate(items):
            a = out_cubic((s - t0 - i * step) / 0.5)
            if a <= 0.02: continue
            ls = wrap(d, txt, size, 880)
            for ln in ls:
                text(d, 80, y, ln, size, col, alpha=a); y += size + 14
            y += 14
        return y

    def attrib(self, d, y, txt, s, t0=0.6):
        text(d, 80, y, txt, 28, MUTED, bold=False, alpha=out_cubic((s - t0) / 0.5))

    def p_hook(self, d, s):
        PY = 1130; a = out_cubic(s / 0.5)
        text(d, 540, PY, "28 दिसंबर 2026", 104, GOLD, "m", stroke=4, alpha=a)
        text(d, 540, PY + 150, "क्यूबा में अमेरिकी कार्रवाई", 62, INK, "m", stroke=3, alpha=out_cubic((s - 0.6) / 0.5))
        text(d, 540, PY + 250, "क्या हुआ? प्रकाशित रिपोर्टों के अनुसार", 42, MUTED, "m", bold=False, alpha=out_cubic((s - 1.2) / 0.5))
        text(d, 540, PY + 400, "क्रम से, सिर्फ़ प्रकाशित तथ्य", 38, GOLD, "m", bold=False, alpha=out_cubic((s - 1.9) / 0.5))

    def p_s0(self, d, s):
        PY = 1115; self.card(d, PY, 560); self.chip(d, PY, "दूरी और संदर्भ")
        text(d, 80, PY + 120, "फ़्लोरिडा से क्यूबा", 40, MUTED, bold=False, alpha=out_cubic((s - 0.5) / 0.5))
        k = in_out((s - 0.8) / 1.0)
        wd = text(d, 80, PY + 170, f"{int(145 * k)}", 150, GOLD, stroke=3, alpha=out_cubic((s - 0.5) / 0.5))
        text(d, 80 + wd + 20, PY + 250, "किमी  (लगभग 90 मील)", 44, INK, alpha=out_cubic((s - 0.8) / 0.5))
        self.lines(d, PY + 370, [("1961 के बे ऑफ़ पिग्स के बाद दोनों देशों का सबसे सीधा टकराव", INK)], s, t0=2.0, size=38)
        self.attrib(d, PY + 500, "एपी (पीबीएस न्यूज़ऑवर) की रिपोर्ट के अनुसार", s, 2.4)

    def p_s1(self, d, s):
        PY = 1115; self.card(d, PY, 600); self.chip(d, PY, "अमेरिका का पक्ष", (110, 160, 255))
        y = self.lines(d, PY + 115, [("हवाना बंदरगाह में सैन्य ठिकाना और नौसैनिक शिपयार्ड निशाने पर", INK),
                                     ("अमेरिका के अनुसार: वहाँ हमलावर ड्रोन बन रहे थे", INK),
                                     ("कार्रवाई एफ़-35 विमानों से; अधिकारियों ने इसे सीमित बताया", INK)], s, t0=0.9, step=1.9, size=40)
        self.attrib(d, PY + 540, "राष्ट्रपति ट्रंप, रक्षा मंत्री हेगसेथ, पेंटागन के बयान (सीबीएस/एनबीसी/एपी)", s, 1.0)

    def p_s2(self, d, s):
        PY = 1115; self.card(d, PY, 560); self.chip(d, PY, "क्यूबा का पक्ष", C_CUBA)
        self.lines(d, PY + 120, [("“हम क्यूबा की संप्रभुता के सम्मान की माँग करते हैं”", GOLD)], s, t0=0.8, size=46)
        self.lines(d, PY + 300, [("मंत्रालय ने इसे अंतरराष्ट्रीय क़ानून का उल्लंघन बताया", INK),
                                 ("क्यूबा सरकार: वह अमेरिका के लिए ख़तरा नहीं है", INK)], s, t0=2.4, step=2.0, size=38)
        self.attrib(d, PY + 500, "क्यूबा के संचार मंत्रालय का बयान (एनबीसी/सीबीएस/एपी)", s, 1.0)

    def p_s3(self, d, s):
        PY = 1115; self.card(d, PY, 560); self.chip(d, PY, "अभी स्पष्ट नहीं", (190, 190, 205))
        self.lines(d, PY + 120, [("क्यूबा में ऐसा कार्यक्रम है या नहीं, साफ़ नहीं  (एपी)", INK),
                                 ("जारी तस्वीरों की स्वतंत्र पुष्टि नहीं  (एनबीसी)", INK),
                                 ("शुरुआती रिपोर्टों में जनहानि का ब्योरा नहीं दिया गया", INK)], s, t0=0.9, step=2.0, size=40)
        self.attrib(d, PY + 500, "स्थिति तेज़ी से बदल रही है; नई जानकारी अगले भागों में", s, 2.0)

    def p_outro(self, d, s):
        PY = 1115; a = out_cubic(s / 0.5)
        d.rounded_rectangle([50, PY, 1030, PY + 600], 44, fill=(20, 26, 56), outline=GOLD, width=4)
        text(d, 540, PY + 40, "अगले वीडियो में", 52, GOLD, "m", alpha=a)
        text(d, 540, PY + 140, "1959 से आज तक:", 56, INK, "m", stroke=2, alpha=out_cubic((s - 0.4) / 0.5))
        text(d, 540, PY + 220, "अमेरिका–क्यूबा तनाव की कहानी", fit_size(d, "अमेरिका–क्यूबा तनाव की कहानी", 56, 920, 34), INK, "m", stroke=2, alpha=out_cubic((s - 0.7) / 0.5))
        text(d, 540, PY + 310, "भाग 1/5  •  ग्लोबल नामा: क्यूबा", 28, MUTED, "m", bold=False, alpha=out_cubic((s - 1.0) / 0.5))
        cta.draw(d, PY + 430, s - self.cta_t)


def make_voice(out):
    d = pathlib.Path(out) / "audio_cuba1"; d.mkdir(parents=True, exist_ok=True)
    for k, v in VOICE.items(): TTS.tts(v, d / f"{k}.wav")
    return d


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--still", type=float); ap.add_argument("--no-voice", action="store_true")
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    durs = None; d = None
    if not a.no_voice:
        d = make_voice(out); durs = {k.stem: len(load_clip(k)) / SR for k in d.glob("*.wav")}
    clips = {k.stem: load_clip(k) for k in d.glob("*.wav")} if d else None
    ep = Ep(durs, clips)
    if a.still is not None:
        ep.frame(a.still).save(out / f"cuba1_still_{a.still:.1f}.png"); print("saved", ep.total); return
    voice = ()
    if durs:
        voice = [(ep.t0[k] + (0.4 if k == "hook" else 0.5), load_clip(d / f"{k}.wav")) for k in KEYS]
    wav = out / "cuba1.wav"
    build_audio(ep.total, ep.events, str(wav), voice=voice)
    n = int(ep.total * FPS); mp4 = out / "cuba1.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav),
                           "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
    for i in range(n): ff.stdin.write(ep.frame(i / FPS).tobytes())
    ff.stdin.close(); ff.wait(); wav.unlink(missing_ok=True)
    print("wrote", mp4, f"{ep.total:.1f}s")


if __name__ == "__main__":
    main()
