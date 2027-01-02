"""Series 'हर बार नया दल': UP seats where a DIFFERENT party family won in each of 2012, 2017 and 2022 (52 seats; Apna Dal factions counted as one),
ranked by the smallest average winning margin (smaller = more finely balanced). Top 50, 5 seats per reel, countdown #50 -> #1, 10 parts.
Official data only (data/official/seat_results.csv, TCPD/ECI). Neutral wording.
Usage: REEL_PART=1..10 python3 src/flip_reel.py --out DIR [--still T] [--no-voice]"""
import argparse, os, pathlib, subprocess, sys
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from reel_lib import *  # noqa
import winner_photos as WP
import tts as TTS
import cta
from narration import hi_num

ROOT = pathlib.Path(__file__).resolve().parent.parent
R = pd.read_csv(ROOT / "data" / "official" / "seat_results.csv", encoding="utf-8-sig")
PART = int(os.environ.get("REEL_PART", "1"))
YEARS = (2012, 2017, 2022)
FAM = lambda x: "ADS" if x in ("AD", "ADAL", "ADS") else x
TC = lambda s: " ".join(w.capitalize() for w in str(s).replace(" S/O ", " s/o ").split())
PHI = {"BJP": "भाजपा", "SP": "सपा", "BSP": "बसपा", "INC": "कांग्रेस", "IND": "निर्दलीय", "RLD": "रालोद", "ADS": "अपना दल", "AD": "अपना दल", "ADAL": "अपना दल",
       "NINSHAD": "निषाद पार्टी", "PECP": "पीस पार्टी", "QED": "क़ौमी एकता दल", "IEMC": "इत्तेहाद-ए-मिल्लत काउंसिल", "SBSP": "सुभासपा"}
HW = {1: "एक", 2: "दो", 3: "तीन", 4: "चार", 5: "पाँच", 6: "छह", 7: "सात", 8: "आठ", 9: "नौ", 10: "दस", 11: "ग्यारह", 12: "बारह", 13: "तेरह", 14: "चौदह", 15: "पंद्रह",
      16: "सोलह", 17: "सत्रह", 18: "अठारह", 19: "उन्नीस", 20: "बीस", 21: "इक्कीस", 22: "बाईस", 23: "तेईस", 24: "चौबीस", 25: "पच्चीस", 26: "छब्बीस", 27: "सत्ताईस",
      28: "अट्ठाईस", 29: "उनतीस", 30: "तीस", 31: "इकतीस", 32: "बत्तीस", 33: "तैंतीस", 34: "चौंतीस", 35: "पैंतीस", 36: "छत्तीस", 37: "सैंतीस", 38: "अड़तीस",
      39: "उनतालीस", 40: "चालीस", 41: "इकतालीस", 42: "बयालीस", 43: "तैंतालीस", 44: "चौवालीस", 45: "पैंतालीस", 46: "छियालीस", 47: "सैंतालीस", 48: "अड़तालीस",
      49: "उनचास", 50: "पचास", 51: "इक्यावन", 52: "बावन"}


def ranking():
    R["fam"] = R.winner_party.map(FAM)
    rows = {}
    for n, g in R.groupby("seat_no"):
        g = g.set_index("year")
        if set(YEARS) <= set(g.index) and g.loc[list(YEARS), "fam"].nunique() == 3:
            rows[n] = {"seat_no": n, "seat": g.loc[2022, "seat"], "avg": float(g.loc[list(YEARS), "margin_votes"].mean()),
                       "y": {y: g.loc[y].to_dict() for y in YEARS}}
    return sorted(rows.values(), key=lambda r: r["avg"])


ALL = ranking()
TOP = ALL[:50]
N_ALL = len(ALL)
RANK0 = 50 - 5 * PART                         # rank just above this part's lowest rank; this part covers ranks RANK0+1 .. RANK0+5
PART_ROWS = TOP[RANK0:RANK0 + 5]              # rank = index + 1; narrowest first
ORDER = list(reversed(PART_ROWS))             # countdown highest rank number first
RANKS = [RANK0 + 5 - i for i in range(5)]
GEO = Geo()
BASE = {n: party_col(R[(R.year == 2022) & (R.seat_no == n)].iloc[0].winner_party) for n in range(1, 404)}
FULL = cam_for(GEO.bounds(range(1, 404)), fill=0.95, smax=500)
OUTNAME = f"flip_p{PART}"
TITLE = f"हर बार नया दल: टॉप 50 • भाग {PART}/10"
SUB = "औसत अंतर के क्रम में • निर्वाचन आयोग के आँकड़े"

