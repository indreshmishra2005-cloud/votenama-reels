"""Parse plan/UP_Reels_Plan.md -> data/episodes.json, and verify every episode's question/answer against official results.
The plan decides grouping, order, dates and the question; numbers are always recomputed from data/official/seat_results.csv."""
import json, pathlib, re
import pandas as pd
ROOT = pathlib.Path(__file__).resolve().parent.parent
txt = (ROOT / "plan" / "UP_Reels_Plan.md").read_text(encoding="utf-8")
R = pd.read_csv(ROOT / "data" / "official" / "seat_results.csv", encoding="utf-8-sig")
M = {y: R[R.year == y].set_index("seat_no") for y in (2012, 2017, 2022)}

region, regions, eps = None, {}, []
head = re.compile(r"^### (\d{3}) · (.+?) \| (\w{3} \d{2} \w{3} \d{4})\s*$", re.M)
sec = re.compile(r"^## (.+)$", re.M)
blocks = list(head.finditer(txt))
secs = [(m.start(), m.group(1)) for m in sec.finditer(txt)]
for i, m in enumerate(blocks):
    body = txt[m.end(): blocks[i + 1].start() if i + 1 < len(blocks) else len(txt)]
    region = [n for p, n in secs if p < m.start()][-1]
    q = re.search(r"^\*\*(.+?)\*\*\s*$", body, re.M).group(1)
    ans = re.search(r"\*\*\s*\n(.+?) • (.+?)\s*$", body, re.M)
    seats = [int(x) for x in re.findall(r"^(\d+) .+? • .+ → .+ → .+ • [\d,]+\s*$", body, re.M)]
    tags = re.search(r"#UPElection2027.*", body).group(0).strip()
    nxt = re.search(r"^(Next|Finale) • (.+)$", body, re.M)
    eps.append(dict(ep=int(m.group(1)), title=m.group(2), date=m.group(3), region=region, question=q,
                    plan_answer=[ans.group(1), ans.group(2)] if ans else None, seats=seats, hashtags=tags,
                    next=nxt.group(2) if nxt else None, finale=bool(nxt and nxt.group(1) == "Finale")))

def metric(q):
    if "सबसे कम वोटों से जीत" in q: return ("min", 2022)
    if "सबसे बड़ी जीत" in q: return ("max", int(re.search(r"(20\d\d) में", q).group(1)))
    if "सबसे करीबी" in q: return ("min", int(re.search(r"(20\d\d) में", q).group(1)))
    if "कहाँ बदला" in q: return ("change", None)
    raise ValueError(q)

bad = []
for e in eps:
    kind, y = metric(e["question"])
    s = e["seats"]
    if kind in ("min", "max"):
        vals = {n: int(M[y].loc[n].margin_votes) for n in s}
        pick = (min if kind == "min" else max)(vals, key=vals.get)
        ans = [M[2022].loc[pick].seat, f"{vals[pick]:,} वोट"]
        ties = [n for n in s if vals[n] == vals[pick]]
    else:
        vals = {n: abs(int(M[2022].loc[n].margin_votes) - int(M[2017].loc[n].margin_votes)) for n in s}
        pick = max(vals, key=vals.get); ties = [n for n in s if vals[n] == vals[pick]]
        ans = [M[2022].loc[pick].seat, f"{int(M[2017].loc[pick].margin_votes):,} → {int(M[2022].loc[pick].margin_votes):,} वोट"]
    e.update(kind=kind, metric_year=y, answer_seat=pick, answer_text=ans[1])
    pa = e["plan_answer"]
    norm = lambda a: re.sub(r"[^a-z0-9→]", "", a.lower().replace("cantonment", "cantt").replace("badaun", "budaun"))
    if len(ties) > 1 or norm(pa[0]) != norm(ans[0]) or norm(pa[1]) != norm(ans[1]):
        bad.append((e["ep"], pa, ans, ties))
(ROOT / "data" / "episodes.json").write_text(json.dumps(eps, ensure_ascii=False, indent=1))
print("episodes:", len(eps), "| seats covered:", len({n for e in eps for n in e["seats"]}), "| total seat slots:", sum(len(e["seats"]) for e in eps))
print("answer mismatches / ties:", len(bad))
for b in bad[:20]: print(b)
print("first/last:", eps[0]["date"], eps[-1]["date"], "| finale:", eps[-1]["finale"])
print({n: sum(1 for e in eps if e["region"] == n) for n in dict.fromkeys(e["region"] for e in eps)})
