"""World-affairs series 'ग्लोबल नामा: क्यूबा' - Episode 2: 1959 to today, a timeline of US-Cuba tension.
Facts: published history/news only (Bay of Pigs 1961, missile crisis 1962, embargo 1960/62, 2014-15 thaw, Jan 2026 oil-tariff order),
each attributed. English burned-in subtitles + follow/share/update end-card (cta.py).
Usage: python3 src/cuba_ep2.py --out DIR [--still T] [--no-voice]"""
import argparse, math, pathlib, re, subprocess, sys
from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cuba_ep1 as C
from reel_lib import *  # noqa
import tts as TTS
import cta

KEYS = ["hook", "s0", "s1", "s2", "s3", "outro"]
HAVANA, KEY_WEST, BAY_OF_PIGS = C.HAVANA, C.KEY_WEST, (-81.15, 22.06)

VOICE = {
    "hook": "अमेरिका और क्यूबा के बीच तनाव नया नहीं है. यह कहानी उन्नीस सौ उनसठ से शुरू होती है. आइए, प्रकाशित इतिहास के अनुसार, इसे क्रम से देखें.",
    "s0": ("उन्नीस सौ उनसठ में, फ़िदेल कास्त्रो की क्रांति के बाद, क्यूबा में नई सरकार बनी. "
           "अमेरिकी संपत्तियों के राष्ट्रीयकरण और सोवियत संघ से नज़दीकी के बीच, रिश्ते बिगड़ते गए. "
           "जनवरी उन्नीस सौ इकसठ में, अमेरिका ने कूटनीतिक संबंध तोड़ दिए. "
           "उसी साल अप्रैल में, अमेरिका समर्थित क्यूबाई निर्वासितों का बे ऑफ़ पिग्स हमला विफल रहा."),
    "s1": ("अक्टूबर उन्नीस सौ बासठ में, निगरानी तस्वीरों में क्यूबा के भीतर सोवियत परमाणु मिसाइल ठिकाने दिखे. "
           "राष्ट्रपति कैनेडी ने क्यूबा की नौसैनिक नाकेबंदी का आदेश दिया, जिसे क्वारंटीन कहा गया. "
           "तेरह दिन के गतिरोध के बाद, सोवियत मिसाइलें हटाने पर सहमति बनी, और अमेरिका ने क्यूबा पर आक्रमण न करने का आश्वासन दिया."),
    "s2": ("इसी दौर में अमेरिका ने क्यूबा पर आर्थिक प्रतिबंध लगाए. "
           "उन्नीस सौ साठ में शुरुआती पाबंदियाँ आईं, और उन्नीस सौ बासठ की फ़रवरी में व्यापार पर व्यापक रोक लग गई. "
           "ये प्रतिबंध दशकों तक जारी रहे, और बदले रूप में आज भी हैं."),
    "s3": ("दिसंबर दो हज़ार चौदह में, ओबामा और राउल कास्त्रो ने संबंध सामान्य करने की घोषणा की, और जुलाई दो हज़ार पंद्रह में दोनों देशों के दूतावास फिर खुले. "
           "इसी साल जनवरी में, राष्ट्रपति ट्रंप ने, क्यूबा को तेल देने वाले देशों पर टैरिफ़ की धमकी वाला आदेश जारी किया."),
    "outro": f"अगले वीडियो में: अभी क्यों? इस कार्रवाई के पीछे की रणनीति, और अलग अलग पक्षों की राय. {cta.CTA_VOICE}",
}
SUBS = {
    "hook": ["US-Cuba tension is not new.", "The story begins in 1959.", "Let's go through it in order, based on published history."],
    "s0": ["In 1959, after Fidel Castro's revolution, a new government took power in Cuba.",
           "Relations worsened amid the nationalisation of US-owned property and Cuba's closeness to the Soviet Union.",
           "In January 1961, the US cut diplomatic ties.",
           "That April, a Bay of Pigs invasion by US-backed Cuban exiles failed."],
    "s1": ["In October 1962, surveillance photos showed Soviet nuclear missile sites in Cuba.",
           "President Kennedy ordered a naval blockade of Cuba, called a quarantine.",
           "After a 13-day standoff, the missiles were withdrawn, and the US pledged not to invade Cuba."],
    "s2": ["In this period the US imposed economic sanctions on Cuba.",
           "Early restrictions came in 1960, and broad limits on trade in February 1962.",
           "The sanctions lasted for decades, and in changed form remain today."],
    "s3": ["In December 2014, Obama and Raúl Castro announced the normalising of relations, and in July 2015 the embassies reopened.",
           "This January, President Trump signed an order threatening tariffs on countries that supply oil to Cuba."],
    "outro": ["Next video: why now?", "The strategy behind this action, and the views of different sides.", "Follow, share, and never miss an update."],
}
CAMS = {"hook": (-86.0, 25.5, 34.0), "s0": (-80.2, 22.3, 9.5), "s1": (-79.6, 22.6, 17.0),
        "s2": (-84.0, 25.0, 28.0), "s3": (-82.0, 24.3, 5.6), "outro": (-86.0, 25.5, 34.0)}


