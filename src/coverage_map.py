"""Coverage map of the daily UP quiz episodes: which districts are published / next, drawn on the 403-seat map.
Usage: python3 src/coverage_map.py OUTDIR  -> coverage_zoom.png, coverage_full.png"""
import csv, pathlib, re, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from reel_lib import *  # noqa

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROWS = list(csv.DictReader(open(ROOT / "schedule" / "schedule.csv", encoding="utf-8")))
NEXT_DATE = sys.argv[2] if len(sys.argv) > 2 else None
COL = {"Western UP": (70, 170, 255), "Braj and the upper Doab": (255, 150, 40)}
NEXTC = (255, 215, 70)


def groups():
    g = {}
    for r in ROWS:
        if r["status"] == "published": st = "done"
        elif r["date"] == NEXT_DATE: st = "next"
        else: continue
        name = re.sub(r"\s*\(\d/\d\)", "", r["episode"]); key = (st, r["region"], name)
        e = g.setdefault(key, {"seats": [], "tickets": []})
        e["seats"] += [int(x) for x in r["seat_nos"].split(",")]; e["tickets"].append(r["ticket"])
    return g


def build(cam, labels, path, geo):
    G = groups()
    col = {n: (44, 50, 84) for n in range(1, 404)}; a = np.full(404, 0.55)
    for (st, reg, name), e in G.items():
        for n in e["seats"]:
            col[n] = COL.get(reg, GOLD) if st == "done" else NEXTC; a[n] = 1.0
    im = background().copy(); d = ImageDraw.Draw(im)
    paste_map(im, draw_map(geo, cam, col, a, [], state_outline=0.8)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([50, 52, 126, 128], 18, fill=(250, 250, 250)); text(d, 88, 56, "व", 60, (30, 20, 20), "m"); text(d, 146, 56, "VOTENAMA", 44, INK)
    text(d, 540, 160, "UP Quiz Episodes: Areas Covered", 56, GOLD, "m", stroke=3)
    done = sorted({n for (st, _, _), e in G.items() if st == "done" for n in e["seats"]}); nxt = sorted({n for (st, _, _), e in G.items() if st == "next" for n in e["seats"]})
    text(d, 540, 238, f"{len(done)} of 403 seats published  •  {round(len(done) * 100 / 403)}%  •  18 episodes (VN-001 to VN-018)", 28, MUTED, "m", bold=False)
    items = sorted(G.items(), key=lambda kv: min(kv[1]["tickets"]))
    for i, ((st, reg, name), e) in enumerate(items, 1):
        if labels:
            xs = [geo.cent[n][0] for n in e["seats"]]; ys = [geo.cent[n][1] for n in e["seats"]]
            x, y = project_pt(sum(xs) / len(xs), sum(ys) / len(ys), cam)
            d.ellipse([x - 19, y - 19, x + 19, y + 19], fill=(20, 24, 50), outline=INK, width=3); text(d, x, y - 15, str(i), 26, INK, "m")
    # legend + list
    y0 = 1130 if labels else 1130
    d.rounded_rectangle([50, y0 - 20, 1030, 1880], 36, fill=(20, 26, 56), outline=(60, 70, 130), width=3)
    ly = y0
    for c, t in ((COL["Western UP"], "Western UP (published)"), (COL["Braj and the upper Doab"], "Braj & upper Doab (published)"), (NEXTC, "Next: 30 Dec"), ((44, 50, 84), "Not covered yet")):
        d.rounded_rectangle([80, ly + 6, 112, ly + 34], 8, fill=c); text(d, 126, ly, t, 28, INK, bold=False); ly += 40
    ly += 14; colx = [70, 560]; rowh = 36; row = 0
    for i, ((st, reg, name), e) in enumerate(items, 1):
        x = colx[0] if row < 8 else colx[1]; yy = ly + (row % 8) * rowh * 1.55 if False else ly + (row % 8) * 58
        c = COL.get(reg, GOLD) if st == "done" else NEXTC
        d.ellipse([x, yy + 4, x + 34, yy + 38], fill=c); text(d, x + 17, yy + 5, str(i), 24, (20, 20, 30), "m")
        nm = name + (" (rest)" if st == "next" and any(k[0] == "done" and k[2] == name for k in G) else "")
        text(d, x + 48, yy, f"{nm} — {len(e['seats'])} seats", 28, INK)
        text(d, x + 48, yy + 30, ", ".join(t.replace("VN-0", "VN-") for t in sorted(e["tickets"])) + (" • next" if st == "next" else ""), 18, MUTED, bold=False)
        row += 1
    im.save(path); print("saved", path)


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); geo = Geo()
    G = groups(); allseats = [n for e in G.values() for n in e["seats"]]
    build(cam_for(geo.bounds(allseats), fill=0.86, smax=900), True, out / "coverage_zoom.png", geo)
    build(cam_for(geo.bounds(range(1, 404)), fill=0.95, smax=500), False, out / "coverage_full.png", geo)
