"""Shared end-card call to action: Follow / Share / Update-bell icons that pop in time with the spoken line
"फ़ॉलो करें, शेयर करें, और कोई अपडेट न चूकें." (owner request 28 Dec 2026: every video should push follow + share + not missing updates)."""
import math
from PIL import ImageDraw
from reel_lib import GOLD, INK, MUTED, BG1, mix, text, out_back, out_cubic

CTA_VOICE = "फ़ॉलो करें, शेयर करें, और कोई अपडेट न चूकें."
LABELS = ("फ़ॉलो करें", "शेयर करें", "अपडेट पाएँ")
COLS = ((255, 205, 60), (110, 180, 255), (255, 140, 90))


def _icon(d, kind, cx, cy, r, col):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col, outline=INK, width=4)
    k = r / 50.0; dk = (28, 22, 40)
    if kind == 0:   # follow: person + small plus
        d.ellipse([cx - 11 * k - 6 * k, cy - 26 * k, cx + 11 * k - 6 * k, cy - 4 * k], fill=dk)
        d.pieslice([cx - 26 * k - 6 * k, cy + 2 * k, cx + 14 * k - 6 * k, cy + 44 * k], 180, 360, fill=dk)
        px, py = cx + 22 * k, cy + 14 * k
        d.rounded_rectangle([px - 12 * k, py - 3 * k, px + 12 * k, py + 3 * k], 2, fill=dk)
        d.rounded_rectangle([px - 3 * k, py - 12 * k, px + 3 * k, py + 12 * k], 2, fill=dk)
    elif kind == 1:  # share: paper plane
        d.polygon([(cx - 28 * k, cy - 2 * k), (cx + 28 * k, cy - 26 * k), (cx + 10 * k, cy + 28 * k), (cx + 1 * k, cy + 8 * k)], fill=dk)
        d.line([(cx + 1 * k, cy + 8 * k), (cx + 28 * k, cy - 26 * k)], fill=col, width=max(2, int(3 * k)))
    else:           # bell
        d.pieslice([cx - 22 * k, cy - 28 * k, cx + 22 * k, cy + 16 * k], 180, 360, fill=dk)
        d.polygon([(cx - 22 * k, cy - 6 * k), (cx + 22 * k, cy - 6 * k), (cx + 30 * k, cy + 18 * k), (cx - 30 * k, cy + 18 * k)], fill=dk)
        d.ellipse([cx - 7 * k, cy + 18 * k, cx + 7 * k, cy + 32 * k], fill=dk)
        d.ellipse([cx - 4 * k, cy - 36 * k, cx + 4 * k, cy - 28 * k], fill=dk)


def draw(d, cy, x, t_icons=(0.0, 0.5, 1.0), r=46, label_size=28):
    """x = seconds since the CTA started. Icons at three fixed columns, labels beneath."""
    for i, cx in enumerate((200, 540, 880)):
        u = out_back((x - t_icons[i]) / 0.4)
        if u <= 0.02: continue
        rr = r * min(1.15, u)
        if x > t_icons[i] + 0.4:   # gentle pulse
            rr *= 1 + 0.04 * math.sin((x - t_icons[i]) * 7)
        _icon(d, i, cx, cy, rr, COLS[i])
        text(d, cx, cy + r + 14, LABELS[i], label_size, INK, "m", stroke=2, alpha=out_cubic((x - t_icons[i] - 0.1) / 0.4))


def events(t0, t_icons=(0.0, 0.5, 1.0)):
    return [(t0 + t_icons[0], "pop", 700), (t0 + t_icons[1], "pop", 840), (t0 + t_icons[2], "ding")]
