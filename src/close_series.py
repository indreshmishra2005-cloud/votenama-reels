"""कांटे की टक्कर — 10-day mini-series: the ten closest UP assembly contests of 2022, one seat a day, counted down #10 -> #1.
Hook-first structure (no generic intro, every scene ends on an open question so the viewer stays):
  hook (#rank slam) -> UP map zoom: district -> seat -> the three faces (Yogi, Akhilesh, third force of that seat)
  -> blank scoreboard "guess who won" (votes hidden, countdown) -> live-count race (lead flips) -> reveal + margin stamp + confetti
  -> "did you know" twists (NOTA > margin, sitting MLA lost, ...) -> tomorrow's teaser (margin shown, seat hidden).
Usage: python3 src/close_series.py DAY [--still 12.0] [--no-voice] [--out DIR] [--text]
All figures: data/official/seat_results.csv + candidates.csv (TCPD Lok Dhaba). Photos: assets/people (Wikimedia Commons),
assets/winners (MyNeta/ADR affidavit photos). Captions never reveal the winner (the reel is a guessing game)."""
import argparse, difflib, functools, json, math, pathlib, re, subprocess, sys
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from reel_lib import *  # noqa
import winner_photos as WP
from series_intro import paste_photo, glow
from narration import hi_num
from hindi_speech import PARTIES

N_DAYS = 10
SERIES_TAG = "#KanteKiTakkar"
R = pd.read_csv(ROOT / "data" / "official" / "seat_results.csv", encoding="utf-8-sig")
C = pd.read_csv(ROOT / "data" / "official" / "candidates.csv", encoding="utf-8-sig")
SM = pd.read_csv(ROOT / "data" / "seat_master.csv")
RY = {y: R[R.year == y].set_index("seat_no") for y in (2012, 2017, 2022)}
# rank 1 = the closest contest of 2022 (ties broken by seat number, so the order is stable)
RANKED = R[R.year == 2022].sort_values(["margin_votes", "seat_no"]).head(N_DAYS).seat_no.astype(int).tolist()
SEAT_COL = {n: party_col(RY[2022].loc[n].winner_party) for n in range(1, 404)}

DIST_HI = {"BIJNOR": "बिजनौर", "BARABANKI": "बाराबंकी", "SULTANPUR": "सुल्तानपुर", "RAMPUR": "रामपुर", "SAHARANPUR": "सहारनपुर",
           "BAGHPAT": "बागपत", "SHAHJAHANPUR": "शाहजहाँपुर", "AURAIYA": "औरैया", "JAUNPUR": "जौनपुर"}
SEAT_HI = {"DHAMPUR": "धामपुर", "KURSI": "कुर्सी", "CHANDPUR": "चांदपुर", "NEHTAUR": "नहटौर", "RAM NAGAR": "रामनगर", "ISAULI": "इसौली",
           "BILASPUR": "बिलासपुर", "NAKUR": "नकुड़", "BARAUT": "बड़ौत", "KATRA": "कटरा", "DIBIYAPUR": "दिबियापुर", "SHAHGANJ": "शाहगंज"}
YOGI = ("yogi_2023.jpg", "योगी आदित्यनाथ", "भाजपा", "BJP")
AKHILESH = ("akhilesh_crop.jpg", "अखिलेश यादव", "सपा", "SP")
THIRD = {"RLD": ("jayant.jpg", "जयंत चौधरी", "रालोद", "RLD"), "BSP": ("mayawati.jpg", "मायावती", "बसपा", "BSP"),
         "INC": ("rahul.jpg", "राहुल गांधी", "कांग्रेस", "INC"), "ADS": ("anupriya.jpg", "अनुप्रिया पटेल", "अपना दल (एस)", "ADS"),
         "AD(S)": ("anupriya.jpg", "अनुप्रिया पटेल", "अपना दल (एस)", "ADS"), "SBSP": ("rajbhar.jpg", "ओम प्रकाश राजभर", "सुभासपा", "SBSP"),
         "ASP": ("azad.jpg", "चंद्रशेखर आज़ाद", "आज़ाद समाज पार्टी", "ASP")}
RED, DARK = (232, 40, 52), (20, 26, 56)
CONTESTANTS = ROOT / "assets" / "contestants" / "2022"   # SSS_R.jpg, R = 1 winner, 2 runner-up, 3 third (fetch_contestant_photos.py)


def _rounded(im, size, radius):
    m = Image.new("L", (size * 3, size * 3), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, size * 3 - 1, size * 3 - 1], radius * 3, fill=255)
    out = im.convert("RGBA"); out.putalpha(m.resize((size, size), Image.LANCZOS)); return out


@functools.lru_cache(512)
def contestant_avatar(n, rank, size, col, radius=24):
    """RGBA affidavit portrait of the rank-th candidate of seat n (MyNeta/ADR), or a neutral silhouette when MyNeta has none."""
    f = CONTESTANTS / f"{n:03d}_{rank}.jpg"
    if not f.exists():
        im = Image.new("RGB", (size, size), tuple(int(c * 0.35) for c in col)); d = ImageDraw.Draw(im)
        d.ellipse([size * .3, size * .16, size * .7, size * .56], fill=tuple(int(c * 0.8) for c in col))
        d.ellipse([size * .12, size * .6, size * .88, size * 1.3], fill=tuple(int(c * 0.8) for c in col))
        return _rounded(im, size, radius)
    im = Image.open(f).convert("RGB"); sc = max(size / im.width, size / im.height)
    im = im.resize((int(im.width * sc) + 1, int(im.height * sc) + 1), Image.LANCZOS)
    x0 = (im.width - size) // 2; y0 = int((im.height - size) * 0.08)
    return _rounded(im.crop((x0, y0, x0 + size, y0 + size)), size, radius)
SCENES = ["hook", "map", "faces", "guess", "count", "reveal", "twist", "outro"]
BASE = dict(hook=4.6, map=7.4, faces=6.4, guess=8.6, count=9.0, reveal=7.6, twist=8.4, outro=6.4)   # minimum scene lengths (s)
LEAD = dict(hook=0.5, map=0.8, faces=0.6, guess=0.8, count=0.5, reveal=1.3, twist=0.9, outro=0.5)   # voice starts this late in the scene
FULL = cam_for(Geo().bounds(range(1, 404)), fill=0.95, smax=500)
GEO = Geo()


def title_case(s):
    return re.sub(r"\s+", " ", str(s)).strip().title()


def party_hi(p):
    return PARTIES.get(str(p).upper(), str(p))


def _key(s):
    return WP._key(s)


def same_person(a, b):
    return difflib.SequenceMatcher(None, _key(a), _key(b)).ratio() >= 0.85


