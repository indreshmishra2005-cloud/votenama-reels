"""Cache MyNeta candidate pages of every seat winner (2012, 2017, 2022) -> data/cache/cand/<year>_<id>.html (raw HTML, not committed).
Uses assets/winners/manifest.csv ids (matched by name+party). Polite: 3 workers."""
import csv, pathlib, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path("/home/user/up-election-reels/data/cache/cand"); OUT.mkdir(parents=True, exist_ok=True)
SLUG = {"2022": "UttarPradesh2022", "2017": "UttarPradesh2017", "2012": "up2012"}
UA = {"User-Agent": "Mozilla/5.0 (civic-data-research)"}

def one(r):
    f = OUT / f"{r['year']}_{r['myneta_candidate_id']}.html"
    if f.exists(): return 1
    for k in range(4):
        try:
            f.write_bytes(urllib.request.urlopen(urllib.request.Request(f"https://www.myneta.info/{SLUG[r['year']]}/candidate.php?candidate_id={r['myneta_candidate_id']}", headers=UA), timeout=40).read()); time.sleep(0.2); return 1
        except Exception: time.sleep(2 * (k + 1))
    return 0

rows = list(csv.DictReader(open(ROOT / "assets" / "winners" / "manifest.csv")))
with ThreadPoolExecutor(3) as ex: ok = sum(ex.map(one, rows))
print("cached", ok, "of", len(rows))
