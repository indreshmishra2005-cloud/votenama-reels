"""Coverage summary reel: constituencies covered so far by the daily quiz episodes, region -> district -> seat, with the party that won each seat in 2022.
Official data only (data/official/seat_results.csv). Neutral wording. Usage: python3 src/summary_reel.py --out DIR [--through VN-018] [--still T] [--no-voice]"""
import argparse, csv, pathlib, subprocess, sys
from collections import Counter
import numpy as np
import pandas as pd
from PIL import ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from reel_lib import *  # noqa
import tts as TTS
import cta
from narration import hi_num

ROOT = pathlib.Path(__file__).resolve().parent.parent
R = pd.read_csv(ROOT / "data" / "official" / "seat_results.csv", encoding="utf-8-sig")
R22 = R[R.year == 2022].set_index("seat_no")
SCH = list(csv.DictReader(open(ROOT / "schedule" / "schedule.csv", encoding="utf-8")))
TC = lambda s: " ".join(w.capitalize() for w in str(s).split())
PHI = {"BJP": "भाजपा", "SP": "सपा", "BSP": "बसपा", "INC": "कांग्रेस", "IND": "निर्दलीय", "RLD": "रालोद", "ADS": "अपना दल", "NINSHAD": "निषाद पार्टी", "SBSP": "सुभासपा", "JDL": "जनसत्ता दल", "AIMIM": "एआईएमआईएम"}
HI_D = {"Saharanpur": "सहारनपुर", "Shamli": "शामली", "Muzaffarnagar": "मुज़फ़्फ़रनगर", "Baghpat": "बागपत", "Meerut": "मेरठ", "Ghaziabad": "ग़ाज़ियाबाद", "Hapur": "हापुड़",
        "Gautam Buddha Nagar": "गौतम बुद्ध नगर", "Bulandshahr": "बुलंदशहर", "Aligarh": "अलीगढ़", "Hathras": "हाथरस", "Mathura": "मथुरा", "Agra": "आगरा", "Firozabad": "फ़िरोज़ाबाद"}
HI_R = {"Western UP": "पश्चिमी यूपी", "Braj and the upper Doab": "ब्रज और ऊपरी दोआब"}
HW = {1: "एक", 2: "दो", 3: "तीन", 4: "चार", 5: "पाँच", 6: "छह", 7: "सात", 8: "आठ", 9: "नौ"}
nm = lambda n: HW.get(n) or hi_num(n)


def covered(through):
    out, order = {}, []
    for r in SCH:
        if r["ticket"] > through: continue
        import re
        d = re.sub(r"\s*\(\d/\d\)", "", r["episode"])
        k = (r["region"], d)
        if k not in out: out[k] = []; order.append(k)
        out[k] += [int(x) for x in r["seat_nos"].split(",")]
    return [{"region": k[0], "name": k[1], "seats": sorted(out[k])} for k in order]


def party(n): return R22.loc[n, "winner_party"]


def tally(seats): return Counter(party(n) for n in seats).most_common()


def tally_voice(seats): return ", ".join(f"{PHI.get(p, p)} {nm(c)}" for p, c in tally(seats))


ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--through", default="VN-018"); ap.add_argument("--still", type=float); ap.add_argument("--no-voice", action="store_true")
A = ap.parse_args()
D = covered(A.through)
REG = list(dict.fromkeys(d["region"] for d in D))
ALL = sorted(n for d in D for n in d["seats"])
GEO = Geo()
BASE = {n: party_col(party(n)) for n in range(1, 404)}
FULL = cam_for(GEO.bounds(range(1, 404)), fill=0.95, smax=500)
CAMS = [cam_for(GEO.bounds(d["seats"]), fill=0.62, smax=2600) for d in D]
REGCAM = {r: cam_for(GEO.bounds([n for d in D if d["region"] == r for n in d["seats"]]), fill=0.8, smax=900) for r in REG}
TITLE = "अब तक कवर की गई सीटें"; SUB = "2022 में निर्वाचित दल • निर्वाचन आयोग के आँकड़े"
regn = {r: sorted(n for d in D if d["region"] == r for n in d["seats"]) for r in REG}


