"""Standalone reel: UP's 5 closest contests (REEL_KIND=biggest -> 5 biggest wins) (2012/2017/2022), countdown #5 -> #1.
Usage: python3 src/closest_reel.py --out DIR [--still T] [--no-voice]
All numbers from data/official/seat_results.csv (TCPD/ECI), margin = winner votes - runner-up votes. Voice: Piper male (src/tts.py)."""
import argparse, os, pathlib, subprocess, sys
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from reel_lib import *  # noqa
import reel_lib as RL
import winner_photos as WP
import tts as TTS
import cta
from narration import hi_num

ROOT = pathlib.Path(__file__).resolve().parent.parent
R = pd.read_csv(ROOT / "data" / "official" / "seat_results.csv", encoding="utf-8-sig")
GEO = Geo()
BASE = {n: party_col(R[(R.year == 2022) & (R.seat_no == n)].iloc[0].winner_party) for n in range(1, 404)}
FULL = cam_for(GEO.bounds(range(1, 404)), fill=0.95, smax=500)
KIND = os.environ.get("REEL_KIND", "closest")
PART = int(os.environ.get("REEL_PART", "0"))      # 1..3 = the 15-seat 'narrowest margins' series (each seat once), 5 seats per part
RANK0 = (3 - PART) * 5 if PART else 0             # rank of the seat just above this part's narrowest
HI_NUM = {1: "एक", 2: "दो", 3: "तीन", 4: "चार", 5: "पाँच", 6: "छह", 7: "सात", 8: "आठ", 9: "नौ", 10: "दस", 11: "ग्यारह", 12: "बारह", 13: "तेरह", 14: "चौदह", 15: "पंद्रह"}
if PART:
    TOP = R.sort_values(["margin_votes", "year"]).drop_duplicates("seat_no").head(15).iloc[RANK0:RANK0 + 5].to_dict("records")
elif KIND == "closest":
    TOP = R.sort_values(["margin_votes", "year"]).head(5).to_dict("records")       # narrowest first
else:  # biggest: each seat once (its largest win), widest first
    TOP = (R.sort_values("margin_votes", ascending=False).drop_duplicates("seat_no").head(5).to_dict("records"))
ORDER = list(reversed(TOP))                                                       # countdown 5 -> 1
PHI = {"BJP": "भाजपा", "SP": "सपा", "BSP": "बसपा", "INC": "कांग्रेस", "IND": "निर्दलीय", "RLD": "रालोद"}
TC = lambda s: " ".join(w.capitalize() for w in str(s).replace(" S/O ", " s/o ").split())
HOOK_T = 4.6


def vtext(i, r):
    rank = RANK0 + 5 - i
    num = HI_NUM[rank]
    if NEU:
        lead = "नंबर एक. " if rank == 1 else f"नंबर {num}. "
        return (f"{lead}{TC(r['seat'])}, {r['year']}. {TC(r['winner'])}, {PHI.get(r['winner_party'], r['winner_party'])}, निर्वाचित. "
                f"दूसरे स्थान पर {TC(r['runner_up'])}, {PHI.get(r['runner_up_party'], r['runner_up_party'])}. "
                f"मतों का अंतर, {hi_num(int(r['margin_votes']))}.")
    lead = "और ये है नंबर एक! " if rank == 1 else f"नंबर {num}. "
    return (f"{lead}{TC(r['seat'])}, {r['year']}. {TC(r['winner'])}, {PHI.get(r['winner_party'], r['winner_party'])}, ने "
            f"{TC(r['runner_up'])}, {PHI.get(r['runner_up_party'], r['runner_up_party'])}, को सिर्फ़ {hi_num(int(r['margin_votes']))} वोट से हराया.")


NEU = KIND != "closest" or bool(PART)
LO, HI = RANK0 + 1, RANK0 + 5
NEXT_PART = {1: "भाग दो, नंबर दस से छह", 2: "भाग तीन, नंबर पाँच से एक"}
HOOK_TEXT = (f"सिर्फ़ {hi_num(int(TOP[0]['margin_votes']))} वोट! यूपी में तीन चुनावों के पाँच सबसे करीबी मुकाबले. "
             "देखिए, कहाँ किस्मत ने फ़ैसला किया.") if KIND == "closest" else \
    ("निर्वाचन आयोग के आँकड़ों के अनुसार, यूपी की पाँच सीटें, जहाँ मतों का अंतर सबसे अधिक रहा. शुरुआत करते हैं नंबर पाँच से.")
