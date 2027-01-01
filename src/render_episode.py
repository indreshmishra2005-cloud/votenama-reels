"""Render one plan episode (2-5 seats of one district) as a 1080x1920 reel.

Usage: python3 src/render_episode.py 1                 -> out/ep001_*.mp4 (+ caption .txt)
       python3 src/render_episode.py 1 --still 3.0     -> PNG of one frame (fast visual check)
Structure follows plan/UP_Reels_Plan.md: map intro -> question -> one card per seat (2012 -> 2017 -> 2022 winners,
2022 margin) -> answer reveal -> tomorrow's area. All numbers come from data/official/seat_results.csv.
"""
import argparse, json, math, pathlib, re, subprocess, sys
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from reel_lib import *  # noqa
import winner_photos as WP
import cta
import comment_q

REGION_HI = {"Western UP": "पश्चिमी यूपी", "Braj and the upper Doab": "ब्रज और ऊपरी दोआब",
             "Rohilkhand and Moradabad": "रुहेलखंड और मुरादाबाद", "Kanpur and the central Doab": "कानपुर और मध्य दोआब",
             "Bundelkhand": "बुंदेलखंड", "Prayagraj and the lower Doab": "प्रयागराज और निचला दोआब",
             "Awadh and Lucknow": "अवध और लखनऊ", "Devipatan and Basti": "देवीपाटन और बस्ती",
             "Gorakhpur and eastern UP": "गोरखपुर और पूर्वी यूपी", "Kashi and Vindhya": "काशी और विंध्य"}
CREDIT = ("स्रोत: TCPD Lok Dhaba, UP Assembly general elections 2012, 2017, 2022 (उप-चुनाव शामिल नहीं). "
          "जीत का अंतर = विजेता के वोट − उपविजेता के वोट. पार्टी कोड आर्काइव के अनुसार. नक्शा: DataMeet/ECI (CC BY 2.5 IN).")

R = pd.read_csv(ROOT / "data" / "official" / "seat_results.csv", encoding="utf-8-sig")
RY = {y: R[R.year == y].set_index("seat_no") for y in (2012, 2017, 2022)}
EPS = json.loads((ROOT / "data" / "episodes.json").read_text())
GEO = Geo()
SEAT_COL = {n: party_col(RY[2022].loc[n].winner_party) for n in range(1, 404)}
FULL = cam_for(GEO.bounds(range(1, 404)), fill=0.95, smax=500)
COUNTS = RY[2022].winner_party.value_counts()


def title_case(s):
    return re.sub(r"\s+", " ", str(s)).strip().title().replace("Cantt", "Cantt")


def seat_alpha(ep_seats_hi, others, base=1.0):
    a = np.full(404, others)
    for n, v in ep_seats_hi.items():
        a[n] = v
    return a


QFIRST = True   # 25 Dec: no 7 s tally scene; the question card + voice start at once (series intro already shows the map)


