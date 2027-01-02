"""Daily VoteNama job helper.  Renders ONLY the reels due on a given day (nothing is rendered in advance).
  python3 src/daily_run.py render [--date YYYY-MM-DD]   render that day's episodes (Sarvam voice) -> videos/epNNN.mp4, prints JSON
  python3 src/daily_run.py mark VN-001 --status fb_scheduled --fb 123 --ig 456 [--note ...]
  python3 src/daily_run.py clean                         delete videos of tickets already published on both platforms
State of record: schedule/schedule.csv (+ .json) for the 403-seat run (VN-xxx) and schedule/close_margin.csv (+ .json) for the
10-day 'कांटे की टक्कर' series (CM-xxx, rendered by src/close_series.py -> videos/cmNN.mp4). Both are handled by every command."""
import argparse, csv, datetime as dt, json, pathlib, re, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

ROOT = pathlib.Path(__file__).resolve().parent.parent
CSV = ROOT / "schedule" / "schedule.csv"
CSV_CLOSE = ROOT / "schedule" / "close_margin.csv"
SCHEDULES = {"VN": CSV, "CM": CSV_CLOSE}
REPO = "indreshmishra2005-cloud/votenama-reels"
LAUNCH = dt.date(2026, 12, 19)   # preview reel (Nakur) went out on 19 Dec; "दिन 1" = 20 Dec
REGION_HI = {"Western UP": "पश्चिमी यूपी", "Braj and the upper Doab": "ब्रज और ऊपरी दोआब", "Rohilkhand and Moradabad": "रुहेलखंड और मुरादाबाद",
             "Kanpur and the central Doab": "कानपुर और मध्य दोआब", "Bundelkhand": "बुंदेलखंड", "Prayagraj and the lower Doab": "प्रयागराज और निचला दोआब",
             "Awadh and Lucknow": "अवध और लखनऊ", "Devipatan and Basti": "देवीपाटन और बस्ती", "Gorakhpur and eastern UP": "गोरखपुर और पूर्वी यूपी",
             "Kashi and Vindhya": "काशी और विंध्य"}


def load(path=CSV):
    with open(path, encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f); return r.fieldnames, list(r)


def save(fields, rows, path=CSV):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    js = pathlib.Path(path).with_suffix(".json")
    if js.exists():
        old = {r["ticket"]: r for r in json.loads(js.read_text())}
        for r in rows:
            o = old.get(r["ticket"], {})
            for k in ("status", "video_file", "fb_post_id", "ig_media_id", "yt_id", "updated", "notes"):
                o[k] = r.get(k, "")
        js.write_text(json.dumps(list(old.values()), ensure_ascii=False, indent=1), encoding="utf-8")


def today_ist():
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).date().isoformat()


def cmd_render(a):
    fields, rows = load()
    due = [r for r in rows if r["date"] == (a.date or today_ist())]
    (ROOT / "videos").mkdir(exist_ok=True)
    out = []
    for r in due:
        ep = int(r["ticket"][3:]); vf = ROOT / "videos" / f"ep{ep:03d}.mp4"
        if not vf.exists() or a.force:
            work = ROOT / "work"; [p.unlink() for p in work.glob(f"ep{ep:03d}_*")] if work.exists() else None
            subprocess.run([sys.executable, str(ROOT / "src" / "render_episode.py"), str(ep), "--out", str(work)], check=True,
                           env={**__import__("os").environ, "OMP_NUM_THREADS": "2"})
            m = next(work.glob(f"ep{ep:03d}_*.mp4"))
            day = (dt.date.fromisoformat(r["date"]) - LAUNCH).days
            import narration as NA, tts as _tts
            first = int(re.split(r"[,; ]+", r["seat_nos"].strip())[0])
            dname = NA.SM[NA.SM.seat_no == first].iloc[0].district
            import district_card as DC
            subprocess.run([sys.executable, str(ROOT / "src" / "with_intro.py"), str(m), str(vf), "--day", str(day),
                            "--topic", f"{r['episode']} • {REGION_HI.get(r['region'], r['region'])}",
                            "--district", dname, "--dist-idx", str(DC.ORDER.index(dname) + 1)], check=True)
            [p.unlink() for p in work.glob(f"ep{ep:03d}_*")]
            # (owner, 21 Dec: the separate X-Ray card looked like an add-on -> district info now lives inside the series intro; male voice)
        r["video_file"] = f"videos/{vf.name}"
        if r["status"] in ("", "planned"): r["status"] = "rendered"
        r["updated"] = today_ist()
        out.append({"ticket": r["ticket"], "episode": ep, "name": r["episode"], "date": r["date"], "publish_time_ist": r["publish_time_ist"], "title": r["title"],
                    "status": r["status"], "video_url": f"https://raw.githubusercontent.com/{REPO}/main/videos/{vf.name}",
                    "caption": __import__("captions").check(r["description"])})
    save(fields, rows)
    out += render_close(a)
    print(json.dumps(out, ensure_ascii=False, indent=1))