if PART:
    HOOK_TEXT = (f"निर्वाचन आयोग के आँकड़ों के अनुसार, यूपी के वे पंद्रह मुकाबले, जहाँ तीन चुनावों में मतों का अंतर सबसे कम रहा. "
                 f"भाग {HI_NUM[PART]}: नंबर {HI_NUM[HI]} से नंबर {HI_NUM[LO]}.")
TITLE = "यूपी के 5 सबसे करीबी मुकाबले" if not NEU else "यूपी की 5 सीटें: सबसे अधिक मत-अंतर"
if PART: TITLE = f"सबसे कम मत-अंतर: टॉप 15 • भाग {PART}/3"
SUB = "जीत का अंतर वोटों में" if not NEU else "मतों का अंतर • निर्वाचन आयोग के आँकड़े"
BADGE = "सबसे करीबी मुकाबला" if not NEU else "सबसे अधिक मत-अंतर"
if PART: BADGE = "सबसे कम मत-अंतर"
L_W, L_R = ("विजेता", "उपविजेता") if not NEU else ("निर्वाचित", "दूसरे स्थान पर")
L_M, UNIT = ("जीत का अंतर", "वोट") if not NEU else ("मतों का अंतर", "मत")
OUTNAME = f"closest15_p{PART}" if PART else ("closest" if KIND == "closest" else "biggest")
OUTRO_TEXT = ("आपके इलाके की सीट कौन सी है? कमेंट में बताइए. रोज़ दो वीडियो, सिर्फ़ वोटनामा पर. " if KIND == "closest" else
              "आपके क्षेत्र की सीट कौन सी है? कृपया कमेंट में बताइए. रोज़ दो वीडियो, वोटनामा पर. ") + cta.CTA_VOICE
if PART:
    OUTRO_TEXT = ("आपके क्षेत्र की सीट कौन सी है? कृपया कमेंट में बताइए. " +
                  (f"अगले भाग में: नंबर {HI_NUM[RANK0]} से {HI_NUM[RANK0 - 4]}. " if PART == 1 else
                   "भाग तीन, यानी नंबर पाँच से एक, हम पहले ही दिखा चुके हैं. उसे हमारे पेज पर ज़रूर देखिए. नई सीरीज़ जल्द आ रही है. " if PART == 2 else "यह टॉप पंद्रह का आख़िरी भाग था. ") + cta.CTA_VOICE)