# ---------------------------------------------------------------- data
def episode(day):
    assert 1 <= day <= N_DAYS
    rank = N_DAYS + 1 - day
    n = RANKED[rank - 1]
    r = RY[2022].loc[n]
    c = C[(C.year == 2022) & (C.seat_no == n)].sort_values("votes", ascending=False)
    cands = [dict(name=title_case(x.candidate), party=str(x.party).strip().upper(), votes=int(x.votes), share=float(x.vote_share_pct_including_nota))
             for x in c.head(3).itertuples()]
    third_party = next((p for p in c.party.str.strip().str.upper() if p in THIRD and p not in ("BJP", "SP")), "BSP")
    district = str(SM[SM.seat_no == n].iloc[0].district).upper()
    dseats = SM[SM.district == district].seat_no.astype(int).tolist()
    e = dict(day=day, rank=rank, n=n, seat=title_case(r.seat), seat_hi=SEAT_HI.get(str(r.seat).upper(), title_case(r.seat)),
             district=district, district_hi=DIST_HI.get(district, title_case(district)), dseats=dseats,
             winner=title_case(r.winner), wparty=str(r.winner_party).upper(), wvotes=int(r.winner_votes),
             runner=title_case(r.runner_up), rparty=str(r.runner_up_party).upper(), rvotes=int(r.runner_up_votes),
             margin=int(r.margin_votes), nota=int(r.nota_votes) if not pd.isna(r.nota_votes) else 0, total=int(r.total_votes_including_nota),
             ncand=int(r.candidate_count), cands=cands, third=THIRD[third_party],
             h12=(title_case(RY[2012].loc[n].winner), str(RY[2012].loc[n].winner_party).upper(), int(RY[2012].loc[n].margin_votes)),
             h17=(title_case(RY[2017].loc[n].winner), str(RY[2017].loc[n].winner_party).upper(), int(RY[2017].loc[n].margin_votes)))
    e["order"] = [int(i) for i in np.random.default_rng(n).permutation(len(cands))]   # scoreboard rows: winner not always on top
    e["twists"] = twists(e)
    if day < N_DAYS:
        nn = RANKED[rank - 2]; e["next_margin"] = int(RY[2022].loc[nn].margin_votes); e["next_rank"] = rank - 1
    else:
        e["next_margin"] = None; e["next_rank"] = None
    return e


def twists(e):
    out = []
    if e["nota"] > e["margin"]:
        out.append(("NOTA", f"NOTA को {e['nota']:,} वोट", f"जीत के अंतर ({e['margin']:,}) से भी ज़्यादा — NOTA फ़ैसला बदल सकता था"))
    w17, p17, m17 = e["h17"]
    losers = [c for c in e["cands"] if c["name"] != e["winner"]]
    if any(same_person(w17, c["name"]) for c in losers) and not same_person(w17, e["winner"]):
        out.append(("विधायक", f"2017 के विजेता {w17} हार गए", f"2017 में {p17} से {m17:,} वोट की जीत • 2022 में {e['margin']:,} वोट से हार"))
    elif same_person(w17, e["winner"]) and m17 > 10 * e["margin"]:
        out.append(("बढ़त", f"2017 में {m17:,} वोट की जीत", f"वही विधायक 2022 में सिर्फ़ {e['margin']:,} वोट से बचे"))
    if len(e["cands"]) > 2 and e["cands"][2]["votes"] > 20 * e["margin"]:
        c3 = e["cands"][2]
        out.append(("तीसरा", f"तीसरे नंबर पर {c3['party']}: {c3['votes']:,} वोट", f"जीत के अंतर से {c3['votes'] // e['margin']} गुना ज़्यादा"))
    a, b = e["cands"][0]["share"], e["cands"][1]["share"]
    out.append(("%", f"वोट शेयर {a:.2f}% बनाम {b:.2f}%", f"फ़र्क सिर्फ़ {a - b:.2f} प्रतिशत • कुल {e['total']:,} वोट पड़े"))
    return out[:3]


def voice_segments(e):
    rows = [e["cands"][i] for i in e["order"]]
    A, B = [c for c in rows if c in e["cands"][:2]]
    others = [c for c in rows if c not in e["cands"][:2]]
    hook = f"यूपी की दस सबसे कांटे की टक्कर. नंबर {e['rank']}. फ़ैसला हज़ार से भी कम वोटों से. क्या आप अंदाज़ा लगा पाएँगे?"
    mp = f"ज़िला {e['district_hi']}. सीट नंबर {e['n']}, {e['seat_hi']}. 2022 का विधानसभा चुनाव, {e['ncand']} उम्मीदवार मैदान में."
    top2 = sorted({e["cands"][0]["party"], e["cands"][1]["party"]})
    third_p = e["cands"][2]["party"] if len(e["cands"]) > 2 else None
    faces = (f"यहाँ सीधी टक्कर {party_hi(top2[0])} और {party_hi(top2[1])} के बीच थी"
             + (f", और तीसरे नंबर पर {party_hi(third_p)}. " if third_p else ". ") + "तीनों बड़े चेहरों की नज़र इस सीट पर थी.")
    guess = (f"अब अंदाज़ा लगाइए. {A['name']}, {party_hi(A['party'])}. या {B['name']}, {party_hi(B['party'])}"
             + (f". या फिर {others[0]['name']}, {party_hi(others[0]['party'])}" if others else "")
             + ". कौन जीता? वीडियो रोकिए मत, कमेंट में लिखिए.")
    count = f"गिनती शुरू. {A['name']} और {B['name']}, दोनों लगभग बराबर. बढ़त इधर, फिर उधर. आख़िरी वोट तक सस्पेंस."
    reveal = (f"विजेता: {e['winner']}, {party_hi(e['wparty'])}, {hi_num(e['wvotes'])} वोट. {e['runner']}, {party_hi(e['rparty'])}, "
              f"{hi_num(e['rvotes'])}. अंतर सिर्फ़ {hi_num(e['margin'])} वोट!")
    tw = e["twists"]
    twist = f"और सुनिए. {tw[0][1]}, यानी जीत के अंतर से भी ज़्यादा." if tw[0][0] == "NOTA" else f"और सुनिए. {tw[0][1]}."
    if len(tw) > 1: twist += f" {tw[1][1]}."
    twist = twist.replace("%", " प्रतिशत")
    if e["next_rank"]:
        outro = (f"कल नंबर {e['next_rank']}: अंतर और भी कम, सिर्फ़ {hi_num(e['next_margin'])} वोट. कौन सी सीट होगी? "
                 f"कमेंट में अपना अंदाज़ा लिखिए, और फॉलो कीजिए.")
    else:
        outro = "यही थी यूपी की सबसे कांटे की टक्कर. दसों सीटें पूरी. कौन सी टक्कर सबसे चौंकाने वाली लगी? कमेंट में बताइए, और शेयर कीजिए."
    return dict(hook=hook, map=mp, faces=faces, guess=guess, count=count, reveal=reveal, twist=twist, outro=outro)


