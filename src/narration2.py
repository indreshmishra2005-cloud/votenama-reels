"""Analyst-style Hindi narration for one seat. Every statement is computed from official results, affidavits or Census.
Scenes: hook, result, math, history, [wealth only for repeat winners whose declared assets rose >=2x and >=Rs 1 crore],
[cases only if a top-4 candidate declared cases], [demo if district data], cta."""
import narration as NA
import analysis as AN
import profiles as PR
from narration import title, hi_num, hi_money, nan

LABEL = {"close": "कांटे की टक्कर", "fort": "किला सीट", "swing": "पलटू सीट", "split": "बिखरा मुकाबला", "lopsided": "एकतरफ़ा जीत", "normal": ""}
TAG = {"won": "पिछले विजेता ने दोबारा जीती", "lost": "पिछले विजेता को हराया", "not_contest": "पिछले विजेता मैदान में नहीं"}


def hook(a):
    f, r22 = a["f"], a["f"]["res"][2022]
    m = int(r22.margin_votes); p = f["parties"]
    if a["kind"] == "close":
        t = f"सिर्फ़ {hi_num(m)} वोट का फ़ैसला!"
        if a["third"] is not None and a["third"].votes > m:
            t += f" और तीसरे नंबर के उम्मीदवार को मिले {hi_num(a['third'].votes)} वोट!"
        return t
    ws = a["wealth_story"]
    if ws:
        return f"{title(ws['name'])} की घोषित संपत्ति {ws['points'][0][0]} से {ws['points'][-1][0]} के बीच {ws['growth']:.1f} गुना!"
    if a["kind"] == "fort":
        return f"तीन में से तीनों बार {p[0]}! क्या ये सीट किला है?"
    if a["kind"] == "swing":
        return "तीन चुनाव, तीन अलग पार्टियाँ! इस सीट ने हर बार मूड बदला!"
    if a["inc"][2022] == "lost":
        return f"2022 में मौजूदा विधायक {title(f['res'][2017].winner)} फिर मैदान में थे — और हार हुई!"
    if a["win_share"] < 45:
        return f"सिर्फ़ {a['win_share']:.0f} प्रतिशत वोट पाकर जीत! {a['others_pct']:.0f} प्रतिशत मतदाताओं ने किसी और को चुना!"
    if m > 50000:
        return f"{hi_num(m)} वोट की बड़ी जीत! क्या आपको याद है?"
    return "क्या आपको याद है 2022 में यहाँ कौन जीता था? चलिए आँकड़ों से समझते हैं!"


