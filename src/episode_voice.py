"""Hindi voiceover for plan quiz episodes (Sarvam TTS). Text is built only from the plan's own question and the official results.
Usage: python3 src/episode_voice.py 1 [--pace 1.25]   -> audio/ep001/{intro,seat0..,answer,outro}.wav"""
import argparse, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pandas as pd
from narration import hi_num, title
from cta import CTA_VOICE
import comment_q

ROOT = pathlib.Path(__file__).resolve().parent.parent
EPS = json.loads((ROOT / "data" / "episodes.json").read_text())
R = pd.read_csv(ROOT / "data" / "official" / "seat_results.csv", encoding="utf-8-sig")
RY = {y: R[R.year == y].set_index("seat_no") for y in (2012, 2017, 2022)}
COVERED = {}


def covered(ep):
    return len({n for x in EPS if x["ep"] <= ep for n in x["seats"]})


def next_phrase(nx):
    m = re.match(r"(.+?) \((\d)/(\d)\)$", nx or "")
    return f"{m.group(1)} का भाग {m.group(2)}" if m else nx


def segments(e):
    segs = {"intro": f"{e['question']} जवाब वीडियो के अंत में."}
    for i, n in enumerate(e["seats"]):
        p = [RY[y].loc[n].winner_party for y in (2012, 2017, 2022)]
        m = int(RY[2022].loc[n].margin_votes)
        note = ""
        if m < 1000:
            note = f" सिर्फ़ {hi_num(m)} वोट का फ़ासला!"
        elif len(set(p)) == 1:
            note = f" तीनों बार {p[0]}."
        elif len(set(p)) == 3:
            note = " हर बार नई पार्टी."
        elif p[1] != p[2]:
            note = f" 2022 में पलटी: {p[1]} से {p[2]}."
        segs[f"seat{i}"] = (f"सीट {n}, {title(RY[2022].loc[n].seat)}. विजेता दल: 2012 में {p[0]}, 2017 में {p[1]}, 2022 में {p[2]}. "
                            f"2022 में जीत का अंतर {hi_num(m)} वोट.{note}")
    n = e["answer_seat"]; name = title(RY[2022].loc[n].seat)
    if e["kind"] == "change":
        a, b = int(RY[2017].loc[n].margin_votes), int(RY[2022].loc[n].margin_votes)
        segs["answer"] = f"जवाब: {name}. 2017 में जीत का अंतर {hi_num(a)} वोट था, 2022 में {hi_num(b)} वोट. {comment_q.VOICE if comment_q.enabled() else comment_q.OLD_VOICE}"
    else:
        v = int(RY[e["metric_year"]].loc[n].margin_votes)
        segs["answer"] = f"जवाब: {name}. {e['metric_year']} में जीत का अंतर {hi_num(v)} वोट. {comment_q.VOICE if comment_q.enabled() else comment_q.OLD_VOICE}"
    if e["finale"] or not e["next"]:
        segs["outro"] = f"सभी 403 सीटें पूरी हुईं! {CTA_VOICE}"
    else:
        segs["outro"] = f"अब तक {covered(e['ep'])} सीटें पूरी. कल: {next_phrase(e['next'])}. {CTA_VOICE}"
    return segs


def gen(ep, pace=None):
    import tts
    d = ROOT / "audio" / f"ep{ep:03d}"; d.mkdir(parents=True, exist_ok=True)
    for k, t in segments(EPS[ep - 1]).items():
        tts.tts(t, d / f"{k}.wav", pace)
    return d


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("ep", type=int); ap.add_argument("--pace", type=float, default=None); ap.add_argument("--text", action="store_true")
    a = ap.parse_args()
    if a.text:
        for k, t in segments(EPS[a.ep - 1]).items(): print(k, len(t), t)
    else:
        print(gen(a.ep, a.pace))
