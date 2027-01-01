"""In-video comment question for the daily quiz episodes (test started 1 Jan 2027).
Old prompt: "आपकी सीट इनमें से कौन सी है? नंबर कमेंट करें" (0 comments on 8 reels). New prompt: a one-word, opinion-style question that
matches the caption question. Switch: env VN_COMMENT_Q=1/0, else config/comment_q.txt ('1' = on). Default OFF until the owner approves."""
import os, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
VOICE = "क्या यह अंतर आपकी उम्मीद के अनुसार था? कमेंट में हाँ या नहीं लिखिए."
OLD_VOICE = "आपकी सीट इनमें से कौन सी है? नंबर कमेंट करें."


def enabled():
    v = os.environ.get("VN_COMMENT_Q")
    if v is not None:
        return v.strip() == "1"
    f = ROOT / "config" / "comment_q.txt"
    return f.exists() and f.read_text().strip() == "1"