def findings(a):
    """Critical, data-backed observations (tone: red=concern, amber=caution, green=positive). Phrased as facts + a question, never as accusation."""
    f = a["f"]; r = f["res"]; r22 = r[2022]; out = []
    m = int(r22.margin_votes); t3 = a["third"]; wp = r22.winner_party
    if t3 is not None and t3.votes > m and a["margin_pct"] < 8:
        out.append((0, dict(tone="red", head=f"वोट बँटे: तीसरे नंबर के वोट अंतर से ज़्यादा",
                            sub=f"{title(t3.candidate)} ({t3.party}) {int(t3.votes):,} वोट, अंतर {m:,}",
                            say=f"वोट बँटे थे. तीसरे नंबर के उम्मीदवार को मिले वोट जीत के अंतर से ज़्यादा थे.")))
    d = a["inc_detail"].get(2022)
    if d:
        sw = d["party"] != d["party0"]
        swtxt = f" (दल बदला: {d['party0']} से {d['party']})" if sw else ""
        if not d["won"]:
            drop = d["share1"] < d["share0"]
            sub = (f"वोट शेयर {d['share0']:.1f}% से {d['share1']:.1f}%" + (" — क्या ये काम पर फ़ैसला था?" if drop else " — बढ़ा, पर प्रतिद्वंद्वी और आगे निकला"))
            say = (f"मौजूदा विधायक {d['name']} फिर मैदान में थे{' — और इस बार पार्टी बदलकर' if sw else ''}, पर हार हुई. "
                   + (f"वोट शेयर {d['share0']:.0f} प्रतिशत से घटकर {d['share1']:.0f} प्रतिशत रह गया. क्या ये काम पर फ़ैसला था?" if drop else
                      f"वोट शेयर {d['share0']:.0f} से बढ़कर {d['share1']:.0f} प्रतिशत हुआ, फिर भी प्रतिद्वंद्वी आगे निकला."))
            out.append((1, dict(tone="red", head=f"मौजूदा विधायक {d['name']} की हार" + (" — पार्टी बदलकर" if sw else ""), sub=sub + swtxt if not sw else f"दल बदला: {d['party0']} से {d['party']} • " + sub, say=say)))
        elif d["share1"] < d["share0"] - 3:
            out.append((3, dict(tone="amber", head=f"जीत तो मिली, पर पकड़ ढीली: {d['name']}",
                                sub=f"वोट शेयर {d['share0']:.1f}% से घटकर {d['share1']:.1f}%" + (f" • दल: {d['party0']} से {d['party']}" if sw else ""),
                                say=f"मौजूदा विधायक को जीत तो मिली, पर वोट शेयर {d['share0']:.0f} प्रतिशत से घटकर {d['share1']:.0f} प्रतिशत रह गया." + (f" और उन्होंने इस बीच दल भी बदला, {d['party0']} से {d['party']}." if sw else ""))))
        elif d["share1"] > d["share0"] + 3:
            out.append((6, dict(tone="green", head="मौजूदा विधायक की पकड़ मज़बूत हुई",
                                sub=f"वोट शेयर {d['share0']:.1f}% से बढ़कर {d['share1']:.1f}%",
                                say=f"मौजूदा विधायक का वोट शेयर {d['share0']:.0f} प्रतिशत से बढ़कर {d['share1']:.0f} प्रतिशत हुआ.")))
    tr = a["trend"].get(wp)
    if tr and tr[1] > 0 and tr[2] > 0 and tr[2] < tr[1] - 3 and not (d and not d["won"]):
        out.append((2, dict(tone="amber", head=f"{wp} का वोट गिरा, फिर भी सीट बची",
                            sub=f"{tr[1]:.1f}% से {tr[2]:.1f}% — विपक्ष के {a['others_pct']:.0f}% वोट बँटे",
                            say=f"{wp} का वोट शेयर {tr[1]:.0f} प्रतिशत से गिरकर {tr[2]:.0f} प्रतिशत हुआ, फिर भी सीट बची, क्योंकि विपक्ष के वोट बँटे थे.")))
    mp = a["margin_pct_y"]
    if a["kind"] == "fort" and mp[2022] < mp[2017] - 8:
        out.append((4, dict(tone="amber", head="किला दरक रहा है?", sub=f"जीत का अंतर {mp[2017]:.0f}% से घटकर {mp[2022]:.0f}% वोट",
                            say=f"किले का अंतर घट रहा है. जीत का अंतर 2017 में कुल वोटों का {mp[2017]:.0f} प्रतिशत था, 2022 में {mp[2022]:.0f} प्रतिशत रह गया.")))
    elif a["kind"] == "fort" and mp[2022] > mp[2017] + 8:
        out.append((6, dict(tone="green", head="किला और मज़बूत", sub=f"जीत का अंतर {mp[2017]:.0f}% से बढ़कर {mp[2022]:.0f}% वोट",
                            say=f"किला और मज़बूत हुआ. जीत का अंतर {mp[2017]:.0f} प्रतिशत से बढ़कर {mp[2022]:.0f} प्रतिशत वोट हो गया.")))
    if a["cases_top4"] >= 2:
        out.append((5, dict(tone="red", head=f"टॉप 4 में {a['cases_top4']} उम्मीदवारों पर घोषित मामले",
                            sub="पार्टियों से सवाल: टिकट का पैमाना क्या था?",
                            say=f"टॉप चार में {a['cases_top4']} उम्मीदवारों ने आपराधिक मामले घोषित किए. सवाल ये है कि पार्टियों ने टिकट का क्या पैमाना रखा.")))
    if a["nota_over_margin"]:
        out.append((7, dict(tone="amber", head="NOTA जीत के अंतर से ज़्यादा", sub=f"NOTA {a['nota']:,} वोट बनाम अंतर {m:,}",
                            say="NOTA के वोट जीत के अंतर से ज़्यादा थे.")))
    c22 = f["cand"][2022]
    if len(c22) >= 3:
        s1, s2, s3 = [float(v) for v in c22.vote_share_pct_including_nota.head(3)]
        if a["enp"] >= 2.7 and s3 >= 10:
            out.append((5.5, dict(tone="amber", head="तीन-तरफ़ा मुकाबला", sub=f"टॉप 3 को {s1:.1f}% / {s2:.1f}% / {s3:.1f}% वोट",
                                  say=f"मुकाबला तीन-तरफ़ा था. टॉप तीन उम्मीदवारों को {s1:.0f}, {s2:.0f} और {s3:.0f} प्रतिशत वोट मिले.")))
        gap = s1 - s2
        out.append((9, dict(tone="green" if gap >= 15 else "amber", head=f"मुख्य चुनौती {r22.runner_up_party}: {gap:.0f} अंक पीछे",
                            sub=f"विजेता {s1:.1f}% बनाम {s2:.1f}%",
                            say=f"मुख्य चुनौती {r22.runner_up_party} की थी, जो {gap:.0f} अंक पीछे रही.")))
    if a["inc"][2022] == "not_contest" and r[2017].winner_party == r22.winner_party:
        out.append((2.5, dict(tone="amber", head="चेहरा बदला, पार्टी वही", sub=f"{title(r[2017].winner)} की जगह {title(r22.winner)} ({wp})",
                              say=f"पार्टी वही रही, पर चेहरा बदला. {title(r[2017].winner)} मैदान में नहीं थे, और {title(r22.winner)} ने जीत दर्ज की.")))
    pf = a.get("prof")
    if pf is not None and PR.nz(pf.itr_self_income) and PR.nz(pf.assets) and pf.assets >= 5e7 and pf.itr_self_income > 0 and pf.assets / pf.itr_self_income >= 60:
        out.append((6.5, dict(tone="amber", head="आय बनाम संपत्ति: बड़ा फ़ासला",
                              sub=f"ITR आय {hi_money(pf.itr_self_income)} ({pf.itr_self_year}) • संपत्ति {hi_money(pf.assets)}",
                              say=f"शपथपत्र में विजेता की ITR आय {hi_money(pf.itr_self_income)} बताई गई, जबकि घोषित संपत्ति {hi_money(pf.assets)} है. संपत्ति पुश्तैनी या पारिवारिक भी हो सकती है.")))
    out.sort(key=lambda x: x[0])
    return [o[1] for o in out[:3]]


