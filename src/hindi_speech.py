"""Make narration text speakable by an offline Hindi TTS voice.
The on-screen text stays in Latin letters; this only changes what the voice reads.
Latin names are converted to Devanagari with a dictionary of very common name words plus a rule-based fallback.
The fallback is APPROXIMATE: unusual names can be mispronounced. A hand-checked Hindi names list overrides it (data/hindi_names.csv: latin,hindi).
"""
import pathlib, re
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent

PARTIES = {"BJP": "भाजपा", "SP": "सपा", "BSP": "बसपा", "INC": "कांग्रेस", "RLD": "आरएलडी", "ADS": "अपना दल", "AIMIM": "एआईएमआईएम",
           "IND": "निर्दलीय", "NISHAD": "निषाद पार्टी", "SBSP": "सुभासपा", "AAAP": "आम आदमी पार्टी", "AAP": "आम आदमी पार्टी", "JD(U)": "जदयू",
           "BSRD": "बीएसआरडी", "JSD(L)": "जनसत्ता दल", "JSDL": "जनसत्ता दल", "CPI": "सीपीआई", "CPM": "सीपीएम", "CPI(M)": "सीपीएम", "NCP": "एनसीपी",
           "AITC": "टीएमसी", "NOTA": "नोटा", "PECP": "पीस पार्टी", "LJP": "एलजेपी", "RLM": "आरएलएम", "AD(S)": "अपना दल", "ADS(S)": "अपना दल",
           "SHS": "शिवसेना", "BMUP": "बहुजन मुक्ति पार्टी", "SS": "शिवसेना", "AD": "अपना दल"}

WORDS = {
    "kumar": "कुमार", "singh": "सिंह", "ram": "राम", "yadav": "यादव", "verma": "वर्मा", "dr": "डॉक्टर", "chandra": "चंद्र", "lal": "लाल",
    "prakash": "प्रकाश", "pal": "पाल", "khan": "खान", "pratap": "प्रताप", "sharma": "शर्मा", "prasad": "प्रसाद", "devi": "देवी", "ali": "अली",
    "mohd": "मोहम्मद", "mohammad": "मोहम्मद", "mohammed": "मोहम्मद", "muhammad": "मोहम्मद", "pandey": "पांडेय", "vijay": "विजय", "ahmad": "अहमद",
    "ahmed": "अहमद", "mishra": "मिश्रा", "sanjay": "संजय", "anil": "अनिल", "ajay": "अजय", "manoj": "मनोज", "urf": "उर्फ", "alias": "उर्फ",
    "tiwari": "तिवारी", "rajesh": "राजेश", "patel": "पटेल", "shukla": "शुक्ला", "gautam": "गौतम", "gupta": "गुप्ता", "ashok": "अशोक",
    "rakesh": "राकेश", "maurya": "मौर्य", "chauhan": "चौहान", "vinod": "विनोद", "chaudhary": "चौधरी", "chaudhari": "चौधरी", "choudhary": "चौधरी",
    "arvind": "अरविंद", "amit": "अमित", "santosh": "संतोष", "sunil": "सुनील", "jitendra": "जितेंद्र", "kushwaha": "कुशवाहा", "ramesh": "रमेश",
    "pradeep": "प्रदीप", "tripathi": "त्रिपाठी", "raj": "राज", "rahul": "राहुल", "nishad": "निषाद", "sushil": "सुशील", "devendra": "देवेंद्र",
    "rajendra": "राजेंद्र", "ansari": "अंसारी", "shankar": "शंकर", "bahadur": "बहादुर", "suresh": "सुरेश", "srivastava": "श्रीवास्तव",
    "shyam": "श्याम", "surendra": "सुरेंद्र", "mohan": "मोहन", "narayan": "नारायण", "om": "ओम", "pathak": "पाठक", "shiv": "शिव", "dinesh": "दिनेश",
    "rawat": "रावत", "brijesh": "बृजेश", "mahaveer": "महावीर", "naresh": "नरेश", "saini": "सैनी", "rana": "राणा", "umar": "उमर", "rais": "रईस",
    "malik": "मलिक", "poonam": "पूनम", "kamboj": "कंबोज", "sahu": "साहू", "jat": "जाट", "baghel": "बघेल", "rajbhar": "राजभर", "dubey": "दुबे",
    "agarwal": "अग्रवाल", "jaiswal": "जायसवाल", "mukesh": "मुकेश", "yogi": "योगी", "adityanath": "आदित्यनाथ", "akhilesh": "अखिलेश",
    "kailash": "कैलाश", "ravi": "रवि", "sudhir": "सुधीर", "satish": "सतीश", "ghanshyam": "घनश्याम", "lakhan": "लखन", "babu": "बाबू",
    "begum": "बेगम", "bano": "बानो", "jai": "जय", "jaiprakash": "जयप्रकाश", "uma": "उमा", "anand": "आनंद", "sunita": "सुनीता", "geeta": "गीता",
    "mayawati": "मायावती", "smt": "श्रीमती", "shri": "श्री", "sri": "श्री", "sh": "श्री", "mr": "मिस्टर", "ji": "जी",
    "saharanpur": "सहारनपुर", "behat": "बेहट", "nakur": "नकुड़", "baraut": "बड़ौत", "gorakhpur": "गोरखपुर", "lucknow": "लखनऊ", "kanpur": "कानपुर",
    "varanasi": "वाराणसी", "agra": "आगरा", "meerut": "मेरठ", "ghaziabad": "गाज़ियाबाद", "noida": "नोएडा", "prayagraj": "प्रयागराज",
    "allahabad": "इलाहाबाद", "mathura": "मथुरा", "ayodhya": "अयोध्या", "faizabad": "फ़ैज़ाबाद", "bareilly": "बरेली", "moradabad": "मुरादाबाद",
    "aligarh": "अलीगढ़", "jhansi": "झाँसी", "shamli": "शामली", "muzaffarnagar": "मुज़फ़्फ़रनगर", "bijnor": "बिजनौर", "rampur": "रामपुर",
    "amethi": "अमेठी", "raebareli": "रायबरेली", "sultanpur": "सुल्तानपुर", "azamgarh": "आज़मगढ़", "ballia": "बलिया", "deoria": "देवरिया",
    "urban": "शहरी", "rural": "ग्रामीण", "city": "सिटी", "sadar": "सदर", "cantt": "कैंट", "cantonment": "कैंट", "east": "पूर्व", "west": "पश्चिम",
    "north": "उत्तर", "south": "दक्षिण", "nagar": "नगर", "pur": "पुर", "ganj": "गंज", "garh": "गढ़", "abad": "आबाद",
}