class Reel:
    def __init__(self, durs=None):
        self.durs = durs or {}
        self.hook = max(HOOK_T, 0.3 + self.durs.get("hook", 0) + 0.5)
        self.sc = [max(7.0, 0.5 + self.durs.get(f"s{i}", 0) + 1.6) for i in range(5)]
        self.outro = max(6.0, 0.3 + self.durs.get("outro", 0) + 0.7)
        self.cta_t = max(1.5, 0.3 + self.durs.get("outro", 0) - 3.0) if self.durs else 2.5
        self.t0 = [self.hook + sum(self.sc[:i]) for i in range(5)]
        self.tO = self.hook + sum(self.sc)
        self.total = self.tO + self.outro
        self.cams = [cam_for(GEO.bounds([r["seat_no"]]), fill=0.62, smax=2600) for r in ORDER]
        ev = [(0.2, "whoosh"), (1.2, "pop", 520)]
        for i in range(5):
            s = self.t0[i]
            ev += [(s + 0.1, "whoosh"), (s + 1.2, "pop", 640), (s + 1.8, "pop", 760)]
            ev += [(s + 2.4 + k * 0.07, "tick") for k in range(10)]
            ev += [(s + 3.3, "ding" if i == 4 else "pop", 900) if i != 4 else (s + 3.3, "ding")]
        ev += [(self.tO + 0.1, "whoosh")] + cta.events(self.tO + self.cta_t)
        self.events = ev

    def idx(self, t):
        if t < self.hook: return -1
        if t >= self.tO: return 5
        return max(i for i in range(5) if self.t0[i] <= t)

    def camera(self, t):
        i = self.idx(t)
        if i == -1: return FULL
        if i == 5: return lerp_cam(self.cams[-1], FULL, in_out((t - self.tO) / 1.6))
        prev = FULL if i == 0 else self.cams[i - 1]
        s = t - self.t0[i]
        # cut-zoom: pull out a little then fly to the next seat
        return lerp_cam(FULL if i else FULL, self.cams[i], in_out(s / 1.5)) if i == 0 else lerp_cam(prev, self.cams[i], in_out(s / 1.6))

    def alpha_col(self, t):
        i = self.idx(t)
        a = np.full(404, 0.30); col = dict(BASE); emph = []
        if i == -1:
            for r in ORDER: a[r["seat_no"]] = 1.0
            a[:] = np.where(a > 0.5, 1.0, 0.40)
            return a, col, []
        if i == 5:
            for r in ORDER: a[r["seat_no"]] = 1.0
            return a, col, []
        r = ORDER[i]; n = r["seat_no"]
        col[n] = party_col(r["winner_party"]); a[n] = 1.0
        return a, col, [n]

    def frame(self, t):
        im = background().copy(); d = ImageDraw.Draw(im)
        cam = self.camera(t); a, col, emph = self.alpha_col(t)
        so = (1.0 - clamp01((cam[2] - FULL[2]) / (FULL[2] * 0.6))) if cam[2] < FULL[2] * 1.6 else 0.0
        mp = draw_map(GEO, cam, col, a, emph, state_outline=so * 0.8)
        paste_map(im, mp); d = ImageDraw.Draw(im)
        i = self.idx(t)
        # header
        d.rounded_rectangle([50, 52, 126, 128], 18, fill=(250, 250, 250)); text(d, 88, 56, "व", 60, (30, 20, 20), "m")
        text(d, 146, 56, "VOTENAMA", 44, INK)
        title = TITLE
        text(d, 540, 160, title, fit_size(d, title, 62, 980, 36), GOLD, "m", stroke=3)
        text(d, 540, 242, f"2012 • 2017 • 2022  |  {SUB}", 30, MUTED, "m", bold=False)
        if i == -1:
            self.hook_panel(d, im, t, cam)
        elif i == 5:
            self.outro_panel(d, t)
        else:
            self.seat_panel(d, im, t, i, cam)
        return im

    def hook_panel(self, d, im, t, cam):
        a = out_cubic(t / 0.5)
        m = int(TOP[0]["margin_votes"])
        k = in_out((t - 0.4) / 1.2)
        if KIND == "closest" and not PART:
            text(d, 540, 1130, "सिर्फ़", 64, INK, "m", alpha=a)
            text(d, 540, 1190, f"{int(m * k)}", 260, GOLD, "m", stroke=4, alpha=a)
            text(d, 540, 1500, "वोट से जीत!", 90, INK, "m", stroke=3, alpha=out_cubic((t - 1.2) / 0.5))
            text(d, 540, 1640, "ये हैं यूपी के 5 सबसे करीबी मुकाबले", 38, MUTED, "m", bold=False, alpha=out_cubic((t - 1.8) / 0.5))
        else:
            text(d, 540, 1130, ("मतों का अंतर" if not PART else "यूपी के सबसे कम मत-अंतर वाले मुकाबले"), 64 if not PART else 44, INK, "m", alpha=a)
            ms = f"{int(m * k):,}"
            text(d, 540, 1220, ms, fit_size(d, ms, 220, 980, 120), GOLD, "m", stroke=4, alpha=a)
            text(d, 540, 1500, "मतों का अंतर", 90, INK, "m", stroke=3, alpha=out_cubic((t - 1.2) / 0.5))
            text(d, 540, 1640, ("उत्तर प्रदेश की 5 सीटें • सबसे अधिक मत-अंतर" if not PART else f"सबसे कम मत-अंतर वाली टॉप 15 सीटें • नंबर {HI} से {LO}"), 38, MUTED, "m", bold=False, alpha=out_cubic((t - 1.8) / 0.5))
        for j, r in enumerate(ORDER):
            u = out_back((t - 0.6 - j * 0.18) / 0.4)
            if u <= 0: continue
            x, y = project_pt(*GEO.cent[r["seat_no"]], cam)
            rr = 20 * min(1, u)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=GOLD, outline=(255, 255, 255), width=3)

    def seat_panel(self, d, im, t, i, cam):
        r = ORDER[i]; s = t - self.t0[i]; n = r["seat_no"]
        rank = RANK0 + 5 - i
        PY = 1115
        slide = (1 - out_cubic((s - 0.2) / 0.5)) * 380
        P = PY + slide
        d.rounded_rectangle([50, P - 8, 1030, P + 600], 44, fill=(20, 26, 56), outline=(60, 70, 130), width=3)
        wcol = party_col(r["winner_party"])
        d.ellipse([72, P + 14, 168, P + 110], fill=GOLD, outline=INK, width=3)
        text(d, 120, P + 30, f"#{rank}", 50, (30, 20, 20), "m")
        nm = TC(r["seat"])
        text(d, 192, P + 8, nm, fit_size(d, nm, 80, 640), INK, stroke=2, alpha=out_cubic((s - 0.4) / 0.4))
        d.rounded_rectangle([860, P + 26, 1010, P + 92], 33, fill=(40, 46, 90), outline=GOLD, width=3)
        text(d, 935, P + 36, str(int(r["year"])), 42, GOLD, "m")
        # winner / runner-up rows
        a1 = out_cubic((s - 1.0) / 0.4); a2 = out_cubic((s - 1.5) / 0.4)
        for row, (lab, nm_, pty, votes, al, y_, c) in enumerate(((L_W, r["winner"], r["winner_party"], r["winner_votes"], a1, P + 140, wcol),
                                                                 (L_R, r["runner_up"], r["runner_up_party"], r["runner_up_votes"], a2, P + 235, party_col(r["runner_up_party"])))):
            if al <= 0.02: continue
            d.rounded_rectangle([75, y_, 835, y_ + 82], 22, fill=mix((28, 34, 70), BG1, al), outline=mix(c, BG1, al), width=3)
            d.rounded_rectangle([88, y_ + 14, 88 + tw(d, str(pty), 28) + 30, y_ + 66], 18, fill=mix(c, BG1, al))
            text(d, 88 + 15, y_ + 18, str(pty), 28, INK, alpha=al)
            xx = 88 + tw(d, str(pty), 28) + 48
            txt = f"{TC(nm_)}"
            text(d, xx, y_ + 8, txt, fit_size(d, txt, 32, 835 - xx - 190, 20), INK, alpha=al)
            text(d, xx, y_ + 46, lab, 22, MUTED, bold=False, alpha=al)
            text(d, 820, y_ + 22, f"{int(votes):,}", 38, INK, "r", alpha=al)
        if a1 > 0.05:
            av = WP.avatar(int(r["year"]), n, 130, wcol, 26); im.paste(av, (880, int(P + 138)), av)
            d.rounded_rectangle([880, P + 138, 1010, P + 268], 26, outline=wcol, width=4)
        # margin
        a3 = out_cubic((s - 2.2) / 0.4)
        k = in_out((s - 2.4) / 1.0)
        m = int(r["margin_votes"])
        text(d, 75, P + 340, L_M, 30, MUTED, bold=False, alpha=a3)
        wd = text(d, 75, P + 372, f"{int(m * k):,}", 130, GOLD, stroke=3, alpha=a3)
        text(d, 75 + wd + 20, P + 440, UNIT, 56, INK, alpha=a3)
        tot = float(r["total_votes_including_nota"]); share = m / tot * 100
        if a3 > 0.1:
            d.rounded_rectangle([75, P + 548, 955, P + 562], 7, fill=(46, 52, 96))
            d.rounded_rectangle([75, P + 548, 75 + max(6, 880 * min(1, share / (5 if KIND == "closest" else 70)) * k), P + 562], 7, fill=GOLD)
            text(d, 955, P + 508, (f"कुल वोट का सिर्फ़ {share:.2f}%" if not NEU else f"कुल मतों का {share:.2f}%"), 26, MUTED, "r", bold=False, alpha=a3)
        if rank == 1 or (PART and i == 4):
            u = out_back((s - 3.4) / 0.4)
            if u > 0:
                w = tw(d, BADGE, 40) + 56
                d.rounded_rectangle([540 - w / 2, VY + 20, 540 + w / 2, VY + 88], 34, fill=GOLD)
                text(d, 540, VY + 28, BADGE, 40, (30, 20, 20), "m")
            if s > 3.4 and rank == 1: draw_confetti(d, s - 3.4, origin=(540, 900))

    def outro_panel(self, d, t):
        x = t - self.tO
        PY = 1120
        a = out_cubic(x / 0.5)
        d.rounded_rectangle([50, PY, 1030, PY + 560], 44, fill=(20, 26, 56), outline=GOLD, width=4)
        text(d, 540, PY + 36, ("आपके इलाके की सीट कौन सी है?" if not NEU else "आपके क्षेत्र की सीट कौन सी है?"), 52, INK, "m", alpha=a)
        text(d, 540, PY + 130, ("कमेंट में नाम लिखिए" if not NEU else "कृपया कमेंट में बताइए"), 46, GOLD, "m", alpha=out_cubic((x - 0.4) / 0.5))
        text(d, 540, PY + 215, "रोज़ 2 वीडियो • यूपी की सभी 403 सीटें", 32, MUTED, "m", bold=False, alpha=out_cubic((x - 0.8) / 0.5))
        if PART == 1:
            text(d, 540, PY + 268, f"अगला भाग: नंबर {RANK0} से {RANK0 - 4}", 38, GOLD, "m", alpha=out_cubic((x - 1.2) / 0.5))
        elif PART == 2:
            text(d, 540, PY + 252, "भाग 3 (नंबर 5 से 1): हमारे पेज पर देखें", 32, GOLD, "m", alpha=out_cubic((x - 1.2) / 0.5))
            text(d, 540, PY + 296, "नई सीरीज़ जल्द आ रही है", 34, INK, "m", stroke=2, alpha=out_cubic((x - 2.2) / 0.5))
        cta.draw(d, PY + (405 if PART == 2 else 375), x - self.cta_t)


