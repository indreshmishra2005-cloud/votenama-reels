"""Join official results (votes) with MyNeta affidavits (cases, assets) -> master tables.

Inputs : data/official/seat_results.csv, data/official/candidates.csv   (user-supplied official results)
         data/myneta_candidates.csv                                       (ADR/MyNeta affidavits)
Outputs: data/master_candidates.csv  one row per candidate per election; votes always present,
                                     affidavit fields present when matched (else blank, never guessed)
         data/seat_master.csv        seat_no, seat, district (for Census lookup)
         data/match_review.csv       every non-exact seat match + unmatched candidates, for human review
"""
import difflib, pathlib, re
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "data"
R = pd.read_csv(D / "official" / "seat_results.csv", encoding="utf-8-sig")
C = pd.read_csv(D / "official" / "candidates.csv", encoding="utf-8-sig")
M = pd.read_csv(D / "myneta_candidates.csv")
M = M[~M.constituency.str.contains("BYE", case=False)].copy()
M["seat_raw"] = M.constituency.str.split(":").str[0].str.strip()
M["district"] = M.constituency.str.split(":").str[-1].str.strip()


def key(s):
    s = str(s).upper()
    s = re.sub(r"\((SC|ST)\)", "", s)
    s = s.replace("CANTONMENT", "CANTT")
    return re.sub(r"[^A-Z]", "", s)


def toks(s):
    s = re.sub(r"\b(dr|mr|mrs|smt|shri|adv|md|mo|mohd|mohammad|mohammed)\b\.?", "", str(s).lower())
    return " ".join(re.sub(r"[^a-z ]", "", s).split())


def sim(a, b, same_party=False):
    a, b = toks(a), toks(b)
    ta, tb = a.split(), b.split()
    short, long_ = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    # MyNeta 2012/2017 often keeps only the first name(s): accept a token-prefix match only when the party also agrees
    if same_party and short and len(short) < len(long_) and long_[:len(short)] == short and len(" ".join(short)) >= 3:
        return 0.9
    return max(difflib.SequenceMatcher(None, a, b).ratio(),
               difflib.SequenceMatcher(None, a.replace(" ", ""), b.replace(" ", "")).ratio())


review, seatmap = [], {}   # seatmap[(year, seat_no)] = myneta seat_raw
for y in (2012, 2017, 2022):
    rs = R[R.year == y].copy(); rs["k"] = rs.seat.map(key)
    ms = M[M.year == y]; mseats = ms.groupby("seat_raw").first().reset_index(); mseats["k"] = mseats.seat_raw.map(key)
    mw = ms[ms.winner == 1].set_index("seat_raw")
    exact = dict(zip(mseats.k, mseats.seat_raw))
    left_m = {k: s for k, s in exact.items() if k not in set(rs.k)}
    for _, r in rs.iterrows():
        if r.k in exact:
            seatmap[(y, r.seat_no)] = exact[r.k]
    pend = rs[~rs.k.isin(exact)]
    cands = []
    for _, r in pend.iterrows():
        for k, s in left_m.items():
            name_s = difflib.SequenceMatcher(None, r.k, k).ratio()
            w_s = sim(r.winner, mw.loc[s].candidate) if s in mw.index else 0
            party = int(s in mw.index and str(mw.loc[s].party).upper()[:3] == str(r.winner_party).upper()[:3])
            cands.append((name_s * 0.6 + w_s * 0.3 + party * 0.1, name_s, w_s, party, r.seat_no, r.seat, s))
    used_r, used_m = set(), set()
    for sc, ns_, ws, p, sn, rseat, s in sorted(cands, reverse=True):
        if sn in used_r or s in used_m or sc < 0.55:
            continue
        used_r.add(sn); used_m.add(s); seatmap[(y, sn)] = s
        review.append(dict(kind="seat_fuzzy", year=y, seat_no=sn, official=rseat, myneta=s, score=round(sc, 2),
                           name_sim=round(ns_, 2), winner_sim=round(ws, 2), winner_party_same=p))
    for _, r in pend.iterrows():
        if (y, r.seat_no) not in seatmap:
            review.append(dict(kind="seat_UNMATCHED", year=y, seat_no=r.seat_no, official=r.seat))

# district per seat_no (any year it matched)
dist = {}
for (y, sn), s in sorted(seatmap.items()):
    d = M[(M.year == y) & (M.seat_raw == s)].district.iloc[0]
    dist[sn] = d
seat_master = R[R.year == 2022][["seat_no", "seat"]].drop_duplicates()
seat_master["district"] = seat_master.seat_no.map(dist)
seat_master.to_csv(D / "seat_master.csv", index=False)

# candidate matching inside each matched seat
rows = []
for (y, sn), g in C.groupby(["year", "seat_no"]):
    g = g.copy()
    for c in ["criminal_cases", "education", "age", "assets_rs", "liabilities_rs", "affidavit_match"]:
        g[c] = None
    s = seatmap.get((y, sn))
    if s is not None:
        mg = M[(M.year == y) & (M.seat_raw == s)]
        pool, used = {i: r for i, r in mg.iterrows()}, set()
        pairs = sorted(((sim(r.candidate, p.candidate, str(r.party)[:2].upper() == str(p.party)[:2].upper())
                         + 0.15 * (str(r.party)[:2].upper() == str(p.party)[:2].upper()), gi, pi)
                        for gi, r in g.iterrows() for pi, p in pool.items()), reverse=True)
        done = set()
        for sc, gi, pi in pairs:
            if gi in done or pi in used or sc < 0.75:
                continue
            done.add(gi); used.add(pi); p = pool[pi]
            for c in ["criminal_cases", "education", "age", "assets_rs", "liabilities_rs"]:
                g.at[gi, c] = p[c]
            g.at[gi, "affidavit_match"] = round(sc, 2)
        # a seat has exactly one winner in each source: pair them if names alone failed (spelling/alias differences)
        ow = g[g.winner == 1].iloc[0]
        mwin = mg[mg.winner == 1]
        if g.at[ow.name, "affidavit_match"] is None and len(mwin) and mwin.index[0] not in used:
            p = mwin.iloc[0]
            for c in ["criminal_cases", "education", "age", "assets_rs", "liabilities_rs"]:
                g.at[ow.name, c] = p[c]
            g.at[ow.name, "affidavit_match"] = 0.5  # winner-of-same-seat pairing
            used.add(mwin.index[0])
        if len(mwin) and sim(ow.candidate, mwin.iloc[0].candidate) < 0.6:
            review.append(dict(kind="WINNER_MISMATCH", year=y, seat_no=sn, official=ow.candidate, myneta=mwin.iloc[0].candidate))
    for gi, r in g.iterrows():
        if s is not None and r.affidavit_match is None and r.votes > 0.02 * g.votes.sum():
            review.append(dict(kind="cand_no_affidavit(>2% votes)", year=y, seat_no=sn, official=r.candidate))
    g["district"] = dist.get(sn)
    rows.append(g)
out = pd.concat(rows)
out.to_csv(D / "master_candidates.csv", index=False)
pd.DataFrame(review).to_csv(D / "match_review.csv", index=False)

print("master rows:", len(out))
print("seats mapped:", {y: sum(1 for (yy, _) in seatmap if yy == y) for y in (2012, 2017, 2022)})
print("districts known for", seat_master.district.notna().sum(), "of", len(seat_master), "seats")
print("candidate rows with affidavit:", out.affidavit_match.notna().sum(), "of", len(out))
rv = pd.DataFrame(review); print(rv.kind.value_counts().to_string())
