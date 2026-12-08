"""Ücretsiz vektör çizim motoru: karakterler, mekânlar ve nesne sahneleri (SVG -> PNG).

Her sahne üç katman olarak çizilir:
  bg.png          arka plan (+ nesne sahnesiyse nesne)
  chars.png       karakterler (gözler açık), şeffaf
  chars_blink.png karakterler (gözler kapalı), şeffaf  -> kurgu sırasında göz kırpma
"""
import glob
import math
import os
import random
import shutil
import subprocess
from xml.sax.saxutils import escape

import cairosvg

W, H = 1080, 1920
INK = "#1d1b2e"
OUT = 10  # çizgi kalınlığı

# ---------------------------------------------------------------- seçenekler
SKINS = {"light": "#f6d2b0", "medium": "#e8b98f", "tan": "#c98e62", "dark": "#8d5a3b"}
HAIR_STYLES = ["bowl", "spiky", "long", "bun", "cap", "curly", "bald"]
HAIR_COLORS = {"black": "#2b2230", "brown": "#6b4026", "blonde": "#e5b84c", "red": "#b8442c",
               "gray": "#a7a4ad", "blue": "#3b5bdb"}
TOP_COLORS = {"navy": "#2c3e7a", "red": "#d64545", "green": "#3f9b6b", "yellow": "#f2b733",
              "purple": "#7a4fb5", "orange": "#ee7a32", "gray": "#7d808c", "white": "#eceef2",
              "black": "#2f2f38", "teal": "#2a9d9b", "pink": "#e58fb5"}
ACCESSORIES = ["none", "glasses", "headphones", "scarf", "beard", "mustache"]
EMOTIONS = ["neutral", "happy", "sad", "scared", "shocked", "worried", "angry", "thinking", "suspicious"]
POSES = ["stand", "phone", "point", "hands_up"]
SETTINGS = ["bedroom", "living_room", "kitchen", "school", "classroom", "street", "corridor",
            "elevator", "park", "rooftop", "plain"]
OBJECTS = ["none", "phone", "clock", "note", "door", "elevator_buttons", "question", "photo"]
EFFECTS = ["none", "shake", "flash_red", "flash_white"]


def ensure_fonts():
    """Paketlenmiş fontları sisteme tanıt (GitHub Actions'ta da çalışır)."""
    dst = os.path.expanduser("~/.fonts")
    os.makedirs(dst, exist_ok=True)
    new = False
    for f in glob.glob(os.path.join(os.path.dirname(__file__), "..", "assets", "fonts", "*.ttf")):
        t = os.path.join(dst, os.path.basename(f))
        if not os.path.exists(t):
            shutil.copy(f, t)
            new = True
    if new:
        subprocess.run(["fc-cache", "-f"], capture_output=True)


# ---------------------------------------------------------------- yardımcılar
def _svg(body, bg=None):
    rect = f'<rect width="{W}" height="{H}" fill="{bg}"/>' if bg else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'{rect}{body}</svg>')


def _png(svg, path):
    cairosvg.svg2png(bytestring=svg.encode("utf-8"), write_to=path, output_width=W, output_height=H)


def _shade(hex_color, f):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    if f < 1:
        r, g, b = (int(c * f) for c in (r, g, b))
    else:
        r, g, b = (int(c + (255 - c) * (f - 1)) for c in (r, g, b))
    return f"#{max(0, min(255, r)):02x}{max(0, min(255, g)):02x}{max(0, min(255, b)):02x}"


def _wrap(text, n):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines


