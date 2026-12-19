"""Render a reel for every 2022 seat (by-elections excluded), 3 in parallel. Resumable: skips existing mp4s.
Usage: python3 src/render_all.py [--limit N]
"""
import argparse, pathlib, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
ROOT = pathlib.Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int); a = ap.parse_args()
df = pd.read_csv(ROOT / "data" / "myneta_candidates.csv")
seats = sorted(df[(df.year == 2022) & ~df.constituency.str.contains("BYE", case=False)].constituency.unique())[: a.limit]
def run(seat):
    out = ROOT / "out" / (re.sub(r"[^a-z0-9]+", "_", seat.lower()).strip("_") + "_2022.mp4")
    if out.exists(): return seat, "skip"
    r = subprocess.run([sys.executable, str(ROOT / "src" / "render_reel.py"), seat, "--year", "2022"], capture_output=True, text=True)
    return seat, "ok" if r.returncode == 0 else "FAIL " + r.stderr[-200:]
with ThreadPoolExecutor(3) as ex:
    for seat, st in ex.map(run, seats): print(st, seat, flush=True)
print(len(seats), "seats processed")
