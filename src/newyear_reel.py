"""Happy New Year 2027 greeting reel from the VoteNama team (owner request 1 Jan 2027). Neutral: no party, leader or prediction.
Usage: python3 src/newyear_reel.py --out DIR [--still T] [--no-voice]"""
import argparse, math, pathlib, subprocess, sys
from PIL import ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from reel_lib import *  # noqa
import tts as TTS
import cta

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUTNAME = "newyear2027"
L1 = "VoteNama परिवार की ओर से, आप सभी को नववर्ष दो हज़ार सत्ताईस की हार्दिक शुभकामनाएँ."
L2 = "हमारे साथ जुड़े रहने और हर आँकड़े को देखने-परखने के लिए, दिल से धन्यवाद."
L3 = "नया साल, नए आँकड़े, और आपकी हर सीट की कहानी, सिर्फ़ चुनाव आयोग के आधिकारिक नतीजों के साथ."
VOICE = [("l1", L1), ("l2", L2), ("l3", L3), ("cta", cta.CTA_VOICE)]
# scene start times (s); filled from voice lengths
MARGIN = 0.5


class Reel:
    def __init__(self, clips):
        self.clips = clips or {}
        ln = {k: (len(v) / SR if k in self.clips else 3.0) for k, v in [(k, self.clips.get(k, [])) for k, _ in VOICE]}
        self.t = {}
        t = 0.4
        self.t["l1"] = t; t += ln["l1"] + MARGIN
        self.t["l2"] = t; t += ln["l2"] + MARGIN
        self.t["l3"] = t; t += ln["l3"] + MARGIN
        self.t["cta"] = t; t += ln["cta"] + 0.9
        self.total = t
        self.events = [(0.35, "whoosh"), (0.9, "blast"), (self.t["l2"] - 0.1, "whoosh"), (self.t["l3"] - 0.1, "whoosh")] + cta.events(self.t["cta"] + 0.2, (0.2, 1.0, 1.8))

    def frame(self, t):
        im = background().copy(); d = ImageDraw.Draw(im)
        # logo
        d.rounded_rectangle([50, 52, 126, 128], 18, fill=(250, 250, 250)); text(d, 88, 56, "व", 60, (30, 20, 20), "m")
        text(d, 146, 56, "VOTENAMA", 44, INK)
        # glow rings behind the year
        pulse = 1 + 0.03 * math.sin(t * 3)
        fade = 1 - clamp01((t - self.t["cta"] + 0.3) / 0.6)
        for r, a in ((520, 0.10), (400, 0.16), (290, 0.22)):
            rr = r * pulse * out_cubic(t / 1.2)
            a = a * fade
            if rr > 2 and a > 0.01:
                d.ellipse([540 - rr, 700 - rr, 540 + rr, 700 + rr], outline=mix(GOLD, BG1, 1 - a), width=5)
        # greeting headline
        u = out_back((t - 0.2) / 0.7)
        if u > 0.02:
            text(d, 540, 330, "नववर्ष की", int(74 * min(1.1, u)), INK, "m", stroke=3, alpha=clamp01(u))
            text(d, 540, 428, "हार्दिक शुभकामनाएँ", int(88 * min(1.1, u)), GOLD, "m", stroke=4, alpha=clamp01(u))
        # big year
        y = out_back((t - 0.6) / 0.8)
        if y > 0.02:
            s = int(300 * min(1.12, y))
            text(d, 540, 560, "2027", s, INK, "m", stroke=6, alpha=clamp01(y))
        draw_confetti(d, t - 0.9, seed=11, n=130, origin=(540, 780))
        draw_confetti(d, t - 2.4, seed=5, n=80, origin=(200, 1000))
        draw_confetti(d, t - 2.6, seed=9, n=80, origin=(880, 1000))
        # message cards
        def card(key, lines, y0, size=54):
            tt = t - self.t[key]
            if tt < -0.2: return
            a = clamp01((tt + 0.2) / 0.5)
            h = 90 + 84 * len(lines)
            off = (1 - out_cubic((tt + 0.2) / 0.5)) * 60
            d.rounded_rectangle([60, y0 + off, 1020, y0 + off + h], 36, fill=mix(CARD, BG1, 1 - a * 0.92), outline=mix(GOLD, BG1, 1 - a * 0.7), width=3)
            for i, ln in enumerate(lines):
                text(d, 540, y0 + off + 44 + i * 84, ln, fit_size(d, ln, size, 900, 34), INK, "m", stroke=2, alpha=a)
        if t >= self.t["l1"] - 0.2 and t < self.t["cta"] - 0.2:
            if t < self.t["l2"] - 0.15:
                card("l1", ["VoteNama टीम की तरफ़ से", "आप सब को प्यार और शुभकामनाएँ"], 1040)
            elif t < self.t["l3"] - 0.15:
                card("l2", ["हमारे साथ जुड़े रहने के लिए", "दिल से धन्यवाद"], 1040)
            else:
                card("l3", ["नया साल, नए आँकड़े", "आपकी हर सीट की कहानी"], 1040)
                text(d, 540, 1340, "सिर्फ़ आधिकारिक चुनाव आयोग के आँकड़े", 36, MUTED, "m", bold=False, alpha=clamp01((t - self.t["l3"]) / 0.6))
        if t >= self.t["cta"] - 0.1:
            x = t - self.t["cta"]
            text(d, 540, 1040, "फ़ॉलो करें • शेयर करें • जुड़े रहें", 46, GOLD, "m", stroke=3, alpha=clamp01(x / 0.4))
            cta.draw(d, 1240, x, t_icons=(0.2, 1.0, 1.8), r=62, label_size=34)
            text(d, 540, 1420, "नववर्ष मंगलमय हो!", 60, INK, "m", stroke=3, alpha=clamp01((x - 0.4) / 0.5))
        return im


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--still", type=float); ap.add_argument("--no-voice", action="store_true")
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    clips = None
    if not a.no_voice:
        clips = {}
        for k, txt in VOICE:
            TTS.tts(txt, out / f"{k}.wav"); clips[k] = load_clip(out / f"{k}.wav")
    rl = Reel(clips)
    if a.still is not None:
        rl.frame(a.still).save(out / f"{OUTNAME}_still_{a.still:.1f}.png"); print("saved", rl.total); return
    voice = [(rl.t[k] + 0.05, clips[k]) for k, _ in VOICE] if clips else ()
    wav = out / f"{OUTNAME}.wav"; build_audio(rl.total, rl.events, str(wav), voice=voice)
    n = int(rl.total * FPS); mp4 = out / f"{OUTNAME}.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav),
                           "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
    for k in range(n): ff.stdin.write(rl.frame(k / FPS).tobytes())
    ff.stdin.close(); ff.wait(); wav.unlink(missing_ok=True)
    print("wrote", mp4, f"{rl.total:.1f}s")


if __name__ == "__main__":
    main()
