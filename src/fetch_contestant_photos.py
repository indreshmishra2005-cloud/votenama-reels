"""Affidavit photos (MyNeta/ADR, from the ECI affidavits) for the top-3 contestants of the seats in a series, not only the winner.
Default: the ten 'कांटे की टक्कर' seats, 2022.   python3 src/fetch_contestant_photos.py [--seats 20,266,...] [--top 3]
Output: assets/contestants/2022/SSS_R.jpg (R = 1 winner, 2 runner-up, 3 third) + assets/contestants/manifest.csv.
Route: winner's MyNeta id (assets/winners/manifest.csv) -> their page links the constituency listing -> match the official
candidates by name + party -> each candidate page -> photo. Polite: sequential, small pauses, resumable (existing files are kept)."""
import argparse, csv, difflib, html, io, pathlib, re, sys, time, urllib.request
import pandas as pd
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "contestants"
SLUG = "UttarPradesh2022"
BASE = f"https://www.myneta.info/{SLUG}/"
UA = {"User-Agent": "Mozilla/5.0 (civic-data-research)"}
C = pd.read_csv(ROOT / "data" / "official" / "candidates.csv", encoding="utf-8-sig")
WIN = {int(r.seat_no): int(r.myneta_candidate_id) for r in pd.read_csv(ROOT / "assets" / "winners" / "manifest.csv").itertuples() if r.year == 2022}


def norm(s):
    return " ".join(sorted(re.sub(r"[^a-z ]", "", re.sub(r"\b(dr|mr|shri|smt|mohd|mo|md|adv)\b\.?", "", html.unescape(str(s)).lower())).split()))


def sim(a, b):
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


def get(url, tries=4):
    for k in range(tries):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read(); time.sleep(0.4); return b
        except Exception:
            time.sleep(1.5 * (k + 1))
    return None


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def listing(constituency_id):
    """[(candidate_id, name, party)] from the constituency page."""
    t = (get(f"{BASE}index.php?action=show_candidates&constituency_id={constituency_id}") or b"").decode("utf-8", "ignore")
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, flags=re.S):
        m = re.search(r"candidate_id=(\d+)", tr)
        if not m: continue
        cells = [clean(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S)]
        if len(cells) >= 3: out.append((m.group(1), cells[1].replace("Winner", "").strip(), cells[2]))
    return out


def photo(candidate_id, dst):
    page = get(f"{BASE}candidate.php?candidate_id={candidate_id}")
    if not page: return "page_fail"
    m = re.search(r"<img src=(https?://[^ >]*images_candidate/[^ >]*\.(?:jpg|jpeg|png))", page.decode("utf-8", "ignore"), re.I)
    if not m: return "no_photo"
    b = get(m.group(1).replace("https://myneta.info", "https://www.myneta.info"))
    if not b: return "img_fail"
    try:
        im = Image.open(io.BytesIO(b)).convert("RGB"); im.thumbnail((360, 480)); dst.parent.mkdir(parents=True, exist_ok=True); im.save(dst, quality=85)
        return "ok"
    except Exception:
        return "bad_image"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--seats"); ap.add_argument("--top", type=int, default=3)
    a = ap.parse_args()
    if a.seats:
        seats = [int(x) for x in a.seats.split(",")]
    else:
        import close_series as CS; seats = CS.RANKED
    rows = []
    mf = OUT / "manifest.csv"
    if mf.exists(): rows = [r for r in csv.DictReader(open(mf)) if int(r["seat_no"]) not in seats]
    for sn in seats:
        off = C[(C.year == 2022) & (C.seat_no == sn)].sort_values("votes", ascending=False).head(a.top)
        wpage = (get(f"{BASE}candidate.php?candidate_id={WIN[sn]}") or b"").decode("utf-8", "ignore")
        m = re.search(r"constituency_id=(\d+)", wpage)
        if not m: print(sn, "no constituency link"); continue
        lst = listing(m.group(1))
        for rank, r in enumerate(off.itertuples(), 1):
            dst = OUT / "2022" / f"{sn:03d}_{rank}.jpg"
            if rank == 1 and (ROOT / "assets" / "winners" / "2022" / f"{sn:03d}.jpg").exists() and not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True); dst.write_bytes((ROOT / "assets" / "winners" / "2022" / f"{sn:03d}.jpg").read_bytes())
            best = max(((sim(nm, r.candidate) + (0.15 if pt.upper() == str(r.party).upper() else 0), cid, nm) for cid, nm, pt in lst), default=(0, None, ""))
            if best[0] < 0.85:
                st, cid = "no_match", ""
            else:
                cid = best[1]; st = "ok" if dst.exists() else photo(cid, dst)
            rows.append(dict(seat_no=sn, rank=rank, candidate=r.candidate, party=r.party, myneta_candidate_id=cid, myneta_name=best[2], status=st))
            print(sn, rank, r.candidate, r.party, "->", cid, best[2], st, flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(mf, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(sorted(rows, key=lambda r: (int(r["seat_no"]), int(r["rank"]))))
    print("manifest:", mf)


if __name__ == "__main__":
    main()
