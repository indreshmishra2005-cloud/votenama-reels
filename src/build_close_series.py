"""Build the 10-day 'कांटे की टक्कर' schedule from the official results: schedule/close_margin.csv (+ .json) and plan/Close_Margin_Series.md.
One ticket per day (CM-001 .. CM-010), rank counted down #10 -> #1 so the closest contest closes the series.
  python3 src/build_close_series.py [--start 2026-12-23] [--time 21:00]
Tracking fields (status, ids, notes) of an existing CSV are kept."""
import argparse, csv, datetime as dt, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import close_series as CS

ROOT = pathlib.Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser(); ap.add_argument("--start", default="2026-12-23"); ap.add_argument("--time", default="21:00")
a = ap.parse_args()
start = dt.date.fromisoformat(a.start)
KEEP = ("status", "video_file", "fb_post_id", "ig_media_id", "yt_id", "updated", "notes")
CSV = ROOT / "schedule" / "close_margin.csv"
old = {r["ticket"]: r for r in csv.DictReader(open(CSV, encoding="utf-8-sig"))} if CSV.exists() else {}

rows, plan = [], []
for day in range(1, CS.N_DAYS + 1):
    e = CS.episode(day); d = start + dt.timedelta(days=day - 1)
    cap = CS.caption(e)
    r = dict(ticket=f"CM-{day:03d}", day=day, rank=e["rank"], date=d.isoformat(), weekday=d.strftime("%a"), publish_time_ist=a.time,
             seat_no=e["n"], seat=e["seat"], district=e["district"].title(), margin=e["margin"], title=CS.shorts_title(e),
             opening_line=f"यूपी की 10 सबसे कांटे की टक्कर • #{e['rank']} • {e['district_hi']} ज़िला",
             reveal=f"{e['winner']} ({e['wparty']}) {e['wvotes']:,} vs {e['runner']} ({e['rparty']}) {e['rvotes']:,} = {e['margin']} votes; NOTA {e['nota']:,}",
             description=cap.strip(), hashtags=" ".join(t for t in cap.split() if t.startswith("#")),
             next=f"#{e['next_rank']} ({e['next_margin']:,} votes)" if e["next_rank"] else "",
             status="planned", video_file="", fb_post_id="", ig_media_id="", yt_id="", updated="", notes="")
    for k in KEEP:
        if r["ticket"] in old: r[k] = old[r["ticket"]].get(k, r[k])
    rows.append(r)
    top = e["cands"]
    plan.append(f"""### CM-{day:03d} · #{e['rank']} {e['seat']} ({e['district'].title()}, seat {e['n']}) | {d.strftime('%a %d %b %Y')} {a.time} IST

**Shorts title** • {CS.shorts_title(e)}
**Faces** • Yogi Adityanath (BJP), Akhilesh Yadav (SP), {e['third'][1]} ({e['third'][3]})
**Scoreboard (shown in this order, votes hidden until the count)** • """ + " • ".join(f"{top[i]['name']} ({top[i]['party']})" for i in e["order"]) + f"""
**Reveal** • {r['reveal']}
**Twists** • """ + " / ".join(f"{l1}: {l2}" for _, l1, l2 in e["twists"]) + f"""
**Tomorrow** • {r['next'] or 'series complete'}

```text
{cap.strip()}
```
""")

(ROOT / "schedule").mkdir(exist_ok=True)
with open(CSV, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
(ROOT / "schedule" / "close_margin.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

head = f"""# कांटे की टक्कर • यूपी की 10 सबसे करीबी सीटें (2022)
**10 days · one seat a day · {start.strftime('%d %b %Y')} to {(start + dt.timedelta(days=CS.N_DAYS - 1)).strftime('%d %b %Y')} · {a.time} IST**

A short mini-series next to the 403-seat run. Rank 1 is the smallest 2022 winning margin in the state; the series counts DOWN from #10 so
the closest contest is the finale (every episode ends with tomorrow's margin shown and the seat hidden, which is the hook to come back).
Renderer: `src/close_series.py DAY` · schedule: `schedule/close_margin.csv` · daily job: `python3 src/daily_run.py render` picks up both series.

## Why people stay (retention design)
- **0–4 s hook**: rank badge slams in, "1,000 से भी कम वोटों ने विधायक तय किया", heartbeat sound, a direct question.
- **Map**: colour-coded UP map zooms district → seat (the viewer locates home turf; the margin stays hidden: "???").
- **Faces**: Yogi, Akhilesh and the third force of that seat (RLD / BSP / INC leader, whichever party placed best after BJP/SP).
- **Blank scoreboard**: names + parties in a shuffled order, votes hidden, a 5-second countdown, "comment your guess". A "सुराग" strip
  shows the 2012 and 2017 winners (a real clue, not the answer).
- **Live count**: votes race up with lead changes and ticking, the lead card flips.
- **Reveal**: winner row lights up with the affidavit photo, "सिर्फ़ N वोट" stamp, confetti, "was your guess right?".
- **Did you know**: NOTA > margin (true for all ten), sitting MLA lost / survived, third party's spoiler votes, vote-share gap.
- **Teaser**: progress map of seats covered, tomorrow's margin shown, seat hidden, follow/share/tag.

Captions never name the winner (the reel is a guessing game); they carry the margin, the two parties, the NOTA line and tomorrow's teaser.

## The ten seats (2022 margins, official results)
| Day | Rank | Seat | District | Winner | Runner-up | Margin | NOTA |
|---|---|---|---|---|---|---:|---:|
"""
for day in range(1, CS.N_DAYS + 1):
    e = CS.episode(day)
    head += f"| {day} | #{e['rank']} | {e['n']} {e['seat']} | {e['district'].title()} | {e['winner']} ({e['wparty']}) | {e['runner']} ({e['rparty']}) | {e['margin']:,} | {e['nota']:,} |\n"
head += ("\nSource: TCPD Lok Dhaba, UP Assembly 2012/2017/2022 (no by-elections). Photos: Wikimedia Commons (leaders), MyNeta/ADR affidavits (winners).\n\n"
         "## Episodes\n\n")
(ROOT / "plan" / "Close_Margin_Series.md").write_text(head + "\n".join(plan), encoding="utf-8")
print(len(rows), "tickets;", rows[0]["date"], "->", rows[-1]["date"], "at", a.time, "IST")
