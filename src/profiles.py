"""MyNeta/ADR winner profiles (data/winner_profiles.csv, built by myneta_parse.py) -> helpers for narration and cards.
All values are candidate self-declared affidavit data; cases are declared, not convictions."""
import json, math, pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
_P = pd.read_csv(ROOT / "data" / "winner_profiles.csv")
_IDX = {(int(r.year), int(r.seat_no)): r for r in _P.itertuples()}

EDU = {"Post Graduate": "स्नातकोत्तर", "Graduate Professional": "प्रोफ़ेशनल स्नातक", "Graduate": "स्नातक", "Doctorate": "डॉक्टरेट", "12th Pass": "12वीं पास",
       "10th Pass": "10वीं पास", "8th Pass": "8वीं पास", "5th Pass": "5वीं पास", "Literate": "साक्षर", "Illiterate": "निरक्षर"}
PROF = [("agricultur", "कृषि"), ("business", "व्यापार"), ("advocate", "वकालत"), ("lawyer", "वकालत"), ("social work", "समाज सेवा"), ("politic", "राजनीति"),
        ("doctor", "डॉक्टर"), ("teach", "शिक्षक"), ("contract", "ठेकेदारी"), ("industr", "उद्योग"), ("service", "नौकरी"), ("pension", "पेंशन"),
        ("house", "गृहिणी"), ("retired", "सेवानिवृत्त"), ("transport", "परिवहन")]
SEC = {"302": "हत्या", "304": "ग़ैर-इरादतन हत्या", "307": "हत्या का प्रयास", "376": "दुष्कर्म", "363": "अपहरण", "364": "अपहरण", "364A": "फिरौती के लिए अपहरण", "365": "अपहरण",
       "366": "अपहरण", "392": "लूट", "395": "डकैती", "396": "डकैती", "397": "लूट", "354": "महिला की मर्यादा भंग", "354A": "यौन उत्पीड़न", "354B": "महिला की मर्यादा भंग", "354C": "यौन उत्पीड़न", "354D": "पीछा करना"}


def nz(v):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else v


def get(year, seat):
    r = _IDX.get((int(year), int(seat)))
    return None if r is None else r


def hindi_prof(s):
    s = (nz(s) or "").lower(); out = []
    for k, v in PROF:
        if k in s and v not in out: out.append(v)
    return " और ".join(out[:2]) or None


def edu_hi(r): return EDU.get(nz(r.education) or "")


def up_wealth_points(seat, year=2022):
    """Declared assets of the SAME person (MyNeta's own cross-election table) in UP assembly elections, oldest first."""
    r = get(year, seat)
    if r is None or nz(r.assets) is None: return []
    pts = {year: int(r.assets)}
    for e in json.loads(r.prior_elections):
        if e["election"].startswith("Uttar Pradesh "):
            pts[int(e["election"].split()[-1])] = int(e["assets"])
    return sorted(pts.items())


def key_sections(r, k=2):
    return [(s, SEC[s]) for s in (nz(r.serious_sections) or "").split(",") if s in SEC][:k] if r is not None else []
