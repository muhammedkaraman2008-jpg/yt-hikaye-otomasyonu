"""Kanal profil resmi (800x800) ve banner (2560x1440): yeni sezonun çizim stiliyle (rig + toon + sets).
python kanal/marka.py"""
import io
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import cairosvg  # noqa: E402
import numpy as np  # noqa: E402
import yaml  # noqa: E402
from PIL import Image, ImageFilter  # noqa: E402

from src import cartoon as C, cartoon2, rig, sets  # noqa: E402

OUT = os.path.dirname(os.path.abspath(__file__))
cast = json.load(open(os.path.join(ROOT, "state", "series.json"), encoding="utf-8"))["bible"]["characters"]
A = cast[0]
B = cast[1] if len(cast) > 1 else A
_hours = yaml.safe_load(open(os.path.join(ROOT, "config.yaml"), encoding="utf-8"))["youtube"]["publish_hours_tr"]
SAATLER = " · ".join(f"{h:02d}:00" for h in _hours)
AMBER, CORAL, INK = C.AMBER, C.CORAL, "#1a1528"


def _png(svg, w, h):
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(), output_width=w, output_height=h))).convert("RGB")


def _finish(img, grain=3.5):
    """Videodaki son işlem: bloom + hafif kontrast + gren."""
    a = np.asarray(img).astype(np.float32)
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    bright = (a * np.clip((lum - 170) / 85, 0, 1)[..., None]).astype(np.uint8)
    w, h = img.size
    glow = Image.fromarray(bright).resize((w // 4, h // 4)).filter(ImageFilter.GaussianBlur(9)).resize((w, h))
    a = 255 - (255 - a) * (255 - np.asarray(glow, np.float32) * 0.55) / 255
    a = (a - 128) * 1.06 + 128 + np.random.default_rng(7).normal(0, grain, (h, w, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _scene(figs, night=True):
    """1080x1920 koridor + karakterler (arka plan hafif bulanık, karakterler net)."""
    bg = _png(f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920">'
              f'<rect width="1080" height="1920" fill="#05050d"/>{sets.corridor(0.4)}'
              f'{cartoon2.atmosphere(night, "at")}</svg>', 1080, 1920).filter(ImageFilter.GaussianBlur(4))
    fg = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920">{figs}</svg>').encode()))).convert("RGBA")
    bg = bg.convert("RGBA")
    bg.alpha_composite(fg)
    return bg.convert("RGB")


def _arda(x, y, sc, uid):
    return rig.figure(A, dict(rig.phone_look(0.3, emotion="shocked"), x=x, y=y, sc=sc), uid=uid)


def _defne(x, y, sc, uid):
    return rig.figure(B, dict(rig.idle(1.1, emotion="suspicious", turn=-0.35, look=-0.4), x=x, y=y, sc=sc, face=-1),
                      uid=uid, rim="#ffd58a")


def avatar():
    # Arda yakın plan: yüz ve telefon, koridor arkada
    img = _scene(_arda(560, 1880, 1.5, "av"))
    img = img.crop((60, 260, 1060, 1260)).resize((800, 800), Image.LANCZOS)
    ring = _png('<svg xmlns="http://www.w3.org/2000/svg" width="800" height="800">'
                f'<circle cx="400" cy="400" r="384" fill="none" stroke="{AMBER}" stroke-width="32"/>'
                f'<circle cx="400" cy="400" r="368" fill="none" stroke="{INK}" stroke-width="6"/></svg>', 800, 800)
    mask = Image.new("L", (800, 800), 0)
    from PIL import ImageDraw
    ImageDraw.Draw(mask).ellipse((24, 24, 776, 776), fill=255)
    out = ring.copy()
    out.paste(_finish(img), (0, 0), mask)
    out.save(f"{OUT}/profil_resmi.png")


def banner():
    W, H = 2560, 1440
    # Koridoru 2560 genişliğe büyüt, ortasını al (kaçış noktası ortada kalır)
    sc = W / 1080
    scene = _scene(_defne(165, 1250, 0.44, "b1") + _arda(915, 1250, 0.44, "b2"))
    big = scene.resize((W, int(1920 * sc)), Image.LANCZOS)
    top = int(1920 * sc * 0.36)
    img = big.crop((0, top, W, top + H))
    cx = W / 2
    txt = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">'
           f'<defs><radialGradient id="dk" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#05040f" stop-opacity="0.55"/>'
           f'<stop offset="1" stop-color="#05040f" stop-opacity="0"/></radialGradient></defs>'
           f'<ellipse cx="{cx}" cy="720" rx="1000" ry="420" fill="url(#dk)"/>'
           f'<g transform="rotate(-2 {cx} 640)">'
           f'<rect x="{cx - 676}" y="544" width="1380" height="230" rx="18" fill="#05040f" opacity="0.5"/>'
           f'<rect x="{cx - 690}" y="530" width="1380" height="230" rx="18" fill="{AMBER}" stroke="{INK}" stroke-width="12"/>'
           + C._text(cx, 715, "SIRADAKİ PART", 190, fill=INK, font="Anton", weight="normal") + '</g>'
           f'<rect x="{cx - 560}" y="800" width="1120" height="86" rx="43" fill="{CORAL}" stroke="{INK}" stroke-width="8"/>'
           + C._text(cx, 862, f"Her gün {len(_hours)} part • {SAATLER}", 54, fill="#ffffff")
           + C._text(cx, 960, "Part part gizem ve gerilim hikâyeleri", 46, fill="#fff6dc", weight="normal")
           + '</svg>')
    t = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=txt.encode()))).convert("RGBA")
    img = _finish(img).convert("RGBA")
    img.alpha_composite(t)
    img.convert("RGB").save(f"{OUT}/banner.png")


if __name__ == "__main__":
    C.ensure_fonts()
    avatar()
    banner()
    print("kanal/profil_resmi.png, kanal/banner.png")
