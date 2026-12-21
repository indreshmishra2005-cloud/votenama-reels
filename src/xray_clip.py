"""3.6 s district X-Ray opening clip (card + whoosh/ding) and helper to prepend it to a finished video.
python3 src/xray_clip.py DISTRICT DAY out.mp4          -> clip only
python3 src/xray_clip.py --prepend DISTRICT DAY in.mp4 out.mp4"""
import pathlib, subprocess, sys, tempfile, wave
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import district_card as DC
import reel_lib as RL

DUR = 3.6


def make(district, day, out):
    tmp = pathlib.Path(tempfile.mkdtemp())
    png = tmp / "card.png"; DC.render(district.upper(), day).save(png)
    n = int(RL.SR * DUR); a = np.zeros(n)
    w = RL.sfx_whoosh(0.9); a[:len(w)] += w
    d = RL.sfx_ding(); a[int(0.9 * RL.SR):int(0.9 * RL.SR) + len(d)] += d * 0.6
    a = np.clip(a, -1, 1)
    wav = tmp / "a.wav"
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(RL.SR); f.writeframes((a * 32000).astype("<i2").tobytes())
    fr = int(DUR * 24)
    vf = f"scale=1188:2112,zoompan=z='1.0+0.05*on/{fr}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d={fr}:s=1080x1920:fps=24,fade=t=in:st=0:d=0.25,format=yuv420p"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(png), "-i", str(wav), "-t", str(DUR), "-vf", vf,
                    "-c:v", "libx264", "-crf", "19", "-preset", "veryfast", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "1", "-movflags", "+faststart", str(out)], check=True)
    return out


def prepend(district, day, src, out):
    clip = pathlib.Path(tempfile.mkdtemp()) / "xray.mp4"; make(district, day, clip)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip), "-i", str(src), "-filter_complex",
                    "[0:a]aresample=44100,aformat=channel_layouts=mono[a0];[1:a]aresample=44100,aformat=channel_layouts=mono[a1];"
                    "[0:v][a0][1:v][a1]concat=n=2:v=1:a=1[v][a]", "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19",
                    "-preset", "veryfast", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)], check=True)


if __name__ == "__main__":
    if sys.argv[1] == "--prepend":
        prepend(sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5])
    else:
        make(sys.argv[1], int(sys.argv[2]), sys.argv[3])
    print("wrote", sys.argv[-1])
