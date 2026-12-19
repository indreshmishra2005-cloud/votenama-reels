"""Render episodes in parallel (resumable) and write out/schedule.csv.
Usage: python3 src/render_all_episodes.py [--from 1] [--to 108] [--workers 3]
"""
import argparse, csv, json, pathlib, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
ROOT = pathlib.Path(__file__).resolve().parent.parent
EPS = json.loads((ROOT / "data" / "episodes.json").read_text())
ap = argparse.ArgumentParser(); ap.add_argument("--from", dest="a", type=int, default=1); ap.add_argument("--to", type=int, default=108); ap.add_argument("--workers", type=int, default=3)
o = ap.parse_args()
def base(e): return ROOT / "out" / f"ep{e['ep']:03d}_{re.sub(r'[^a-z0-9]+', '_', e['title'].lower()).strip('_')}"
def run(e):
    if base(e).with_suffix(".mp4").exists():
        return e["ep"], "skip"
    r = subprocess.run([sys.executable, "-I", str(ROOT / "src" / "render_episode.py"), str(e["ep"])], capture_output=True, text=True)
    return e["ep"], "ok" if r.returncode == 0 else "FAIL " + r.stderr[-300:]
todo = [e for e in EPS if o.a <= e["ep"] <= o.to]
with ThreadPoolExecutor(o.workers) as ex:
    for ep, st in ex.map(run, todo):
        print(ep, st, flush=True)
with open(ROOT / "out" / "schedule.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["episode", "post_date", "time_ist", "title", "seats", "video", "caption"])
    for e in EPS:
        b = base(e)
        w.writerow([e["ep"], e["date"], "19:30", e["title"], len(e["seats"]), b.with_suffix(".mp4").name, f"{b.name}_caption.txt"])
print("schedule written")