def make_voice(out):
    d = pathlib.Path(out) / f"audio_{OUTNAME}"; d.mkdir(parents=True, exist_ok=True)
    texts = {"hook": HOOK_TEXT, **{f"s{i}": vtext(i, r) for i, r in enumerate(ORDER)}, "outro": OUTRO_TEXT}
    for k, v in texts.items():
        TTS.tts(v, d / f"{k}.wav")
    return d


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--still", type=float); ap.add_argument("--no-voice", action="store_true")
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    durs = None; d = None
    if not a.no_voice:
        d = make_voice(out); durs = {k.stem: len(load_clip(k)) / SR for k in d.glob("*.wav")}
    rl = Reel(durs)
    if a.still is not None:
        rl.frame(a.still).save(out / f"{OUTNAME}_still_{a.still:.1f}.png"); print("saved", rl.total); return
    voice = ()
    if durs:
        starts = [("hook", 0.3)] + [(f"s{i}", rl.t0[i] + 0.5) for i in range(5)] + [("outro", rl.tO + 0.3)]
        voice = [(t, load_clip(d / f"{k}.wav")) for k, t in starts]
    wav = out / f"{OUTNAME}.wav"
    build_audio(rl.total, rl.events, str(wav), voice=voice)
    n = int(rl.total * FPS)
    mp4 = out / f"{OUTNAME}.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav),
                           "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
    for i in range(n):
        ff.stdin.write(rl.frame(i / FPS).tobytes())
    ff.stdin.close(); ff.wait(); wav.unlink(missing_ok=True)
    print("wrote", mp4, f"{rl.total:.1f}s")


if __name__ == "__main__":
    main()