CONS = [("chh", "छ"), ("ch", "च"), ("kh", "ख"), ("gh", "घ"), ("jh", "झ"), ("th", "थ"), ("dh", "ध"), ("ph", "फ"), ("bh", "भ"), ("sh", "श"),
        ("ck", "क"), ("k", "क"), ("g", "ग"), ("j", "ज"), ("t", "त"), ("d", "द"), ("p", "प"), ("b", "ब"), ("m", "म"), ("n", "न"), ("y", "य"),
        ("r", "र"), ("l", "ल"), ("v", "व"), ("w", "व"), ("s", "स"), ("h", "ह"), ("f", "फ़"), ("z", "ज़"), ("q", "क"), ("x", "क्स"), ("c", "क")]
VOW = [("aa", "आ", "ा"), ("ai", "ऐ", "ै"), ("au", "औ", "ौ"), ("ee", "ई", "ी"), ("oo", "ऊ", "ू"), ("a", "अ", ""), ("e", "ए", "े"),
       ("i", "इ", "ि"), ("o", "ओ", "ो"), ("u", "उ", "ु")]
LETTER_NAMES = dict(zip("abcdefghijklmnopqrstuvwxyz", "ए बी सी डी ई एफ जी एच आई जे के एल एम एन ओ पी क्यू आर एस टी यू वी डब्ल्यू एक्स वाई ज़ेड".split()))

_user = {}
_p = ROOT / "data" / "hindi_names.csv"
if _p.exists():
    _d = pd.read_csv(_p)
    _user = {str(a).strip().lower(): str(b).strip() for a, b in zip(_d.iloc[:, 0], _d.iloc[:, 1])}


def _match(lst, s, i):
    for item in lst:
        if s.startswith(item[0], i):
            return item
    return None


def translit_word(w):
    """Rule-based Latin -> Devanagari for one lowercase word (approximate)."""
    w = w.lower()
    if w in _user:
        return _user[w]
    if w in WORDS:
        return WORDS[w]
    nv = len(re.findall(r"[aeiou]+", w))
    out, i, prev_cons = "", 0, False
    while i < len(w):
        if w.startswith("ngh", i) or (w.startswith("ng", i) and i + 2 >= len(w)):
            out += "ं" + ("ह" if w.startswith("ngh", i) else "ग"); i += 3 if w.startswith("ngh", i) else 2; prev_cons = True; continue
        if w.startswith("ey", i) and i + 2 == len(w):
            out += "े"; i += 2; prev_cons = False; continue
        c = _match(CONS, w, i)
        if c:
            # a consonant directly after another consonant: join with halant
            if prev_cons and out and not out.endswith("्"):
                out += "्"
            out += c[1]; i += len(c[0]); prev_cons = True; continue
        v = _match(VOW, w, i)
        if v:
            tok = v[0]; end = i + len(tok); final = end >= len(w)
            if not prev_cons:
                out += v[1]
            else:
                m = v[2]
                if tok == "a":
                    if final and nv > 1:
                        m = "ा"       # Rana, Sharma, Gupta: final a is long
                    elif nv == 1 and (len(w) - end) == 1:
                        m = "ा"       # Ram, Lal, Khan: single-syllable name
                    else:
                        m = ""        # inherent vowel
                elif tok == "i" and final:
                    m = "ी"
                elif tok == "u" and final and nv > 1:
                    m = "ू"
                out += m
            i = end; prev_cons = False; continue
        i += 1
    return out


def spell(w):
    return " ".join(LETTER_NAMES.get(ch, ch) for ch in w.lower())


def speak(text):
    """Return text with Latin words replaced by speakable Devanagari. Digits are left (the voice reads Hindi numerals)."""
    def party(m):
        s = m.group(0)
        return PARTIES.get(s, PARTIES.get(s.upper(), None)) or None

    for k in sorted(PARTIES, key=len, reverse=True):
        text = re.sub(r"(?<![A-Za-z])" + re.escape(k) + r"(?![A-Za-z])", PARTIES[k], text)

    def word(m):
        w = m.group(0)
        if len(w) <= 3 and w.isupper():
            return spell(w)
        return translit_word(w)
    text = re.sub(r"[A-Za-z]+", word, text)
    text = text.replace("%", " प्रतिशत")
    return re.sub(r"\s+", " ", text)


if __name__ == "__main__":
    import sys
    for t in sys.argv[1:] or ["Umar Ali Khan, SP", "Naresh Saini (BJP)", "Mahaveer Singh Rana", "Behat", "Poonam Kamboj", "Ramphal Chaudhary"]:
        print(t, "->", speak(t))
