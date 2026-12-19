"""Winner portraits. 2022 photos come from MyNeta/ADR (ECI affidavits) via fetch_photos.py. MyNeta carries no photos for 2012/2017, so those years
use the 2022 photo only when the SAME person (matching name) won a seat in 2022; otherwise a neutral silhouette is drawn."""
import difflib, functools, html, pathlib, re
import pandas as pd
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "assets" / "winners"
R = pd.read_csv(ROOT / "data" / "official" / "seat_results.csv", encoding="utf-8-sig")


def _key(s):
    t = re.sub(r"[^a-z ]", "", re.sub(r"\b(dr|mr|shri|smt|mohd|mo|md)\b\.?", "", html.unescape(str(s)).lower())).split()
    return " ".join(sorted(t))


@functools.lru_cache(None)
def _idx22():
    return {_key(r.winner): DIR / "2022" / f"{r.seat_no:03d}.jpg" for r in R[R.year == 2022].itertuples() if (DIR / "2022" / f"{r.seat_no:03d}.jpg").exists()}


@functools.lru_cache(None)
def photo_path(year, seat_no):
    f = DIR / str(year) / f"{seat_no:03d}.jpg"
    if f.exists(): return f
    name = _key(R[(R.year == year) & (R.seat_no == seat_no)].iloc[0].winner)
    best = max(((difflib.SequenceMatcher(None, name, k).ratio(), p) for k, p in _idx22().items()), default=(0, None))
    return best[1] if best[0] >= 0.92 else None


def coverage():
    return {y: sum(photo_path(y, n) is not None for n in range(1, 404)) for y in (2012, 2017, 2022)}


@functools.lru_cache(512)
def avatar(year, seat_no, size, col=(120, 128, 170), radius=None):
    """RGBA rounded-square portrait (face-biased crop) or silhouette."""
    radius = radius or size // 5
    p = photo_path(year, seat_no)
    if p:
        im = Image.open(p).convert("RGB"); s = max(size / im.width, size / im.height)
        im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
        x0 = (im.width - size) // 2; y0 = int((im.height - size) * 0.08)
        im = im.crop((x0, y0, x0 + size, y0 + size))
    else:
        im = Image.new("RGB", (size, size), tuple(int(c * 0.35) for c in col)); d = ImageDraw.Draw(im)
        d.ellipse([size * .3, size * .16, size * .7, size * .56], fill=tuple(int(c * 0.8) for c in col))
        d.ellipse([size * .12, size * .6, size * .88, size * 1.3], fill=tuple(int(c * 0.8) for c in col))
    m = Image.new("L", (size * 3, size * 3), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, size * 3 - 1, size * 3 - 1], radius * 3, fill=255)
    out = im.convert("RGBA"); out.putalpha(m.resize((size, size), Image.LANCZOS)); return out


if __name__ == "__main__":
    print(coverage())