def gen_voice(e, pace=None, keep=False):
    import tts
    d = ROOT / "audio" / f"cm{e['day']:02d}"; d.mkdir(parents=True, exist_ok=True)
    segs = voice_segments(e)
    if keep and all((d / f"{k}.wav").exists() for k in segs): return d
    for k, t in segs.items():
        tts.tts(t, d / f"{k}.wav", pace)
    return d


# ---------------------------------------------------------------- captions
def shorts_title(e):
    return f"{e['seat']} | 2022 में सिर्फ़ {e['margin']:,} वोट से फ़ैसला — कौन जीता?"


def caption(e):
    import captions as CP
    top2 = sorted({e["cands"][0]["party"], e["cands"][1]["party"]})
    nxt = (f"कल #{e['next_rank']}: अंतर और भी कम — सिर्फ़ {e['next_margin']:,} वोट। कौन सी सीट? अंदाज़ा कमेंट में!" if e["next_rank"]
           else "यही थी यूपी की सबसे कांटे की टक्कर — सीरीज़ पूरी! सबसे चौंकाने वाली सीट कौन सी लगी?")
    body = (f"यूपी की 10 सबसे कांटे की टक्कर • #{e['rank']}\n"
            f"{e['district_hi']} ज़िले की {e['seat_hi']} सीट (सीट {e['n']}) — 2022 में जीत का अंतर सिर्फ़ {e['margin']:,} वोट!\n"
            f"{top2[0]} बनाम {top2[1]}, और NOTA को {e['nota']:,} वोट — अंतर से भी ज़्यादा।\n\n"
            f"कौन जीता? 👇 अंदाज़ा कमेंट में लिखिए, फिर वीडियो आख़िर तक देखिए।\n{nxt}\n\n"
            f"{CP.PHOTO_CREDIT.replace('विजेताओं की', 'उम्मीदवारों की')}\n" + " ".join(CP.hashtags([e["seat"], e["district"].title()], [SERIES_TAG, "#UP2022Results"])))
    return CP.check(body) + "\n"