def build(n):
    a = AN.analyse(n)
    f = a["f"]; r = f["res"]; r22, r17, r12 = r[2022], r[2017], r[2012]
    c22 = f["cand"][2022]; win = c22.iloc[0]; ru = c22.iloc[1] if len(c22) > 1 else None
    sc = []
    sc.append(dict(key="hook", min_dur=6.5, text=f"{hook(a)} सीट नंबर {n}, {f['name']}."))
    sc.append(dict(key="result", min_dur=8.0, text=(
        f"2022 में {int(r22.candidate_count)} उम्मीदवार. विजेता {title(r22.winner)}, {r22.winner_party} — "
        f"{hi_num(r22.winner_votes)} वोट, {win.vote_share_pct_including_nota:.1f} प्रतिशत. अंतर {hi_num(r22.margin_votes)} वोट.")))
    pf = a.get("prof")
    if pf is not None:
        bits = [f"{title(r22.winner)}, उम्र {int(pf.age)} साल"] if PR.nz(pf.age) else [title(r22.winner)]
        pr, ed = PR.hindi_prof(pf.self_profession), PR.edu_hi(pf)
        if pr: bits.append(f"पेशा {pr}")
        if ed: bits.append(f"शिक्षा {ed}")
        t = ", ".join(bits) + f". घोषित संपत्ति {hi_money(pf.assets)}"
        t += f", देनदारी {hi_money(pf.liabilities)}." if PR.nz(pf.liabilities) and pf.liabilities > 0 else "."
        sc.append(dict(key="profile", min_dur=6.5, text=t))
    # --- vote maths
    wp = r22.winner_party
    if a["win_share"] < 50:
        mt = f"विजेता को सिर्फ़ {a['win_share']:.0f} प्रतिशत वोट मिले — {a['others_pct']:.0f} प्रतिशत मतदाताओं ने किसी और को चुना."
    else:
        mt = f"विजेता को आधे से ज़्यादा, {a['win_share']:.0f} प्रतिशत वोट मिले."
    if a["win_gap"] is not None and wp != "IND" and abs(a["win_gap"]) >= 5:
        mt += f" राज्य में {wp} का औसत {a['win_state_share']:.0f} प्रतिशत; यहाँ {abs(a['win_gap']):.0f} अंक {'ऊपर' if a['win_gap'] > 0 else 'नीचे'}."
    if a["kind"] == "close":
        mt += f" अंतर कुल वोटों का सिर्फ़ {a['margin_pct']:.1f} प्रतिशत."
    sc.append(dict(key="math", min_dur=7.0, text=mt))
    # --- history
    sc.append(dict(key="history", min_dur=9.0, text=(
        f"2012 में {title(r12.winner)}, {r12.winner_party}. 2017 में {title(r17.winner)}, {r17.winner_party} — {TAG[a['inc'][2017]]}. "
        f"2022 में {title(r22.winner)}, {r22.winner_party} — {TAG[a['inc'][2022]]}.")))
    fl = findings(a); a["finds"] = fl
    if fl:
        sc.append(dict(key="scrutiny", min_dur=9.0, text="सीधे सवाल. " + " ".join(x["say"] for x in (fl[:2] if len(fl) > 1 and len(fl[0]["say"]) + len(fl[1]["say"]) < 170 else fl[:1]))))
    # --- wealth: only repeat winners with drastic growth
    ws = a["wealth_story"]
    if ws:
        p0, p1 = ws["points"][0], ws["points"][-1]
        mid = f" {ws['points'][1][0]} में {hi_money(ws['points'][1][1])}," if len(ws["points"]) == 3 else ""
        sc.append(dict(key="wealth", min_dur=8.0, text=(
            f"{title(ws['name'])}, {ws['party']}. घोषित संपत्ति {p0[0]} में {hi_money(p0[1])},{mid} {p1[0]} में {hi_money(p1[1])} — {ws['growth']:.1f} गुना. "
            f"ये शपथपत्रों के घोषित आँकड़े हैं.")))
    # --- cases: only when someone in the top 4 declared cases
    top4 = c22.head(4)
    cs = top4.criminal_cases.fillna(0)
    if (cs > 0).any():
        pct, _ = AN.winners_with_cases_2022()
        wc = win.criminal_cases
        pf = a.get("prof"); extra = ""
        if nan(wc):
            ct = "विजेता के शपथपत्र का डेटा उपलब्ध नहीं."
        elif wc == 0:
            who = top4[cs > 0].iloc[0]
            ct = f"विजेता का कोई मामला घोषित नहीं, पर {title(who.candidate)} के {int(who.criminal_cases)} घोषित हैं."
        else:
            ct = f"विजेता ने {int(wc)} मामले घोषित किए."
            if pf is not None and PR.nz(pf.cases_charges_framed) is not None and pf.cases_charges_framed > 0:
                ct += f" इनमें {int(pf.cases_charges_framed)} में अदालत ने आरोप तय किए हैं."
            ks = PR.key_sections(pf)
            if ks:
                ct += " घोषित धाराओं में " + ", ".join(h for _, h in ks) + " शामिल."
            if pf is not None and pf.cases_convicted and pf.cases_convicted > 0:
                ct += f" {int(pf.cases_convicted)} मामले में दोषसिद्धि घोषित है."
        ct += f" UP के {pct} प्रतिशत विजेताओं ने किए थे." + ("" if pf is not None and PR.nz(pf.cases_convicted) and pf.cases_convicted > 0 else " ये घोषित मामले हैं, दोषसिद्धि नहीं.")
        sc.append(dict(key="cases", min_dur=7.0, text=ct, pct=pct))
    d = None  # district demographics scene dropped (no seat-level data)
    if d is not None:
        sc.append(dict(key="demo", min_dur=7.5, text=(
            f"{f['district']} ज़िले में, जनगणना 2011 के मुताबिक़, {d.hindu_pct:.0f} प्रतिशत हिंदू, {d.muslim_pct:.0f} प्रतिशत मुस्लिम, अनुसूचित जाति {d.sc_pct:.0f} प्रतिशत. ये ज़िले के आँकड़े हैं, सीट के नहीं.")))
    parties = list(dict.fromkeys(c22.party.head(3)))[:2]
    a["poll"] = parties
    ptxt = " या ".join(parties)
    sc.append(dict(key="cta", min_dur=7.0, text=(
        f"2027 में यहाँ कौन जीतेगा? कमेंट में बताइए, और दोस्त को टैग कीजिए! कल नई सीट!")))
    return f, sc, a


if __name__ == "__main__":
    import sys
    for n in map(int, sys.argv[1:]):
        f, sc, a = build(n)
        print("====", n, f["name"], a["kind"], "chars:", sum(len(s["text"]) for s in sc))
        for s in sc: print(f"[{s['key']}] {s['text']}\n")