def _hook_v2():
    """New opening (test from Part 4, owner asked 2 Jan): a personal question + the five seat names on screen in the first seconds.
    Switch: env FLIP_HOOK=1/0, else config/flip_hook.txt ('1' = on). Default off until approved. Part 1 keeps its own opening."""
    v = os.environ.get("FLIP_HOOK")
    if v is None:
        f = ROOT / "config" / "flip_hook.txt"; v = f.read_text().strip() if f.exists() else "0"
    return v.strip() == "1" and PART >= 2


HOOK2 = _hook_v2()
HOOK_TEXT = (f"यूपी की {HW[N_ALL]} सीटें, जहाँ तीन चुनावों में, तीन अलग दल निर्वाचित हुए. टॉप पचास, भाग एक." if PART == 1 else
             f"तीन चुनाव, तीन अलग दल. टॉप पचास, भाग {HW[PART]}." if PART < 10 else "तीन चुनाव, तीन अलग दल. टॉप पचास, आख़िरी भाग.")
if HOOK2:
    HOOK_TEXT = "क्या आपकी सीट इनमें है? " + HOOK_TEXT


def seat_clips(rank, r):
    """list of (key, text) voice clips for one seat, spoken one after another."""
    y = r["y"]
    lead = f"नंबर {HW[rank]}. {TC(r['seat'])}." if rank > 1 else f"और नंबर एक. {TC(r['seat'])}."
    cl = [("lead", lead)]
    for yr in YEARS:
        cl.append((f"y{yr}", f"{yr}, {PHI.get(y[yr]['winner_party'], y[yr]['winner_party'])}. {hi_num(int(y[yr]['margin_votes']))} मत."))
    if rank == 1: cl.append(("tail", f"औसत अंतर, सबसे कम. {hi_num(int(round(r['avg'])))} मत."))
    return cl


OUTRO_TEXT = ("आपके क्षेत्र की सीट कौन सी है? कृपया कमेंट में बताइए. " +
              (f"अगले भाग में: नंबर {HW[RANK0]} से {HW[RANK0 - 4]}. " if PART < 10 else "यह सीरीज़ का आख़िरी भाग था. ") + cta.CTA_VOICE)