# ---------------------------------------------------------------- renderer
class Reel:
    def __init__(self, e, durs=None):
        self.e = e
        durs = durs or {}
        self.dur = {k: max(BASE[k], LEAD[k] + durs[k] + 0.7) if k in durs else BASE[k] for k in SCENES}
        self.t0, acc = {}, 0.0
        for k in SCENES:
            self.t0[k] = acc; acc += self.dur[k]
        self.total = acc
        self.distcam = cam_for(GEO.bounds(e["dseats"]), fill=0.72, smax=2600)
        self.seatcam = cam_for(GEO.bounds([e["n"]]), fill=0.62, smax=4200)
        self.covered = [RANKED[N_DAYS - d] for d in range(1, e["day"] + 1)]   # seats shown so far (days 1..today)
        self.events = self.build_events()
        self.top2 = e["cands"][:2]

    def scene(self, t):
        for k in reversed(SCENES):
            if t >= self.t0[k]: return k, t - self.t0[k]
        return "hook", t

    def voice_starts(self):
        return {k: self.t0[k] + LEAD[k] for k in SCENES}

    def build_events(self):
        ev = []
        h = self.t0["hook"]
        ev += [(h + 0.25 + i * 0.85, "pop", 95) for i in range(5)] + [(h + 0.6, "whoosh")]
        m = self.t0["map"]
        ev += [(m + 0.1, "whoosh"), (m + 2.2, "pop", 620), (m + 3.6, "whoosh"), (m + 5.0, "pop", 840)]
        f = self.t0["faces"]
        ev += [(f + 0.1, "whoosh")] + [(f + 0.5 + i * 0.45, "pop", 600 + 120 * i) for i in range(3)]
        g = self.t0["guess"]
        ev += [(g + 0.1, "whoosh")] + [(g + 0.5 + i * 0.3, "pop", 520 + 80 * i) for i in range(3)]
        ev += [(g + self.dur["guess"] - 5.2 + i, "tick") for i in range(5)]
        c = self.t0["count"]
        ev += [(c + 0.1, "whoosh")] + [(c + 0.6 + k * 0.11, "tick") for k in range(int((self.dur["count"] - 1.6) / 0.11))]
        r = self.t0["reveal"]
        ev += [(r + 0.9, "ding"), (r + 0.9, "blast"), (r + 2.4, "pop", 980)]
        w = self.t0["twist"]
        ev += [(w + 0.1, "whoosh")] + [(w + 0.5 + i * 1.0, "pop", 700) for i in range(len(self.e["twists"]))]
        o = self.t0["outro"]
        ev += [(o + 0.1, "whoosh"), (o + 1.4, "pop", 760), (o + 2.6, "ding")]
        return ev

    # ---- shared chrome ----
    def header(self, d, a=1.0):
        e = self.e
        text(d, 60, 70, "VOTENAMA", 34, GOLD, alpha=a)
        d.rounded_rectangle([700, 62, 1020, 118], 28, fill=mix(RED, BG1, a), outline=mix(INK, BG1, a), width=3)
        text(d, 860, 70, f"#{e['rank']} / {N_DAYS}", 34, INK, "m", alpha=a, stroke=2)
        for i, c in enumerate(((255, 140, 40), (240, 240, 245), (30, 150, 70))):
            d.rectangle([60 + i * 320, 132, 60 + (i + 1) * 320 - 8, 140], fill=mix(c, BG1, a))
        text(d, 60, 158, "कांटे की टक्कर", 64, INK, alpha=a, stroke=2)
        text(d, 60, 246, "यूपी की 10 सबसे करीबी सीटें • विधानसभा 2022", 28, MUTED, bold=False, alpha=a)

    def ticker(self, d):
        d.rounded_rectangle([50, 1760, 1030, 1830], 35, fill=(22, 27, 58))
        msg = f"दिन {self.e['day']}/{N_DAYS}  •  रोज़ 1 सीट  •  सिर्फ़ आधिकारिक आँकड़े  •  VOTENAMA"
        text(d, 540, 1772, msg, fit_size(d, msg, 28, 930), MUTED, "m", bold=False)

    def chip(self, d, cx, cy, party, size=30, a=1.0):
        s = str(party); w = tw(d, s, size) + 40
        d.rounded_rectangle([cx - w / 2, cy - size / 2 - 8, cx + w / 2, cy + size / 2 + 8], 20, fill=mix(party_col(party), BG1, a), outline=mix(INK, BG1, a), width=2)
        text(d, cx, cy - size / 2 - 1, s, size, INK, "m", alpha=a, stroke=2)
        return w

    def pulse_bar(self, d, t, msg, y, a=1.0):
        if a <= 0.02: return
        p = 0.65 + 0.35 * math.sin(t * 6)
        d.rounded_rectangle([110, y, 970, y + 56], 28, fill=mix(mix((70, 40, 160), DARK, p), BG1, a))
        text(d, 540, y + 7, msg, fit_size(d, msg, 30, 820), INK, "m", alpha=a)

    # ---- scene 1: hook ----
    def s_hook(self, t, x):
        im = background().copy()
        beat = 0.55 + 0.45 * max(0.0, math.sin(x * 7.4)) ** 3
        im = glow(im, 540, 700, 520, RED, 0.28 * beat * out_cubic(x / 0.5))
        d = ImageDraw.Draw(im)
        a0 = out_cubic((x - 0.1) / 0.5)
        text(d, 540, 300, "यूपी की 10 सबसे", 60, INK, "m", alpha=a0)
        a1 = out_cubic((x - 0.3) / 0.6); sc = 1 + 0.12 * (1 - a1)
        ts = fit_size(d, "कांटे की टक्कर", int(136 * sc), 980)
        text(d, 540, 380, "कांटे की टक्कर", ts, GOLD, "m", alpha=a1, stroke=3)
        k = out_back((x - 0.9) / 0.6)
        if k > 0.02:
            r = int(230 * min(1.25, k))
            d.ellipse([540 - r, 870 - r, 540 + r, 870 + r], fill=mix(RED, BG1, min(1, k)), outline=INK, width=6)
            text(d, 540, 870 - int(150 * min(1.25, k)) + 10, f"#{self.e['rank']}", int(250 * min(1.25, k)), INK, "m", stroke=4)
        a2 = out_cubic((x - 1.8) / 0.5)
        text(d, 540, 1180, "जहाँ 1,000 से भी कम वोटों ने", 46, INK, "m", alpha=a2)
        text(d, 540, 1245, "विधायक तय किया", 46, INK, "m", alpha=a2)
        a3 = out_cubic((x - 2.7) / 0.5)
        if a3 > 0.03:
            p = 0.7 + 0.3 * math.sin(t * 7)
            text(d, 540, 1400, "क्या आप सही अंदाज़ा लगा पाएँगे?", 44, mix(GOLD, INK, p), "m", alpha=a3, stroke=2)
            text(d, 540, 1480, f"दिन {self.e['day']} / {N_DAYS}  •  VOTENAMA", 30, MUTED, "m", bold=False, alpha=a3)
        if x < 0.3: im = Image.blend(im, Image.new("RGB", (W, H), BG1), 1 - x / 0.3)
        return im

    # ---- scene 2: map ----
    def camera(self, x):
        if x < 0.3: return FULL
        if x < 2.1: return lerp_cam(FULL, self.distcam, in_out((x - 0.3) / 1.8))
        if x < 3.5: return self.distcam
        if x < 5.0: return lerp_cam(self.distcam, self.seatcam, in_out((x - 3.5) / 1.5))
        c = self.seatcam
        return (c[0], c[1], c[2] * (1 + 0.03 * clamp01((x - 5.0) / 3)))

    def s_map(self, t, x):
        e = self.e; im = background().copy()
        cam = self.camera(x)
        b = in_out((x - 0.6) / 1.2)
        alpha = np.full(404, 1.0 - 0.75 * b)
        for n in e["dseats"]: alpha[n] = 1.0 - 0.4 * b
        alpha[e["n"]] = 1.0
        emph = [e["n"]] if x > 2.0 else []
        so = (1.0 - clamp01((cam[2] - FULL[2]) / (FULL[2] * 0.6))) if cam[2] < FULL[2] * 1.6 else 0.0
        mp = draw_map(GEO, cam, SEAT_COL, alpha, emph, state_outline=so * 0.8, wipe=clamp01(0.4 + x / 0.8) if x < 0.5 else 1.0)
        paste_map(im, mp)
        d = ImageDraw.Draw(im)
        self.header(d)
        d.rounded_rectangle([60, VY + 16, 300, VY + 62], 23, fill=(40, 46, 90)); text(d, 180, VY + 22, "विधानसभा 2022", 24, INK, "m")
        px, py = project_pt(*GEO.cent[e["n"]], cam)
        if x > 2.0 and VY + 20 < py < VY + VH - 20:
            r = 30 + 30 * ((t * 1.4) % 1.0)
            d.ellipse([px - r, py - r, px + r, py + r], outline=mix(GOLD, BG1, 1 - ((t * 1.4) % 1.0)), width=5)
            if cam[2] > 900:
                lab = f"सीट {e['n']} • {e['seat']}"; w = tw(d, lab, 30) + 44
                ly = py - 95 if py > VY + 160 else py + 60
                d.rounded_rectangle([px - w / 2, ly, px + w / 2, ly + 52], 26, fill=DARK, outline=GOLD, width=3)
                text(d, px, ly + 8, lab, 30, INK, "m")
        # lower panel: district card
        PY = 1115; a = out_cubic((x - 0.4) / 0.5)
        d.rounded_rectangle([50, PY - 8, 1030, PY + 462], 44, fill=mix(DARK, BG1, a), outline=mix((60, 70, 130), BG1, a), width=3)
        text(d, 90, PY + 14, "ज़िला", 30, MUTED, bold=False, alpha=a)
        text(d, 90, PY + 48, e["district_hi"], fit_size(d, e["district_hi"], 92, 600, 50), INK, alpha=a, stroke=2)
        text(d, 90, PY + 158, f"{len(e['dseats'])} सीटें • 2022 में किसने कितनी जीतीं", 28, MUTED, bold=False, alpha=a)
        cnt = {}
        for n in e["dseats"]:
            p = str(RY[2022].loc[n].winner_party).upper(); cnt[p] = cnt.get(p, 0) + 1
        xx = 90
        for p, c_ in sorted(cnt.items(), key=lambda kv: -kv[1]):
            lab = f"{p} {c_}"; w = tw(d, lab, 30) + 50
            d.rounded_rectangle([xx, PY + 205, xx + w, PY + 257], 26, fill=mix(party_col(p), BG1, a), outline=mix(INK, BG1, a), width=2)
            text(d, xx + 25, PY + 212, lab, 30, INK, alpha=a, stroke=2); xx += w + 14
        a2 = out_cubic((x - 3.6) / 0.5)
        if a2 > 0.03:
            d.rounded_rectangle([75, PY + 290, 1005, PY + 440], 30, fill=mix((34, 40, 84), BG1, a2), outline=mix(GOLD, BG1, a2), width=3)
            text(d, 100, PY + 300, f"सीट {e['n']}", 30, GOLD, alpha=a2)
            text(d, 100, PY + 338, e["seat"], fit_size(d, e["seat"], 80, 580, 44), INK, alpha=a2, stroke=2)
            text(d, 985, PY + 345, f"{e['ncand']} उम्मीदवार", 30, MUTED, "r", bold=False, alpha=a2)
            text(d, 985, PY + 390, "जीत का अंतर: ???", 34, GOLD, "r", alpha=a2)
        if a2 <= 0.03:
            text(d, 540, PY + 400, "ज़ूम कर रहे हैं उस सीट पर…", 30, GOLD, "m", alpha=a)
        self.ticker(d)
        return im

    # ---- scene 3: faces ----
    def s_faces(self, t, x):
        e = self.e; im = background().copy()
        for k, c in enumerate((PARTY_COL["BJP"], PARTY_COL["SP"], party_col(e["third"][3]))):
            im = glow(im, int(220 + k * 320), 760, 260, c, 0.18 * out_cubic(x / 0.8))
        d = ImageDraw.Draw(im)
        self.header(d)
        text(d, 540, 345, "मैदान में तीन बड़े चेहरे", 54, GOLD, "m", alpha=out_cubic(x / 0.5), stroke=2)
        faces = [YOGI, AKHILESH, e["third"]]
        for i, (f, nm, pt, pc) in enumerate(faces):
            u = out_cubic((x - 0.4 - i * 0.45) / 0.6)
            if u <= 0.02: continue
            xx = 60 + i * 330; y = 450 + int(60 * (1 - u)); col = party_col(pc)
            paste_photo(im, f, xx, y, 300, 340, a=u, zoom=1.0 + 0.04 * clamp01(x / 6), border=col, radius=28)
            d = ImageDraw.Draw(im)
            text(d, xx + 150, y + 352, nm, fit_size(d, nm, 34, 300, 22), INK, "m", alpha=u, stroke=2)
            w = tw(d, pt, 26) + 36
            d.rounded_rectangle([xx + 150 - w / 2, y + 398, xx + 150 + w / 2, y + 438], 20, fill=mix(col, BG1, u)); text(d, xx + 150, y + 401, pt, 26, INK, "m", alpha=u)
        a = out_cubic((x - 1.9) / 0.5)
        top2 = sorted({e["cands"][0]["party"], e["cands"][1]["party"]})
        if a > 0.02: d.rounded_rectangle([50, 960, 1030, 1290], 44, fill=mix(DARK, BG1, a), outline=mix(GOLD, BG1, a), width=4)
        text(d, 90, 975, "इस सीट पर सीधी टक्कर", 30, MUTED, bold=False, alpha=a)
        rows = [c for i in e["order"] for c in [e["cands"][i]] if c in e["cands"][:2]]   # the real top two, scoreboard order (no leak)
        if a > 0.02:
            for k, c in enumerate(rows):
                xx = 90 if k == 0 else 600; rank = e["cands"].index(c) + 1; col = party_col(c["party"])
                av = contestant_avatar(e["n"], rank, 96, col, 20)
                if a < 1: av = av.copy(); av.putalpha(av.getchannel("A").point(lambda v: int(v * a)))
                im.paste(av, (xx, 1015), av); d = ImageDraw.Draw(im)
                d.rounded_rectangle([xx, 1015, xx + 96, 1111], 20, outline=mix(col, BG1, a), width=3)
                text(d, xx + 112, 1018, c["name"], fit_size(d, c["name"], 32, 270, 20), INK, alpha=a, stroke=2)
                self.chip(d, xx + 112 + (tw(d, c["party"], 26) + 40) / 2, 1082, c["party"], 26, a)
            text(d, 540, 1040, "बनाम", 34, GOLD, "m", alpha=a, stroke=2)
        third_p = e["cands"][2]["party"] if len(e["cands"]) > 2 else None
        text(d, 90, 1140, (f"तीसरे नंबर पर: {third_p}  •  " if third_p else "") + f"कुल {e['ncand']} उम्मीदवार", 30, INK, bold=False, alpha=a)
        a2 = out_cubic((x - 2.8) / 0.5)
        if a2 > 0.03:
            rng = np.random.default_rng(int(t * 10))
            scr = "".join("?" if rng.random() < 0.88 else str(rng.integers(0, 10)) for _ in range(3))
            text(d, 90, 1200, "जीत का अंतर:", 34, MUTED, bold=False, alpha=a2)
            text(d, 90 + tw(d, "जीत का अंतर:", 34) + 20, 1190, scr, 54, GOLD, alpha=a2, stroke=2)
            text(d, 90 + tw(d, "जीत का अंतर:", 34) + 20 + tw(d, "???", 54) + 14, 1200, "वोट • 1,000 से भी कम!", 34, INK, alpha=a2)
        text(d, 540, 1370, "अगले सीन में: अंदाज़ा लगाइए कौन जीता", 34, GOLD, "m", alpha=out_cubic((x - 3.6) / 0.5))
        cr = "फोटो: नेता — Wikimedia Commons (GODL-India / CC BY / CC BY-SA / CC0) • उम्मीदवार — MyNeta/ADR • क्रेडिट कैप्शन में"
        text(d, 540, 1690, cr, fit_size(d, cr, 22, 1000, 14, bold=False), (110, 118, 160), "m", bold=False)
        self.ticker(d)
        return im

    # ---- scoreboard (shared by guess / count / reveal) ----
    def board(self, d, im, t, x, mode, prog=0.0):
        """mode: 'blank' (votes hidden) | 'count' (prog 0..1) | 'final'."""
        e = self.e; rows = [e["cands"][i] for i in e["order"]]
        TY = 470; RH = 170
        d.rounded_rectangle([50, TY, 1030, TY + 70 + RH * len(rows) + 20], 44, fill=DARK, outline=GOLD if mode == "final" else (60, 70, 130), width=4)
        text(d, 90, TY + 18, "उम्मीदवार", 26, MUTED, bold=False); text(d, 620, TY + 18, "पार्टी", 26, MUTED, bold=False); text(d, 990, TY + 18, "वोट", 26, MUTED, "r", bold=False)
        d.line([70, TY + 62, 1010, TY + 62], fill=(60, 70, 130), width=2)
        vmax = max(c["votes"] for c in rows)
        vals = []
        for j, c in enumerate(rows):
            if mode == "blank": vals.append(None); continue
            if mode == "final": vals.append(c["votes"]); continue
            wob = 0.022 * math.sin(prog * 11 + j * 2.1) * (1 - prog) if c in self.top2 else 0.0
            vals.append(int(c["votes"] * clamp01(prog + wob)))
        for j, c in enumerate(rows):
            slide = (1 - out_cubic((x - 0.3 - j * 0.3) / 0.5)) * 300 if mode == "blank" else 0
            y = TY + 80 + j * RH + slide
            if slide > 290: continue
            is_w = c["name"] == e["winner"]
            if mode == "final" and is_w:
                d.rounded_rectangle([68, y - 8, 1012, y + RH - 20], 30, fill=(48, 44, 30), outline=GOLD, width=4)
            else:
                d.rounded_rectangle([68, y - 8, 1012, y + RH - 20], 30, fill=(26, 32, 66))
            rank = e["cands"].index(c) + 1
            av = contestant_avatar(e["n"], rank, 116, party_col(c["party"]), 24); im.paste(av, (84, int(y + 6)), av)
            d.rounded_rectangle([84, y + 6, 200, y + 122], 24, outline=GOLD if (mode == "final" and is_w) else party_col(c["party"]), width=4)
            bl = "?" if mode == "blank" else str(j + 1)
            d.ellipse([170, y + 92, 214, y + 136], fill=GOLD if mode == "blank" else (40, 46, 90), outline=INK, width=2)
            text(d, 192, y + 97, bl, 28, (30, 20, 20) if mode == "blank" else INK, "m")
            text(d, 215, y + 10, c["name"], fit_size(d, c["name"], 40, 380, 24), INK, stroke=2)
            self.chip(d, 215 + (tw(d, c["party"], 30) + 40) / 2, y + 88, c["party"], 30)
            if mode == "blank":
                rng = np.random.default_rng(int(t * 10) + j)
                s = "".join("?" if rng.random() < 0.7 else str(rng.integers(0, 10)) for _ in range(5))
                text(d, 990, y + 20, s, 58, mix(GOLD, MUTED, 0.5), "r", stroke=2)
            else:
                v = vals[j]
                text(d, 990, y + 14, f"{v:,}", 62, GOLD if (mode == "final" and is_w) else INK, "r", stroke=2)
                d.rounded_rectangle([560, y + 100, 990, y + 118], 9, fill=(46, 52, 96))
                bw = 430 * v / vmax
                d.rounded_rectangle([560, y + 100, 560 + bw, y + 118], 9, fill=party_col(c["party"]))
                if mode == "final": text(d, 548, y + 94, f"{c['share']:.2f}%", 22, MUTED, "r", bold=False)
            if mode == "final" and is_w:
                w = tw(d, "विजेता", 28) + 40
                d.rounded_rectangle([1012 - w - 6, y - 30, 1012 - 6, y + 10], 20, fill=GOLD); text(d, 1012 - 6 - w / 2, y - 27, "विजेता", 28, (30, 20, 20), "m")
        return TY + 70 + RH * len(rows) + 20, vals

    def history(self, d, y, x, show22, a=1.0):
        """2012 -> 2017 -> 2022 winner trail of this seat (2022 hidden until the reveal)."""
        e = self.e
        if a <= 0.02: return
        d.rounded_rectangle([50, y, 1030, y + 250], 40, fill=mix(DARK, BG1, a), outline=mix((60, 70, 130), BG1, a), width=3)
        text(d, 90, y + 18, ("सुराग: " if not show22 else "") + "इस सीट का इतिहास • विजेता दल", 28, MUTED, bold=False, alpha=a)
        items = [("2012", e["h12"][1], e["h12"][0], e["h12"][2]), ("2017", e["h17"][1], e["h17"][0], e["h17"][2]),
                 ("2022", e["wparty"] if show22 else "?", e["winner"] if show22 else "कौन?", e["margin"] if show22 else None)]
        for j, (yr, p, who, m) in enumerate(items):
            cx = 200 + j * 340; u = out_cubic((x - 0.6 - j * 0.35) / 0.4) * a
            if u <= 0.02: continue
            text(d, cx, y + 62, yr, 30, GOLD if yr == "2022" else MUTED, "m", alpha=u)
            if p == "?":
                d.rounded_rectangle([cx - 70, y + 100, cx + 70, y + 160], 26, fill=mix((40, 46, 90), BG1, u), outline=mix(GOLD, BG1, u), width=3)
                text(d, cx, y + 106, "?", 44, GOLD, "m", alpha=u, stroke=2)
            else:
                self.chip(d, cx, y + 130, p, 40, u)
            text(d, cx, y + 176, who, fit_size(d, who, 24, 300, 16), INK, "m", bold=False, alpha=u)
            text(d, cx, y + 208, f"अंतर {m:,} वोट" if m is not None else "अंतर ???", 22, MUTED, "m", bold=False, alpha=u)
            if j < 2:
                ax = cx + 170; d.polygon([(ax - 12, y + 112), (ax + 12, y + 130), (ax - 12, y + 148)], fill=mix(MUTED, BG1, u))

    def s_guess(self, t, x):
        e = self.e; im = background().copy(); d = ImageDraw.Draw(im)
        self.header(d)
        text(d, 540, 345, "अंदाज़ा लगाइए — कौन जीता?", fit_size(d, "अंदाज़ा लगाइए — कौन जीता?", 58, 980), GOLD, "m", alpha=out_cubic(x / 0.5), stroke=2)
        text(d, 540, 420, f"{e['seat']} • 2022 • वोट अभी छुपे हैं", 28, MUTED, "m", bold=False, alpha=out_cubic((x - 0.2) / 0.5))
        by, _ = self.board(d, im, t, x, "blank")
        left = self.dur["guess"] - x
        a = out_cubic((x - 1.4) / 0.5)
        if a > 0.02: d.rounded_rectangle([50, by + 30, 1030, by + 260], 40, fill=mix(DARK, BG1, a), outline=mix(RED, BG1, a), width=4)
        text(d, 90, by + 50, "अपना जवाब कमेंट में लिखिए", 40, INK, alpha=a)
        text(d, 90, by + 110, "कौन बना विधायक? गिनती बस शुरू होने वाली है…", 28, MUTED, bold=False, alpha=a)
        if left <= 5.2:
            n = int(math.ceil(left - 0.2)); n = max(1, min(5, n))
            r = 70; cx, cy = 930, by + 145
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(40, 46, 90), outline=INK, width=4)
            frac = clamp01(left / 5.0)
            d.pieslice([cx - r + 6, cy - r + 6, cx + r - 6, cy + r - 6], -90, -90 + int(360 * frac), fill=RED)
            d.ellipse([cx - r + 22, cy - r + 22, cx + r - 22, cy + r - 22], fill=(40, 46, 90))
            text(d, cx, cy - 36, str(n), 60, INK, "m", stroke=2)
            d.rounded_rectangle([90, by + 180, 820, by + 206], 13, fill=(46, 52, 96))
            d.rounded_rectangle([90, by + 180, 90 + 730 * frac, by + 206], 13, fill=RED)
            text(d, 90, by + 214, "वीडियो रोकिए मत — जवाब अगले सीन में", 24, GOLD, bold=False)
        else:
            self.pulse_bar(d, t, "रुकिए मत • पहले अंदाज़ा, फिर गिनती", by + 185, a)
        self.history(d, by + 290, x, False, out_cubic((x - 1.8) / 0.5))
        self.ticker(d)
        return im

    def s_count(self, t, x):
        e = self.e; im = background().copy(); d = ImageDraw.Draw(im)
        self.header(d)
        u = clamp01((x - 0.4) / (self.dur["count"] - 1.4)); prog = in_out(u) if u < 1 else 1.0
        text(d, 540, 345, "गिनती शुरू!" if u < 0.25 else "कांटे की टक्कर…" if u < 1 else "गिनती पूरी", 58, GOLD if u < 1 else INK, "m", stroke=2)
        text(d, 540, 420, f"गिनती {int(prog * 100)}% • {e['seat']} • 2022", 28, MUTED, "m", bold=False)
        by, vals = self.board(d, im, t, x, "count", prog)
        rows = [e["cands"][i] for i in e["order"]]
        a = out_cubic((x - 0.5) / 0.4)
        d.rounded_rectangle([50, by + 30, 1030, by + 260], 40, fill=mix(DARK, BG1, a), outline=mix((60, 70, 130), BG1, a), width=3)
        if prog < 1:
            idx = [k for k, c in enumerate(rows) if c in self.top2]
            j = max(idx, key=lambda k: vals[k]); o = [k for k in idx if k != j][0]
            diff = vals[j] - vals[o]
            text(d, 90, by + 50, "आगे", 28, MUTED, bold=False, alpha=a)
            text(d, 90, by + 86, rows[j]["name"], fit_size(d, rows[j]["name"], 46, 620, 28), INK, alpha=a, stroke=2)
            self.chip(d, 90 + (tw(d, rows[j]["party"], 30) + 40) / 2, by + 180, rows[j]["party"], 30, a)
            text(d, 990, by + 70, f"+{diff:,}", 72, GOLD, "r", alpha=a, stroke=2)
            text(d, 990, by + 160, "वोटों की बढ़त", 26, MUTED, "r", bold=False, alpha=a)
        else:
            text(d, 540, by + 60, "आख़िरी नतीजा…", 54, GOLD, "m", alpha=out_cubic((x - (self.dur['count'] - 1.0)) / 0.4), stroke=2)
            text(d, 540, by + 150, "अगले सीन में विजेता", 30, MUTED, "m", bold=False)
        self.history(d, by + 290, x + 1.0, False, a)
        self.ticker(d)
        return im

    def s_reveal(self, t, x):
        e = self.e; im = background().copy()
        if x > 0.9: im = glow(im, 540, 900, 600, GOLD, 0.16 * out_cubic((x - 0.9) / 0.6))
        d = ImageDraw.Draw(im)
        self.header(d)
        text(d, 540, 345, "विजेता", 58, GOLD, "m", alpha=out_cubic(x / 0.4), stroke=2)
        text(d, 540, 420, f"{e['winner']} ({e['wparty']}) • {e['seat']} 2022", fit_size(d, f"{e['winner']} ({e['wparty']}) • {e['seat']} 2022", 30, 960, 22), INK, "m", bold=False, alpha=out_cubic((x - 0.3) / 0.4))
        by, _ = self.board(d, im, t, x, "final" if x >= 0.9 else "count", 1.0)
        k = out_back((x - 0.9) / 0.6)
        if k > 0.02:
            s = min(1.2, k)
            d.rounded_rectangle([50, by + 30, 1030, by + 262], 40, fill=mix((70, 20, 30), BG1, min(1, k)), outline=mix(RED, BG1, min(1, k)), width=5)
            lab = f"सिर्फ़ {e['margin']:,} वोट"
            text(d, 540, by + 40 + int((1 - s) * 30), lab, int(fit_size(d, lab, 110, 900) * s), GOLD, "m", stroke=4)
            text(d, 540, by + 180, f"से बना विधायक  •  {e['runner']} ({e['rparty']}) को {e['rvotes']:,}", fit_size(d, f"से बना विधायक  •  {e['runner']} ({e['rparty']}) को {e['rvotes']:,}", 30, 920, 20), INK, "m", bold=False, alpha=out_cubic((x - 1.6) / 0.5))
        if x >= 0.9: draw_confetti(d, x - 0.9, origin=(540, by + 100))
        text(d, 540, by + 290, "क्या आपका अंदाज़ा सही था? कमेंट में हाँ या ना", 32, GOLD, "m", alpha=out_cubic((x - 2.6) / 0.5))
        self.history(d, by + 350, x - 2.0, True, out_cubic((x - 2.4) / 0.5))
        self.ticker(d)
        return im

    # ---- scene 7: twists ----
    def s_twist(self, t, x):
        e = self.e; im = background().copy(); d = ImageDraw.Draw(im)
        self.header(d)
        text(d, 540, 345, "क्या आप जानते हैं?", 58, GOLD, "m", alpha=out_cubic(x / 0.5), stroke=2)
        text(d, 540, 420, f"{e['seat']} 2022 के आँकड़ों से", 28, MUTED, "m", bold=False, alpha=out_cubic((x - 0.2) / 0.5))
        y = 490
        for i, (tag, l1, l2) in enumerate(e["twists"]):
            a = out_cubic((x - 0.5 - i * 1.0) / 0.6)
            if a <= 0.02: continue
            yy = y + i * 300 + int(50 * (1 - a))
            d.rounded_rectangle([50, yy, 1030, yy + 270], 40, fill=mix(DARK, BG1, a), outline=mix(RED if i == 0 else (60, 70, 130), BG1, a), width=4)
            r = 58; d.ellipse([90, yy + 40, 90 + 2 * r, yy + 40 + 2 * r], fill=mix(RED if i == 0 else (70, 40, 160), BG1, a))
            text(d, 90 + r, yy + 40 + r - 18 - (6 if len(tag) > 2 else 0), tag, 26 if len(tag) > 3 else 34, INK, "m", alpha=a, stroke=2)
            text(d, 230, yy + 30, l1, fit_size(d, l1, 44, 770, 26), INK, alpha=a, stroke=2)
            for j, ln in enumerate(wrap(d, l2, 28, 770, bold=False)[:3]):
                text(d, 230, yy + 100 + j * 40, ln, 28, MUTED, bold=False, alpha=a)
        self.pulse_bar(d, t, "ऐसी सीटों पर एक-एक वोट मायने रखता है", 1450, out_cubic((x - 2.8) / 0.5))
        self.ticker(d)
        return im

    # ---- scene 8: outro ----
    def s_outro(self, t, x):
        e = self.e; im = background().copy()
        alpha = np.full(404, 0.2)
        for n in self.covered: alpha[n] = 1.0
        mp = draw_map(GEO, FULL, SEAT_COL, alpha, self.covered, state_outline=0.8)
        paste_map(im, mp)
        d = ImageDraw.Draw(im)
        self.header(d)
        for n in self.covered:
            px, py = project_pt(*GEO.cent[n], FULL)
            r = 14 if n != e["n"] else 18 + 8 * ((t * 1.5) % 1.0)
            d.ellipse([px - r, py - r, px + r, py + r], outline=GOLD, width=3)
        text(d, 540, VY + VH - 50, f"अब तक {e['day']} / {N_DAYS} सीटें", 30, GOLD, "m", alpha=out_cubic(x / 0.5))
        PY = 1115; a = out_cubic((x - 0.2) / 0.5)
        d.rounded_rectangle([50, PY - 8, 1030, PY + 462], 44, fill=mix(DARK, BG1, a), outline=mix(GOLD, BG1, a), width=4)
        bx = 90
        for r_ in range(N_DAYS, 0, -1):
            done = r_ >= e["rank"]; cur = r_ == e["rank"]
            d.rounded_rectangle([bx, PY + 20, bx + 78, PY + 70], 14, fill=mix(GOLD if done else (46, 52, 96), BG1, a), outline=mix(INK if cur else (46, 52, 96), BG1, a), width=3)
            text(d, bx + 39, PY + 28, f"#{r_}", 26, (30, 20, 20) if done else MUTED, "m", alpha=a); bx += 90
        if e["next_rank"]:
            text(d, 90, PY + 100, "कल", 32, MUTED, bold=False, alpha=a)
            text(d, 90, PY + 136, f"#{e['next_rank']}", 110, GOLD, alpha=out_cubic((x - 0.8) / 0.5), stroke=3)
            a2 = out_cubic((x - 1.4) / 0.5)
            text(d, 360, PY + 150, "जीत का अंतर", 30, MUTED, bold=False, alpha=a2)
            text(d, 360, PY + 186, f"सिर्फ़ {e['next_margin']:,} वोट", fit_size(d, f"सिर्फ़ {e['next_margin']:,} वोट", 64, 640, 40), INK, alpha=a2, stroke=2)
            rng = np.random.default_rng(int(t * 8))
            hid = " ".join(rng.choice(list("?#*")) for _ in range(6))
            text(d, 360, PY + 272, "सीट: " + hid, 34, GOLD, alpha=out_cubic((x - 2.0) / 0.5))
            text(d, 90, PY + 330, "आपका अंदाज़ा? सीट का नाम कमेंट में", 30, INK, alpha=out_cubic((x - 2.4) / 0.5))
        else:
            text(d, 540, PY + 110, "सभी 10 सीटें पूरी!", 70, INK, "m", alpha=out_cubic((x - 0.8) / 0.5), stroke=2)
            text(d, 540, PY + 210, "सबसे चौंकाने वाली टक्कर कौन सी लगी?", 36, GOLD, "m", alpha=out_cubic((x - 1.4) / 0.5))
            text(d, 540, PY + 270, "कमेंट में सीट का नाम लिखिए • पूरी सीरीज़ प्रोफ़ाइल पर", 28, MUTED, "m", bold=False, alpha=out_cubic((x - 2.0) / 0.5))
        self.pulse_bar(d, t, "फॉलो करें • शेयर करें • दोस्त को टैग करें", PY + 390, out_cubic((x - 2.6) / 0.5))
        self.ticker(d)
        if x > self.dur["outro"] - 0.5:
            im = Image.blend(im, Image.new("RGB", (W, H), BG1), clamp01((x - (self.dur["outro"] - 0.5)) / 0.5) * 0.9)
        return im

    def frame(self, t):
        k, x = self.scene(t)
        return getattr(self, "s_" + k)(t, x)


