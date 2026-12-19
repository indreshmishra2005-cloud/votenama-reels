"""Scrape ADR/MyNeta candidate affidavit summaries for UP assembly elections.

Output: data/myneta_candidates.csv with one row per candidate per election.
Votes are NOT on MyNeta; they come from TCPD Lokdhaba / ECI (see merge step).
Be polite: small worker pool, retries, resumable cache.
"""
import csv, html, re, sys, time, json, pathlib
from concurrent.futures import ThreadPoolExecutor
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "cache"
CACHE.mkdir(parents=True, exist_ok=True)
YEARS = {2022: "UttarPradesh2022", 2017: "UttarPradesh2017", 2012: "up2012"}
BASE = "https://www.myneta.info/"
UA = {"User-Agent": "Mozilla/5.0 (civic-data-research; contact via repo owner)"}


def get(url, cache_name):
    f = CACHE / cache_name
    if f.exists():
        return f.read_text(errors="ignore")
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=40) as r:
                txt = r.read().decode("utf-8", "ignore")
            f.write_text(txt)
            time.sleep(0.15)
            return txt
        except Exception as e:  # noqa
            time.sleep(1.5 * (attempt + 1))
    print("FAILED", url, file=sys.stderr)
    return ""


def clean(s):
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", html.unescape(s).replace("\xa0", " ")).strip()


def rupees(s):
    m = re.search(r"Rs\s*([\d,]+)", s)
    return int(m.group(1).replace(",", "")) if m else None


def constituency_ids(slug):
    """Ids are sequential but not exactly 1..403; sweep a generous range and keep pages that list candidates."""
    return [(cid, "") for cid in range(1, 461)]


def parse_constituency(year, slug, cid, name):
    txt = get(f"{BASE}{slug}/index.php?action=show_candidates&constituency_id={cid}", f"{slug}_{cid}.html")
    rows = []
    t = re.search(r"List of Candidates in ([^<]*?) (?:Uttar Pradesh|UP)", txt)
    if t:
        name = clean(t.group(1))
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", txt, flags=re.S):
        cells = [clean(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S)]
        if len(cells) >= 8 and cells[0].isdigit():
            cand = cells[1]
            winner = "Winner" in cand
            cand = cand.replace("Winner", "").strip()
            rows.append(dict(
                year=year, constituency_id=cid, constituency=name,
                candidate=cand, winner=int(winner), party=cells[2],
                criminal_cases=int(cells[3]) if cells[3].isdigit() else None,
                education=cells[4], age=int(cells[5]) if cells[5].isdigit() else None,
                assets_rs=rupees(cells[6]), liabilities_rs=rupees(cells[7]),
            ))
    return rows


def main():
    out = ROOT / "data" / "myneta_candidates.csv"
    allrows = []
    for year, slug in YEARS.items():
        cons = constituency_ids(slug)
        print(year, "constituencies:", len(cons), flush=True)
        with ThreadPoolExecutor(6) as ex:
            for rows in ex.map(lambda c: parse_constituency(year, slug, c[0], c[1]), cons):
                allrows.extend(rows)
    cols = list(allrows[0].keys())
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(allrows)
    print("rows:", len(allrows), "->", out)


if __name__ == "__main__":
    main()