class Reel:
    def __init__(self, clips=None):
        self.clips = clips or {}                         # {(i, key): array}, plus "hook", "outro"
        self.hook = max(4.6, 0.3 + len(self.clips.get("hook", [])) / SR + 0.5) if self.clips else 4.6
        self.seat_t = []                                 # per seat: dict key -> start offset within scene, and scene length
        for i in range(5):
            off = 0.5; st = {}
            for key in ("lead", "y2012", "y2017", "y2022", "tail"):
                st[key] = off
                off += ((len(self.clips[(i, key)]) / SR if (i, key) in self.clips else 0.0) if self.clips else (0 if key == "tail" and i != 4 else 1.6)) + 0.15
            self.seat_t.append((st, max(8.0, off + 0.9)))
        self.outro = max(6.5, 0.3 + (len(self.clips.get("outro", [])) / SR if self.clips else 6.0) + 0.7)
        self.cta_t = max(1.5, 0.3 + (len(self.clips.get("outro", [])) / SR if self.clips else 6.0) - 3.0)
        self.t0 = []; t = self.hook
        for st, ln in self.seat_t: self.t0.append(t); t += ln
        self.tO = t; self.total = t + self.outro
        self.cams = [cam_for(GEO.bounds([r["seat_no"]]), fill=0.62, smax=2600) for r in ORDER]
        ev = [(0.2, "whoosh"), (1.2, "pop", 520)]
        for i in range(5):
            s0 = self.t0[i]; st = self.seat_t[i][0]
            ev += [(s0 + 0.1, "whoosh")]
            for k, key in enumerate(("y2012", "y2017", "y2022")): ev += [(s0 + st[key], "pop", 620 + 120 * k)]
            ev += [(s0 + st["tail"], "ding")] if i == 4 else [(s0 + st["tail"], "pop", 900)]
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
        return lerp_cam(prev, self.cams[i], in_out((t - self.t0[i]) / 1.6))

    def alpha_col(self, t):
        i = self.idx(t)
        a = np.full(404, 0.30); col = dict(BASE)
        if i in (-1, 5):
            for r in ORDER: a[r["seat_no"]] = 1.0
            a[:] = np.where(a > 0.5, 1.0, 0.40)
            return a, col, []
        r = ORDER[i]; n = r["seat_no"]; s = t - self.t0[i]; st = self.seat_t[i][0]
        cur = None
        for yr in YEARS:
            if s >= st[f"y{yr}"]: cur = r["y"][yr]["winner_party"]
        col[n] = party_col(cur) if cur else (70, 76, 110)
        a[n] = 1.0
        return a, col, [n]

    def frame(self, t):
        im = background().copy(); d = ImageDraw.Draw(im)
        cam = self.camera(t); a, col, emph = self.alpha_col(t)
        so = (1.0 - clamp01((cam[2] - FULL[2]) / (FULL[2] * 0.6))) if cam[2] < FULL[2] * 1.6 else 0.0
        paste_map(im, draw_map(GEO, cam, col, a, emph, state_outline=so * 0.8)); d = ImageDraw.Draw(im)
        i = self.idx(t)
        d.rounded_rectangle([50, 52, 126, 128], 18, fill=(250, 250, 250)); text(d, 88, 56, "व", 60, (30, 20, 20), "m")
        text(d, 146, 56, "VOTENAMA", 44, INK)
        text(d, 540, 160, TITLE, fit_size(d, TITLE, 62, 980, 36), GOLD, "m", stroke=3)
        text(d, 540, 242, f"2012 • 2017 • 2022  |  {SUB}", 28, MUTED, "m", bold=False)
        if i == -1: self.hook_panel(d, t, cam)
        elif i == 5: self.outro_panel(d, t)
        else: self.seat_panel(d, im, t, i)
        return im

    def hook_panel(self, d, t, cam):
        if HOOK2: return self.hook_panel_v2(d, t, cam)
        a = out_cubic(t / 0.5)
        text(d, 540, 1130, "तीन चुनाव • तीन अलग दल", 52, INK, "m", stroke=2, alpha=a)
        k = in_out((t - 0.4) / 1.2)
        text(d, 540, 1200, f"{int(N_ALL * k)}", 250, GOLD, "m", stroke=4, alpha=a)
        text(d, 540, 1500, "सीटें, हर बार नया दल", 70, INK, "m", stroke=3, alpha=out_cubic((t - 1.2) / 0.5))
        text(d, 540, 1640, f"टॉप 50 की सीरीज़ • आज: नंबर {RANKS[0]} से {RANKS[-1]}", 38, MUTED, "m", bold=False, alpha=out_cubic((t - 1.8) / 0.5))
        for j, r in enumerate(ORDER):
            u = out_back((t - 0.6 - j * 0.18) / 0.4)
            if u <= 0: continue
            x, y = project_pt(*GEO.cent[r["seat_no"]], cam); rr = 20 * min(1, u)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=GOLD, outline=(255, 255, 255), width=3)

    def hook_panel_v2(self, d, t, cam):
        a = out_cubic(t / 0.4)
        text(d, 540, 1090, "क्या आपकी सीट इनमें है?", 70, INK, "m", stroke=3, alpha=a)
        text(d, 540, 1180, "तीन चुनाव • तीन अलग दल", 36, GOLD, "m", alpha=out_cubic((t - 0.3) / 0.4))
        for j, r in enumerate(ORDER):
            al = out_cubic((t - 0.7 - j * 0.3) / 0.35)
            if al <= 0.02: continue
            y0 = 1245 + j * 78
            d.rounded_rectangle([70, y0, 1010, y0 + 68], 24, fill=mix((28, 34, 70), BG1, al), outline=mix((60, 70, 130), BG1, al), width=3)
            d.ellipse([84, y0 + 8, 136, y0 + 60], fill=mix(GOLD, BG1, al))
            text(d, 110, y0 + 17, f"#{RANKS[j]}", 26, (30, 20, 20), "m", alpha=al)
            nm = TC(r["seat"]); text(d, 160, y0 + 10, nm, fit_size(d, nm, 44, 780), INK, stroke=1, alpha=al)
            u = out_back((t - 0.7 - j * 0.3) / 0.4)
            x, y = project_pt(*GEO.cent[r["seat_no"]], cam); rr = 20 * min(1, max(u, 0))
            if rr > 0: d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=GOLD, outline=(255, 255, 255), width=3)
        text(d, 540, 1665, f"टॉप 50 की सीरीज़ • आज: नंबर {RANKS[0]} से {RANKS[-1]}", 34, MUTED, "m", bold=False, alpha=out_cubic((t - 2.4) / 0.5))

    def seat_panel(self, d, im, t, i):
        r = ORDER[i]; s = t - self.t0[i]; n = r["seat_no"]; st = self.seat_t[i][0]; rank = RANKS[i]
        PY = 1105; P = PY + (1 - out_cubic((s - 0.2) / 0.5)) * 380
        d.rounded_rectangle([50, P - 8, 1030, P + 640], 44, fill=(20, 26, 56), outline=(60, 70, 130), width=3)
        d.ellipse([72, P + 14, 168, P + 110], fill=GOLD, outline=INK, width=3)
        text(d, 120, P + 30, f"#{rank}", 50 if rank < 10 else 44, (30, 20, 20), "m")
        nm = TC(r["seat"]); text(d, 192, P + 8, nm, fit_size(d, nm, 80, 800), INK, stroke=2, alpha=out_cubic((s - 0.4) / 0.4))
        for k, yr in enumerate(YEARS):
            al = out_cubic((s - st[f"y{yr}"]) / 0.4)
            if al <= 0.02: continue
            y0 = P + 128 + k * 128; row = r["y"][yr]; c = party_col(row["winner_party"])
            d.rounded_rectangle([70, y0, 1010, y0 + 116], 24, fill=mix((28, 34, 70), BG1, al), outline=mix(c, BG1, al), width=3)
            text(d, 92, y0 + 36, str(yr), 40, GOLD, alpha=al)
            av = WP.avatar(yr, n, 88, c, 20); im.paste(av, (222, int(y0 + 14)), av)
            code = str(row["winner_party"]); cw = tw(d, code, 26) + 28
            d.rounded_rectangle([330, y0 + 14, 330 + cw, y0 + 56], 16, fill=mix(c, BG1, al)); text(d, 330 + 14, y0 + 17, code, 26, INK, alpha=al)
            wn = TC(row["winner"]); text(d, 330, y0 + 64, wn, fit_size(d, wn, 30, 420, 18), INK, alpha=al)
            text(d, 990, y0 + 20, f"{int(row['margin_votes']):,}", 40, INK, "r", alpha=al)
            text(d, 990, y0 + 72, "मतों का अंतर", 22, MUTED, "r", bold=False, alpha=al)
        a3 = out_cubic((s - st["tail"]) / 0.4)
        if a3 > 0.02:
            text(d, 540, P + 530, f"तीन चुनावों में औसत अंतर: {int(round(r['avg'])):,} मत", 36, GOLD, "m", alpha=a3)
        if rank == 1:
            u = out_back((s - st["tail"]) / 0.4)
            if u > 0:
                bt = "सबसे कम औसत अंतर"; w = tw(d, bt, 40) + 56
                d.rounded_rectangle([540 - w / 2, VY + 20, 540 + w / 2, VY + 88], 34, fill=GOLD); text(d, 540, VY + 28, bt, 40, (30, 20, 20), "m")
            if s > st["tail"]: draw_confetti(d, s - st["tail"], origin=(540, 900))

    def outro_panel(self, d, t):
        x = t - self.tO; PY = 1120
        d.rounded_rectangle([50, PY, 1030, PY + 560], 44, fill=(20, 26, 56), outline=GOLD, width=4)
        text(d, 540, PY + 36, "आपके क्षेत्र की सीट कौन सी है?", 52, INK, "m", alpha=out_cubic(x / 0.5))
        text(d, 540, PY + 130, "कृपया कमेंट में बताइए", 46, GOLD, "m", alpha=out_cubic((x - 0.4) / 0.5))
        text(d, 540, PY + 215, "रोज़ 2 वीडियो • यूपी की सभी 403 सीटें", 32, MUTED, "m", bold=False, alpha=out_cubic((x - 0.8) / 0.5))
        if PART < 10:
            text(d, 540, PY + 268, f"अगला भाग: नंबर {RANK0} से {RANK0 - 4}", 38, GOLD, "m", alpha=out_cubic((x - 1.2) / 0.5))
        cta.draw(d, PY + 375, x - self.cta_t)


