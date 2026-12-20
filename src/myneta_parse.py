"""Parse cached MyNeta winner pages -> data/winner_profiles.csv (one row per year+seat winner).
Fields: age, father/spouse, voter_enrolled_in, self/spouse profession, education category/detail, assets, liabilities, total cases,
cases_pending, cases_charges_framed, cases_convicted, top_sections, itr_self_latest (year, rupees), prior_elections (json list of {election, assets, cases})."""
import csv, glob, html, json, pathlib, re, sys
from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = pathlib.Path("/home/user/up-election-reels/data/cache/cand")


def rs(s):
    m = re.search(r"Rs\s*([\d,]+)", s or "")
    return int(m.group(1).replace(",", "")) if m else None


def clean(s): return re.sub(r"\s+", " ", html.unescape(s or "")).strip()


def parse(path):
    t = path.read_text(errors="ignore"); soup = BeautifulSoup(t, "lxml")
    for x in soup(["script", "style"]): x.decompose()
    txt = clean(soup.get_text(" "))
    o = {}
    g = lambda pat: (re.search(pat, txt).group(1).strip() if re.search(pat, txt) else None)
    o["name"] = g(r"Home → Uttar Pradesh \d{4} → .+? → .+? → (.+?) \(Criminal")
    o["age"] = g(r"Age: (\d+)")
    o["relative"] = g(r"S/o\|D/o\|W/o: (.+?) Age:")
    o["voter_enrolled_in"] = g(r"Name Enrolled as Voter in: (.+?) (?:constituency|Self Profession)")
    o["self_profession"] = g(r"Self Profession: (.+?) Spouse Profession")
    o["spouse_profession"] = g(r"Spouse Profession: (.+?)(?: Other Elections| Print Profile| Crime-O-Meter)")
    o["education"] = g(r"Educational Details Category: (Post Graduate|Graduate Professional|Graduate|Doctorate|12th Pass|10th Pass|8th Pass|5th Pass|Literate|Illiterate|Others|Not Given|Post Graduate)")
    o["assets"] = rs(g(r"Assets: (Rs [\d,]+)")); o["liabilities"] = rs(g(r"Liabilities: (Rs [\d,]+)")) or 0
    m = re.search(r"Number of Criminal Cases: (\d+)", txt); o["cases_total"] = int(m.group(1)) if m else 0
    framed = 0; conv = 0; secs_all = []
    for tb in soup.find_all("table"):
        tx = clean(tb.get_text(" "))
        if "Charges Framed" in tx:
            for r in tb.find_all("tr")[1:]:
                c = [clean(x.get_text(" ")) for x in r.find_all(["td", "th"])]
                if len(c) >= 7 and c[0].isdigit():
                    if c[6].lower().startswith("yes"): framed += 1
                    secs_all += re.findall(r"\d+[A-Za-z]*(?:\(\d+\))?", c[4])
        elif "Punishment Imposed" in tx:
            for r in tb.find_all("tr")[1:]:
                c = [clean(x.get_text(" ")) for x in r.find_all(["td", "th"])]
                if c and c[0].isdigit(): conv += 1
    o["cases_charges_framed"] = framed; o["cases_convicted"] = conv
    SERIOUS = {"302", "304", "307", "376", "363", "364", "364A", "365", "366", "367", "392", "395", "396", "397", "398", "399", "120B", "354", "354A", "354B", "354C", "354D", "323"} - {"323", "120B"}
    o["serious_sections"] = ",".join(sorted({x for x in secs_all if x in SERIOUS}))
    o["has_serious"] = int(bool(o["serious_sections"]))
    segs = re.findall(r"(\d+) charges related to (.+?) \(IPC Section-([^)]+)\)", txt)
    o["top_sections"] = "; ".join(f"{n}x {d[:60]} (s.{x})" for n, d, x in segs[:3])
    # ITR latest self
    m = re.search(r"self Y (\d{4}) - (\d{4}) \d{4} - \d{4} \*\* Rs ([\d,]+)", txt)
    o["itr_self_year"] = f"{m.group(1)}-{m.group(2)}" if m else None; o["itr_self_income"] = int(m.group(3).replace(",", "")) if m else None
    m = re.search(r"spouse Y (\d{4}) - (\d{4}) \d{4} - \d{4} \*\* Rs ([\d,]+)", txt)
    o["itr_spouse_income"] = int(m.group(3).replace(",", "")) if m else None
    # other elections declarations
    prior = []
    oe = re.search(r"Other Elections Declaration in Declared Assets Declared Cases (.+?) Click here for more details", txt)
    if oe:
        for mm in re.finditer(r"((?:Uttar Pradesh|Lok Sabha|[A-Z][A-Za-z ]+?)) ((?:19|20)\d\d) Rs ?([\d,]+) ~ ?[^ ]+ ?[^ ]* (\d+)", oe.group(1) + " "):
            prior.append(dict(election=f"{mm.group(1).strip()} {mm.group(2)}", assets=int(mm.group(3).replace(",", "")), cases=int(mm.group(4))))
    o["prior_elections"] = json.dumps(prior, ensure_ascii=False)
    return o


if __name__ == "__main__":
    man = list(csv.DictReader(open(ROOT / "assets" / "winners" / "manifest.csv")))
    out = []
    for r in man:
        f = CACHE / f"{r['year']}_{r['myneta_candidate_id']}.html"
        if not f.exists(): continue
        d = parse(f); d.update(year=int(r["year"]), seat_no=int(r["seat_no"]), myneta_id=r["myneta_candidate_id"]); out.append(d)
    cols = ["year", "seat_no", "myneta_id", "name", "age", "relative", "voter_enrolled_in", "self_profession", "spouse_profession", "education", "assets", "liabilities",
            "cases_total", "cases_charges_framed", "cases_convicted", "has_serious", "serious_sections", "top_sections", "itr_self_year", "itr_self_income", "itr_spouse_income", "prior_elections"]
    with open(ROOT / "data" / "winner_profiles.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(out)
    print("rows", len(out))
