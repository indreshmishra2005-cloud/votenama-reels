"""python3 src/with_intro.py main.mp4 out.mp4 --day N --topic "..."  -> series intro + main video (one file)."""
import argparse, pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import series_intro

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("main"); ap.add_argument("out"); ap.add_argument("--day", type=int, required=True)
    ap.add_argument("--topic", default=""); ap.add_argument("--no-voice", action="store_true"); ap.add_argument("--district"); ap.add_argument("--dist-idx", type=int, default=1)
    a = ap.parse_args()
    out = pathlib.Path(a.out); tmp = out.with_name(out.stem + "_intro.mp4")
    series_intro.render(a.day, a.topic, tmp, voice=not a.no_voice, district=(a.district.upper(), a.dist_idx) if a.district else None)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-i", a.main, "-filter_complex",
                    "[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]", "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-crf", "19", "-preset", "medium", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)], check=True)
    tmp.unlink(missing_ok=True); print("wrote", out)