def make_voice(out):
    d = pathlib.Path(out) / f"audio_{OUTNAME}"; d.mkdir(parents=True, exist_ok=True)
    TTS.tts(HOOK_TEXT, d / "hook.wav"); TTS.tts(OUTRO_TEXT, d / "outro.wav")
    for i, r in enumerate(ORDER):
        for key, txt in seat_clips(RANKS[i], r): TTS.tts(txt, d / f"s{i}_{key}.wav")
        if RANKS[i] != 1 and (d / f"s{i}_tail.wav").exists(): (d / f"s{i}_tail.wav").unlink()
    clips = {"hook": load_clip(d / "hook.wav"), "outro": load_clip(d / "outro.wav")}
    for i in range(5):
        for key in ("lead", "y2012", "y2017", "y2022", "tail"):
            if (d / f"s{i}_{key}.wav").exists(): clips[(i, key)] = load_clip(d / f"s{i}_{key}.wav")
    return clips


def caption():
    names = [TC(r["seat"]) for r in PART_ROWS]
    tags = " ".join("#" + n.replace(" ", "") for n in names)
    lines = []
    for k, r in reversed(list(enumerate(PART_ROWS))):
        ps = " → ".join(r["y"][y]["winner_party"] for y in YEARS)
        lines.append(f"#{k + 1 + RANK0 - 0} {TC(r['seat'])} — {ps} (औसत अंतर {int(round(r['avg'])):,} मत)")
    lines = [f"#{RANK0 + 5 - j} {TC(r['seat'])} — " + " → ".join(r["y"][y]["winner_party"] for y in YEARS) + f" (औसत अंतर {int(round(r['avg'])):,} मत)" for j, r in enumerate(ORDER)]
    nxt = f"अगला भाग: नंबर {RANK0} से {RANK0 - 4}।" if PART < 10 else "यह सीरीज़ का आख़िरी भाग था।"
    return (f"निर्वाचन आयोग के आँकड़ों के अनुसार, यूपी की वे सीटें जहाँ 2012, 2017 और 2022 में हर बार अलग दल निर्वाचित हुआ — टॉप 50, भाग {PART}/10: नंबर {RANKS[0]} से {RANKS[-1]}\n"
            f"#YogiBaba #AkhileshYadav {tags} #UPElection2027 #यूपीचुनाव #UPAssemblyElection #ElectionCommission #UP403Seats #UttarPradesh #VoteNama\n\n"
            + "\n".join(lines) +
            f"\n\n(कुल {N_ALL} ऐसी सीटें; क्रम औसत जीत-अंतर के अनुसार, कम अंतर ऊपर)\n{nxt} आपके क्षेत्र की सीट कौन सी है? कृपया कमेंट में बताइए 🙏\n"
            f"VoteNama • हर बार नया दल • भाग {PART}/10\n\n"
            "यह जानकारी केवल पिछले चुनावों के आधिकारिक नतीजों पर आधारित है; किसी दल या व्यक्ति के पक्ष या विरोध में नहीं।\n"
            "फोटो: निर्वाचित उम्मीदवारों की — MyNeta/ADR (चुनाव आयोग शपथपत्र). नक्शा: DataMeet/ECI (CC BY 2.5 IN).\n")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--still", type=float); ap.add_argument("--no-voice", action="store_true")
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    clips = None if a.no_voice else make_voice(out)
    rl = Reel(clips)
    (out / f"{OUTNAME}_caption.txt").write_text(caption(), encoding="utf-8")
    if a.still is not None:
        rl.frame(a.still).save(out / f"{OUTNAME}_still_{a.still:.1f}.png"); print("saved", rl.total); return
    voice = ()
    if clips:
        voice = [(0.3, clips["hook"])] + [(rl.t0[i] + rl.seat_t[i][0][k], clips[(i, k)]) for i in range(5) for k in ("lead", "y2012", "y2017", "y2022", "tail") if (i, k) in clips] + [(rl.tO + 0.3, clips["outro"])]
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