# ---------------------------------------------------------------- render
def render(day, outd, voice=True, pace=None, keep_voice=False):
    e = episode(day)
    durs = None
    if voice:
        d = gen_voice(e, pace, keep_voice)
        durs = {k.stem: len(load_clip(k)) / SR for k in d.glob("*.wav")}
    reel = Reel(e, durs)
    outd = pathlib.Path(outd); outd.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", e["seat"].lower()).strip("_")
    base = outd / f"cm{day:02d}_{slug}"
    wav = f"{base}.wav"
    vox = [(reel.voice_starts()[k], load_clip(ROOT / "audio" / f"cm{day:02d}" / f"{k}.wav")) for k in SCENES] if durs else ()
    build_audio(reel.total, reel.events, wav, voice=vox)
    n = int(reel.total * FPS)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-i", wav, "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
                           "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", f"{base}.mp4"], stdin=subprocess.PIPE)
    for i in range(n):
        ff.stdin.write(reel.frame(i / FPS).tobytes())
    ff.stdin.close(); ff.wait()
    pathlib.Path(wav).unlink(missing_ok=True)
    pathlib.Path(f"{base}_caption.txt").write_text(caption(e), encoding="utf-8")
    print("wrote", f"{base}.mp4", f"({reel.total:.1f}s, {n} frames)")
    return pathlib.Path(f"{base}.mp4")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("day", type=int, help=f"1..{N_DAYS} (day 1 = #10, day {N_DAYS} = #1 the closest)")
    ap.add_argument("--still", type=float, help="save one frame (PNG) at this time instead of rendering")
    ap.add_argument("--no-voice", action="store_true", help="music/SFX only (no TTS call)")
    ap.add_argument("--pace", type=float, default=None)
    ap.add_argument("--keep-voice", action="store_true", help="reuse audio/cmNN/*.wav if all clips exist (visual iteration)")
    ap.add_argument("--out", help="output directory (default ./out)")
    ap.add_argument("--text", action="store_true", help="print the voice script, caption and data, no render")
    a = ap.parse_args()
    e = episode(a.day)
    if a.text:
        print(json.dumps({k: v for k, v in e.items() if k != "dseats"}, ensure_ascii=False, indent=1, default=str))
        for k, t in voice_segments(e).items(): print(f"[{k}] ({len(t)}) {t}")
        print("\nTITLE:", shorts_title(e)); print("\n" + caption(e)); return
    outd = pathlib.Path(a.out) if a.out else ROOT / "out"
    if a.still is not None:
        outd.mkdir(parents=True, exist_ok=True)
        f = outd / f"cm{a.day:02d}_still_{a.still:.1f}.png"
        Reel(e).frame(a.still).save(f); print("saved", f); return
    render(a.day, outd, voice=not a.no_voice, pace=a.pace, keep_voice=a.keep_voice)


if __name__ == "__main__":
    main()
