"""District-level Census 2011 religion + SC/ST shares for UP, keyed to MyNeta district names.
Census does NOT publish per-assembly-seat data; these are DISTRICT figures and must be labelled so.
Source CSV: Census 2011 district tables (copy in nishusharma1608/India-Census-2011-Analysis).
"""
import pandas as pd, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
CEN = "/home/user/nishusharma1608/india-census-2011-analysis/india-districts-census-2011.csv"
# MyNeta name -> (Census 2011 district, approx?)  approx=1 means district was carved out after 2011 -> parent shown
RENAME = {
 "AYODHYA": "Faizabad", "PRAYAGRAJ": "Allahabad", "BALIA": "Ballia", "BARABANKI": "Bara Banki",
 "BHADOHI": "Sant Ravidas Nagar (Bhadohi)", "SANT RAVIDAS NAGAR": "Sant Ravidas Nagar (Bhadohi)",
 "BULANDSAHAR": "Bulandshahr", "BULANDSHAHAR": "Bulandshahr", "MAHARAJGANJ": "Mahrajganj",
 "SIDDARTHNAGAR": "Siddharthnagar", "BADAUN": "Budaun", "KUSHI NAGAR": "Kushinagar",
 "KANSHIRAMNAGAR": "Kanshiram Nagar", "KASGANJ": "Kanshiram Nagar", "HATHRAS": "Mahamaya Nagar",
 "AMROHA": "Jyotiba Phule Nagar", "RAMABAI NAGAR": "Kanpur Dehat",
}
PARENT = {  # carved out after Census 2011 -> parent district (approximate)
 "HAPUR": "Ghaziabad", "PANCHSHEEL NAGAR": "Ghaziabad", "SAMBHAL": "Moradabad", "BHEEM NAGAR": "Moradabad",
 "SHAMLI": "Muzaffarnagar", "PRABUDDHA NAGAR": "Muzaffarnagar",
}  # AMETHI / CSJM NAGAR: no clean parent -> intentionally omitted
c = pd.read_csv(CEN)
c = c[c["State name"].str.upper().str.contains("UTTAR PRADESH")].copy()
c.index = c["District name"].str.upper()
m = pd.read_csv(ROOT / "data" / "myneta_candidates.csv")
ds = sorted({x.split(":")[-1].strip().upper() for x in m.constituency if "BYE" not in x.upper()})
rows = []
for d in ds:
    approx, key = 0, None
    if d in PARENT: key, approx = PARENT[d].upper(), 1
    elif d in RENAME: key = RENAME[d].upper()
    elif d in c.index: key = d
    if key is None or key not in c.index:
        print("no census match:", d); continue
    r = c.loc[key]; p = r["Population"]
    rows.append(dict(district=d, census_district=r["District name"], approx_parent=approx, population=int(p),
        hindu_pct=round(r["Hindus"]/p*100, 1), muslim_pct=round(r["Muslims"]/p*100, 1),
        other_pct=round((p-r["Hindus"]-r["Muslims"])/p*100, 1),
        sc_pct=round(r["SC"]/p*100, 1), st_pct=round(r["ST"]/p*100, 2)))
out = pd.DataFrame(rows); out.to_csv(ROOT / "data" / "district_demographics.csv", index=False)
print(len(out), "districts written"); print(out.head(6).to_string())
