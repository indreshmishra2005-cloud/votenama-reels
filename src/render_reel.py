"""Render one vertical (1080x1920) reel for one UP assembly seat.

Usage: python3 src/render_reel.py 1            (by seat number 1..403)
       python3 src/render_reel.py "BEHAT"       (by seat name)

Data: data/official/*.csv  results (votes, margins, runner-up)       -> every election 2012/2017/2022
      data/master_candidates.csv  official rows + MyNeta affidavit fields (cases, assets)
      data/seat_master.csv + data/district_demographics.csv  Census 2011, DISTRICT level only
Every number on screen comes from those files. Missing data is shown as missing, never estimated.
"""
import argparse, math, pathlib, random, re, subprocess
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 24
FONT = str(ROOT / "fonts" / "NotoSansDevanagari.ttf")
SRC_RESULTS = "स्रोत: चुनाव परिणाम (ECI)"
SRC_AFFIDAVIT = "स्रोत: ADR/MyNeta शपथपत्र • केस = घोषित, दोषसिद्धि नहीं"
SRC_CENSUS = "स्रोत: भारत की जनगणना 2011 (जिला स्तर)"
PARTY_COL = {"BJP": (255, 130, 30), "SP": (230, 40, 50), "BSP": (40, 90, 220), "INC": (30, 160, 220),
             "RLD": (20, 150, 70), "AAP": (30, 120, 200), "AAAP": (30, 120, 200), "AD(S)": (255, 190, 60),
             "SBSP": (250, 220, 40), "NISHAD": (140, 70, 200)}
BG1, BG2, INK, MUTED, GOLD = (14, 18, 38), (38, 14, 54), (255, 255, 255), (170, 175, 205), (255, 205, 60)
CARD = (30, 36, 70)


def font(size, bold=True):
    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_name("Bold" if bold else "Regular")
    except Exception:
        pass
    return f


