"""Extend winner portraits: a 2012/2017 winner who ALSO stood in 2022 (any seat, winner or not) has a MyNeta/ADR 2022 affidavit photo.
Match is conservative: normalised name similarity >= 0.95, at least two name tokens, and the 2022 candidacy is in the same district as the earlier win.
Writes assets/winners/{year}/{seat:03d}.jpg (+ extra_manifest.csv with the matched candidate for audit). Needs MyNeta listing cache."""
import csv, difflib, html, io, pathlib, re, sys
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from PIL import Image
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fetch_photos as FP
import winner_photos as WP

ROOT = FP.ROOT; OUT = FP.OUT
M = pd.read_csv(ROOT / "data" / "master_candidates.csv")


def listing_all():
    out = []
    for f in FP.CACHE.glob("UttarPradesh2022_*.html"):
        if f.name.endswith("winners.html"): continue
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", f.read_text(errors="ignore"), flags=re.S):
            if "candidate_id=" in tr:
                cid = re.search(r"candidate_id=(\d+)", tr).group(1)
                cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S)]
                if len(cells) >= 3: out.append((cid, cells[1].replace("Winner", "").strip(), cells[2]))
    return out


def plan(years=(2017, 2012)):
    cands = listing_all()
    m22 = M[M.year == 2022]
    jobs, audit = [], []
    for y in years:
        for r in WP.R[WP.R.year == y].itertuples():
            if WP.photo_path(y, r.seat_no) is not None: continue
            dist = M[(M.year == y) & (M.seat_no == r.seat_no)].district.iloc[0]
            nm = " ".join(sorted(FP.norm(r.winner)))
            if len(nm.split()) < 2: continue
            best = None
            for cid, name, party in cands:
                k = " ".join(sorted(FP.norm(name)))
                s = difflib.SequenceMatcher(None, nm, k).ratio()
                if s >= 0.95 and best is None or (best and s > best[0]): 
                    if s >= 0.95: best = (s, cid, name, party)
            if not best: continue
            # same-district corroboration via master 2022 rows
            rows = m22[m22.candidate.map(lambda c: " ".join(sorted(FP.norm(c)))) == " ".join(sorted(FP.norm(best[2])))]
            if not len(rows) or dist not in set(rows.district): continue
            jobs.append((y, r.seat_no, best[1])); audit.append((y, r.seat_no, r.winner, r.winner_party, best[1], best[2], best[3], round(best[0], 3), dist))
    return jobs, audit


def fetch(job):
    year, sn, cid = job
    dst = OUT / str(year) / f"{sn:03d}.jpg"
    if dst.exists(): return (year, sn, cid, "ok")
    page = FP.get(f"https://www.myneta.info/{FP.SLUG[2022]}/candidate.php?candidate_id={cid}")
    if not page: return (year, sn, cid, "page_fail")
    m = re.search(r"<img src=(https?://[^ >]*images_candidate/[^ >]*\.(?:jpg|jpeg|png))", page.decode("utf-8", "ignore"), re.I)
    if not m: return (year, sn, cid, "no_photo")
    b = FP.get(m.group(1).replace("https://myneta.info", "https://www.myneta.info"))
    if not b: return (year, sn, cid, "img_fail")
    try:
        im = Image.open(io.BytesIO(b)).convert("RGB"); im.thumbnail((360, 480)); dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, quality=85); return (year, sn, cid, "ok")
    except Exception:
        return (year, sn, cid, "bad_image")


if __name__ == "__main__":
    jobs, audit = plan()
    print("matches:", len(jobs), {y: sum(j[0] == y for j in jobs) for y in (2012, 2017)})
    if "--dry" in sys.argv:
        for a in audit[:60]: print(a)
        sys.exit()
    with ThreadPoolExecutor(4) as ex: res = list(ex.map(fetch, jobs))
    from collections import Counter
    print(Counter((r[0], r[3]) for r in res))
    with open(OUT / "extra_manifest.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["year", "seat_no", "winner", "winner_party", "matched_2022_candidate_id", "matched_2022_name", "matched_2022_party", "similarity", "district"]); w.writerows(audit)
