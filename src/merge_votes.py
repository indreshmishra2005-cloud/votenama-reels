"""Turn a TCPD Lokdhaba UP assembly CSV into data/votes.csv keyed to MyNeta seat + candidate names.

Usage: python3 src/merge_votes.py path/to/lokdhaba_up.csv [--out data/votes.csv]
Prints a match report; anything unmatched is listed, never guessed silently.
"""
import argparse, difflib, pathlib, re
import pandas as pd
ROOT = pathlib.Path(__file__).resolve().parent.parent

def norm_seat(s):
    s = re.sub(r"\((SC|ST)\)", "", str(s).upper())
    return re.sub(r"[^A-Z]", "", s)

def norm_name(s):
    return re.sub(r"[^a-z ]", "", re.sub(r"\b(dr|mr|mrs|smt|shri|adv)\b\.?", "", str(s).lower())).split()

def pick(df, *names):
    low = {c.lower(): c for c in df.columns}
    for n in names:
        if n.lower() in low: return low[n.lower()]
    raise SystemExit(f"Column not found, tried {names}. Have: {list(df.columns)}")

ap = argparse.ArgumentParser(); ap.add_argument("csv"); ap.add_argument("--out", default=str(ROOT / "data" / "votes.csv"))
a = ap.parse_args()
L = pd.read_csv(a.csv, low_memory=False)
cY, cC, cN, cV = pick(L, "Year"), pick(L, "Constituency_Name"), pick(L, "Candidate"), pick(L, "Votes")
cS = next((c for c in L.columns if c.lower() == "vote_share_percentage"), None)
cP = next((c for c in L.columns if c.lower() == "poll_no"), None)
if cP: L = L[L[cP] == 0]                      # general election only, not by-polls
if "State_Name" in L.columns: L = L[L["State_Name"].str.contains("Uttar", case=False, na=False)]
L = L[L[cY].isin([2012, 2017, 2022])].copy()
L["_seat"] = L[cC].map(norm_seat)

M = pd.read_csv(ROOT / "data" / "myneta_candidates.csv")
M = M[~M.constituency.str.contains("BYE", case=False)]
out, unmatched_seats, unmatched_cands = [], set(), []
for (y, seat), g in M.groupby(["year", "constituency"]):
    key = norm_seat(seat.split(":")[0])
    lg = L[(L[cY] == y) & (L["_seat"] == key)]
    if lg.empty: unmatched_seats.add((y, seat)); continue
    pool = {i: norm_name(n) for i, n in lg[cN].items()}
    used = set()
    for _, r in g.iterrows():
        mine = norm_name(r.candidate)
        best = max(((difflib.SequenceMatcher(None, " ".join(mine), " ".join(p)).ratio(), i) for i, p in pool.items() if i not in used), default=(0, None))
        if best[0] >= 0.72:
            used.add(best[1]); row = lg.loc[best[1]]
            out.append(dict(year=y, constituency=seat, candidate=r.candidate, votes=row[cV], **({"vote_share": row[cS]} if cS else {})))
        else:
            unmatched_cands.append((y, seat, r.candidate))
pd.DataFrame(out).to_csv(a.out, index=False)
print(f"wrote {len(out)} rows -> {a.out}")
print(f"unmatched seats: {len(unmatched_seats)}", sorted(unmatched_seats)[:10])
print(f"unmatched candidates: {len(unmatched_cands)} (kept without votes)", unmatched_cands[:10])
