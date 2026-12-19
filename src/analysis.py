"""Seat-level political analysis derived only from official results + affidavits + Census. No caste data, no opinions."""
import re, math, difflib, functools
import pandas as pd
import narration as NA

M = NA.M.copy()
M["pn"] = M.party.astype(str)
TITLES = {"DR", "SMT", "SHRI", "SH", "MR", "MRS", "ADV", "PROF", "PT", "THAKUR", "KUNWAR", "RAJA", "CHAUDHARY", "CH", "MOHD", "MD", "MOHAMMAD"}


def norm(s):
    toks = [t for t in re.findall(r"[A-Z]+", str(s).upper()) if t not in TITLES and len(t) > 1]
    return sorted(toks)


def same_person(a, b):
    ta, tb = norm(a), norm(b)
    if not ta or not tb:
        return False
    sa, sb = " ".join(ta), " ".join(tb)
    if difflib.SequenceMatcher(None, sa, sb).ratio() >= 0.82:
        return True
    # one name is a subset of the other (e.g. "NARESH" vs "NARESH SAINI") and the shorter one has >=2 tokens or is distinctive
    A, B = set(ta), set(tb)
    return (A <= B or B <= A) and min(len(A), len(B)) >= 2


@functools.lru_cache(None)
def state_party_share():
    out = {}
    for y in (2012, 2017, 2022):
        d = M[M.year == y]
        tot = NA.R[NA.R.year == y].total_votes_including_nota.sum()
        out[y] = (d.groupby("party").votes.sum() / tot * 100).to_dict()
    return out


@functools.lru_cache(None)
def winners_with_cases_2022():
    w = M[(M.year == 2022) & (M.winner == 1)].dropna(subset=["criminal_cases"])
    return round(100 * (w.criminal_cases > 0).mean()), len(w)


def analyse(n):
    f = NA.seat_facts(n)
    res, cand = f["res"], f["cand"]
    a = {"f": f}
    c22 = cand[2022]
    r22 = res[2022]
    tot = float(r22.total_votes_including_nota)
    shares = (c22.votes / tot * 100).tolist()
    a["enp"] = 1 / sum((s / 100) ** 2 for s in shares)
    a["win_share"] = shares[0]
    a["margin_pct"] = float(r22.margin_votes) / tot * 100
    a["others_pct"] = 100 - shares[0]
    a["third"] = c22.iloc[2] if len(c22) > 2 else None
    a["third_over_margin"] = (a["third"].votes / r22.margin_votes) if a["third"] is not None and r22.margin_votes else 0
    a["nota"] = None if NA.nan(r22.nota_votes) else int(r22.nota_votes)
    a["nota_over_margin"] = a["nota"] > r22.margin_votes if a["nota"] is not None else False
    sp = state_party_share()
    wp, rp = r22.winner_party, r22.runner_up_party
    a["win_state_share"] = sp[2022].get(wp)
    a["win_gap"] = None if a["win_state_share"] is None else shares[0] - a["win_state_share"]
    # party share trend on this seat: share of each of the 2022 top-2 parties in each year (0 if absent)
    trend = {}
    for p in dict.fromkeys([wp, rp]):
        trend[p] = [float(cand[y][cand[y].party == p].vote_share_pct_including_nota.sum()) for y in (2012, 2017, 2022)]
    a["trend"] = trend
    # incumbency
    inc = {}
    for y0, y1 in ((2012, 2017), (2017, 2022)):
        prev = res[y0].winner
        me = next((c for c in cand[y1].itertuples() if same_person(prev, c.candidate)), None)
        if me is None:
            inc[y1] = "not_contest"
        else:
            inc[y1] = "won" if me.winner == 1 else "lost"
    a["inc"] = inc
    # repeat winners (same person won >=2 elections in this seat)
    wins = {y: cand[y].iloc[0] for y in (2012, 2017, 2022)}
    chain = []
    for y in (2012, 2017, 2022):
        if chain and same_person(chain[-1][1].candidate, wins[y].candidate):
            chain.append((y, wins[y]))
        elif not chain or len(chain) < 2:
            chain = [(y, wins[y])]
    a["repeat"] = chain if len(chain) >= 2 else None
    a["wealth_story"] = None
    if a["repeat"]:
        # guard against wrong-person affidavit matches: ages must advance by about the number of years between elections
        ages = [(y, c.age) for y, c in a["repeat"]]
        ok = all(not NA.nan(g1) and not NA.nan(g0) and abs((g1 - g0) - (y1 - y0)) <= 2 for (y0, g0), (y1, g1) in zip(ages, ages[1:]))
        ok = ok and all(not NA.nan(c.affidavit_match) and c.affidavit_match >= 1.0 for _, c in a["repeat"])
        v = [(y, c.assets_rs) for y, c in a["repeat"] if not NA.nan(c.assets_rs)] if ok else []
        if len(v) >= 2 and v[0][1] > 0:
            g, d = v[-1][1] / v[0][1], v[-1][1] - v[0][1]
            if g >= 2.0 and d >= 1e7:
                a["wealth_story"] = dict(points=v, growth=g, delta=d, name=NA.title(a["repeat"][-1][1].candidate), party=a["repeat"][-1][1].party)
    # seat type
    p = f["parties"]
    if a["margin_pct"] < 3:
        kind = "close"
    elif len(set(p)) == 1:
        kind = "fort"
    elif len(set(p)) == 3:
        kind = "swing"
    elif a["enp"] >= 3.0:
        kind = "split"
    elif a["margin_pct"] > 25:
        kind = "lopsided"
    else:
        kind = "normal"
    a["kind"] = kind
    # per-year margin as % of all votes, winner share per year
    a["margin_pct_y"] = {y: float(res[y].margin_votes) / float(res[y].total_votes_including_nota) * 100 for y in (2012, 2017, 2022)}
    a["win_share_y"] = {y: float(cand[y].iloc[0].vote_share_pct_including_nota) for y in (2012, 2017, 2022)}
    # same-person incumbent share change (previous winner contesting again)
    a["inc_detail"] = {}
    for y0, y1 in ((2012, 2017), (2017, 2022)):
        prev = res[y0].winner
        me = next((c for c in cand[y1].itertuples() if same_person(prev, c.candidate)), None)
        if me is not None:
            a["inc_detail"][y1] = dict(name=NA.title(prev), share0=a["win_share_y"][y0], share1=float(me.vote_share_pct_including_nota), won=bool(me.winner == 1), party=me.party, party0=res[y0].winner_party)
    top4 = c22.head(4)
    a["cases_top4"] = int((top4.criminal_cases.fillna(0) > 0).sum())
    return a


if __name__ == "__main__":
    import sys, collections
    if len(sys.argv) > 1:
        a = analyse(int(sys.argv[1]))
        print({k: v for k, v in a.items() if k not in ("f",)})
    else:
        kinds, ws, inc = collections.Counter(), 0, collections.Counter()
        for n in range(1, 404):
            a = analyse(n); kinds[a["kind"]] += 1; ws += bool(a["wealth_story"]); inc.update(a["inc"].values())
        print(kinds, "wealth stories:", ws, inc, winners_with_cases_2022())
