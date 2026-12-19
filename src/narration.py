"""Hindi narration script for one seat, generated from the data (no invented facts).
Scenes: hook, result, history, wealth, cases, demo, cta.  Each has `text` (what is spoken) and `min_dur` (seconds).
Only official/affidavit/Census numbers are used. Caste-group shares are NOT used anywhere: no official source exists.
"""
import math, pathlib, re
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
R = pd.read_csv(ROOT / "data" / "official" / "seat_results.csv", encoding="utf-8-sig")
RY = {y: R[R.year == y].set_index("seat_no") for y in (2012, 2017, 2022)}
M = pd.read_csv(ROOT / "data" / "master_candidates.csv")
SM = pd.read_csv(ROOT / "data" / "seat_master.csv")
DEM = pd.read_csv(ROOT / "data" / "district_demographics.csv")


def title(s):
    return re.sub(r"\s+", " ", str(s)).strip().title()


def nan(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def hi_num(n):
    """Indian-style spoken number with digits: 134513 -> '1 लाख 34 हज़ार 513'."""
    n = int(round(n))
    if n >= 100000:
        l, r = divmod(n, 100000); k, u = divmod(r, 1000)
        return f"{l} लाख" + (f" {k} हज़ार" if k else "") + (f" {u}" if u else "")
    if n >= 1000:
        k, u = divmod(n, 1000)
        return f"{k} हज़ार" + (f" {u}" if u else "")
    return str(n)


def hi_money(rs):
    if nan(rs):
        return None
    if rs >= 1e7:
        return f"{rs / 1e7:.2f} करोड़ रुपये"
    if rs >= 1e5:
        return f"{rs / 1e5:.1f} लाख रुपये"
    return f"{int(rs):,} रुपये"


def seat_facts(n):
    seat = SM[SM.seat_no == n].iloc[0]
    res = {y: RY[y].loc[n] for y in RY}
    cand = {y: M[(M.year == y) & (M.seat_no == n)].sort_values("votes", ascending=False) for y in RY}
    parties = [res[y].winner_party for y in (2012, 2017, 2022)]
    d = DEM[DEM.district == str(seat.district).upper()]
    return dict(n=n, name=title(seat.seat), district=title(seat.district), res=res, cand=cand, parties=parties,
                demo=None if d.empty else d.iloc[0])


def hook_line(f):
    p, m = f["parties"], int(f["res"][2022].margin_votes)
    if m < 1000:
        return f"सिर्फ़ {m} वोट! इतने कम अंतर से यहाँ फ़ैसला हुआ था!", "tight"
    if len(set(p)) == 3:
        return "तीन चुनाव, तीन अलग पार्टियाँ! इस सीट ने हर बार मूड बदला!", "flip3"
    if len(set(p)) == 1:
        return f"तीन में से तीनों बार {p[0]}! क्या ये सीट किला है?", "fort"
    if p[1] != p[2]:
        return f"2022 में इस सीट ने पाला बदल लिया था — {p[1]} से {p[2]}!", "flip22"
    if m > 50000:
        return f"{hi_num(m)} वोट की बड़ी जीत! क्या आपको याद है?", "big"
    return "क्या आपको याद है 2022 में यहाँ कौन जीता था? चलिए देखते हैं!", "plain"


def build(n):
    f = seat_facts(n)
    r22, r17, r12 = f["res"][2022], f["res"][2017], f["res"][2012]
    c22 = f["cand"][2022]
    win = c22.iloc[0]
    hook, hook_kind = hook_line(f)
    sc = []
    sc.append(dict(key="hook", min_dur=7.0, text=f"{hook} सीट नंबर {n}, {f['name']}, ज़िला {f['district']}."))
    sc.append(dict(key="result", min_dur=11.0, text=(
        f"2022 में {int(r22.candidate_count)} उम्मीदवार मैदान में थे. {title(r22.winner)}, {r22.winner_party}, "
        f"जीते {hi_num(r22.winner_votes)} वोट लेकर — {win.vote_share_pct_including_nota:.1f} प्रतिशत वोट शेयर. "
        f"दूसरे नंबर पर {title(r22.runner_up)}, {r22.runner_up_party}. जीत का अंतर {hi_num(r22.margin_votes)} वोट.")))
    k = len(set(f["parties"]))
    tail = "यानी हर बार वही पार्टी." if k == 1 else f"यानी तीन चुनाव, {k} अलग पार्टियाँ."
    sc.append(dict(key="history", min_dur=10.0, text=(
        f"अब पिछले तीन चुनाव. 2012 में {title(r12.winner)}, {r12.winner_party}. 2017 में {title(r17.winner)}, {r17.winner_party}. "
        f"2022 में {title(r22.winner)}, {r22.winner_party}. {tail}")))
    top4 = c22.head(4)
    w_assets = win.assets_rs
    rich = top4.dropna(subset=["assets_rs"]).sort_values("assets_rs", ascending=False)
    if nan(w_assets):
        wt = "अब दौलत की बात. विजेता के शपथपत्र का डेटा उपलब्ध नहीं है."
    else:
        wt = f"अब दौलत की बात. शपथपत्र के मुताबिक़ विजेता की घोषित संपत्ति {hi_money(w_assets)}."
    if len(rich) and rich.iloc[0].candidate != win.candidate:
        rr = rich.iloc[0]; wt += f" टॉप चार में सबसे अमीर {title(rr.candidate)}, {hi_money(rr.assets_rs)}."
    elif len(rich) > 1:
        wt += " टॉप चार में यही सबसे अमीर हैं."
    sc.append(dict(key="wealth", min_dur=8.0, text=wt))
    wc = win.criminal_cases
    with_cases = int((top4.criminal_cases.fillna(0) > 0).sum())
    if nan(wc):
        ct = "अब आपराधिक मामले. विजेता के शपथपत्र का डेटा उपलब्ध नहीं है."
    elif wc == 0:
        ct = "अब आपराधिक मामले. विजेता ने कोई मामला घोषित नहीं किया."
    else:
        ct = f"अब आपराधिक मामले. विजेता ने {int(wc)} मामले घोषित किए."
    who = ("टॉप चार में किसी ने नहीं." if with_cases == 0 else "टॉप चार में 1 उम्मीदवार ने." if with_cases == 1 else f"टॉप चार में {with_cases} उम्मीदवारों ने.")
    ct += f" {who} ये घोषित और लंबित मामले हैं, दोषसिद्धि नहीं."
    sc.append(dict(key="cases", min_dur=8.0, text=ct))
    d = f["demo"]
    if d is not None:
        st_txt = "लगभग शून्य" if d.st_pct < 0.05 else f"{d.st_pct:.1f} प्रतिशत"
        sc.append(dict(key="demo", min_dur=9.0, text=(
            f"अब आबादी. जनगणना 2011 में {f['district']} ज़िले में {d.hindu_pct:.0f} प्रतिशत हिंदू, {d.muslim_pct:.0f} प्रतिशत मुस्लिम, "
            f"अनुसूचित जाति {d.sc_pct:.0f} प्रतिशत, जनजाति {st_txt}. ये ज़िले के आँकड़े हैं, सीट के नहीं.")))
    sc.append(dict(key="cta", min_dur=8.0, text=(
        "आपके हिसाब से क्या यहाँ के विधायक ने काम किया? कमेंट में हाँ या ना लिखिए, और इस सीट वाले दोस्त को टैग कीजिए! कल मिलते हैं नई सीट के साथ!")))
    return f, sc, hook_kind


if __name__ == "__main__":
    import sys
    f, sc, hk = build(int(sys.argv[1]))
    print(f["name"], f["district"], "hook:", hk)
    tot = 0
    for s in sc:
        print(f"[{s['key']}] ({len(s['text'])} chars) {s['text']}\n"); tot += len(s["text"])
    print("total chars:", tot, "-> TTS cost ~ $%.3f" % (tot / 1000 * 0.08))
