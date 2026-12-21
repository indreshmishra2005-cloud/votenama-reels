"""One TTS entry point.  Engine comes from config/voice.txt:  piper (free, offline, default while testing)  |  sarvam (paid; only when the owner says so).
Override for one command:  VOICE_ENGINE=sarvam python3 ..."""
import os, pathlib, sys, wave
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hindi_speech import speak

ROOT = pathlib.Path(__file__).resolve().parent.parent
_V = {}


def engine():
    return (os.environ.get("VOICE_ENGINE") or (ROOT / "config" / "voice.txt").read_text().strip() or "piper").lower()


def PIPER_VOICE():
    f = ROOT / "config" / "piper_voice.txt"
    return (os.environ.get("PIPER_VOICE") or (f.read_text().strip() if f.exists() else "") or "hi_IN-pratham-medium")   # male voice


def _piper(text, path, pace):
    from piper import PiperVoice, SynthesisConfig
    if "p" not in _V:
        for d in (ROOT / "voices", pathlib.Path("/home/user/up-election-reels/voices")):
            f = d / (PIPER_VOICE() + ".onnx")
            if f.exists(): _V["p"] = PiperVoice.load(str(f)); break
    with wave.open(str(path), "wb") as w:
        _V["p"].synthesize_wav(speak(text), w, syn_config=SynthesisConfig(length_scale=1.0 / pace))


def default_pace():
    return 1.5 if engine() != "sarvam" else 1.25


def tts(text, path, pace=None):
    pace = pace or default_pace()
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    if engine() == "sarvam":
        import sarvam_tts
        sarvam_tts.tts(text, path, "bulbul:v3", "ritu", pace)
    else:
        _piper(text, path, pace)


def gen_seat(n, pace=None, tag=None):
    """Per-scene narration clips for a per-seat reel -> audio/seatNNN_<engine>/<scene>.wav (uses narration2 text)."""
    import narration2 as N2
    d = ROOT / "audio" / f"seat{n:03d}_{tag or engine()}"; d.mkdir(parents=True, exist_ok=True)
    [x.unlink() for x in d.glob("*.wav")]
    for s in N2.build(n)[1]:
        tts(s["text"], d / f"{s['key']}.wav", pace)
    return d


if __name__ == "__main__":
    print(gen_seat(int(sys.argv[1])))
