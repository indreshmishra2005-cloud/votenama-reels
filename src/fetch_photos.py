"""Fetch the winner's affidavit photo (MyNeta/ADR, from the ECI affidavit) for every seat and year -> assets/winners/YYYY/SSS.jpg + manifest.csv.
Resumable. Needs the cached MyNeta listing pages (data/cache, made by scrape_myneta.py)."""
import csv, difflib, html, pathlib, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from PIL import Image
import io

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = pathlib.Path("/home/user/up-election-reels/data/cache")
SLUG = {2022: "UttarPradesh2022", 2017: "UttarPradesh2017", 2012: "up2012"}
OUT = ROOT / "assets" / "winners"
UA = {"User-Agent": "Mozilla/5.0 (civic-data-research)"}
R = pd.read_csv(ROOT / "data" / "official" / "seat_results.csv", encoding="utf-8-sig")


def norm(s):
    return re.sub(r"[^a-z ]", "", re.sub(r"\b(dr|mr|shri|smt|mohd|mo|md)\b\.?", "", html.unescape(str(s)).lower())).split()


def sim(a, b):
    a, b = " ".join(sorted(norm(a))), " ".join(sorted(norm(b)))
    return difflib.SequenceMatcher(None, a, b).ratio()


def listing_winners(year):
    out = []
    for f in CACHE.glob(f"{SLUG[year]}_*.html"):
        if f.name.endswith("winners.html"): continue
        t = f.read_text(errors="ignore")
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, flags=re.S):
            if "Winner" in tr and "candidate_id=" in tr:
                cid = re.search(r"candidate_id=(\d+)", tr).group(1)
                cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S)]
                if len(cells) >= 3: out.append((cid, cells[1].replace("Winner", "").strip(), cells[2]))
    return out


def match(year):
    off = R[R.year == year]
    cand = []
    for cid, name, party in listing_winners(year):
        for r in off.itertuples():
            s = sim(name, r.winner) + (0.15 if str(r.winner_party).upper() == party.upper() else 0)
            if s > 0.85: cand.append((s, cid, r.seat_no))
    used_c, used_s, res = set(), set(), {}
    for s, cid, sn in sorted(cand, reverse=True):
        if cid in used_c or sn in used_s: continue
        used_c.add(cid); used_s.add(sn); res[sn] = cid
    return res


def get(url, tries=4):
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read()
        except Exception:
            time.sleep(1.5 * (k + 1))
    return None


def one(job):
    year, sn, cid = job
    dst = OUT / str(year) / f"{sn:03d}.jpg"
    if dst.exists(): return (year, sn, cid, "ok")
    page = get(f"https://www.myneta.info/{SLUG[year]}/candidate.php?candidate_id={cid}")
    if not page: return (year, sn, cid, "page_fail")
    m = re.search(r"<img src=(https?://[^ >]*images_candidate/[^ >]*\.(?:jpg|jpeg|png))", page.decode("utf-8", "ignore"), re.I)
    if not m: return (year, sn, cid, "no_photo")
    b = get(m.group(1).replace("https://myneta.info", "https://www.myneta.info"))
    if not b: return (year, sn, cid, "img_fail")
    try:
        im = Image.open(io.BytesIO(b)).convert("RGB"); im.thumbnail((360, 480)); dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, quality=85); return (year, sn, cid, "ok")
    except Exception:
        return (year, sn, cid, "bad_image")


if __name__ == "__main__":
    jobs = []
    for y in (2022, 2017, 2012):
        mm = match(y); print(y, "winners matched to MyNeta ids:", len(mm), "of 403", flush=True)
        jobs += [(y, sn, cid) for sn, cid in sorted(mm.items())]
    (OUT).mkdir(parents=True, exist_ok=True)
    res = []
    with ThreadPoolExecutor(4) as ex:
        for i, r in enumerate(ex.map(one, jobs)):
            res.append(r)
            if i % 100 == 0: print(i, len(jobs), flush=True)
    with open(OUT / "manifest.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["year", "seat_no", "myneta_candidate_id", "status"]); w.writerows(res)
    from collections import Counter
    print(Counter((r[0], r[3]) for r in res))