def _text(x, y, s, size, fill=INK, font="Baloo 2", weight="bold", anchor="middle", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{escape(s)}</text>')


# ---------------------------------------------------------------- karakter
def _face(e, blink):
    """Yüz: kafa merkezine göre (0,0). Kafa yarıçapı 200."""
    s = []
    ey, ex = -5, 72
    # kaşlar
    brows = {"neutral": (0, -75), "happy": (-6, -85), "sad": (14, -78), "scared": (16, -92),
             "shocked": (-4, -100), "worried": (16, -84), "angry": (-20, -66), "thinking": (8, -82),
             "suspicious": (-14, -70)}[e]
    tilt, by = brows
    for side in (-1, 1):
        x = side * ex
        t = tilt * side if e != "thinking" else (tilt if side < 0 else -tilt)
        s.append(f'<line x1="{x - 34}" y1="{by + t}" x2="{x + 34}" y2="{by - t}" stroke="{INK}" '
                 f'stroke-width="13" stroke-linecap="round"/>')
    # gözler
    for side in (-1, 1):
        x = side * ex
        if blink or e == "happy":
            s.append(f'<path d="M {x - 30} {ey + 4} Q {x} {ey - 26 if e == "happy" else ey + 22} {x + 30} {ey + 4}" '
                     f'fill="none" stroke="{INK}" stroke-width="11" stroke-linecap="round"/>')
            continue
        r = {"shocked": 46, "scared": 44, "suspicious": 34}.get(e, 38)
        pr = {"shocked": 10, "scared": 11}.get(e, 15)
        px = {"thinking": 14, "suspicious": 10 * side}.get(e, 0)
        py = {"thinking": -12, "sad": 8}.get(e, 4)
        s.append(f'<circle cx="{x}" cy="{ey}" r="{r}" fill="#fff" stroke="{INK}" stroke-width="8"/>')
        s.append(f'<circle cx="{x + px}" cy="{ey + py}" r="{pr}" fill="{INK}"/>')
        if e in ("suspicious", "angry"):
            s.append(f'<path d="M {x - r - 4} {ey - 6} L {x + r + 4} {ey - 6} L {x + r + 4} {ey - r - 6} '
                     f'L {x - r - 4} {ey - r - 6} Z" fill="{{SKIN}}" stroke="none"/>')
            s.append(f'<line x1="{x - r}" y1="{ey - 6}" x2="{x + r}" y2="{ey - 6}" stroke="{INK}" stroke-width="8"/>')
    # ağız
    my = 92
    mouth = {
        "neutral": f'<line x1="-34" y1="{my}" x2="34" y2="{my}" stroke="{INK}" stroke-width="11" stroke-linecap="round"/>',
        "happy": f'<path d="M -58 {my - 12} Q 0 {my + 70} 58 {my - 12} Z" fill="#7a2532" stroke="{INK}" stroke-width="9" stroke-linejoin="round"/>'
                 f'<path d="M -40 {my + 14} Q 0 {my + 40} 40 {my + 14}" fill="#f07a8a"/>',
        "sad": f'<path d="M -40 {my + 18} Q 0 {my - 22} 40 {my + 18}" fill="none" stroke="{INK}" stroke-width="11" stroke-linecap="round"/>',
        "scared": f'<path d="M -46 {my + 10} q 11.5 -16 23 0 t 23 0 t 23 0 t 23 0" fill="none" stroke="{INK}" stroke-width="10" stroke-linecap="round"/>',
        "shocked": f'<ellipse cx="0" cy="{my + 10}" rx="30" ry="40" fill="#5a1f2a" stroke="{INK}" stroke-width="9"/>',
        "worried": f'<path d="M -36 {my + 8} Q -12 {my - 8} 6 {my + 4} T 40 {my}" fill="none" stroke="{INK}" stroke-width="10" stroke-linecap="round"/>',
        "angry": f'<path d="M -44 {my + 16} L -20 {my} L 20 {my} L 44 {my + 16}" fill="none" stroke="{INK}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>',
        "thinking": f'<line x1="-6" y1="{my + 4}" x2="36" y2="{my - 6}" stroke="{INK}" stroke-width="10" stroke-linecap="round"/>',
        "suspicious": f'<path d="M -34 {my + 6} Q 10 {my + 6} 40 {my - 14}" fill="none" stroke="{INK}" stroke-width="10" stroke-linecap="round"/>',
    }[e]
    s.append(mouth)
    if e == "happy":
        for side in (-1, 1):
            s.append(f'<ellipse cx="{side * 128}" cy="58" rx="30" ry="16" fill="#f28b8b" opacity="0.55"/>')
    if e in ("scared", "worried", "shocked"):
        s.append('<path d="M 168 -90 Q 150 -50 168 -40 Q 186 -50 168 -90 Z" fill="#8fd3f4" stroke="#1d1b2e" stroke-width="6"/>')
    if e == "angry":
        s.append(f'<g transform="translate(150,-150)" stroke="#d93a3a" stroke-width="10" stroke-linecap="round">'
                 f'<path d="M -20 -6 Q -6 -6 -6 -20 M 6 -20 Q 6 -6 20 -6 M 20 6 Q 6 6 6 20 M -6 20 Q -6 6 -20 6" fill="none"/></g>')
    return "".join(s)


def _hair_back(style, color):
    if style == "long":
        return (f'<path d="M -215 -40 Q -240 180 -170 300 L 170 300 Q 240 180 215 -40 Z" fill="{color}" '
                f'stroke="{INK}" stroke-width="{OUT}" stroke-linejoin="round"/>')
    if style == "bun":
        return f'<circle cx="0" cy="-225" r="78" fill="{color}" stroke="{INK}" stroke-width="{OUT}"/>'
    return ""


def _hair_front(style, color):
    st = f'fill="{color}" stroke="{INK}" stroke-width="{OUT}" stroke-linejoin="round"'
    if style in ("bowl", "long", "bun"):
        return (f'<path d="M -210 -20 C -230 -270 230 -270 210 -20 Q 190 -70 120 -95 Q 60 -60 0 -100 '
                f'Q -70 -60 -130 -95 Q -190 -70 -210 -20 Z" {st}/>')
    if style == "spiky":
        return (f'<path d="M -208 -30 L -230 -150 L -150 -160 L -150 -250 L -60 -205 L 0 -290 L 60 -205 '
                f'L 150 -250 L 150 -160 L 230 -150 L 208 -30 Q 120 -110 0 -105 Q -120 -110 -208 -30 Z" {st}/>')
    if style == "curly":
        bumps = "".join(f'<circle cx="{x}" cy="{y}" r="62" {st}/>' for x, y in
                        [(-170, -90), (-120, -170), (-40, -205), (40, -205), (120, -170), (170, -90)])
        return bumps + f'<path d="M -190 -70 Q 0 -230 190 -70 Q 0 -140 -190 -70 Z" fill="{color}"/>'
    if style == "cap":
        return (f'<path d="M -205 -60 C -215 -280 215 -280 205 -60 Z" {st}/>'
                f'<path d="M -60 -75 Q 120 -110 290 -55 Q 150 -30 -60 -60 Z" {st}/>'
                f'<circle cx="0" cy="-238" r="16" fill="{INK}"/>')
    return ""  # bald


def _accessory(acc, top):
    if acc == "glasses":
        return ('<g fill="none" stroke="#1d1b2e" stroke-width="10"><circle cx="-72" cy="-5" r="56"/>'
                '<circle cx="72" cy="-5" r="56"/><line x1="-16" y1="-10" x2="16" y2="-10"/></g>')
    if acc == "headphones":
        return ('<path d="M -215 0 C -230 -330 230 -330 215 0" fill="none" stroke="#1d1b2e" stroke-width="26"/>'
                '<rect x="-245" y="-50" width="60" height="110" rx="26" fill="#e64980" stroke="#1d1b2e" stroke-width="10"/>'
                '<rect x="185" y="-50" width="60" height="110" rx="26" fill="#e64980" stroke="#1d1b2e" stroke-width="10"/>')
    if acc == "beard":
        return (f'<path d="M -190 40 Q -170 230 0 235 Q 170 230 190 40 Q 120 150 0 150 Q -120 150 -190 40 Z" '
                f'fill="#4a3426" stroke="{INK}" stroke-width="8"/>')
    if acc == "mustache":
        return '<path d="M -70 72 Q -35 40 0 64 Q 35 40 70 72 Q 35 62 0 78 Q -35 62 -70 72 Z" fill="#4a3426" stroke="#1d1b2e" stroke-width="6"/>'
    return ""


def character(c, emotion="neutral", pose="stand", blink=False):
    """Ayak tabanı (0,0), yukarı doğru ~1000 birim. SVG grubu döner."""
    skin = SKINS.get(c.get("skin"), SKINS["light"])
    top = TOP_COLORS.get(c.get("top_color"), TOP_COLORS["navy"])
    pants = "#3a3f55" if c.get("top_color") != "black" else "#4b5069"
    hair = HAIR_COLORS.get(c.get("hair_color"), HAIR_COLORS["black"])
    style = c.get("hair_style", "bowl")
    acc = c.get("accessory", "none")
    emotion = emotion if emotion in EMOTIONS else "neutral"
    pose = pose if pose in POSES else "stand"
    st = f'stroke="{INK}" stroke-width="{OUT}" stroke-linejoin="round" stroke-linecap="round"'
    p = []
    # bacaklar + ayakkabı
    for x in (-62, 62):
        p.append(f'<rect x="{x - 22}" y="-260" width="44" height="235" rx="18" fill="{pants}" {st}/>')
        p.append(f'<ellipse cx="{x + (10 if x > 0 else -10)}" cy="-22" rx="52" ry="26" fill="#f4f4f6" {st}/>')
    # kollar (gövdenin arkasında başlayan)
    arms = {
        "stand": [((-140, -520), (-188, -400), (-182, -285)), ((140, -520), (188, -400), (182, -285))],
        "phone": [((-140, -520), (-188, -400), (-182, -285)), ((140, -520), (210, -400), (95, -440))],
        "point": [((-140, -520), (-188, -400), (-182, -285)), ((140, -520), (260, -560), (370, -610))],
        "hands_up": [((-140, -520), (-250, -650), (-275, -800)), ((140, -520), (250, -650), (275, -800))],
    }[pose]
    arm_svg = []
    for (a, b, cpt) in arms:
        d = f"M {a[0]} {a[1]} Q {b[0]} {b[1]} {cpt[0]} {cpt[1]}"
        arm_svg.append(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="70" stroke-linecap="round"/>')
        arm_svg.append(f'<path d="{d}" fill="none" stroke="{top}" stroke-width="50" stroke-linecap="round"/>')
        arm_svg.append(f'<circle cx="{cpt[0]}" cy="{cpt[1]}" r="30" fill="{skin}" {st}/>')
    # gövde (kapüşonlu)
    body = (f'<path d="M -150 -250 L -150 -470 Q -150 -585 -40 -590 L 40 -590 Q 150 -585 150 -470 '
            f'L 150 -250 Q 150 -230 130 -230 L -130 -230 Q -150 -230 -150 -250 Z" fill="{top}" {st}/>'
            f'<path d="M -95 -370 L 95 -370 L 80 -290 L -80 -290 Z" fill="{_shade(top, 0.82)}" stroke="{INK}" stroke-width="7" stroke-linejoin="round"/>'
            f'<line x1="-30" y1="-585" x2="-36" y2="-480" stroke="#fff" stroke-width="7" stroke-linecap="round"/>'
            f'<line x1="30" y1="-585" x2="36" y2="-480" stroke="#fff" stroke-width="7" stroke-linecap="round"/>')
    if acc == "scarf":
        body += (f'<path d="M -120 -600 Q 0 -540 120 -600 L 110 -540 Q 0 -500 -110 -540 Z" fill="#e8590c" {st}/>'
                 f'<rect x="40" y="-560" width="50" height="150" rx="14" fill="#e8590c" {st}/>')
    p.extend(arm_svg[:3])  # sol kol gövdenin arkasında
    p.append(body)
    p.extend(arm_svg[3:])
    if pose == "phone":
        p.append(f'<g transform="rotate(-12 70 -470)"><rect x="20" y="-560" width="110" height="190" rx="18" '
                 f'fill="#2a2d3a" {st}/><rect x="32" y="-545" width="86" height="160" rx="8" fill="#9fe3ff"/></g>'
                 f'<circle cx="95" cy="-440" r="30" fill="{skin}" {st}/>')
    # kafa
    head = [f'<g transform="translate(0,-790)">', _hair_back(style, hair),
            f'<circle cx="0" cy="0" r="200" fill="{skin}" {st}/>',
            f'<ellipse cx="-203" cy="10" rx="24" ry="36" fill="{skin}" {st}/>',
            f'<ellipse cx="203" cy="10" rx="24" ry="36" fill="{skin}" {st}/>',
            _face(emotion, blink).replace("{SKIN}", skin),
            _hair_front(style, hair), _accessory(acc, top), '</g>']
    p.extend(head)
    return "".join(p)


# ---------------------------------------------------------------- mekânlar
def _window(x, y, w, h, night, curtain="#2f6f73"):
    sky = "#1b2350" if night else "#9bd4f5"
    s = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{sky}" stroke="{INK}" stroke-width="{OUT}"/>']
    if night:
        s.append(f'<circle cx="{x + w * 0.7}" cy="{y + h * 0.3}" r="{w * 0.12}" fill="#f8f1c8"/>')
        rnd = random.Random(x + y)
        for _ in range(7):
            s.append(f'<circle cx="{x + rnd.uniform(10, w - 10)}" cy="{y + rnd.uniform(10, h * 0.7)}" r="4" fill="#fff"/>')
    else:
        s.append(f'<circle cx="{x + w * 0.7}" cy="{y + h * 0.3}" r="{w * 0.14}" fill="#ffd84d"/>')
        s.append(f'<rect x="{x}" y="{y + h * 0.7}" width="{w}" height="{h * 0.3}" fill="#c8a27a"/>'
                 f'<rect x="{x + w * 0.15}" y="{y + h * 0.55}" width="{w * 0.25}" height="{h * 0.45}" fill="#d9b48a" stroke="{INK}" stroke-width="5"/>')
    s.append(f'<line x1="{x + w / 2}" y1="{y}" x2="{x + w / 2}" y2="{y + h}" stroke="{INK}" stroke-width="8"/>')
    s.append(f'<rect x="{x - 40}" y="{y - 30}" width="70" height="{h + 80}" fill="{curtain}" stroke="{INK}" stroke-width="8"/>'
             f'<rect x="{x + w - 30}" y="{y - 30}" width="70" height="{h + 80}" fill="{curtain}" stroke="{INK}" stroke-width="8"/>')
    return "".join(s)


def _floor(y, color):
    return (f'<rect x="0" y="{y}" width="{W}" height="{H - y}" fill="{color}"/>'
            f'<line x1="0" y1="{y}" x2="{W}" y2="{y}" stroke="{INK}" stroke-width="6" opacity="0.5"/>')


def _night(body, night, strength=0.45):
    if not night:
        return body
    return body + f'<rect width="{W}" height="{H}" fill="#0b1240" opacity="{strength}"/>'


def background(setting, night=False):
    fy = 1500  # zemin çizgisi
    s = []
    if setting == "bedroom":
        s.append(f'<rect width="{W}" height="{H}" fill="#5b4b8a"/>')
        s.append(_window(620, 380, 300, 420, night))
        s.append(_floor(fy, "#3a5a8c"))
        s.append(f'<rect x="-20" y="1260" width="560" height="120" rx="30" fill="#e9ecef" stroke="{INK}" stroke-width="{OUT}"/>'
                 f'<rect x="-20" y="1350" width="600" height="170" rx="20" fill="#d9703f" stroke="{INK}" stroke-width="{OUT}"/>'
                 f'<rect x="40" y="1200" width="200" height="110" rx="40" fill="#fff" stroke="{INK}" stroke-width="{OUT}"/>')
        s.append(f'<rect x="760" y="1280" width="180" height="230" fill="#8a5a3c" stroke="{INK}" stroke-width="{OUT}"/>'
                 f'<path d="M 800 1280 L 820 1160 L 880 1160 L 900 1280 Z" fill="{"#ffe066" if night else "#f1f3f5"}" stroke="{INK}" stroke-width="8"/>')
    elif setting == "living_room":
        s.append(f'<rect width="{W}" height="{H}" fill="#4c3b6e"/>')
        s.append(_window(640, 350, 300, 450, night))
        s.append(_floor(fy, "#2c4a6e"))
        s.append(f'<rect x="-30" y="1300" width="1140" height="230" rx="40" fill="#e0603a" stroke="{INK}" stroke-width="{OUT}"/>'
                 f'<rect x="-30" y="1230" width="1140" height="110" rx="40" fill="#c94e2c" stroke="{INK}" stroke-width="{OUT}"/>'
                 f'<ellipse cx="540" cy="1720" rx="430" ry="70" fill="#2f6f73" opacity="0.8"/>')
    elif setting == "kitchen":
        s.append(f'<rect width="{W}" height="{H}" fill="#f3e3c3"/>')
        for i in range(0, W, 90):
            for j in range(900, 1250, 90):
                s.append(f'<rect x="{i}" y="{j}" width="90" height="90" fill="none" stroke="#d8c39b" stroke-width="4"/>')
        s.append(_window(380, 330, 320, 380, night, curtain="#e07a5f"))
        s.append(f'<rect x="0" y="1250" width="{W}" height="300" fill="#7a5c45" stroke="{INK}" stroke-width="{OUT}"/>'
                 f'<rect x="0" y="1230" width="{W}" height="40" fill="#e9ecef" stroke="{INK}" stroke-width="8"/>'
                 f'<rect x="850" y="600" width="230" height="950" rx="20" fill="#dee2e6" stroke="{INK}" stroke-width="{OUT}"/>')
        s.append(_floor(1550, "#b08968"))
    elif setting == "school":
        s.append(f'<rect width="{W}" height="{H}" fill="#e7e2d3"/>')
        for i, x in enumerate(range(20, W, 175)):
            col = ["#3f8fd2", "#e5534b", "#3fae74"][i % 3]
            s.append(f'<rect x="{x}" y="620" width="160" height="880" fill="{col}" stroke="{INK}" stroke-width="{OUT}"/>'
                     f'<line x1="{x + 30}" y1="680" x2="{x + 130}" y2="680" stroke="{INK}" stroke-width="6"/>'
                     f'<line x1="{x + 30}" y1="710" x2="{x + 130}" y2="710" stroke="{INK}" stroke-width="6"/>'
                     f'<rect x="{x + 120}" y="1020" width="18" height="60" rx="6" fill="#f1f3f5" stroke="{INK}" stroke-width="5"/>')
        s.append(_floor(fy, "#b9b2a0"))
    elif setting == "classroom":
        s.append(f'<rect width="{W}" height="{H}" fill="#f1e6cc"/>')
        s.append(f'<rect x="90" y="420" width="900" height="480" fill="#2f5d50" stroke="#7a5230" stroke-width="28"/>'
                 f'<path d="M 160 520 q 60 -40 120 0 t 120 0" stroke="#fff" stroke-width="6" fill="none" opacity="0.7"/>')
        s.append(_floor(fy, "#c9a77c"))
        s.append(f'<rect x="60" y="1380" width="380" height="40" fill="#a0703f" stroke="{INK}" stroke-width="8"/>'
                 f'<rect x="640" y="1380" width="380" height="40" fill="#a0703f" stroke="{INK}" stroke-width="8"/>')
    elif setting == "street":
        sky = "#1b2350" if night else "#a5d8ff"
        s.append(f'<rect width="{W}" height="{H}" fill="{sky}"/>')
        rnd = random.Random(7)
        x = -20
        while x < W:
            w = rnd.randint(170, 260)
            h = rnd.randint(500, 900)
            col = rnd.choice(["#e9a46a", "#d1738a", "#7aa5c9", "#c9b37a", "#8fb996"])
            s.append(f'<rect x="{x}" y="{1450 - h}" width="{w}" height="{h}" fill="{col}" stroke="{INK}" stroke-width="{OUT}"/>')
            for wy in range(1450 - h + 60, 1400, 130):
                for wx in range(x + 30, x + w - 50, 80):
                    lit = night and rnd.random() < 0.5
                    s.append(f'<rect x="{wx}" y="{wy}" width="44" height="60" fill="{"#ffe066" if lit else "#4a5b7a"}" stroke="{INK}" stroke-width="5"/>')
            x += w
        s.append(f'<rect x="0" y="1450" width="{W}" height="{H - 1450}" fill="#868e96"/>'
                 f'<rect x="0" y="1450" width="{W}" height="60" fill="#adb5bd" stroke="{INK}" stroke-width="6"/>'
                 f'<rect x="880" y="900" width="22" height="560" fill="#495057" stroke="{INK}" stroke-width="6"/>'
                 f'<ellipse cx="891" cy="900" rx="60" ry="26" fill="{"#ffe066" if night else "#dee2e6"}" stroke="{INK}" stroke-width="6"/>')
        if night:
            s.append('<path d="M 891 920 L 720 1450 L 1060 1450 Z" fill="#ffe066" opacity="0.18"/>')
        return _svg("".join(s))
    elif setting == "corridor":
        s.append(f'<rect width="{W}" height="{H}" fill="#cbb89d"/>')
        s.append(f'<polygon points="0,300 1080,300 760,700 320,700" fill="#e9dcc5" stroke="{INK}" stroke-width="8"/>'
                 f'<polygon points="320,700 760,700 760,1250 320,1250" fill="#a3907a" stroke="{INK}" stroke-width="8"/>'
                 f'<polygon points="0,1700 1080,1700 760,1250 320,1250" fill="#7d6b5a" stroke="{INK}" stroke-width="8"/>'
                 f'<polygon points="40,520 230,610 230,1340 40,1520" fill="#8a5a3c" stroke="{INK}" stroke-width="8"/>'
                 f'<polygon points="1040,520 850,610 850,1340 1040,1520" fill="#8a5a3c" stroke="{INK}" stroke-width="8"/>'
                 f'<rect x="490" y="900" width="100" height="350" fill="#5c3d2e" stroke="{INK}" stroke-width="6"/>'
                 f'<ellipse cx="540" cy="360" rx="90" ry="20" fill="{"#ffe066" if not night else "#ffd43b"}" stroke="{INK}" stroke-width="6"/>')
        return _svg(_night("".join(s), night, 0.5))
    elif setting == "elevator":
        s.append(f'<rect width="{W}" height="{H}" fill="#adb5bd"/>')
        s.append(f'<rect x="0" y="0" width="{W}" height="1560" fill="#ced4da"/>'
                 f'<rect x="60" y="140" width="960" height="1420" fill="#dee2e6" stroke="{INK}" stroke-width="{OUT}"/>'
                 f'<line x1="540" y1="140" x2="540" y2="1560" stroke="{INK}" stroke-width="8"/>'
                 f'<rect x="440" y="60" width="200" height="60" rx="10" fill="#212529" stroke="{INK}" stroke-width="6"/>')
        s.append(_floor(1560, "#868e96"))
    elif setting == "park":
        sky = "#1b2350" if night else "#a5d8ff"
        s.append(f'<rect width="{W}" height="{H}" fill="{sky}"/>'
                 f'<ellipse cx="300" cy="1350" rx="700" ry="300" fill="#69b578"/>'
                 f'<ellipse cx="900" cy="1400" rx="600" ry="260" fill="#5aa469"/>'
                 f'<rect x="0" y="1450" width="{W}" height="{H - 1450}" fill="#7cc47f"/>'
                 f'<rect x="830" y="900" width="60" height="560" fill="#7a5230" stroke="{INK}" stroke-width="8"/>'
                 f'<circle cx="860" cy="820" r="220" fill="#3f8f4f" stroke="{INK}" stroke-width="{OUT}"/>')
        if not night:
            s.append('<circle cx="200" cy="300" r="90" fill="#ffd84d"/>')
        return _svg(_night("".join(s), night, 0.35))
    elif setting == "rooftop":
        sky = "#141a3f" if night else "#ffb380"
        s.append(f'<rect width="{W}" height="{H}" fill="{sky}"/>')
        rnd = random.Random(3)
        for x in range(0, W, 120):
            h = rnd.randint(200, 600)
            s.append(f'<rect x="{x}" y="{1300 - h}" width="110" height="{h}" fill="#2b2f4a"/>')
        if night:
            s.append('<circle cx="820" cy="320" r="90" fill="#f8f1c8"/>')
        s.append(f'<rect x="0" y="1300" width="{W}" height="{H - 1300}" fill="#5c5f73"/>'
                 f'<rect x="0" y="1300" width="{W}" height="50" fill="#868e96" stroke="{INK}" stroke-width="6"/>')
        return _svg("".join(s))
    else:  # plain: referanstaki gibi açık radyal zemin
        return _svg(f'<defs><radialGradient id="g" cx="50%" cy="45%" r="70%"><stop offset="0" stop-color="#fffaf0"/>'
                    f'<stop offset="1" stop-color="{"#3b3f5c" if night else "#e9e4da"}"/></radialGradient></defs>'
                    f'<rect width="{W}" height="{H}" fill="url(#g)"/>')
    return _svg(_night("".join(s), night))


# ---------------------------------------------------------------- nesne sahneleri
def _rings(color):
    return "".join(f'<circle cx="540" cy="900" r="{r}" fill="none" stroke="{color}" stroke-width="8" opacity="{0.35 - r / 4000}"/>'
                   for r in range(260, 1000, 110))


def object_layer(obj):
    t = obj.get("type", "none")
    text = obj.get("text", "") or ""
    s = []
    if t == "phone":
        s.append(_rings("#74c0fc"))
        s.append(f'<rect x="250" y="360" width="580" height="1100" rx="70" fill="#20222e" stroke="{INK}" stroke-width="{OUT}"/>'
                 f'<rect x="280" y="420" width="520" height="980" rx="30" fill="#f8f9fa"/>'
                 f'<rect x="280" y="420" width="520" height="140" rx="30" fill="#4263eb"/>'
                 f'<rect x="280" y="500" width="520" height="60" fill="#4263eb"/>'
                 f'<circle cx="345" cy="490" r="36" fill="#dbe4ff"/>')
        s.append(_text(400, 505, (obj.get("sender") or "Bilinmeyen")[:18], 40, fill="#fff", anchor="start"))
        lines = _wrap(text, 15)[:8]
        bh = 74 * len(lines) + 56
        s.append(f'<rect x="310" y="620" width="470" height="{bh}" rx="30" fill="#e9ecef" stroke="#ced4da" stroke-width="4"/>')
        for i, ln in enumerate(lines):
            s.append(_text(336, 690 + i * 74, ln, 56, anchor="start", weight="600"))
        if obj.get("time"):
            s.append(_text(760, 620 + bh + 50, obj["time"], 34, fill="#868e96", anchor="end"))
    elif t == "clock":
        s.append(_rings("#ff6b6b"))
        s.append(f'<rect x="170" y="680" width="740" height="420" rx="60" fill="#2b2d42" stroke="{INK}" stroke-width="{OUT}"/>'
                 f'<rect x="220" y="730" width="640" height="320" rx="24" fill="#111"/>'
                 f'<rect x="260" y="1100" width="80" height="60" fill="#2b2d42" stroke="{INK}" stroke-width="8"/>'
                 f'<rect x="740" y="1100" width="80" height="60" fill="#2b2d42" stroke="{INK}" stroke-width="8"/>')
        s.append(_text(540, 970, obj.get("time") or text or "03:17", 210, fill="#ff3b3b", font="DejaVu Sans Mono"))
    elif t == "note":
        lines = _wrap(text, 12)[:6]
        s.append(f'<g transform="rotate(-5 540 900)"><rect x="200" y="520" width="680" height="760" fill="#fff9db" '
                 f'stroke="{INK}" stroke-width="{OUT}"/>')
        for y in range(715, 1260, 105):
            s.append(f'<line x1="230" y1="{y}" x2="850" y2="{y}" stroke="#a5d8ff" stroke-width="4"/>')
        s.append(f'<rect x="470" y="490" width="140" height="60" fill="#ffd43b" opacity="0.8"/>')
        for i, ln in enumerate(lines):
            s.append(_text(540, 700 + i * 105, ln, 112, font="Caveat", weight="bold", fill="#1c3d8f"))
        s.append('</g>')
    elif t == "door":
        s.append(f'<rect x="270" y="420" width="540" height="1100" fill="#3b2f2f" stroke="{INK}" stroke-width="{OUT}"/>'
                 f'<rect x="300" y="450" width="480" height="1070" fill="#fff3bf"/>'
                 f'<polygon points="300,450 600,520 600,1470 300,1520" fill="#8a5a3c" stroke="{INK}" stroke-width="{OUT}"/>'
                 f'<circle cx="565" cy="1000" r="18" fill="#ffd43b" stroke="{INK}" stroke-width="6"/>'
                 f'<polygon points="600,1520 780,1520 1080,1920 420,1920" fill="#fff3bf" opacity="0.45"/>')
        if text:
            s.append(_text(690, 560, text[:6], 70, fill="#3b2f2f", font="Bangers", weight="normal"))
    elif t == "elevator_buttons":
        s.append(f'<rect x="330" y="300" width="420" height="1320" rx="40" fill="#adb5bd" stroke="{INK}" stroke-width="{OUT}"/>')
        hl = (text or "8").strip()
        labels = [str(i) for i in range(7, 0, -1)]
        if hl not in labels:
            labels.insert(0, hl)
        for i, lb in enumerate(labels[:8]):
            y = 420 + i * 150
            on = lb == hl
            s.append(f'<circle cx="540" cy="{y}" r="58" fill="{"#ffe066" if on else "#e9ecef"}" stroke="{INK}" stroke-width="8"/>')
            if on:
                s.append(f'<circle cx="540" cy="{y}" r="90" fill="none" stroke="#ffe066" stroke-width="10" opacity="0.6"/>')
            s.append(_text(540, y + 26, lb, 70, fill=INK))
    elif t == "question":
        s.append(_rings("#845ef7"))
        s.append(_text(540, 1200, "?", 900, fill="#845ef7", font="Bangers", weight="normal",
                       extra=f'stroke="{INK}" stroke-width="18"'))
    elif t == "photo":
        s.append(f'<g transform="rotate(4 540 900)"><rect x="220" y="480" width="640" height="800" fill="#fff" '
                 f'stroke="{INK}" stroke-width="{OUT}"/><rect x="260" y="520" width="560" height="560" fill="#c9b79c"/>'
                 f'<circle cx="540" cy="760" r="110" fill="#8d7b68"/><rect x="420" y="860" width="240" height="220" rx="60" fill="#8d7b68"/>')
        s.append(_text(540, 1200, (text or "")[:20], 64, font="Caveat", fill="#495057"))
        s.append('</g>')
    return "".join(s)


# ---------------------------------------------------------------- sahne
def render_scene(scene, cast, out_dir, idx):
    """scene: setting, night, shot, characters[{name,emotion,pose}], object{...}. Dosya yollarını döner."""
    ensure_fonts()
    os.makedirs(out_dir, exist_ok=True)
    night = bool(scene.get("night"))
    obj = scene.get("object") or {"type": "none"}
    is_obj = scene.get("shot") == "object" and obj.get("type", "none") != "none"
    setting = "plain" if is_obj else scene.get("setting", "plain")
    bg_svg = background(setting if setting in SETTINGS else "plain", night)
    if is_obj:
        bg_svg = bg_svg.replace("</svg>", object_layer(obj) + "</svg>")
    bg = os.path.join(out_dir, f"scene_{idx:02d}_bg.png")
    _png(bg_svg, bg)

    chars = [c for c in scene.get("characters", []) if c.get("name") in cast][:2]
    if is_obj:
        chars = []
    paths = {"bg": bg, "chars": None, "blink": None}
    if not chars:
        return paths
    close = scene.get("shot") == "closeup" and len(chars) == 1
    if close:
        places = [(540, 2380, 1.75)]
    elif len(chars) == 1:
        places = [(540, 1740, 1.1)]
    else:
        places = [(300, 1740, 0.92), (790, 1740, 0.92)]
    for blink in (False, True):
        g = []
        for (x, y, sc), ch in zip(places, chars):
            look = cast[ch["name"]]
            g.append(f'<ellipse cx="{x}" cy="{y - 10}" rx="{190 * sc}" ry="{30 * sc}" fill="#000" opacity="0.18"/>' if not close else "")
            g.append(f'<g transform="translate({x},{y}) scale({sc})">'
                     f'{character(look, ch.get("emotion", "neutral"), ch.get("pose", "stand"), blink)}</g>')
        p = os.path.join(out_dir, f"scene_{idx:02d}_chars{'_blink' if blink else ''}.png")
        _png(_svg("".join(g)), p)
        paths["blink" if blink else "chars"] = p
    return paths


def scene_variants(scene, cast, out_dir, idx):
    """Hızlı kurgu için sahnenin kesme varyantları: geniş <-> yakın plan dönüşümü."""
    base = render_scene(scene, cast, out_dir, idx)
    chars = [c for c in scene.get("characters", []) if c.get("name") in cast]
    if scene.get("shot") == "object" or not chars:
        return [base]
    alt = dict(scene)
    if scene.get("shot") == "closeup":
        alt["shot"] = "wide"
        alt["characters"] = chars[:1]
    else:
        alt["shot"] = "closeup"
        alt["characters"] = chars[-1:] if len(chars) > 1 else chars[:1]
    return [base, render_scene(alt, cast, out_dir, idx * 10 + 100)]


def preview(cast, scene, path):
    """Katmanları tek PNG'de birleştirir (önizleme için)."""
    import tempfile
    d = tempfile.mkdtemp()
    p = render_scene(scene, cast, d, 0)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", p["bg"]]
    if p["chars"]:
        cmd += ["-i", p["chars"], "-filter_complex", "[0][1]overlay=0:0"]
    cmd += ["-frames:v", "1", path]
    subprocess.run(cmd, check=True)
    shutil.rmtree(d)
    return path
