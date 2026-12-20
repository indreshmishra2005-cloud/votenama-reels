"""Per-seat deep-dive reel: UP map -> zoom into the seat -> 2022 result (all contestants, vote share) -> 3-election history
-> declared wealth -> declared criminal cases -> district demographics (Census 2011) -> comment/tag call to action.

Usage: python3 src/render_seat.py 1                  # seat number 1..403  (out/seat001_behat.mp4 + script/srt/caption)
       python3 src/render_seat.py 1 --still 20.0     # one PNG frame for a quick look
Voiceover: if audio/seat001/<scene>.mp3 exist (hook,result,history,wealth,cases,demo,cta) they are mixed in and scene
lengths follow the clips. Otherwise the script + .srt are written for recording/TTS, and the reel has music + effects only.
Only official results, affidavits and Census figures are shown. No caste-group (OBC/Brahmin/Thakur) numbers: no official source.
"""
import argparse, math, pathlib, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from reel_lib import *  # noqa
import narration as NA
import narration2 as N2
import winner_photos as WP
import profiles as PR

GEO = Geo()
RY = NA.RY
SEAT_COL = {n: party_col(RY[2022].loc[n].winner_party) for n in range(1, 404)}
FULL = cam_for(GEO.bounds(range(1, 404)), fill=0.95, smax=500)
COUNTS = RY[2022].winner_party.value_counts()
SUB = {"hook": None, "math": "वोटों का गणित", "scrutiny": "सीधे सवाल", "result": "2022 का नतीजा", "profile": "विजेता की प्रोफ़ाइल (शपथपत्र)", "history": "पिछले 3 चुनाव", "wealth": "घोषित संपत्ति (शपथपत्र)",
       "cases": "घोषित आपराधिक मामले", "demo": "जनगणना 2011 • ज़िला स्तर", "cta": "आपकी राय"}
PY = 1115


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return float(out)