class Episode:
    def __init__(self, e, durs=None):
        self.e = e
        self.seats = e["seats"]
        self.N = len(self.seats)
        self.durs = durs or {}          # voice clip lengths (s): intro, seat0.., answer, outro
        self.ts = max(7.5, min(9.0, 40 / self.N))
        if durs:
            self.ts = max(self.ts, max(durs[f"seat{i}"] for i in range(self.N)) + 1.4)
        self.T_INTRO, self.T_ANS, self.T_OUT = (4.8 if QFIRST else 7.0), 8.0, 4.4
        if durs:
            self.T_INTRO = max(4.8, 0.3 + durs["intro"] + 0.7) if QFIRST else max(7.0, 1.0 + durs["intro"] + 0.7)
            self.T_ANS = max(8.0, 2.0 + durs["answer"] + 0.9)
            self.T_OUT = max(4.4, 0.4 + durs["outro"] + 0.7)
        self.card0 = self.T_INTRO
        self.ans0 = self.card0 + self.N * self.ts
        self.out0 = self.ans0 + self.T_ANS
        # follow/share/update icons appear while the voice says the closing call-to-action (its last ~3 s)
        self.cta_t = max(1.6, 0.4 + durs["outro"] - 3.0) if durs else 2.0
        self.total = self.out0 + self.T_OUT
        self.epcam = cam_for(GEO.bounds(self.seats), fill=0.78, smax=2600)
        self.seatcam = [cam_for(GEO.bounds([n]), fill=0.70, smax=4200) for n in self.seats]
        self.covered = {n for x in EPS if x["ep"] <= e["ep"] for n in x["seats"]}
        self.ans_seat = e["answer_seat"]
        # alpha phases: (start_time, alpha_vector, emph)
        ep_all = {n: 1.0 for n in self.seats}
        ph = [(0.0, np.full(404, 1.0), []), (0.4 if QFIRST else 2.0, seat_alpha(ep_all, 0.2), [])]
        for i, n in enumerate(self.seats):
            d_ = {m: 0.55 for m in self.seats}; d_[n] = 1.0
            ph.append((self.card0 + i * self.ts, seat_alpha(d_, 0.2), [n]))
        d_ = {m: 0.45 for m in self.seats}; d_[self.ans_seat] = 1.0
        ph.append((self.ans0, seat_alpha(d_, 0.15), [self.ans_seat]))
        cov = np.full(404, 0.16)
        for n in self.covered: cov[n] = 0.95
        for n in self.seats: cov[n] = 1.0
        ph.append((self.out0, cov, []))
        self.phases = ph
        self.events = self.build_events()

    # ---- timeline helpers ----
    def margin(self, y, n):
        return int(RY[y].loc[n].margin_votes)

    def camera(self, t):
        if QFIRST:
            if t < self.card0: return self.epcam   # series intro already ends zoomed on today's district: continue from there
        else:
            if t < 2.3: return FULL
            if t < 4.6: return lerp_cam(FULL, self.epcam, in_out((t - 2.3) / 2.3))
        if t < self.card0: return self.epcam
        if t < self.ans0:
            i = min(self.N - 1, int((t - self.card0) // self.ts)); x = t - self.card0 - i * self.ts
            prev = self.epcam if i == 0 else self.seatcam[i - 1]
            c = lerp_cam(prev, self.seatcam[i], in_out(x / 1.4))
            return (c[0], c[1], c[2] * (1 + 0.035 * clamp01(x / self.ts)))
        if t < self.out0:
            x = t - self.ans0
            return lerp_cam(self.seatcam[-1], self.epcam, in_out(x / 1.3))
        return lerp_cam(self.epcam, FULL, in_out((t - self.out0) / 2.2))

    def alphas(self, t):
        k = max(i for i, p in enumerate(self.phases) if p[0] <= t)
        st, vec, emph = self.phases[k]
        prev = self.phases[k - 1][1] if k else vec
        b = in_out((t - st) / 0.7)
        return prev * (1 - b) + vec * b, emph

    def build_events(self):
        ev = [(0.3, "whoosh"), (0.9, "pop", 520)] if QFIRST else [(2.2, "whoosh"), (3.6, "pop", 520)]
        for i, n in enumerate(self.seats):
            s0 = self.card0 + i * self.ts
            ev += [(s0 + 0.1, "whoosh"), (s0 + 0.9, "pop", 600), (s0 + 1.5, "pop", 700), (s0 + 2.1, "pop", 840)]
            ev += [(s0 + 3.1 + k * 0.09, "tick") for k in range(15)]
            ev += [(s0 + 4.8, "pop", 980)]
        ev += [(self.ans0 + 0.1, "whoosh"), (self.ans0 + 1.8, "ding"), (self.ans0 + 1.8, "blast"),
               (self.out0 + 0.1, "whoosh")] + cta.events(self.out0 + self.cta_t)
        return ev

    # ---- drawing ----
    def header(self, d, t, show_q):
        e = self.e
        text(d, 60, 150, "UP की 403 सीटें", 38, GOLD)
        d.rounded_rectangle([700, 146, 1020, 196], 25, fill=(40, 46, 90))
        text(d, 860, 152, f"एपिसोड {e['ep']:03d}/108", 30, INK, "m")
        title = e["title"]
        text(d, 60, 200, title, fit_size(d, title, 72, 960), INK, stroke=2)
        if show_q:
            lines = wrap(d, e["question"], 30, 960, bold=False)[:2]
            for i, ln in enumerate(lines):
                text(d, 60, 280 + i * 38, ln, 30, MUTED, bold=False, alpha=out_cubic((t - self.card0 + 0.5) / 0.5) if t < self.card0 + 1 else 1)
        else:
            text(d, 60, 285, REGION_HI.get(e["region"], e["region"]), 30, MUTED, bold=False)

    def intro_panel(self, d, t):
        PY = 1115
        if t < 3.3 and not QFIRST:
            a = out_cubic(t / 0.5)
            text(d, 60, PY + 10, "2022 के नतीजे: किसने कितनी सीटें जीतीं?", fit_size(d, "2022 के नतीजे: किसने कितनी सीटें जीतीं?", 38, 960), INK, alpha=a)
            k = in_out((t - 0.4) / 1.6)
            x = 60
            top = list(COUNTS.items())
            for p, c in top:
                w = 960 * c / 403 * k
                d.rectangle([x, PY + 90, x + w, PY + 150], fill=party_col(p)); x += w
            for j, (p, c) in enumerate(top[:4]):
                cx = 60 + j * 240
                d.ellipse([cx, PY + 185, cx + 28, PY + 213], fill=party_col(p))
                text(d, cx + 40, PY + 170, f"{p} {int(c * k)}", 42, INK)
            rest = int(sum(c for _, c in top[4:]) * k)
            text(d, 60, PY + 250, f"बाकी दल: {rest}   •   कुल 403", 34, MUTED, bold=False)
            text(d, 60, PY + 320, "आपकी सीट पर क्या हुआ? देखिए 2012 से 2022 तक", 34, GOLD, alpha=out_cubic((t - 1.5) / 0.6))
        else:
            a = out_cubic(t / 0.35) if QFIRST else out_cubic((t - 3.3) / 0.5)
            t0 = 0.0 if QFIRST else 3.3
            d.rounded_rectangle([50, PY, 1030, PY + 440], 44, fill=mix(CARD, BG1, a), outline=mix(GOLD, BG1, a), width=4)
            text(d, 90, PY + 28, "आज का सवाल", 34, GOLD, alpha=a)
            lines = wrap(d, self.e["question"], 52, 900)[:4]
            for i, ln in enumerate(lines):
                text(d, 90, PY + 90 + i * 72, ln, 52, INK, alpha=out_cubic((t - t0 - 0.2 - i * 0.12) / 0.35))
            text(d, 90, PY + 390, "जवाब वीडियो के अंत में • कमेंट में अपना अंदाज़ा बताइए", 28, MUTED, bold=False, alpha=out_cubic((t - t0 - 1.3) / 0.5))

    def chip(self, d, cx, y, party, k):
        w, h = 240, 84
        s = 0.55 + 0.45 * out_back(k)
        ww, hh = w * s, h * s
        col = party_col(party)
        d.rounded_rectangle([cx - ww / 2, y + (h - hh) / 2, cx + ww / 2, y + (h + hh) / 2], 26, fill=col, outline=(255, 255, 255), width=3)
        text(d, cx, y + 12 * s + (h - hh) / 2, str(party), int(46 * s), INK, "m", stroke=3)

    def seat_card(self, d, t, i):
        n = self.seats[i]; x = t - self.card0 - i * self.ts
        PY = 1115
        slide = (1 - out_cubic((x - 0.2) / 0.5)) * 360
        if slide > 1:
            PYs = PY + slide
        else:
            PYs = PY
        d.rounded_rectangle([50, PYs - 8, 1030, PYs + 462], 44, fill=(20, 26, 56), outline=(60, 70, 130), width=3)
        name = title_case(RY[2022].loc[n].seat)
        wcol = SEAT_COL[n]
        d.ellipse([75, PYs + 12, 155, PYs + 92], fill=wcol, outline=INK, width=3)
        text(d, 115, PYs + 28, str(n), 38 if n < 100 else 34, INK, "m", stroke=2)
        text(d, 180, PYs + 6, name, fit_size(d, name, 74, 800), INK, stroke=2, alpha=out_cubic((x - 0.4) / 0.4))
        # party trail
        yrs = (2012, 2017, 2022); cxs = (200, 540, 880)
        for j, (y_, cx) in enumerate(zip(yrs, cxs)):
            t0 = 0.9 + 0.6 * j
            k = (x - t0) / 0.45
            if k > 0:
                text(d, cx, PYs + 108, str(y_), 28, GOLD if y_ == 2022 else MUTED, "m", bold=True)
                self.chip(d, cx, PYs + 138, RY[y_].loc[n].winner_party, k)
        for j in range(2):
            if x > 1.2 + 0.6 * j:
                ax = (cxs[j] + cxs[j + 1]) / 2
                d.polygon([(ax - 14, PYs + 160), (ax + 14, PYs + 180), (ax - 14, PYs + 200)], fill=MUTED)
        w22 = RY[2022].loc[n]
        a = out_cubic((x - 2.8) / 0.4)
        wl = f"विजेता 2022: {title_case(w22.winner)} ({w22.winner_party})"
        text(d, 75, PYs + 238, wl, fit_size(d, wl, 32, 930, 22), INK, bold=False, alpha=a)
        if a > 0.05:
            av = WP.avatar(2022, n, 160, wcol, 30); d._image.paste(av, (860, int(PYs + 226)), av)
            d.rounded_rectangle([860, PYs + 226, 1020, PYs + 386], 30, outline=wcol, width=4)
            text(d, 940, PYs + 388, "विजेता 2022", 20, MUTED, "m", bold=False)
        text(d, 75, PYs + 282, "2022 में जीत का अंतर", 28, MUTED, bold=False, alpha=a)
        m = self.margin(2022, n)
        k = in_out((x - 3.1) / 1.4)
        txt = f"{int(m * k):,}"
        wd = text(d, 75, PYs + 308, txt, 92, GOLD, stroke=2, alpha=a)
        text(d, 75 + wd + 18, PYs + 345, "वोट", 42, INK, alpha=a)
        share = m / float(w22.total_votes_including_nota) * 100
        d.rounded_rectangle([75, PYs + 428, 955, PYs + 442], 7, fill=(46, 52, 96))
        d.rounded_rectangle([75, PYs + 428, 75 + 880 * min(1, share / 30) * k, PYs + 442], 7, fill=GOLD)
        text(d, 830, PYs + 396, f"कुल वोट का {share:.1f}%", 24, MUTED, "r", bold=False, alpha=a)
        # badges over map
        if x > 4.8:
            for j, (lab, col) in enumerate(self.badges(n)):
                b = out_back((x - 4.8 - 0.25 * j) / 0.4)
                w = tw(d, lab, 34) + 44
                x1 = 1030
                y0 = VY + 24 + j * 66
                d.rounded_rectangle([x1 - w * b, y0, x1, y0 + 54], 27, fill=col, outline=INK, width=3)
                if b > 0.9:
                    text(d, x1 - w / 2, y0 + 6, lab, 34, INK, "m", stroke=2)

    def badges(self, n):
        p = [RY[y].loc[n].winner_party for y in (2012, 2017, 2022)]
        out = []
        if len(set(p)) == 1:
            out.append((f"किला • 3 में 3 बार {p[2]}", (150, 60, 190)))
        elif len(set(p)) == 3:
            out.append(("हर बार नई पार्टी!", (200, 50, 90)))
        elif p[1] != p[2]:
            out.append((f"2022 में पलटी: {p[1]} से {p[2]}", (200, 90, 30)))
        else:
            out.append((f"2017 में पलटी: {p[0]} से {p[1]}", (40, 130, 150)))
        m = self.margin(2022, n)
        if m < 1000:
            out.append((f"सिर्फ {m:,} वोट का फ़ासला!", (210, 40, 60)))
        return out[:2]

    def answer_panel(self, d, t):
        x = t - self.ans0; PY = 1115
        d.rounded_rectangle([50, PY - 8, 1030, PY + 462], 44, fill=(20, 26, 56), outline=GOLD, width=4)
        text(d, 540, PY + 14, "जवाब", 44, GOLD, "m", alpha=out_cubic((x - 0.5) / 0.4))
        n = self.ans_seat
        name = title_case(RY[2022].loc[n].seat)
        s = out_back((x - 1.0) / 0.6)
        if x > 1.0:
            sz = int(fit_size(d, name, 100, 900) * (0.6 + 0.4 * min(1.2, s)))
            text(d, 540, PY + 52, name, sz, INK, "m", stroke=3)
        k = in_out((x - 1.8) / 1.4)
        if self.e["kind"] == "change":
            a, b = self.margin(2017, n), self.margin(2022, n)
            if x > 1.8:
                sa, sb = f"{int(a):,}", f"{int(a + (b - a) * k):,}"
                size = 84
                while size > 40 and tw(d, f"{a:,}", size) + tw(d, f"{b:,}", size) + 110 > 920:
                    size -= 4
                wa, wb, gap = tw(d, f"{a:,}", size), tw(d, f"{b:,}", size), 110
                x0 = 540 - (wa + gap + wb) / 2
                text(d, x0, PY + 180, sa, size, MUTED, stroke=2)
                ay = PY + 180 + size * 0.78
                d.rectangle([x0 + wa + 22, ay - 5, x0 + wa + gap - 40, ay + 5], fill=GOLD)
                d.polygon([(x0 + wa + gap - 44, ay - 22), (x0 + wa + gap - 12, ay), (x0 + wa + gap - 44, ay + 22)], fill=GOLD)
                text(d, x0 + wa + gap, PY + 180, sb, size, GOLD, stroke=2)
                text(d, 540, PY + 292, "2017 से 2022 में जीत का अंतर (वोट)", 26, MUTED, "m", bold=False)
        else:
            v = self.margin(self.e["metric_year"], n)
            if x > 1.8:
                val = f"{int(v * k):,}"
                w = tw(d, val, 96)
                text(d, 540 - (w + 120) / 2, PY + 178, val, 96, GOLD, stroke=3)
                text(d, 540 + (w - 120) / 2 + 20, PY + 218, "वोट", 44, INK)
                text(d, 540, PY + 292, f"{self.e['metric_year']} में जीत का अंतर", 26, MUTED, "m", bold=False)
        pulse = 0.7 + 0.3 * math.sin(t * 7)
        if x > 4.2:
            a = out_cubic((x - 4.2) / 0.5)
            if comment_q.enabled():
                q = "क्या यह अंतर आपकी उम्मीद के अनुसार था?"
                text(d, 540, PY + 332, q, fit_size(d, q, 38, 900), INK, "m", alpha=a)
                for (x0, x1), lab, col in (((110, 520), "कमेंट: हाँ", (30, 130, 90)), ((560, 970), "कमेंट: नहीं", (170, 60, 60))):
                    d.rounded_rectangle([x0, PY + 392, x1, PY + 452], 30, fill=mix(col, (20, 26, 56), 0.15 + 0.2 * (1 - pulse)), outline=INK, width=2)
                    text(d, (x0 + x1) / 2, PY + 400, lab, 34, INK, "m")
            else:
                text(d, 540, PY + 338, "आपकी सीट इनमें से कौन सी है?", 38, INK, "m", alpha=a)
                d.rounded_rectangle([110, PY + 398, 970, PY + 446], 24, fill=mix((70, 40, 160), (20, 26, 56), pulse))
                text(d, 540, PY + 402, "कमेंट में सीट का नंबर लिखें • दोस्त को टैग करें", 28, INK, "m")

    def outro_panel(self, d, t):
        x = t - self.out0; PY = 1115
        d.rounded_rectangle([50, PY - 8, 1030, PY + 540], 44, fill=(20, 26, 56), outline=(60, 70, 130), width=3)
        done = len(self.covered)
        k = in_out(x / 1.4)
        text(d, 540, PY + 18, "सीरीज़ प्रोग्रेस", 32, MUTED, "m", bold=False)
        text(d, 540, PY + 58, f"{int(done * k)}/403 सीटें पूरी", 76, GOLD, "m", stroke=2)
        d.rounded_rectangle([90, PY + 168, 990, PY + 188], 10, fill=(46, 52, 96))
        d.rounded_rectangle([90, PY + 168, 90 + 900 * done / 403 * k, PY + 188], 10, fill=GOLD)
        if self.e["finale"] or not self.e["next"]:
            text(d, 540, PY + 240, "सभी 403 सीटें पूरी!", 64, INK, "m", stroke=2, alpha=out_cubic((x - 1.2) / 0.5))
            text(d, 540, PY + 312, "इस सीरीज़ को शेयर करें", 44, GOLD, "m", alpha=out_cubic((x - 1.8) / 0.5))
        else:
            text(d, 540, PY + 228, "कल का एपिसोड", 30, MUTED, "m", bold=False, alpha=out_cubic((x - 1.2) / 0.5))
            nx = self.e["next"]
            text(d, 540, PY + 268, nx, fit_size(d, nx, 78, 900), INK, "m", stroke=2, alpha=out_cubic((x - 1.4) / 0.5))
        cta.draw(d, PY + 420, x - self.cta_t)

    def labels(self, d, cam, alpha):
        if cam[2] < 420:
            return
        for n in self.seats:
            if alpha[n] < 0.4 or not seat_visible(GEO, n, cam):
                continue
            cx, cy = project_pt(*GEO.cent[n], cam)
            if not (VY + 10 < cy < VY + VH - 10):
                continue
            d.ellipse([cx - 19, cy - 19, cx + 19, cy + 19], fill=(14, 18, 40), outline=INK, width=2)
            text(d, cx, cy - 15, str(n), 22 if n < 100 else 19, INK, "m")

    def frame(self, t):
        im = background().copy()
        cam = self.camera(t)
        alpha, emph = self.alphas(t)
        wipe = 1.0 if QFIRST else (clamp01(0.3 + t / 1.5) if t < 1.1 else 1.0)
        so = (1.0 - clamp01((cam[2] - FULL[2]) / (FULL[2] * 0.6))) if cam[2] < FULL[2] * 1.6 else 0.0
        mp = draw_map(GEO, cam, SEAT_COL, alpha, emph, state_outline=so * 0.8, wipe=wipe)
        paste_map(im, mp)
        d = ImageDraw.Draw(im)
        self.labels(d, cam, alpha)
        in_cards = self.card0 <= t < self.ans0
        self.header(d, t, show_q=t >= self.card0)
        if t < self.card0:
            self.intro_panel(d, t)
        elif in_cards:
            self.seat_card(d, t, min(self.N - 1, int((t - self.card0) // self.ts)))
        elif t < self.out0:
            self.answer_panel(d, t)
            x = t - self.ans0
            if x >= 1.0:  # pulse ring at the answer seat
                px, py = project_pt(*GEO.cent[self.ans_seat], cam)
                r = 34 + 26 * ((t * 1.6) % 1.0)
                d.ellipse([px - r, py - r, px + r, py + r], outline=GOLD, width=4)
            if x >= 1.8:
                draw_confetti(d, x - 1.8, origin=(540, 900))
        else:
            self.outro_panel(d, t)
        return im


def caption(ep):
    sj = ROOT / "schedule" / "schedule.json"
    if sj.exists():
        for r in json.loads(sj.read_text()):
            if r["episode"] == ep.e["ep"] and r.get("description"):
                return r["description"].rstrip() + "\n"
    e = ep.e
    seats = ", ".join(title_case(RY[2022].loc[n].seat) for n in e["seats"])
    nxt = f"कल: {e['next']}" if e["next"] else "सभी 403 सीटें पूरी!"
    return (f"{e['question']}\n\n👇 अपना जवाब कमेंट में लिखिए, और बताइए आपकी सीट कौन सी है!\n"
            f"सीटें: {seats}\n{nxt}\n\n{e['hashtags']}\n\n{CREDIT}\n")


def voice_track(ep, tag="v"):
    """(start_s, mono array) list from audio/epNNN/*.wav, in timeline order."""
    d = ROOT / "audio" / f"ep{ep.e['ep']:03d}"
    starts = [("intro", 0.3 if QFIRST else 1.0)] + [(f"seat{i}", ep.card0 + i * ep.ts + 0.9) for i in range(ep.N)] + [("answer", ep.ans0 + 2.0), ("outro", ep.out0 + 0.4)]
    return [(t, load_clip(d / f"{k}.wav")) for k, t in starts]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ep", type=int)
    ap.add_argument("--still", type=float)
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--no-voice", action="store_true", help="music/SFX only, no Sarvam call")
    ap.add_argument("--pace", type=float, default=None)
    ap.add_argument("--out", help="output directory (default ./out)")
    a = ap.parse_args()
    e = EPS[a.ep - 1]
    durs = None
    if not a.no_voice and a.still is None:
        import episode_voice
        d = episode_voice.gen(a.ep, a.pace)
        durs = {k.stem: len(load_clip(k)) / SR for k in d.glob("*.wav")}
    ep = Episode(e, durs)
    outd = pathlib.Path(a.out) if a.out else ROOT / "out"; outd.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", ep.e["title"].lower()).strip("_")
    base = outd / f"ep{ep.e['ep']:03d}_{slug}"
    if a.still is not None:
        ep.frame(a.still).save(f"{base}_still_{a.still:.1f}.png"); print("saved", f"{base}_still_{a.still:.1f}.png"); return
    wav = f"{base}.wav"
    build_audio(ep.total, ep.events, wav, voice=voice_track(ep) if durs else ())
    n = int(ep.total * FPS)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-i", wav, "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
                           "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", f"{base}.mp4"], stdin=subprocess.PIPE)
    for i in range(n):
        ff.stdin.write(ep.frame(i / FPS).tobytes())
    ff.stdin.close(); ff.wait()
    pathlib.Path(wav).unlink(missing_ok=True)
    pathlib.Path(f"{base}_caption.txt").write_text(caption(ep), encoding="utf-8")
    print("wrote", f"{base}.mp4", f"({ep.total:.1f}s, {n} frames)")


if __name__ == "__main__":
    main()