class Ep2(C.Ep):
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
        self.events = ev + cta.events(self.t0["outro"] + self.cta_t)
        self.sub_t = []
        for k in KEYS:
            if k not in self.clips: continue
            v0 = self.t0[k] + (0.4 if k == "hook" else 0.5); dur = len(self.clips[k]) / SR
            parts = re.split(r"(?<=[.?])\s+", VOICE[k]); assert len(parts) == len(SUBS[k]), (k, len(parts), len(SUBS[k]))
            for (a, b), txt in zip(C.sentence_windows(self.clips[k], [len(x) for x in parts], dur), SUBS[k]):
                self.sub_t.append((v0 + a, v0 + b + (0.25 if txt is SUBS[k][-1] else 0.0), txt))

    def idx(self, t):
        for k in reversed(KEYS):
            if t >= self.t0[k]: return k
        return "hook"

    def camera(self, t):
        k = self.idx(t); i = KEYS.index(k)
        if i == 0: return CAMS["hook"]
        return C.lerp(CAMS[KEYS[i - 1]], CAMS[k], in_out((t - self.t0[k]) / 1.6))

    def frame(self, t):
        im = background().copy()
        k = self.idx(t); s = t - self.t0[k]; cam = self.camera(t)
        C.paste_viewport(im, C.draw_map_img(cam, True, True)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([50, 52, 126, 128], 18, fill=(250, 250, 250)); text(d, 88, 56, "व", 60, (30, 20, 20), "m")
        text(d, 146, 56, "VOTENAMA", 44, INK)
        title = "ग्लोबल नामा: क्यूबा  •  भाग 2/5"
        text(d, 540, 160, title, fit_size(d, title, 56, 980, 34), GOLD, "m", stroke=3)
        text(d, 540, 238, "टाइमलाइन 1959 से 2026  |  प्रकाशित रिपोर्टों के अनुसार", 28, MUTED, "m", bold=False)
        self.map_labels(d, cam, k, s)
        self.subtitle(im, t)
        getattr(self, "p_" + k)(d, s)
        return im

    def map_labels(self, d, cam, k, s):
        def P(ll):
            x, y = C.proj(ll[0], ll[1], cam); return x + VX, y + VY
        def pin(ll, lab, off, r=11):
            x, y = P(ll); d.ellipse([x - r, y - r, x + r, y + r], fill=GOLD, outline=INK, width=3)
            text(d, x + off[0], y + off[1], lab, 34, INK, "r" if off[0] < 0 else "l", stroke=3)
        if cam[2] > 9:
            for lab, ll in (("यूएसए", (-92.5, 33.2)), ("क्यूबा", (-79.2, 19.9)), ("मेक्सिको", (-101.5, 24.0))):
                x, y = P(ll)
                if 60 < x < VW - 60 and VY + 50 < y < VY + VH - 90: text(d, x, y, lab, 30, INK, "m", stroke=3, alpha=0.9)
        if k == "s0":
            pin(HAVANA, "हवाना", (-16, -36))
            if s > 1.2: pin(BAY_OF_PIGS, "बे ऑफ़ पिग्स", (16, 30))
        elif k == "s1":
            pts = [P((-79.6 + 7.2 * math.cos(a / 60 * 2 * math.pi), 21.9 + 3.0 * math.sin(a / 60 * 2 * math.pi))) for a in range(61)]
            pul = 0.5 + 0.5 * math.sin(s * 4)
            for j in range(0, 60, 2): d.line([pts[j], pts[j + 1]], fill=mix((255, 90, 70), BG1, 0.55 + 0.45 * pul), width=6)
            if s > 1.0:
                x, y = P((-79.6, 24.5)); text(d, x, y, "नौसैनिक नाकेबंदी (क्वारंटीन)", 32, (255, 130, 110), "m", stroke=3, alpha=out_cubic((s - 1.0) / 0.5))
        elif k == "s3":
            kw, hv = P(KEY_WEST), P(HAVANA)
            for j in range(0, 14, 2):
                u0, u1 = j / 14, (j + 1) / 14
                d.line([(kw[0] + (hv[0] - kw[0]) * u0, kw[1] + (hv[1] - kw[1]) * u0), (kw[0] + (hv[0] - kw[0]) * u1, kw[1] + (hv[1] - kw[1]) * u1)], fill=GOLD, width=5)
            for nm, pt, off in (("की वेस्ट, फ़्लोरिडा", kw, (-16, -52)), ("हवाना", hv, (16, 12))):
                d.ellipse([pt[0] - 10, pt[1] - 10, pt[0] + 10, pt[1] + 10], fill=GOLD, outline=INK, width=3)
                text(d, pt[0] + off[0], pt[1] + off[1], nm, 34, INK, "r" if off[0] < 0 else "l", stroke=3)

    # ----- bottom panels -----
    def timeline(self, d, y0, s, rows, size=38):
        """rows: [(year label, text)] revealed one by one."""
        y = y0
        for i, (yr, txt) in enumerate(rows):
            a = out_cubic((s - 0.7 - i * 1.4) / 0.5)
            if a > 0.02:
                text(d, 80, y, yr, size, GOLD, alpha=a, stroke=1)
                ls = wrap(d, txt, size - 2, 660)
                for j, ln in enumerate(ls): text(d, 330, y + j * (size + 6), ln, size - 2, INK, alpha=a)
                y += max(1, len(ls)) * (size + 6) + 16
            else: y += size + 22
        return y

    def p_hook(self, d, s):
        PY = 1130
        text(d, 540, PY, "1959  →  2026", 104, GOLD, "m", stroke=4, alpha=out_cubic(s / 0.5))
        text(d, 540, PY + 150, "अमेरिका–क्यूबा तनाव की कहानी", fit_size(d, "अमेरिका–क्यूबा तनाव की कहानी", 62, 960, 36), INK, "m", stroke=3, alpha=out_cubic((s - 0.6) / 0.5))
        text(d, 540, PY + 250, "क्रम से, प्रकाशित इतिहास के अनुसार", 42, MUTED, "m", bold=False, alpha=out_cubic((s - 1.2) / 0.5))
        text(d, 540, PY + 400, "चार पड़ाव • एक टाइमलाइन", 38, GOLD, "m", bold=False, alpha=out_cubic((s - 1.9) / 0.5))

    def p_s0(self, d, s):
        PY = 1115; self.card(d, PY, 600); self.chip(d, PY, "1959 – 1961", (110, 160, 255))
        self.timeline(d, PY + 115, s, [("1959", "क्यूबा में क्रांति के बाद नई सरकार"), ("जन. 1961", "अमेरिका ने कूटनीतिक संबंध तोड़े"), ("अप्रैल 1961", "बे ऑफ़ पिग्स: निर्वासितों का हमला विफल")], 44)
        self.attrib(d, PY + 545, "प्रकाशित ऐतिहासिक विवरणों के अनुसार", s, 1.0)

    def p_s1(self, d, s):
        PY = 1115; self.card(d, PY, 600); self.chip(d, PY, "अक्टूबर 1962", (255, 130, 110))
        self.timeline(d, PY + 115, s, [("दिखे", "क्यूबा में सोवियत परमाणु मिसाइल ठिकाने"), ("आदेश", "अमेरिका की नौसैनिक नाकेबंदी (क्वारंटीन)"), ("13 दिन", "गतिरोध के बाद मिसाइलें हटीं; आक्रमण न करने का आश्वासन")], 44)
        self.attrib(d, PY + 545, "प्रकाशित ऐतिहासिक विवरणों के अनुसार", s, 1.0)

    def p_s2(self, d, s):
        PY = 1115; self.card(d, PY, 600); self.chip(d, PY, "आर्थिक प्रतिबंध", GOLD)
        self.timeline(d, PY + 115, s, [("1960", "शुरुआती पाबंदियाँ"), ("फ़र. 1962", "व्यापार पर व्यापक रोक"), ("आज", "बदले रूप में आज भी जारी")], 46)
        self.attrib(d, PY + 545, "प्रकाशित ऐतिहासिक विवरणों के अनुसार", s, 1.0)

    def p_s3(self, d, s):
        PY = 1115; self.card(d, PY, 600); self.chip(d, PY, "2014 से 2026", (150, 220, 160))
        self.timeline(d, PY + 115, s, [("दिस. 2014", "ओबामा–राउल कास्त्रो: संबंध सामान्य करने की घोषणा"), ("जुलाई 2015", "दोनों देशों के दूतावास फिर खुले"), ("जन. 2026", "क्यूबा को तेल देने वाले देशों पर टैरिफ़ की धमकी का आदेश")], 42)
        self.attrib(d, PY + 545, "पीबीएस, सीबीएस, एनबीसी और प्रकाशित विवरणों के अनुसार", s, 1.0)

    def p_outro(self, d, s):
        PY = 1115
        d.rounded_rectangle([50, PY, 1030, PY + 600], 44, fill=(20, 26, 56), outline=GOLD, width=4)
        text(d, 540, PY + 40, "अगले वीडियो में", 52, GOLD, "m", alpha=out_cubic(s / 0.5))
        text(d, 540, PY + 140, "अभी क्यों?", 64, INK, "m", stroke=2, alpha=out_cubic((s - 0.4) / 0.5))
        text(d, 540, PY + 225, "रणनीति और अलग-अलग पक्षों की राय", fit_size(d, "रणनीति और अलग-अलग पक्षों की राय", 46, 920, 30), INK, "m", stroke=2, alpha=out_cubic((s - 0.7) / 0.5))
        text(d, 540, PY + 310, "भाग 2/5  •  ग्लोबल नामा: क्यूबा", 28, MUTED, "m", bold=False, alpha=out_cubic((s - 1.0) / 0.5))
        cta.draw(d, PY + 430, s - self.cta_t)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--still", type=float); ap.add_argument("--no-voice", action="store_true")
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    d = None; durs = None
    if not a.no_voice:
        d = out / "audio_cuba2"; d.mkdir(parents=True, exist_ok=True)
        for k, v in VOICE.items(): TTS.tts(v, d / f"{k}.wav")
        durs = {p.stem: len(load_clip(p)) / SR for p in d.glob("*.wav")}
    clips = {p.stem: load_clip(p) for p in d.glob("*.wav")} if d else None
    ep = Ep2(durs, clips)
    if a.still is not None:
        ep.frame(a.still).save(out / f"cuba2_still_{a.still:.1f}.png"); print("saved", ep.total); return
    voice = [(ep.t0[k] + (0.4 if k == "hook" else 0.5), clips[k]) for k in KEYS] if clips else ()
    wav = out / "cuba2.wav"; build_audio(ep.total, ep.events, str(wav), voice=voice)
    n = int(ep.total * FPS); mp4 = out / "cuba2.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav),
                           "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
    for i in range(n): ff.stdin.write(ep.frame(i / FPS).tobytes())
    ff.stdin.close(); ff.wait(); wav.unlink(missing_ok=True)
    print("wrote", mp4, f"{ep.total:.1f}s")


if __name__ == "__main__":
    main()
