"""Sarvam text-to-speech. Reads SARVAM_API_KEY from the environment (or from ./.env). Never prints the key.
First call:  python3 src/sarvam_tts.py            -> out/sarvam_test.wav
Whole seat:  python3 src/sarvam_tts.py --seat 1   -> audio/seat001_sarvam/<scene>.wav
Options: --model bulbul:v3|bulbul:v4-flash  --speaker NAME  --pace 1.0"""
import argparse, base64, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from sarvamai import SarvamAI
from hindi_speech import speak

ROOT = pathlib.Path(__file__).resolve().parent.parent
if "SARVAM_API_KEY" not in os.environ and (ROOT / ".env").exists():
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("SARVAM_API_KEY="):
            os.environ["SARVAM_API_KEY"] = line.split("=", 1)[1].strip()
os.environ.setdefault("SARVAM_API_KEY", "proxy-injected")  # real key is injected by the network proxy
client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])


def tts(text, path, model="bulbul:v3", speaker="ritu", pace=1.0):
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    r = client.text_to_speech.convert(text=speak(text), language_code="hi-IN", model=model, speaker=speaker, pace=pace,
                                      speech_sample_rate=24000)
    pathlib.Path(path).write_bytes(base64.b64decode("".join(r.audios)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seat", type=int); ap.add_argument("--model", default="bulbul:v3"); ap.add_argument("--speaker", default="ritu")
    ap.add_argument("--pace", type=float, default=1.2); ap.add_argument("--tag", default="sarvam")
    a = ap.parse_args()
    if a.seat is None:
        out = ROOT / "out" / "sarvam_test.wav"
        tts("सिर्फ़ 514 वोट! इतने कम अंतर से यहाँ फ़ैसला हुआ था! 2022 में 8 उम्मीदवार मैदान में थे.", out, a.model, a.speaker, a.pace)
        print("saved", out)
    else:
        import narration2 as N2
        d = ROOT / "audio" / f"seat{a.seat:03d}_{a.tag}"; d.mkdir(parents=True, exist_ok=True)
        [x.unlink() for x in d.glob("*.wav")]
        for s in N2.build(a.seat)[1]:
            tts(s["text"], d / f"{s['key']}.wav", a.model, a.speaker, a.pace)
        print("saved", d)
