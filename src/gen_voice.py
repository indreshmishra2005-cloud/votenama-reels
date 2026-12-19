"""Generate Hindi voiceover clips offline (Piper neural voice) for one seat: audio/seatNNN/<scene>.wav
Usage: python3 src/gen_voice.py 1 [--voice priyamvada|pratham|rohan] [--speed 1.0]"""
import argparse, pathlib, sys, wave
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import narration as NA
from hindi_speech import speak
from piper import PiperVoice, SynthesisConfig

ROOT = pathlib.Path(__file__).resolve().parent.parent
_V = {}


def voice(name):
    if name not in _V:
        _V[name] = PiperVoice.load(str(ROOT / "voices" / f"hi_IN-{name}-medium.onnx"))
    return _V[name]


def synth(text, path, name="priyamvada", speed=1.0):
    v = voice(name)
    with wave.open(str(path), "wb") as w:
        v.synthesize_wav(speak(text), w, syn_config=SynthesisConfig(length_scale=1.0 / speed))


def synth_eleven(text, path, voice_id, speed=1.0):
    """ElevenLabs TTS. Key is read from the ELEVENLABS_API_KEY environment variable (never stored in a file)."""
    import json, os, urllib.request
    key = os.environ["ELEVENLABS_API_KEY"]
    body = {"text": speak(text), "model_id": "eleven_multilingual_v2",
            "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True, "speed": speed}}
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128",
                                 data=json.dumps(body).encode(), headers={"xi-api-key": key, "Content-Type": "application/json"})
    pathlib.Path(path).write_bytes(urllib.request.urlopen(req, timeout=120).read())


def gen_seat_eleven(n, voice_id, speed=1.0, tag="el"):
    out = ROOT / "audio" / f"seat{n:03d}_{tag}"; out.mkdir(parents=True, exist_ok=True)
    f, scenes, _ = NA.build(n)
    for s in scenes:
        synth_eleven(s["text"], out / f"{s['key']}.mp3", voice_id, speed)
    return out


def gen_seat(n, name="priyamvada", speed=1.2):
    out = ROOT / "audio" / f"seat{n:03d}"; out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.*"):
        old.unlink()
    f, scenes, _ = NA.build(n)
    for s in scenes:
        synth(s["text"], out / f"{s['key']}.wav", name, speed)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("seat", type=int); ap.add_argument("--voice", default="priyamvada"); ap.add_argument("--speed", type=float, default=1.2)
    ap.add_argument("--eleven-voice", help="ElevenLabs voice_id; uses the ELEVENLABS_API_KEY env var")
    a = ap.parse_args()
    print(gen_seat_eleven(a.seat, a.eleven_voice, a.speed if a.speed != 1.2 else 1.0) if a.eleven_voice else gen_seat(a.seat, a.voice, a.speed))
