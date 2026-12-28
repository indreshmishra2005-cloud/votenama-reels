"""Caption rules: every post carries #YogiBaba #AkhileshYadav + one hashtag per constituency in the video + series tags, and the photo credit."""
import csv, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
PHOTO_CREDIT = ("फोटो: नेताओं की — Wikimedia Commons (GODL-India / CC BY / CC BY-SA / CC0); विजेताओं की — MyNeta/ADR (चुनाव आयोग शपथपत्र)."
                )
ONLY_FROM = 10  # VN-010 onward use the hashtags-on-top layout
FIXED = ["#YogiBaba", "#AkhileshYadav"]
SERIES = ["#UPElection2027", "#यूपीचुनाव", "#UP403Seats", "#UttarPradesh", "#VoteNama"]
POLITE = "कृपया कमेंट में अपनी राय साझा करें 🙏"
# A/B test from 29 Dec (VN-017 onward): a specific, polite question instead of the generic "share your opinion" line.
TEST_FROM = 17
POLITE_Q = "क्या आपके क्षेत्र में पिछले चुनावों का यह अंतर आपकी उम्मीद के अनुसार था? कृपया कमेंट में बताइए 🙏"
NEUTRAL = "यह जानकारी केवल पिछले चुनावों के आधिकारिक नतीजों पर आधारित है; किसी दल या व्यक्ति के पक्ष या विरोध में नहीं।"


def tag(name):
    return "#" + re.sub(r"[^0-9A-Za-z]+", "", name.title())


def hashtags(seat_names, extra=()):
    out = []
    for t in FIXED + [tag(n) for n in seat_names] + list(extra) + SERIES:
        if t.lower() not in [o.lower() for o in out]: out.append(t)
    return out[:30]


def seat_names(seats_field):
    return [re.sub(r"^\d+\s*", "", s.strip()) for s in seats_field.split(";") if s.strip()]


BANNED = ("github.com", "स्रोत:", "Source:")  # owner rule: no GitHub link and no source line in any public caption


def check(caption):
    """Raise if a caption carries a banned element. Call before publishing anywhere."""
    bad = [b for b in BANNED if b in caption]
    if bad:
        raise ValueError(f"caption contains banned text {bad}: owner does not want a GitHub link or source line in posts")
    return caption


def rewrite(desc, names, extra=(), cta=None):
    cta = cta or POLITE
    lines = [l for l in desc.rstrip().split("\n")]
    lines = [l for l in lines if not (l.startswith("#") or l == POLITE or l == POLITE_Q or l == NEUTRAL or l.startswith("फोटो:") or l.startswith("स्रोत:") or "github.com" in l)]
    lines = [l.split(" • स्रोत:")[0] if " • स्रोत:" in l else l for l in lines]
    while lines and not lines[-1].strip(): lines.pop()
    # 25 Dec (owner: "hashtags are missing"): Instagram folds a caption after ~2 lines, so the tags sat behind "... more".
    # Hook line first, hashtags immediately under it (visible), details after, photo credit last.
    tags = " ".join(hashtags(names, extra))
    return check(lines[0] + "\n" + tags + "\n\n" + "\n".join(lines[1:]).strip() + "\n" + cta + "\n\n" + NEUTRAL + "\n" + PHOTO_CREDIT)


def apply_schedule():
    js = ROOT / "schedule" / "schedule.json"; rows = json.loads(js.read_text())
    for r in rows:
        if int(r["ticket"][3:]) < ONLY_FROM: continue
        names = seat_names(r["seats"]); dist = tag(re.sub(r"\s*\(\d/\d\)", "", r["episode"]))
        extra = [t for t in r["hashtags"].split() if t.lower() not in [x.lower() for x in FIXED + SERIES]
                 and t.lower() not in [tag(n).lower() for n in names]]
        if dist.lower() not in [e.lower() for e in extra] and dist.lower() not in [tag(n).lower() for n in names]: extra.append(dist)
        r["description"] = rewrite(r["description"], names, extra, POLITE_Q if int(r["ticket"][3:]) >= TEST_FROM else POLITE); r["hashtags"] = " ".join(hashtags(names, extra))
    js.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    cs = ROOT / "schedule" / "schedule.csv"
    with open(cs, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f); fields = rd.fieldnames; old = list(rd)
    by = {r["ticket"]: r for r in rows}
    for o in old: o["description"] = by[o["ticket"]]["description"]; o["hashtags"] = by[o["ticket"]]["hashtags"]
    with open(cs, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(old)
    print("updated", len(rows))


if __name__ == "__main__":
    apply_schedule()