F = dict(xl=font(120), l=font(80), m=font(56), s=font(40, False), xs=font(30, False), sb=font(40), n=font(72))


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def nan(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def crore(x):
    if nan(x):
        return "घोषित नहीं"
    return f"₹{x/1e7:.2f} करोड़" if x >= 1e7 else f"₹{x/1e5:.1f} लाख"


def num(x):
    return f"{int(x):,}"


def title(s):
    return re.sub(r"\s+", " ", str(s)).strip().title()


_BG = None


def canvas():
    global _BG
    if _BG is None:
        im = Image.new("RGB", (W, H), BG1)
        px = ImageDraw.Draw(im)
        for y in range(0, H, 4):
            t = y / H
            px.rectangle([0, y, W, y + 4], fill=tuple(int(BG1[i] * (1 - t) + BG2[i] * t) for i in range(3)))
        _BG = im
    return _BG.copy()


def fit(d, text, key, maxw, min_size=28, bold=True):
    size = {"xl": 120, "l": 80, "m": 56, "s": 40, "xs": 30, "n": 72}[key]
    while size > min_size:
        f = font(size, bold)
        if d.textlength(text, font=f) <= maxw:
            return f
        size -= 4
    return font(min_size, bold)


def center(d, y, text, f, fill=INK, alpha=1.0):
    w = d.textlength(text, font=f)
    col = tuple(int(fill[i] * alpha + BG1[i] * (1 - alpha)) for i in range(3))
    d.text(((W - w) / 2, y), text, font=f, fill=col)


def pc(p):
    return PARTY_COL.get(str(p).upper(), (140, 145, 170))


def load(seat_no):
    R = pd.read_csv(ROOT / "data" / "official" / "seat_results.csv", encoding="utf-8-sig")
    M = pd.read_csv(ROOT / "data" / "master_candidates.csv")
    S = pd.read_csv(ROOT / "data" / "seat_master.csv")
    dem = pd.read_csv(ROOT / "data" / "district_demographics.csv")
    seat = S[S.seat_no == seat_no].iloc[0]
    res = R[R.seat_no == seat_no].set_index("year")
    cand = M[M.seat_no == seat_no]
    d = dem[dem.district == str(seat.district).upper()]
    return seat, res, cand, (None if d.empty else d.iloc[0])


def render(seat_no, out):
    seat, res, cand, demo = load(seat_no)
    year = 2022
    name, district = title(seat.seat), title(seat.district)
    c22 = cand[cand.year == year].sort_values("votes", ascending=False)
    top = c22.head(4)
    win, r22 = top.iloc[0], res.loc[year]
    others_votes = c22.votes.iloc[4:].sum()
    parties = [res.loc[y].winner_party for y in (2012, 2017, 2022)]
    T = dict(hook=3.2, poll=4.5, reveal=4.8, votes=5.5, history=6.2, wealth=5.0, cases=4.5,
             demo=5.5 if demo is not None else 0.0, cta=4.0)
    starts, t0 = {}, 0.0
    for k, v in T.items():
        starts[k], t0 = t0, t0 + v
    total, n = t0, int(t0 * FPS)
    order = list(T)

    def scene(t):
        cur = order[0]
        for k in order:
            if T[k] > 0 and t >= starts[k]:
                cur = k
        return cur

    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest", "-c:v", "libx264", "-pix_fmt",
         "yuv420p", "-crf", "20", "-c:a", "aac", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    opts = list(top.itertuples())
    random.Random(seat_no).shuffle(opts)
    maxA = max(top.assets_rs.fillna(0).max(), 1)
    maxV = top.votes.max()

    for i in range(n):
        t = i / FPS
        sc = scene(t)
        x = t - starts[sc]
        im = canvas()
        d = ImageDraw.Draw(im)
        d.text((60, 70), f"उत्तर प्रदेश विधानसभा • सीट {seat_no} • {district}", font=F["xs"], fill=MUTED)
        d.rectangle([0, 0, int(W * t / total), 10], fill=GOLD)
        src = {"wealth": SRC_AFFIDAVIT, "cases": SRC_AFFIDAVIT, "demo": SRC_CENSUS}.get(sc, SRC_RESULTS)
        d.text((60, H - 110), src, font=F["xs"], fill=MUTED)

        if sc == "hook":
            a = ease(x / 0.6)
            center(d, 540 + (1 - a) * 80, name, fit(d, name, "xl", W - 120), GOLD, a)
            center(d, 740 + (1 - a) * 80, "विधानसभा सीट", F["l"], INK, a)
            center(d, 940, "3 चुनाव, कौन जीता?", F["m"], MUTED, ease((x - 0.8) / 0.6))
            center(d, 1030, "कितने वोट? कितनी संपत्ति?", F["m"], MUTED, ease((x - 1.4) / 0.6))
        elif sc == "poll":
            center(d, 330, f"{year} में {name} से", fit(d, f"{year} में {name} से", "m", W - 120), MUTED, ease(x / 0.5))
            center(d, 410, "कौन जीता था?", F["xl"], INK, ease(x / 0.5))
            for j, o in enumerate(opts):
                a = ease((x - 0.7 - 0.25 * j) / 0.4)
                y, xo = 720 + j * 215, int((1 - a) * 600)
                d.rounded_rectangle([90 + xo, y, W - 90 + xo, y + 170], 36, fill=CARD, outline=pc(o.party), width=6)
                d.ellipse([125 + xo, y + 45, 205 + xo, y + 125], fill=pc(o.party))
                d.text((152 + xo, y + 60), "ABCD"[j], font=F["sb"], fill=INK)
                d.text((240 + xo, y + 24), title(o.candidate)[:24], font=fit(d, title(o.candidate), "m", W - 400), fill=INK)
                d.text((240 + xo, y + 100), str(o.party), font=F["s"], fill=pc(o.party))
            center(d, 1620, "कमेंट में A, B, C या D लिखें", F["m"], GOLD, 0.6 + 0.4 * math.sin(t * 6) ** 2)
        elif sc == "reveal":
            center(d, 330, "जवाब:", F["m"], MUTED, ease(x / 0.4))
            a = ease((x - 0.5) / 0.5)
            d.rounded_rectangle([70, 440, W - 70, 1130], 48, fill=pc(win.party))
            wn = title(win.candidate)
            center(d, 490 + (1 - a) * 60, wn, fit(d, wn, "l", W - 200), INK, a)
            center(d, 610, str(win.party), F["xl"], INK, a)
            center(d, 790, f"{num(win.votes)} वोट", F["l"], INK, ease((x - 1.2) / 0.5))
            center(d, 900, f"वोट शेयर {win.vote_share_pct_including_nota:.1f}%", F["m"], INK, ease((x - 1.6) / 0.5))
            center(d, 1000, f"जीत का अंतर {num(r22.margin_votes)} वोट", F["m"], INK, ease((x - 2.0) / 0.5))
            ru = f"दूसरे नंबर पर: {title(r22.runner_up)} ({r22.runner_up_party}) {num(r22.runner_up_votes)}"
            center(d, 1220, ru, fit(d, ru, "s", W - 120, 24, False), MUTED, ease((x - 2.6) / 0.5))
        elif sc == "votes":
            center(d, 230, f"{year}: किसे कितने वोट?", F["l"], GOLD, ease(x / 0.5))
            for j, o in enumerate(top.itertuples()):
                a = ease((x - 0.5 - 0.35 * j) / 1.2)
                y = 400 + j * 270
                nm = f"{title(o.candidate)} ({o.party})"
                d.text((90, y), nm, font=fit(d, nm, "s", W - 180, 24, False), fill=INK)
                bw = int((W - 180) * (o.votes / maxV) * a)
                d.rounded_rectangle([90, y + 62, 90 + max(bw, 14), y + 142], 24, fill=pc(o.party))
                d.text((115, y + 76), f"{int(o.votes * a):,}", font=F["sb"], fill=INK)
                d.text((90, y + 150), f"{o.vote_share_pct_including_nota * a:.1f}%", font=F["s"], fill=MUTED)
            tail = []
            if others_votes > 0:
                tail.append(f"बाकी उम्मीदवार: {num(others_votes)} वोट")
            if not nan(r22.nota_votes):
                tail.append(f"NOTA: {num(r22.nota_votes)}")
            center(d, 1560, "   •   ".join(tail), F["s"], MUTED, ease((x - 3.2) / 0.5))
            center(d, 1630, f"कुल {int(r22.candidate_count)} उम्मीदवार", F["s"], MUTED, ease((x - 3.4) / 0.5))
        elif sc == "history":
            same = len(set(parties))
            head = (f"3 में से 3 बार {parties[0]}" if same == 1 else
                    f"3 चुनाव, {same} अलग पार्टियां")
            center(d, 230, "पिछले 3 चुनाव", F["xl"], GOLD, ease(x / 0.5))
            center(d, 380, head, F["m"], MUTED, ease((x - 0.3) / 0.5))
            for j, y_ in enumerate((2022, 2017, 2012)):
                r = res.loc[y_]
                a = ease((x - 0.8 - 0.8 * j) / 0.5)
                top_y, xo = 520 + j * 330, int((1 - a) * 700)
                d.rounded_rectangle([70 + xo, top_y, W - 70 + xo, top_y + 290], 40, fill=CARD, outline=pc(r.winner_party), width=6)
                d.text((110 + xo, top_y + 22), str(y_), font=F["l"], fill=GOLD)
                d.rounded_rectangle([390 + xo, top_y + 30, W - 110 + xo, top_y + 100], 20, fill=pc(r.winner_party))
                d.text((415 + xo, top_y + 36), str(r.winner_party), font=F["sb"], fill=INK)
                wn = title(r.winner)
                d.text((110 + xo, top_y + 130), wn, font=fit(d, wn, "m", W - 260), fill=INK)
                d.text((110 + xo, top_y + 205), f"{num(r.winner_votes)} वोट • अंतर {num(r.margin_votes)}", font=F["s"], fill=MUTED)
        elif sc == "wealth":
            center(d, 230, "घोषित संपत्ति", F["xl"], GOLD, ease(x / 0.5))
            center(d, 370, "टॉप 4 उम्मीदवारों के शपथपत्र से", F["s"], MUTED, ease(x / 0.5))
            for j, o in enumerate(top.itertuples()):
                a = ease((x - 0.6 - 0.35 * j) / 1.2)
                y = 520 + j * 270
                miss = nan(o.assets_rs)
                nm = f"{title(o.candidate)} ({o.party})"
                d.text((90, y), nm, font=fit(d, nm, "s", W - 180, 24, False), fill=INK)
                v = 0 if miss else o.assets_rs
                bw = int((W - 220) * (v / maxA) * a)
                d.rounded_rectangle([90, y + 62, 90 + max(bw, 14), y + 132], 22, fill=pc(o.party))
                if miss:
                    d.text((115, y + 72), "शपथपत्र का डेटा उपलब्ध नहीं", font=F["s"], fill=MUTED)
                elif a > 0.3:
                    d.text((115, y + 72), crore(v * a), font=F["s"], fill=INK)
        elif sc == "cases":
            center(d, 260, "आपराधिक मामले", F["xl"], GOLD, ease(x / 0.5))
            center(d, 400, "(घोषित, लंबित — दोषसिद्ध नहीं)", F["s"], MUTED, ease(x / 0.5))
            for j, o in enumerate(top.itertuples()):
                a = ease((x - 0.5 - 0.3 * j) / 0.5)
                y = 560 + j * 230
                miss = nan(o.criminal_cases)
                c = 0 if miss else int(o.criminal_cases)
                d.rounded_rectangle([90, y, W - 90, y + 190], 36, fill=CARD)
                nm = title(o.candidate)
                d.text((130, y + 25), nm, font=fit(d, nm, "s", W - 520, 24, False), fill=INK)
                d.text((130, y + 105), str(o.party), font=F["xs"], fill=pc(o.party))
                col = (110, 115, 140) if miss else ((230, 60, 60) if c else (70, 190, 110))
                d.ellipse([W - 280, y + 30, W - 140, y + 160], fill=col)
                s_ = "?" if miss else str(int(c * a)) if c else "0"
                d.text((W - 210 - d.textlength(s_, font=F["n"]) / 2, y + 45), s_, font=F["n"], fill=INK)
            if any(nan(v) for v in top.criminal_cases):
                center(d, 1560, "? = शपथपत्र का डेटा उपलब्ध नहीं", F["xs"], MUTED, ease((x - 2.5) / 0.5))
        elif sc == "demo":
            center(d, 230, "जिले की आबादी", F["xl"], GOLD, ease(x / 0.5))
            lbl = f"{demo.census_district}" + (" (पुराना जिला)" if demo.approx_parent else "")
            center(d, 370, f"जनगणना 2011 • {lbl}", F["s"], MUTED, ease(x / 0.5))
            a = ease((x - 0.5) / 1.5)
            bx, bw, by = 90, W - 180, 560
            d.text((bx, by - 70), "धर्म", font=F["s"], fill=MUTED)
            segs = [("हिंदू", demo.hindu_pct, (255, 140, 40)), ("मुस्लिम", demo.muslim_pct, (40, 170, 110)), ("अन्य", demo.other_pct, (140, 145, 170))]
            cx = bx
            for nm, pct, col in segs:
                w = bw * pct / 100 * a
                d.rectangle([cx, by, cx + w, by + 110], fill=col)
                cx += w
            yy = by + 140
            for nm, pct, col in segs:
                d.ellipse([bx, yy + 8, bx + 30, yy + 38], fill=col)
                d.text((bx + 50, yy), f"{nm}  {pct * a:.1f}%", font=F["s"], fill=INK)
                yy += 65
            b = ease((x - 2.0) / 1.5)
            d.text((bx, 1000), "अनुसूचित वर्ग (सभी धर्मों में)", font=F["s"], fill=MUTED)
            for j, (nm, pct, col) in enumerate([("SC", demo.sc_pct, (120, 110, 255)), ("ST", demo.st_pct, (230, 190, 60))]):
                y = 1080 + j * 150
                d.text((bx, y), nm, font=F["m"], fill=INK)
                L = (bw - 330) * min(pct, 40) / 40 * b
                d.rounded_rectangle([bx + 130, y + 10, bx + 130 + max(14, L), y + 80], 22, fill=col)
                d.text((bx + 150 + L, y + 14), f"{pct * b:.1f}%", font=F["s"], fill=INK)
            note = "यह जिले का आंकड़ा है, विधानसभा सीट का नहीं" + (" • नया जिला: मूल जिले का आंकड़ा" if demo.approx_parent else "")
            center(d, 1560, note, F["xs"], GOLD, ease((x - 3.0) / 0.5))
        else:  # cta
            center(d, 480, "क्या आपके विधायक ने", F["l"], INK, ease(x / 0.5))
            center(d, 590, "काम किया?", F["xl"], GOLD, ease((x - 0.3) / 0.5))
            center(d, 860, "कमेंट में लिखें:", F["m"], MUTED, ease((x - 1) / 0.5))
            center(d, 950, "हां   /   नहीं", F["l"], INK, ease((x - 1.2) / 0.5))
            center(d, 1250, "रोज़ एक सीट — फॉलो करें", F["m"], GOLD, ease((x - 2) / 0.5))
            center(d, 1340, f"अगली सीट: {seat_no + 1}" if seat_no < 403 else "सभी 403 सीट पूरी!", F["m"], INK, ease((x - 2.4) / 0.5))
        ff.stdin.write(im.tobytes())
    ff.stdin.close()
    ff.wait()

    wn = title(win.candidate)
    cap = (f"{name} ({district}) — 2022 में किसने जीता? 🗳️\n"
           f"विजेता: {wn} ({win.party}) • {num(win.votes)} वोट ({win.vote_share_pct_including_nota:.1f}%) • अंतर {num(r22.margin_votes)}\n"
           f"पिछले 3 चुनाव: {parties[0]} (2012) → {parties[1]} (2017) → {parties[2]} (2022)\n"
           f"आपका जवाब कमेंट में A/B/C/D\n\n"
           f"स्रोत: चुनाव परिणाम; ADR/MyNeta शपथपत्र (केस घोषित हैं, दोषसिद्धि नहीं); जनगणना 2011 (जिला स्तर)\n"
           f"#UPElection2027 #{re.sub(r'[^A-Za-z]', '', name)} #{re.sub(r'[^A-Za-z]', '', district)}")
    pathlib.Path(str(out).replace(".mp4", "_caption.txt")).write_text(cap)
    print("wrote", out, f"({total:.1f}s)")


def out_path(seat_no, seat):
    return ROOT / "out" / f"{seat_no:03d}_{re.sub(r'[^a-z0-9]+', '_', str(seat).lower()).strip('_')}.mp4"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("seat")
    a = ap.parse_args()
    S = pd.read_csv(ROOT / "data" / "seat_master.csv")
    if a.seat.isdigit():
        row = S[S.seat_no == int(a.seat)].iloc[0]
    else:
        row = S[S.seat.str.upper().str.contains(a.seat.upper())].iloc[0]
    (ROOT / "out").mkdir(exist_ok=True)
    render(int(row.seat_no), out_path(int(row.seat_no), row.seat))