class SeatReel:
    def __init__(self, n, audio_dir=None):
        self.n = n
        f, scenes, self.a = N2.build(n)
        self.f, self.scenes = f, scenes
        self.hook_kind = self.a['kind']
        self.hook_text = N2.hook(self.a)
        ad = pathlib.Path(audio_dir) if audio_dir else ROOT / "audio" / f"seat{n:03d}"
        self.voice_files, t = {}, 0.0
        self.starts, self.dur, self.order = {}, {}, []
        for s in scenes:
            clip = next((ad / f"{s['key']}.{e}" for e in ("mp3", "wav") if (ad / f"{s['key']}.{e}").exists()), None)
            if clip:
                self.voice_files[s["key"]] = clip
                d = max(s["min_dur"], probe(clip) + 0.6)
            else:
                d = max(s["min_dur"], 0.9 + len(s["text"]) / 14)
            self.starts[s["key"]], self.dur[s["key"]] = t, d
            self.order.append(s["key"]); t += d
        self.total = t
        self.c22 = f["cand"][2022]; self.top = self.c22.head(4)
        self.seatcam = cam_for(GEO.bounds([n]), fill=0.70, smax=4200)
        self.has_demo = "demo" in self.order
        sm = NA.SM
        self.dist_seats = [int(x) for x in sm[sm.district == sm[sm.seat_no == n].iloc[0].district].seat_no]
        self.distcam = cam_for(GEO.bounds(self.dist_seats), fill=0.8, smax=2600)
        self.moves = self.build_moves()
        self.phases = self.build_phases()
        self.events = self.build_events()

    # ---------- timeline ----------
    def build_moves(self):
        S = self.starts
        mv = [(0.0, 2.3, FULL, FULL, False), (2.3, 4.9, FULL, self.seatcam, True)]
        last = self.seatcam
        if self.has_demo:
            mv.append((S["demo"], S["demo"] + 1.4, self.seatcam, self.distcam, False)); last = self.distcam
        mv.append((S["cta"], S["cta"] + 2.2, last, FULL, False))
        return mv

    def camera(self, t):
        cur = None
        for m in self.moves:
            if t >= m[0]:
                cur = m
        if cur is None:
            return FULL
        t0, t1, a, b, seat_end = cur
        c = lerp_cam(a, b, in_out((t - t0) / (t1 - t0))) if t < t1 else b
        in_seat_hold = (b is self.seatcam) and t >= t1 and (not self.has_demo or t < self.starts["demo"])
        if in_seat_hold:
            c = (c[0], c[1], c[2] * (1 + 0.04 * clamp01((t - t1) / 25)))
        return c

    def build_phases(self):
        n = self.n; S = self.starts
        def vec(hi, others, base=None):
            a = np.full(404, others)
            for k, v in hi.items(): a[k] = v
            return a
        ph = [(0.0, np.full(404, 1.0), []), (2.0, vec({n: 1.0}, 0.2), [n])]
        if self.has_demo:
            d = {k: 0.8 for k in self.dist_seats}; d[n] = 1.0
            ph.append((S["demo"], vec(d, 0.15), [n]))
        ph.append((S["cta"], vec({n: 1.0}, 0.45), []))
        return ph

    def alphas(self, t):
        k = max(i for i, p in enumerate(self.phases) if p[0] <= t)
        st, v, e = self.phases[k]
        prev = self.phases[k - 1][1] if k else v
        b = in_out((t - st) / 0.7)
        return prev * (1 - b) + v * b, e

    def scene_at(self, t):
        cur = self.order[0]
        for k in self.order:
            if t >= self.starts[k]:
                cur = k
        return cur

    def build_events(self):
        S, ev = self.starts, [(2.3, "whoosh"), (3.6, "pop", 520)]
        for k in self.order[1:]:
            ev.append((S[k] + 0.05, "whoosh"))
        ev += [(S["result"] + 0.5 + i * 0.09, "tick") for i in range(16)] + [(S["result"] + 2.2, "ding")]
        ev += [(S["history"] + 0.45 + 0.7 * i, "pop", 600 + 120 * i) for i in range(3)]
        ev += [(S["math"] + 0.8 + 1.0 * i, "pop", 560 + 90 * i) for i in range(3)]
        if "scrutiny" in S:
            ev += [(S["scrutiny"] + 0.7 + 1.0 * i, "pop", 420 + 70 * i) for i in range(len(self.a["finds"]))]
        if "wealth" in S:
            ev += [(S["wealth"] + 0.7 + 0.5 * i, "pop", 700 + 60 * i) for i in range(3)] + [(S["wealth"] + 2.4, "ding")]
        if "profile" in S:
            ev += [(S["profile"] + 0.6 + 0.45 * i, "pop", 560 + 70 * i) for i in range(4)]
        if "cases" in S:
            ev += [(S["cases"] + 0.6 + 0.3 * i, "pop", 500 + 60 * i) for i in range(4)]
        if self.has_demo:
            ev += [(S["demo"] + 1.6, "pop", 640), (S["demo"] + 3.2, "pop", 760)]
        ev += [(S["cta"] + 0.6, "ding")]
        return ev

    # ---------- drawing ----------
    def header(self, d, t, sc):
        text(d, 60, 150, "UP की 403 सीटें", 38, GOLD)
        d.rounded_rectangle([760, 146, 1020, 196], 25, fill=(40, 46, 90))
        text(d, 890, 152, f"सीट {self.n}/403", 30, INK, "m")
        nm = self.f["name"]
        text(d, 60, 200, nm, fit_size(d, nm, 74, 960), INK, stroke=2)
        sub = SUB[sc]
        line = f"{self.f['district']} ज़िला" + (f" • {sub}" if sub else "")
        text(d, 60, 290, line, 30, MUTED, bold=False)

    def box(self, d, x, outline=(60, 70, 130)):
        slide = (1 - out_cubic(x / 0.45)) * 340
        y = PY + slide
        d.rounded_rectangle([50, y - 8, 1030, y + 462], 44, fill=(20, 26, 56), outline=outline, width=3)
        return y

    def p_hook(self, d, t):
        if t < 3.3:
            a = out_cubic(t / 0.5)
            lab = "2022 के नतीजे: किसने कितनी सीटें जीतीं?"
            text(d, 60, PY + 10, lab, fit_size(d, lab, 38, 960), INK, alpha=a)
            k = in_out((t - 0.4) / 1.6); x = 60
            for p, c in COUNTS.items():
                w = 960 * c / 403 * k
                d.rectangle([x, PY + 90, x + w, PY + 150], fill=party_col(p)); x += w
            for j, (p, c) in enumerate(list(COUNTS.items())[:4]):
                cx = 60 + j * 240
                d.ellipse([cx, PY + 185, cx + 28, PY + 213], fill=party_col(p))
                text(d, cx + 40, PY + 170, f"{p} {int(c * k)}", 42, INK)
            text(d, 60, PY + 300, "अब देखिए आपकी सीट की पूरी कुंडली", 36, GOLD, alpha=out_cubic((t - 1.5) / 0.6))
        else:
            x = t - 3.3
            a = out_cubic(x / 0.5)
            d.rounded_rectangle([50, PY, 1030, PY + 440], 44, fill=mix(CARD, BG1, a), outline=mix(GOLD, BG1, a), width=4)
            d.ellipse([80, PY + 26, 160, PY + 106], fill=SEAT_COL[self.n], outline=INK, width=3)
            text(d, 120, PY + 42, str(self.n), 38 if self.n < 100 else 32, INK, "m", stroke=2, alpha=a)
            lab = N2.LABEL.get(self.a["kind"], "")
            hd = f"{self.f['name']} • {self.f['district']}"
            text(d, 185, PY + 36, hd, fit_size(d, hd, 38, 560 if lab else 800), MUTED, alpha=a)
            if lab:
                w = tw(d, lab, 30) + 44
                d.rounded_rectangle([1000 - w, PY + 30, 1000, PY + 82], 26, fill=mix(GOLD, BG1, a))
                text(d, 1000 - w / 2, PY + 36, lab, 30, BG1, "m", alpha=a)
            for i, ln in enumerate(wrap(d, self.hook_text, 58, 900)[:4]):
                text(d, 90, PY + 130 + i * 76, ln, 58, INK, stroke=2, alpha=out_cubic((x - 0.2 - 0.18 * i) / 0.4))

    def p_result(self, d, x):
        y0 = self.box(d, x)
        r22 = self.f["res"][2022]
        text(d, 80, y0 + 14, "2022 का नतीजा", 38, GOLD)
        label = f"{int(r22.candidate_count)} उम्मीदवार"
        w = tw(d, label, 30) + 44
        d.rounded_rectangle([1000 - w, y0 + 12, 1000, y0 + 62], 25, fill=(70, 44, 150))
        text(d, 1000 - w / 2, y0 + 18, label, 30, INK, "m")
        mx = max(self.top.votes.max(), 1)
        for i, o in enumerate(self.top.itertuples()):
            a = out_cubic((x - 0.5 - 0.3 * i) / 0.8)
            y = y0 + 76 + i * 84
            nm = f"{NA.title(o.candidate)} ({o.party})"
            text(d, 80, y, nm, fit_size(d, nm, 30, 520, 22, False), INK, bold=False)
            text(d, 1000, y + 2, f"{int(o.votes * a):,} • {o.vote_share_pct_including_nota * a:.1f}%", 28, GOLD if i == 0 else MUTED, "r")
            d.rounded_rectangle([80, y + 42, 1000, y + 64], 11, fill=(44, 50, 94))
            bw = 920 * o.votes / mx * a
            d.rounded_rectangle([80, y + 42, 80 + max(bw, 12), y + 64], 11, fill=party_col(o.party), outline=INK if i == 0 else None, width=2)
        a = out_cubic((x - 2.6) / 0.5)
        text(d, 80, y0 + 418, f"जीत का अंतर {int(r22.margin_votes):,} वोट", 34, GOLD, alpha=a)
        if not NA.nan(r22.nota_votes):
            text(d, 1000, y0 + 424, f"NOTA {int(r22.nota_votes):,}", 26, MUTED, "r", bold=False, alpha=a)

    def p_history(self, d, x):
        y0 = self.box(d, x)
        for i, y_ in enumerate((2012, 2017, 2022)):
            r = self.f["res"][y_]; wcand = self.f["cand"][y_].iloc[0]
            k = out_back((x - 0.4 - 0.7 * i) / 0.5)
            if k <= 0:
                continue
            yb = y0 + 14 + i * 140; sl = (1 - clamp01(k)) * 500
            d.rounded_rectangle([70 + sl, yb, 1010 + sl, yb + 128], 30, fill=CARD, outline=party_col(r.winner_party), width=4)
            av = WP.avatar(y_, self.n, 104, party_col(r.winner_party), 22); d._image.paste(av, (int(82 + sl), int(yb + 12)), av)
            d.rounded_rectangle([82 + sl, yb + 12, 186 + sl, yb + 116], 22, outline=party_col(r.winner_party), width=3)
            text(d, 204 + sl, yb + 42, str(y_), 40, GOLD if y_ == 2022 else MUTED)
            d.rounded_rectangle([300 + sl, yb + 36, 420 + sl, yb + 92], 18, fill=party_col(r.winner_party), outline=INK, width=2)
            text(d, 360 + sl, yb + 42, str(r.winner_party), 30, INK, "m", stroke=2)
            nm = NA.title(r.winner)
            text(d, 440 + sl, yb + 14, nm, fit_size(d, nm, 30, 380, 22), INK)
            if y_ == 2012:
                text(d, 440 + sl, yb + 62, f"{int(r.candidate_count)} उम्मीदवार • अंतर {int(r.margin_votes):,}", 24, MUTED, bold=False)
            else:
                st = self.a["inc"][y_]
                text(d, 440 + sl, yb + 62, N2.TAG[st], 24, (70, 200, 120) if st == "won" else (255, 150, 90) if st == "lost" else MUTED, bold=False)
            sh = wcand.vote_share_pct_including_nota
            text(d, 990 + sl, yb + 8, f"{sh:.1f}%", 52, GOLD, "r", stroke=2)
            d.rounded_rectangle([830 + sl, yb + 92, 990 + sl, yb + 104], 6, fill=(50, 56, 100))
            d.rounded_rectangle([830 + sl, yb + 92, 830 + sl + 160 * min(1, sh / 70), yb + 104], 6, fill=GOLD)
        kk = len(set(self.f["parties"]))
        wp = self.f["res"][2022].winner_party; tr = self.a["trend"].get(wp)
        if tr and tr[1] > 0 and tr[2] > 0:
            msg = f"{wp} का वोट शेयर यहाँ: {tr[1]:.1f}% से {tr[2]:.1f}% (2017 से 2022)"
        else:
            msg = "तीनों बार वही पार्टी" if kk == 1 else f"तीन चुनाव • {kk} अलग पार्टियाँ"
        text(d, 540, y0 + 428, msg, 30, MUTED, "m", alpha=out_cubic((x - 2.8) / 0.5))

    def p_profile(self, d, x):
        y0 = self.box(d, x)
        pf = self.a["prof"]; w = self.f["cand"][2022].iloc[0]; col = party_col(w.party)
        av = WP.avatar(2022, self.n, 210, col, 30); d._image.paste(av, (80, int(y0 + 24)), av)
        d.rounded_rectangle([80, y0 + 24, 290, y0 + 234], 30, outline=col, width=4)
        nm = NA.title(w.candidate)
        text(d, 320, y0 + 22, nm, fit_size(d, nm, 40, 660, 28), INK, stroke=2)
        d.rounded_rectangle([320, y0 + 80, 440, y0 + 130], 22, fill=col, outline=INK, width=2)
        text(d, 380, y0 + 86, str(w.party), 28, INK, "m", stroke=2)
        age = f"उम्र {int(pf.age)} साल" if PR.nz(pf.age) else ""
        text(d, 460, y0 + 88, age, 30, MUTED, bold=False)
        rows = [("पेशा", PR.hindi_prof(pf.self_profession)), ("शिक्षा", PR.edu_hi(pf))]
        yy = y0 + 148
        for k, v in rows:
            if v:
                a_ = out_cubic((x - 0.5 - 0.2 * rows.index((k, v))) / 0.4)
                text(d, 320, yy, f"{k}: {v}", fit_size(d, f"{k}: {v}", 30, 680, 22), INK, bold=False, alpha=a_); yy += 44
        # assets vs liabilities bars
        A = float(pf.assets); L = float(pf.liabilities or 0); mx = max(A, 1)
        for i, (lab, v, c) in enumerate((("संपत्ति", A, (70, 190, 110)), ("देनदारी", L, (230, 90, 90)))):
            a_ = out_cubic((x - 1.0 - 0.5 * i) / 0.8)
            y = y0 + 262 + i * 70
            text(d, 80, y + 8, lab, 30, MUTED, bold=False)
            d.rounded_rectangle([240, y, 1000, y + 52], 22, fill=(44, 50, 94))
            bw = 760 * v / mx * a_
            if v > 0: d.rounded_rectangle([240, y, 240 + max(bw, 24), y + 52], 22, fill=c, outline=INK, width=2)
            val = (f"₹{v * a_ / 1e7:.2f} करोड़" if v >= 1e7 else f"₹{v * a_ / 1e5:.1f} लाख") if v > 0 else "कोई नहीं"
            text(d, 262, y + 7, val, 30, INK, stroke=2)
        itr = PR.nz(pf.itr_self_income)
        foot = (f"ITR में घोषित आय ({pf.itr_self_year}): ₹{itr / 1e5:.1f} लाख" if itr else "स्रोत: MyNeta / ADR (चुनाव आयोग शपथपत्र)")
        text(d, 540, y0 + 396, foot, 26, GOLD if itr else MUTED, "m", bold=False, alpha=out_cubic((x - 2.2) / 0.5))
        text(d, 540, y0 + 432, "स्वयं घोषित जानकारी • स्रोत: MyNeta / ADR", 22, MUTED, "m", bold=False)

    def p_math(self, d, x):
        y0 = self.box(d, x)
        a_, r22 = self.a, self.f["res"][2022]
        text(d, 80, y0 + 14, "वोटों का गणित", 36, GOLD)
        rows = []
        ws = a_["win_share"]
        rows.append((f"{ws:.0f}%", "विजेता का वोट शेयर", f"{a_['others_pct']:.0f}% ने किसी और को चुना" if ws < 50 else "आधे से ज़्यादा वोट", ws))
        wp = r22.winner_party
        if a_["win_gap"] is not None and wp != "IND":
            g = a_["win_gap"]
            rows.append((f"{'+' if g > 0 else '−'}{abs(g):.0f} अंक", f"राज्य में {wp} का औसत {a_['win_state_share']:.0f}%", f"यहाँ {ws:.0f}% — राज्य औसत से {'ऊपर' if g > 0 else 'नीचे'}", None))
        else:
            rows.append((f"{a_['margin_pct']:.1f}%", "जीत का अंतर", "कुल वोटों का", None))
        m = int(r22.margin_votes); t3 = a_["third"]
        if t3 is not None and t3.votes > m:
            nm = NA.title(t3.candidate)
            if a_["third_over_margin"] >= 2:
                rows.append((f"{a_['third_over_margin']:.0f} गुना", f"तीसरे नंबर: {nm} ({t3.party})", f"{int(t3.votes):,} वोट बनाम अंतर {m:,}", None))
            else:
                rows.append((f"{int(t3.votes):,}", f"तीसरे नंबर: {nm} ({t3.party})", f"ये वोट जीत के अंतर {m:,} से ज़्यादा", None))
        elif a_["nota_over_margin"]:
            rows.append((f"{a_['nota']:,}", "NOTA के वोट", f"जीत के अंतर {m:,} से ज़्यादा", None))
        else:
            rows.append((f"{m:,}", "जीत का अंतर (वोट)", f"कुल वोटों का {a_['margin_pct']:.1f}%", None))
        if len(rows) == 3 and rows[1][1] == "जीत का अंतर" and rows[2][1].startswith("जीत का अंतर"):
            rows = rows[:2]
        for i, (big, lab, sub, bar) in enumerate(rows):
            k = out_back((x - 0.5 - 0.9 * i) / 0.5)
            if k <= 0:
                continue
            yb = y0 + 66 + i * 127; sl = (1 - clamp01(k)) * 500
            d.rounded_rectangle([70 + sl, yb, 1010 + sl, yb + 116], 28, fill=CARD, outline=(70, 80, 150), width=3)
            text(d, 100 + sl, yb + 22, big, fit_size(d, big, 60, 320, 36), GOLD, stroke=2)
            text(d, 450 + sl, yb + 18, lab, fit_size(d, lab, 30, 540, 22), INK)
            text(d, 450 + sl, yb + 64, sub, fit_size(d, sub, 26, 540, 20, False), MUTED, bold=False)
            if bar is not None:
                d.rounded_rectangle([100 + sl, yb + 98, 420 + sl, yb + 108], 5, fill=(50, 56, 100))
                d.rounded_rectangle([100 + sl, yb + 98, 100 + sl + 320 * bar / 100 * in_out((x - 1.0) / 1.2), yb + 108], 5, fill=GOLD)
                d.line([100 + sl + 160, yb + 94, 100 + sl + 160, yb + 112], fill=INK, width=2)

    def p_scrutiny(self, d, x):
        y0 = self.box(d, x, (230, 90, 70))
        text(d, 80, y0 + 14, "इस सीट पर सीधे सवाल", 36, GOLD)
        cols = {"red": (230, 60, 60), "amber": (255, 170, 40), "green": (70, 190, 110)}
        for i, fd in enumerate(self.a["finds"]):
            k = out_back((x - 0.5 - 1.0 * i) / 0.5)
            if k <= 0:
                continue
            yb = y0 + 68 + i * 128; sl = (1 - clamp01(k)) * 500
            c = cols[fd["tone"]]
            d.rounded_rectangle([70 + sl, yb, 1010 + sl, yb + 118], 28, fill=CARD, outline=c, width=4)
            d.ellipse([95 + sl, yb + 38, 137 + sl, yb + 80], fill=c)
            text(d, 116 + sl, yb + 40, "!" if fd["tone"] != "green" else "✓" if False else "+", 34, BG1, "m")
            text(d, 160 + sl, yb + 12, fd["head"], fit_size(d, fd["head"], 31, 820, 22), INK)
            text(d, 160 + sl, yb + 62, fd["sub"], fit_size(d, fd["sub"], 25, 820, 18, False), MUTED, bold=False)

    def p_wealth(self, d, x):
        y0 = self.box(d, x)
        ws = self.a["wealth_story"]
        hd = f"{NA.title(ws['name'])} ({ws['party']}) — 2022 के विजेता"
        text(d, 80, y0 + 14, hd, fit_size(d, hd, 36, 900, 26), GOLD)
        pts = ws["points"]; mx = max(v for _, v in pts)
        for i, (y_, v) in enumerate(pts):
            a = in_out((x - 0.6 - 0.6 * i) / 1.2)
            y = y0 + 80 + i * 92
            text(d, 80, y + 8, str(y_), 40, MUTED)
            d.rounded_rectangle([210, y, 1000, y + 64], 24, fill=(44, 50, 94))
            d.rounded_rectangle([210, y, 210 + max(24, 790 * v / mx * a), y + 64], 24, fill=party_col(ws["party"]), outline=INK, width=2)
            if a > 0.3:
                vv = v * a
                text(d, 235, y + 10, f"₹{vv / 1e7:.2f} करोड़" if v >= 1e7 else f"₹{vv / 1e5:.1f} लाख", 34, INK, stroke=2)
        b = out_back((x - 2.3) / 0.5)
        if b > 0:
            cx = 540
            d.rounded_rectangle([140, y0 + 350, 940, y0 + 410], 30, fill=(70, 44, 150), outline=GOLD, width=3)
            text(d, cx, y0 + 354, f"{ws['growth']:.1f} गुना  •  +₹{ws['delta'] / 1e7:.1f} करोड़", 38, INK, "m", stroke=2, alpha=clamp01(b))
        text(d, 540, y0 + 424, "घोषित शपथपत्र के आँकड़े — किसी गड़बड़ी का दावा नहीं", 22, MUTED, "m", bold=False, alpha=out_cubic((x - 3.0) / 0.5))

    def p_cases(self, d, x):
        y0 = self.box(d, x)
        text(d, 80, y0 + 14, "घोषित आपराधिक मामले", 36, GOLD)
        miss_any = False
        for i, o in enumerate(self.top.itertuples()):
            a = out_cubic((x - 0.5 - 0.3 * i) / 0.5)
            y = y0 + 58 + i * 74
            miss = NA.nan(o.criminal_cases); miss_any |= miss
            c = 0 if miss else int(o.criminal_cases)
            d.rounded_rectangle([80, y, 1000, y + 66], 26, fill=CARD)
            nm = NA.title(o.candidate)
            text(d, 105, y + 3, nm, fit_size(d, nm, 28, 600, 22, False), INK, bold=False)
            text(d, 105, y + 37, str(o.party), 24, party_col(o.party))
            col = (110, 115, 140) if miss else ((230, 60, 60) if c else (70, 190, 110))
            d.ellipse([885, y + 4, 947, y + 62], fill=col)
            s_ = "?" if miss else str(int(c * a)) if c else "0"
            text(d, 916, y + 8, s_, 38, INK, "m")
        pf = self.a.get("prof")
        parts = []
        if pf is not None and PR.nz(pf.cases_total) and pf.cases_total > 0:
            if pf.cases_charges_framed > 0: parts.append(f"विजेता: {int(pf.cases_total)} में से {int(pf.cases_charges_framed)} मामलों में आरोप तय")
            ks = PR.key_sections(pf)
            if ks: parts.append("धाराएँ: " + ", ".join(f"{h} ({s_})" for s_, h in ks))
            if pf.cases_convicted > 0: parts.append(f"दोषसिद्ध {int(pf.cases_convicted)}")
        if parts:
            ln = "  •  ".join(parts)
            text(d, 540, y0 + 358, ln, fit_size(d, ln, 26, 930, 18), (255, 170, 110), "m", alpha=out_cubic((x - 1.8) / 0.5))
        pct = next(sc_["pct"] for sc_ in self.scenes if sc_["key"] == "cases")
        text(d, 540, y0 + 396, f"2022 में UP के {pct}% विजेताओं ने मामले घोषित किए", 28, GOLD, "m", alpha=out_cubic((x - 2.4) / 0.5))
        text(d, 540, y0 + 432, "घोषित व लंबित मामले — दोषसिद्ध नहीं" + ("  •  ? = डेटा नहीं" if miss_any else ""), 22, MUTED, "m", bold=False)


    def p_demo(self, d, x):
        y0 = self.box(d, x)
        dm = self.f["demo"]
        text(d, 80, y0 + 14, f"{self.f['district']} ज़िला • जनगणना 2011", fit_size(d, f"{self.f['district']} ज़िला • जनगणना 2011", 36, 900), GOLD)
        a = in_out((x - 0.6) / 1.5)
        bx, bw, by = 80, 920, y0 + 80
        segs = [("हिंदू", dm.hindu_pct, (255, 140, 40)), ("मुस्लिम", dm.muslim_pct, (40, 170, 110)), ("अन्य", dm.other_pct, (140, 145, 170))]
        cx = bx
        for nm, pct, col in segs:
            w = bw * pct / 100 * a
            d.rectangle([cx, by, cx + w, by + 64], fill=col); cx += w
        for j, (nm, pct, col) in enumerate(segs):
            lx = 80 + j * 310
            d.ellipse([lx, by + 90, lx + 26, by + 116], fill=col)
            text(d, lx + 38, by + 82, f"{nm} {pct * a:.1f}%", 34, INK)
        b = in_out((x - 2.2) / 1.4)
        text(d, 80, y0 + 238, "अनुसूचित वर्ग (सभी धर्मों में)", 28, MUTED, bold=False)
        for j, (nm, pct, col) in enumerate([("SC", dm.sc_pct, (130, 120, 255)), ("ST", dm.st_pct, (235, 195, 60))]):
            y = y0 + 280 + j * 70
            text(d, 80, y, nm, 40, INK)
            L = 640 * min(pct, 40) / 40 * b
            d.rounded_rectangle([190, y + 8, 190 + max(14, L), y + 48], 20, fill=col)
            text(d, 210 + L, y + 6, f"{pct * b:.1f}%", 32, INK)
        note = "ये ज़िले के आँकड़े हैं — विधानसभा सीट के नहीं" + (" • नया ज़िला: मूल ज़िले का डेटा" if dm.approx_parent else "")
        text(d, 540, y0 + 424, note, 24, GOLD, "m", bold=False, alpha=out_cubic((x - 3.4) / 0.5))

    def p_cta(self, d, x):
        y0 = self.box(d, x, GOLD)
        for i, ln in enumerate(wrap(d, "2027 में यहाँ कौन जीतेगा?", 58, 900)[:2]):
            text(d, 540, y0 + 22 + i * 72, ln, 58, INK, "m", stroke=2, alpha=out_cubic((x - 0.2 - 0.2 * i) / 0.4))
        items = list(self.a["poll"]) + ["कोई और"]
        ws = [tw(d, t, 40) + 56 for t in items]
        tot = sum(ws) + 24 * (len(ws) - 1); cx = 540 - tot / 2
        for i, (t, w) in enumerate(zip(items, ws)):
            k = out_back((x - 1.0 - 0.25 * i) / 0.4)
            if k > 0:
                col = party_col(t) if i < len(items) - 1 else (90, 96, 140)
                yy = y0 + 118 - (1 - clamp01(k)) * 40
                d.rounded_rectangle([cx, yy, cx + w, yy + 74], 37, fill=col, outline=INK, width=3)
                text(d, cx + w / 2, yy + 12, t, 40, INK, "m", stroke=2, alpha=clamp01(k))
            cx += w + 24
        pulse = 0.65 + 0.35 * math.sin(x * 7)
        d.rounded_rectangle([110, y0 + 222, 970, y0 + 288], 33, fill=mix((70, 40, 160), (20, 26, 56), pulse))
        text(d, 540, y0 + 230, "कमेंट में अपनी पसंद लिखिए", 38, INK, "m", alpha=out_cubic((x - 2.0) / 0.4))
        text(d, 540, y0 + 316, "इस सीट वाले दोस्त को टैग करें", 38, GOLD, "m", alpha=out_cubic((x - 2.8) / 0.4))
        text(d, 540, y0 + 376, "रोज़ एक नई सीट • फॉलो करें • शेयर करें", 32, MUTED, "m", alpha=out_cubic((x - 3.6) / 0.4))

    def labels(self, d, cam, alpha, sc):
        seats = self.dist_seats if sc == "demo" else [self.n]
        for k in seats:
            if cam[2] < 330 or alpha[k] < 0.5 or not seat_visible(GEO, k, cam):
                continue
            cx, cy = project_pt(*GEO.cent[k], cam)
            if not (VY + 10 < cy < VY + VH - 10):
                continue
            d.ellipse([cx - 19, cy - 19, cx + 19, cy + 19], fill=(14, 18, 40), outline=INK, width=2)
            text(d, cx, cy - 15, str(k), 22 if k < 100 else 19, INK, "m")

    def frame(self, t):
        im = background().copy()
        cam = self.camera(t); alpha, emph = self.alphas(t); sc = self.scene_at(t); x = t - self.starts[sc]
        wipe = clamp01(t / 1.5)
        so = (1.0 - clamp01((cam[2] - FULL[2]) / (FULL[2] * 0.6))) if cam[2] < FULL[2] * 1.6 else 0.0
        paste_map(im, draw_map(GEO, cam, SEAT_COL, alpha, emph, state_outline=so * 0.8, wipe=wipe))
        d = ImageDraw.Draw(im)
        self.labels(d, cam, alpha, sc)
        self.header(d, t, sc)
        getattr(self, "p_" + sc)(d, t if sc == "hook" else x)
        if sc == "result" and x >= 2.2:
            draw_confetti(d, x - 2.2, origin=(540, 1000), n=60)
        if sc == "cta" and cam[2] < 600:  # tease: pulse ring on the current seat while zooming out
            px, py = project_pt(*GEO.cent[self.n], cam)
            r = 14 + 22 * ((t * 1.4) % 1.0)
            d.ellipse([px - r, py - r, px + r, py + r], outline=GOLD, width=3)
        return im

    # ---------- outputs ----------
    def srt_and_script(self):
        def ts(s):
            h, r = divmod(s, 3600); m, r = divmod(r, 60)
            return f"{int(h):02d}:{int(m):02d}:{int(r):02d},{int((r % 1) * 1000):03d}"
        srt, script, i = [], [f"सीट {self.n}: {self.f['name']} ({self.f['district']}) — वॉइसओवर स्क्रिप्ट\n"], 1
        for s in self.scenes:
            k = s["key"]; t0, d0 = self.starts[k], self.dur[k]
            script.append(f"[{t0:5.1f}s – {t0 + d0:5.1f}s] ({k})\n{s['text']}\n")
            parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", s["text"]) if p.strip()]
            span = max(1.0, d0 - 1.0); total = sum(len(p) for p in parts); cur = t0 + 0.3
            for p in parts:
                dd = span * len(p) / total
                srt.append(f"{i}\n{ts(cur)} --> {ts(cur + dd - 0.05)}\n{p}\n"); i += 1; cur += dd
        return "\n".join(srt), "\n".join(script)

    def caption(self):
        import captions
        f = self.f
        body = (f"{self.hook_text}\n\n{f['name']} ({f['district']}) — 2022 में कौन जीता? 2012, 2017, 2022 का पूरा हिसाब, वोटों का गणित और घोषित मामले.\n\n"
                f"👇 कमेंट में बताइए: 2027 में यहाँ कौन जीतेगा? {' / '.join(self.a['poll'])} / कोई और\nइस सीट वाले दोस्त को टैग करें!\n\n"
                "स्रोत: चुनाव परिणाम — TCPD Lok Dhaba (UP Assembly 2012, 2017, 2022); उम्मीदवार शपथपत्र — ADR/MyNeta (घोषित मामले, दोषसिद्धि नहीं). "
                "नक्शा: DataMeet/ECI (CC BY 2.5 IN).")
        return captions.rewrite(body, [f["name"], f["district"].title()]) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("seat", type=int)
    ap.add_argument("--still", type=float)
    ap.add_argument("--audio-dir")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    r = SeatReel(a.seat, a.audio_dir)
    (ROOT / "out").mkdir(exist_ok=True)
    base = ROOT / "out" / f"seat{a.seat:03d}_{re.sub(r'[^a-z0-9]+', '_', r.f['name'].lower()).strip('_')}{('_' + a.tag) if a.tag else ''}"
    srt, script = r.srt_and_script()
    pathlib.Path(f"{base}_subs.srt").write_text(srt, encoding="utf-8")
    pathlib.Path(f"{base}_script.txt").write_text(script, encoding="utf-8")
    pathlib.Path(f"{base}_caption.txt").write_text(r.caption(), encoding="utf-8")
    if a.still is not None:
        r.frame(a.still).save(f"{base}_still_{a.still:05.1f}.png"); print("saved", f"{base}_still_{a.still:05.1f}.png", f"(total {r.total:.1f}s)"); return
    wav = f"{base}.wav"
    voice = [(r.starts[k] + 0.35, load_clip(p)) for k, p in r.voice_files.items()]
    build_audio(r.total, r.events, wav, voice)
    n = int(r.total * FPS)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-i", wav, "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
                           "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", f"{base}.mp4"], stdin=subprocess.PIPE)
    for i in range(n):
        ff.stdin.write(r.frame(i / FPS).tobytes())
    ff.stdin.close(); ff.wait()
    pathlib.Path(wav).unlink(missing_ok=True)
    print("wrote", f"{base}.mp4", f"({r.total:.1f}s, voiceover clips: {len(r.voice_files)}/{len(r.scenes)})")


if __name__ == "__main__":
    main()