def clip_texts():
    t = {"hook": f"अब तक हमने उत्तर प्रदेश की चार सौ तीन में से {hi_num(len(ALL))} सीटें कवर की हैं. देखिए, 2022 में हर सीट पर कौन सा दल निर्वाचित हुआ."}
    for i, d in enumerate(D):
        t[f"d{i}"] = f"{HI_D.get(d['name'], d['name'])}. {nm(len(d['seats']))} सीटें. {tally_voice(d['seats'])}."
    s = f"कुल {hi_num(len(ALL))} सीटें. "
    for r in REG: s += f"{HI_R[r]} की {hi_num(len(regn[r]))} सीटों में {tally_voice(regn[r])}. "
    t["sum"] = s + f"बाक़ी {hi_num(403 - len(ALL))} सीटें आने वाले एपिसोड में."
    t["outro"] = "आपके क्षेत्र की सीट कौन सी है? कृपया कमेंट में बताइए. " + cta.CTA_VOICE
    return t


class Reel:
    def __init__(self, clips=None):
        L = lambda k, dflt: (len(clips[k]) / SR if clips else dflt)
        self.hook = max(5.5, 0.3 + L("hook", 6) + 0.5)
        self.dl = [max(4.3, 0.5 + L(f"d{i}", 4) + 0.9) for i in range(len(D))]
        self.sum = max(9.0, 0.5 + L("sum", 10) + 0.8)
        self.outro = max(6.5, 0.3 + L("outro", 6) + 0.7)
        self.cta_t = max(1.5, 0.3 + L("outro", 6) - 3.0)
        self.t0 = []; t = self.hook
        for x in self.dl: self.t0.append(t); t += x
        self.tS = t; self.tO = t + self.sum; self.total = self.tO + self.outro
        ev = [(0.2, "whoosh")]
        for i, d in enumerate(D):
            ev += [(self.t0[i] + 0.1, "whoosh")] + [(self.t0[i] + 0.6 + 0.2 * k, "pop", 600 + 40 * k) for k in range(len(d["seats"]))]
        ev += [(self.tS + 0.1, "whoosh"), (self.tS + 2.0, "ding"), (self.tO + 0.1, "whoosh")] + cta.events(self.tO + self.cta_t)
        self.events = ev

    def idx(self, t):
        if t < self.hook: return -1
        if t >= self.tS: return len(D)
        return max(i for i in range(len(D)) if self.t0[i] <= t)

    def camera(self, t):
        i = self.idx(t)
        if i == -1: return FULL
        if i == len(D): return lerp_cam(CAMS[-1], FULL, in_out((t - self.tS) / 1.6))
        prev = FULL if i == 0 else CAMS[i - 1]
        return lerp_cam(prev, CAMS[i], in_out((t - self.t0[i]) / 1.6))

    def frame(self, t):
        im = background().copy(); d = ImageDraw.Draw(im)
        cam = self.camera(t); i = self.idx(t)
        a = np.full(404, 0.16); col = dict(BASE)
        for n in ALL: a[n] = 0.95 if i in (-1, len(D)) else 0.5
        emph = []
        if 0 <= i < len(D):
            for n in D[i]["seats"]: a[n] = 1.0
            emph = list(D[i]["seats"])
        so = (1.0 - clamp01((cam[2] - FULL[2]) / (FULL[2] * 0.6))) if cam[2] < FULL[2] * 1.6 else 0.0
        paste_map(im, draw_map(GEO, cam, col, a, emph, state_outline=so * 0.8)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([50, 52, 126, 128], 18, fill=(250, 250, 250)); text(d, 88, 56, "व", 60, (30, 20, 20), "m"); text(d, 146, 56, "VOTENAMA", 44, INK)
        text(d, 540, 160, TITLE, 62, GOLD, "m", stroke=3); text(d, 540, 242, SUB, 28, MUTED, "m", bold=False)
        if i == -1: self.hook_panel(d, t)
        elif i == len(D): (self.sum_panel(d, t - self.tS) if t < self.tO else self.outro_panel(d, t - self.tO))
        else: self.dist_panel(d, t, i)
        return im

    def hook_panel(self, d, t):
        text(d, 540, 1130, "उत्तर प्रदेश की 403 सीटों में से", 46, INK, "m", stroke=2, alpha=out_cubic(t / 0.5))
        k = in_out((t - 0.4) / 1.4)
        text(d, 540, 1200, f"{int(len(ALL) * k)}", 250, GOLD, "m", stroke=4, alpha=out_cubic(t / 0.5))
        text(d, 540, 1500, "सीटें कवर हो चुकी हैं", 66, INK, "m", stroke=3, alpha=out_cubic((t - 1.2) / 0.5))
        text(d, 540, 1640, "देखिए, 2022 में हर सीट पर कौन सा दल निर्वाचित हुआ", 34, MUTED, "m", bold=False, alpha=out_cubic((t - 1.8) / 0.5))

    def dist_panel(self, d, t, i):
        dd = D[i]; s = t - self.t0[i]; PY = 1085; P = PY + (1 - out_cubic((s - 0.2) / 0.5)) * 380
        d.rounded_rectangle([50, P - 8, 1030, P + 700], 44, fill=(20, 26, 56), outline=(60, 70, 130), width=3)
        rc = (70, 170, 255) if dd["region"] == "Western UP" else (255, 150, 40)
        rg = HI_R[dd["region"]]; w = tw(d, rg, 26) + 36
        d.rounded_rectangle([70, P + 14, 70 + w, P + 54], 20, fill=rc); text(d, 88, P + 16, rg, 26, (20, 20, 30))
        text(d, 970, P + 14, f"{i + 1}/{len(D)}", 28, MUTED, "r", bold=False)
        hn = HI_D.get(dd["name"], dd["name"]); text(d, 70, P + 62, hn, fit_size(d, hn, 76, 640), INK, stroke=2, alpha=out_cubic((s - 0.3) / 0.4))
        text(d, 1010, P + 84, f"{len(dd['seats'])} सीटें", 40, GOLD, "r", alpha=out_cubic((s - 0.4) / 0.4))
        for k, n in enumerate(dd["seats"]):
            al = out_cubic((s - 0.6 - 0.2 * k) / 0.35)
            if al <= 0.02: continue
            y0 = P + 168 + k * 66; p = party(n); c = party_col(p)
            d.rounded_rectangle([70, y0, 1010, y0 + 58], 18, fill=mix((28, 34, 70), BG1, al), outline=mix(c, BG1, al), width=2)
            text(d, 92, y0 + 11, f"{n}", 28, MUTED, bold=False, alpha=al)
            sn = TC(R22.loc[n, "seat"]); text(d, 170, y0 + 8, sn, fit_size(d, sn, 36, 480, 22), INK, alpha=al)
            lab = PHI.get(p, p); cw = tw(d, lab, 30) + 44
            d.rounded_rectangle([1010 - 12 - cw, y0 + 8, 1010 - 12, y0 + 50], 18, fill=mix(c, BG1, al)); text(d, 1010 - 12 - cw / 2, y0 + 9, lab, 30, INK, "m", alpha=al)
        a3 = out_cubic((s - 0.9 - 0.2 * len(dd["seats"])) / 0.4)
        if a3 > 0.02:
            tx = "  •  ".join(f"{PHI.get(p, p)} {c}" for p, c in tally(dd["seats"]))
            text(d, 540, P + 168 + 7 * 66 + 12, tx, fit_size(d, tx, 34, 900, 20), GOLD, "m", alpha=a3)

    def sum_panel(self, d, x):
        PY = 1085; d.rounded_rectangle([50, PY, 1030, PY + 760], 44, fill=(20, 26, 56), outline=GOLD, width=4)
        text(d, 540, PY + 26, f"कुल {len(ALL)} / 403 सीटें कवर", 50, GOLD, "m", alpha=out_cubic(x / 0.5))
        for j, r in enumerate(REG):
            y0 = PY + 120 + j * 300; al = out_cubic((x - 0.6 - 0.9 * j) / 0.5)
            if al <= 0.02: continue
            text(d, 70, y0, f"{HI_R[r]} — {len(regn[r])} सीटें", 38, INK, alpha=al)
            tl = tally(regn[r]); tot = len(regn[r]); bx = 70; W_ = 900; prog = in_out((x - 0.8 - 0.9 * j) / 0.9)
            for p, c in tl:
                wseg = W_ * c / tot * prog
                if wseg > 1: d.rectangle([bx, y0 + 62, bx + wseg, y0 + 112], fill=party_col(p))
                bx += wseg
            ly = y0 + 130; lx = 70
            for p, c in tl[:6]:
                lab = f"{PHI.get(p, p)} {c}"; w = tw(d, lab, 28, False) + 60
                if lx + w > 1010: lx = 70; ly += 44
                d.ellipse([lx, ly + 8, lx + 22, ly + 30], fill=party_col(p)); text(d, lx + 32, ly, lab, 28, INK, bold=False, alpha=al); lx += w
        text(d, 540, PY + 700, f"बाक़ी {403 - len(ALL)} सीटें आने वाले एपिसोड में", 34, MUTED, "m", bold=False, alpha=out_cubic((x - 2.2) / 0.5))

    def outro_panel(self, d, x):
        PY = 1120; d.rounded_rectangle([50, PY, 1030, PY + 560], 44, fill=(20, 26, 56), outline=GOLD, width=4)
        text(d, 540, PY + 36, "आपके क्षेत्र की सीट कौन सी है?", 52, INK, "m", alpha=out_cubic(x / 0.5))
        text(d, 540, PY + 130, "कृपया कमेंट में बताइए", 46, GOLD, "m", alpha=out_cubic((x - 0.4) / 0.5))
        text(d, 540, PY + 215, f"रोज़ 2 वीडियो • बाक़ी {403 - len(ALL)} सीटें जल्द", 32, MUTED, "m", bold=False, alpha=out_cubic((x - 0.8) / 0.5))
        cta.draw(d, PY + 375, x - self.cta_t)


def caption():
    names = " ".join("#" + dd["name"].replace(" ", "") for dd in D)
    lines = []
    for r in REG:
        lines.append(f"\n{HI_R[r]} ({len(regn[r])} सीटें): " + ", ".join(f"{PHI.get(p, p)} {c}" for p, c in tally(regn[r])))
        for dd in D:
            if dd["region"] == r: lines.append(f"• {HI_D.get(dd['name'], dd['name'])}: " + ", ".join(f"{PHI.get(p, p)} {c}" for p, c in tally(dd["seats"])))
    return (f"उत्तर प्रदेश की {len(ALL)} सीटें अब तक कवर — निर्वाचन आयोग के आँकड़ों के अनुसार 2022 में हर सीट पर निर्वाचित दल (क्षेत्रवार)\n"
            f"#YogiBaba #AkhileshYadav {names} #UPElection2027 #यूपीचुनाव #UPAssemblyElection #ElectionCommission #UP403Seats #UttarPradesh #VoteNama\n"
            + "\n".join(lines) + f"\n\nकुल: " + ", ".join(f"{PHI.get(p, p)} {c}" for p, c in tally(ALL)) +
            f"\nबाक़ी {403 - len(ALL)} सीटें आने वाले एपिसोड में। आपके क्षेत्र की सीट कौन सी है? कृपया कमेंट में बताइए 🙏\nVoteNama • अब तक का सार\n\n"
            "यह जानकारी केवल पिछले चुनावों के आधिकारिक नतीजों पर आधारित है; किसी दल या व्यक्ति के पक्ष या विरोध में नहीं।\nनक्शा: DataMeet/ECI (CC BY 2.5 IN).\n")


def main():
    out = pathlib.Path(A.out); out.mkdir(parents=True, exist_ok=True)
    clips = None
    if not A.no_voice:
        d = out / "audio_summary"; d.mkdir(exist_ok=True); clips = {}
        for k, v in clip_texts().items():
            TTS.tts(v, d / f"{k}.wav"); clips[k] = load_clip(d / f"{k}.wav")
    rl = Reel(clips); (out / "summary_caption.txt").write_text(caption(), encoding="utf-8")
    if A.still is not None:
        rl.frame(A.still).save(out / f"summary_still_{A.still:.1f}.png"); print("total", round(rl.total, 1)); return
    voice = ()
    if clips:
        voice = [(0.3, clips["hook"])] + [(rl.t0[i] + 0.5, clips[f"d{i}"]) for i in range(len(D))] + [(rl.tS + 0.5, clips["sum"]), (rl.tO + 0.3, clips["outro"])]
    wav = out / "summary.wav"; build_audio(rl.total, rl.events, str(wav), voice=voice)
    n = int(rl.total * FPS); mp4 = out / "summary.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav), "-shortest",
                           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
    for k in range(n): ff.stdin.write(rl.frame(k / FPS).tobytes())
    ff.stdin.close(); ff.wait(); wav.unlink(missing_ok=True); print("wrote", mp4, f"{rl.total:.1f}s")


main()
