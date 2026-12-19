"""Parse plan/VoteNama_Plan.md into schedule/schedule.csv + schedule/schedule.json (one ticket per day)."""
import argparse, csv, datetime as dt, json, pathlib, re

ap = argparse.ArgumentParser(); ap.add_argument("--per-day", type=int, default=2); ap.add_argument("--start", default="2026-12-21")
args = ap.parse_args()
SLOTS = {1: ["19:30"], 2: ["13:00", "19:30"], 3: ["09:00", "13:00", "19:30"], 4: ["08:00", "12:00", "16:00", "19:30"]}[args.per_day]

ROOT = pathlib.Path(__file__).resolve().parent.parent
txt = (ROOT / "plan" / "VoteNama_Plan.md").read_text(encoding="utf-8")
region = ""
rows = []
blocks = re.split(r"(?m)^(?=## |### )", txt)
for b in blocks:
    if b.startswith("## ") and not b.startswith("###"):
        region = b.split("\n", 1)[0][3:].strip(); continue
    m = re.match(r"### (\d+) · (.+?) \| (\w{3}) (\d{1,2} \w{3} \d{4})", b)
    if not m:
        continue
    day = int(m.group(1)); date = dt.datetime.strptime(m.group(4), "%d %b %Y").date()
    g = lambda label: (re.search(r"\*\*" + label + r"\*\* • (.+)", b) or [None, ""])[1].strip()
    code = re.search(r"```text\n(.*?)```", b, re.S).group(1).strip()
    tags = re.findall(r"#\S+", code.splitlines()[-1])
    seats = re.findall(r"(?m)^(\d+) (.+?) • (.+?) • ([\d,]+|—|-)\s*$", b)
    nxt = (re.search(r"(?m)^(Next|Finale) • (.+)$", b) or [None, "", ""])[2]
    rows.append(dict(
        ticket=f"VN-{day:03d}", day=day, date=date.isoformat(), weekday=m.group(3), publish_time_ist="19:30", region=region, episode=m.group(2),
        title=g("Shorts title"), opening_line=g("Opening line"), reveal=g("Reveal"),
        seats="; ".join(f"{a} {b}" for a, b, _, _ in seats), seat_nos=",".join(a for a, *_ in seats),
        description=code, hashtags=" ".join(tags), next=nxt,
        status="planned", video_file="", fb_post_id="", ig_media_id="", yt_id="", updated="", notes=""))
rows.sort(key=lambda r: r["day"])
# keep tracking fields from the previous run
old = {}
prev = ROOT / "schedule" / "schedule.csv"
if prev.exists():
    old = {r["ticket"]: r for r in csv.DictReader(open(prev, encoding="utf-8-sig"))}
start = dt.date.fromisoformat(args.start)
for i, r in enumerate(rows):
    r["plan_date"] = r["date"]
    d = start + dt.timedelta(days=i // args.per_day)
    r["date"] = d.isoformat(); r["weekday"] = d.strftime("%a"); r["publish_time_ist"] = SLOTS[i % args.per_day]
    o = old.get(r["ticket"])
    if o:
        for k in ("status", "video_file", "fb_post_id", "ig_media_id", "yt_id", "updated", "notes"):
            r[k] = o.get(k, r[k])
(ROOT / "schedule").mkdir(exist_ok=True)
with open(ROOT / "schedule" / "schedule.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
(ROOT / "schedule" / "schedule.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
print(args.per_day, "posts/day;", len(rows), "tickets;", rows[0]["date"], "->", rows[-1]["date"])
print("days contiguous:", [r["day"] for r in rows] == list(range(1, len(rows) + 1)),
      "| dates contiguous:", all((dt.date.fromisoformat(b["date"]) - dt.date.fromisoformat(a["date"])).days == 1 for a, b in zip(rows, rows[1:])))
print("tickets w/o 5 hashtags:", [r["ticket"] for r in rows if len(r["hashtags"].split()) != 5], "| without seats:", [r["ticket"] for r in rows if not r["seat_nos"]][:5])
print("total seats:", sum(len(r["seat_nos"].split(",")) for r in rows))