def render_close(a):
    """Render the 'कांटे की टक्कर' reel due that day (CM-xxx -> videos/cmNN.mp4). Hook-first format: no series intro is prepended."""
    if not CSV_CLOSE.exists(): return []
    fields, rows = load(CSV_CLOSE)
    out = []
    for r in [r for r in rows if r["date"] == (a.date or today_ist())]:
        day = int(r["ticket"][3:]); vf = ROOT / "videos" / f"cm{day:02d}.mp4"
        if not vf.exists() or a.force:
            work = ROOT / "work"; work.mkdir(exist_ok=True); [p.unlink() for p in work.glob(f"cm{day:02d}_*")]
            subprocess.run([sys.executable, str(ROOT / "src" / "close_series.py"), str(day), "--out", str(work)], check=True,
                           env={**__import__("os").environ, "OMP_NUM_THREADS": "2"})
            next(work.glob(f"cm{day:02d}_*.mp4")).replace(vf)
            [p.unlink() for p in work.glob(f"cm{day:02d}_*")]
        r["video_file"] = f"videos/{vf.name}"
        if r["status"] in ("", "planned"): r["status"] = "rendered"
        r["updated"] = today_ist()
        out.append({"ticket": r["ticket"], "series": "close_margin", "rank": int(r["rank"]), "name": f"#{r['rank']} {r['seat']} ({r['district']})",
                    "date": r["date"], "publish_time_ist": r["publish_time_ist"], "title": r["title"], "status": r["status"],
                    "video_url": f"https://raw.githubusercontent.com/{REPO}/main/videos/{vf.name}", "caption": __import__("captions").check(r["description"])})
    save(fields, rows, CSV_CLOSE)
    return out


def cmd_mark(a):
    path = SCHEDULES.get(a.ticket[:2], CSV)
    fields, rows = load(path)
    r = next(x for x in rows if x["ticket"] == a.ticket)
    for k, v in (("status", a.status), ("fb_post_id", a.fb), ("ig_media_id", a.ig), ("notes", a.note)):
        if v: r[k] = v
    r["updated"] = today_ist(); save(fields, rows, path); print("ok", r["ticket"], r["status"])


def cmd_clean(a):
    n = 0
    for path in SCHEDULES.values():
        if not path.exists(): continue
        fields, rows = load(path)
        for r in rows:
            f = ROOT / r["video_file"] if r["video_file"] else None
            if f and f.exists() and r["status"] == "published" and r["date"] < today_ist():
                f.unlink(); n += 1
    print("removed", n)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="c", required=True)
    p = sub.add_parser("render"); p.add_argument("--date"); p.add_argument("--force", action="store_true"); p.set_defaults(f=cmd_render)
    p = sub.add_parser("mark"); p.add_argument("ticket"); p.add_argument("--status"); p.add_argument("--fb"); p.add_argument("--ig"); p.add_argument("--note"); p.set_defaults(f=cmd_mark)
    p = sub.add_parser("clean"); p.set_defaults(f=cmd_clean)
    a = ap.parse_args(); a.f(a)
