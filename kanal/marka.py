"""Kanal profil resmi (800x800) ve banner (2560x1440) çizer: python kanal/marka.py"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import cairosvg
from src import cartoon as C

OUT = os.path.dirname(os.path.abspath(__file__))
NAVY, NAVY2 = "#1b2150", "#232a5c"
# banner karakterleri ilk seriden (kanalın tanınan yüzleri); arşiv yoksa güncel seri
_arc = os.path.join(OUT, "..", "state", "archive", "series_1.json")
_src = _arc if os.path.exists(_arc) else os.path.join(OUT, "..", "state", "series.json")
cast = json.load(open(_src, encoding="utf-8"))["bible"]["characters"]
import yaml
_hours = yaml.safe_load(open(os.path.join(OUT, "..", "config.yaml"), encoding="utf-8"))["youtube"]["publish_hours_tr"]
SAATLER = " · ".join(f"{h:02d}:00" for h in _hours)
A = cast[0]
B = cast[1] if len(cast) > 1 else A
Cc = cast[2] if len(cast) > 2 else A


def stars(w, h, n, seed=3):
    import random
    r = random.Random(seed)
    return "".join(f'<circle cx="{r.uniform(0, w):.0f}" cy="{r.uniform(0, h):.0f}" r="{r.uniform(2, 5):.1f}" '
                   f'fill="#fff6dc" opacity="{r.uniform(.25, .8):.2f}"/>' for _ in range(n))


def fig(look, emo, pose, x, y, sc, uid):
    g = f'<g transform="translate({x},{y}) scale({sc})">{C.character(look, emo, pose, False, uid)}</g>'
    return C._silhouette(g) + g


def avatar():
    W = H = 800
    s = [f'<rect width="{W}" height="{H}" fill="{NAVY}"/>', stars(W, H, 30),
         f'<circle cx="400" cy="420" r="330" fill="{NAVY2}"/>',
         f'<polygon points="440,760 140,120 740,120" fill="{C.TEAL}" opacity="0.10"/>',
         fig(A, "shocked", "phone", 400, 1230, 1.05, "av"),
         f'<circle cx="400" cy="400" r="384" fill="none" stroke="{C.AMBER}" stroke-width="32"/>']
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">{"".join(s)}</svg>'
    cairosvg.svg2png(bytestring=svg.encode(), write_to=f"{OUT}/profil_resmi.png", output_width=W, output_height=H)


def banner():
    W, H = 2560, 1440
    cx = W / 2
    s = [f'<rect width="{W}" height="{H}" fill="{NAVY}"/>', stars(W, H, 140, 9),
         f'<circle cx="2150" cy="300" r="90" fill="#fff6dc"/><circle cx="2190" cy="270" r="90" fill="{NAVY}"/>',
         f'<rect x="0" y="1040" width="{W}" height="400" fill="#151a3f"/>',
         fig(B, "worried", "stand", 330, 1180, 0.62, "b1"),
         fig(A, "shocked", "phone", 2230, 1180, 0.62, "b2"),
         # başlık bandı (güvenli alan: 1546x423 ortada)
         f'<g transform="rotate(-2 {cx} 640)"><rect x="{cx - 690}" y="530" width="1380" height="230" rx="18" fill="{C.AMBER}"/>',
         C._text(cx, 715, "SIRADAKİ PART", 190, fill=C.EYE, font="Anton", weight="normal"), '</g>',
         f'<rect x="{cx - 560}" y="800" width="1120" height="86" rx="43" fill="{C.CORAL}"/>',
         C._text(cx, 862, f"Her gün {len(_hours)} part • {SAATLER}", 54, fill="#ffffff"),
         C._text(cx, 960, "Part part gizem ve gerilim hikâyeleri", 46, fill="#fff6dc", weight="normal")]
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">{"".join(s)}</svg>'
    cairosvg.svg2png(bytestring=svg.encode(), write_to=f"{OUT}/banner.png", output_width=W, output_height=H)


if __name__ == "__main__":
    C.ensure_fonts()
    avatar()
    banner()
    print("kanal/profil_resmi.png, kanal/banner.png")
