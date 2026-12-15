"""MerakLab çizim motoru (ücretsiz, SVG -> PNG).

Görsel kimlik:
  * dış çizgi yok; "kesik kâğıt" şekiller + kaymış gölge
  * hap şeklinde uzun kafalar, yüzde iki tonlu (tek ışık kaynağı) gölge
  * gece/gizem paleti: lacivert-mor zemin + tek vurgu rengi (kehribar)
  * çapraz ışık huzmeleri ve karakterlerin uzun çapraz gölgeleri

Her sahne üç katman: bg.png, chars.png, chars_blink.png (göz kırpma için).
"""
import glob
import os
import random
import re
import shutil
import subprocess
from xml.sax.saxutils import escape

import cairosvg

W, H = 1080, 1920

# ---------------------------------------------------------------- seçenekler
SKINS = {"light": "#f3cfae", "medium": "#dca983", "tan": "#b98260", "dark": "#7d5039"}
HAIR_STYLES = ["bowl", "spiky", "long", "bun", "cap", "curly", "bald"]
HAIR_COLORS = {"black": "#1c1a2b", "brown": "#5a3826", "blonde": "#e2b65c", "red": "#a8412c",
               "gray": "#a9a6b3", "blue": "#3d57c9"}
TOP_COLORS = {"navy": "#34418a", "red": "#c9434b", "green": "#3c8f6a", "yellow": "#e9a93a",
              "purple": "#6f4bb0", "orange": "#e2733a", "gray": "#6e7282", "white": "#e8e4dc",
              "black": "#272634", "teal": "#2b9b98", "pink": "#d98aae"}
ACCESSORIES = ["none", "glasses", "headphones", "scarf", "beard", "mustache"]
EMOTIONS = ["neutral", "happy", "sad", "scared", "shocked", "worried", "angry", "thinking", "suspicious"]
POSES = ["stand", "phone", "point", "hands_up"]
SETTINGS = ["bedroom", "living_room", "kitchen", "school", "classroom", "street", "corridor",
            "elevator", "park", "rooftop", "plain"]
OBJECTS = ["none", "phone", "clock", "note", "door", "elevator_buttons", "question", "photo"]
EFFECTS = ["none", "shake", "flash_red", "flash_white"]

EYE = "#17152a"
# Çizim sürümü: "v1" (sade) ya da "v2" (gelişmiş, cartoon2.py). main.py seri formatına göre ayarlar.
ART = "v1"
AMBER = "#ffb547"
CORAL = "#ff6b6b"
TEAL = "#3fd0c9"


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


def _text(x, y, s, size, fill=EYE, font="Baloo 2", weight="bold", anchor="middle", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{escape(s)}</text>')


def _silhouette(svg_group, color="#0b0a1a", opacity=0.28, dx=16, dy=14):
    """Kesik kâğıt gölgesi: aynı şekli tek renk ve kaydırılmış çiz."""
    g = re.sub(r'fill="(?!none)[^"]+"', f'fill="{color}"', svg_group)
    g = re.sub(r'stroke="(?!none)[^"]+"', f'stroke="{color}"', g)
    g = re.sub(r'opacity="[^"]+"', '', g)
    g = re.sub(r'id="([^"]+)"', r'id="s\1"', g)
    g = re.sub(r'url\(#([^)]+)\)', r'url(#s\1)', g)
    return f'<g transform="translate({dx},{dy})" opacity="{opacity}">{g}</g>'


def _pal(night):
    if night:
        return dict(wall="#232a5c", wall2="#1b2150", floor="#151a3f", floor2="#11153a", furn="#2f3878",
                    furn2="#3b4590", accent=AMBER, light=AMBER, sky="#2a3478", sky2="#1a2058", win="#ffe7a3")
    return dict(wall="#efe3cf", wall2="#e5d5bc", floor="#cdb293", floor2="#bea283", furn="#6f8fb8",
                furn2="#5d7ba3", accent="#d9774b", light="#fff4d6", sky="#a9d3ee", sky2="#cde6f5", win="#fff6dc")


# ---------------------------------------------------------------- karakter
def _eyes(e, blink):
    s = []
    ex, ey = 56, -8
    if blink:
        for side in (-1, 1):
            s.append(f'<rect x="{side * ex - 22}" y="{ey - 4}" width="44" height="10" rx="5" fill="{EYE}"/>')
        return "".join(s)
    for side in (-1, 1):
        x = side * ex
        if e == "happy":
            s.append(f'<path d="M {x - 22} {ey + 8} Q {x} {ey - 22} {x + 22} {ey + 8}" fill="none" stroke="{EYE}" '
                     f'stroke-width="11" stroke-linecap="round"/>')
        elif e in ("scared", "shocked"):
            r = 34 if e == "shocked" else 30
            s.append(f'<circle cx="{x}" cy="{ey}" r="{r}" fill="#fbf7ef"/>')
            s.append(f'<circle cx="{x}" cy="{ey + 2}" r="{9 if e == "shocked" else 11}" fill="{EYE}"/>')
        elif e == "suspicious":
            s.append(f'<ellipse cx="{x}" cy="{ey + 6}" rx="19" ry="14" fill="{EYE}"/>')
            s.append(f'<rect x="{x - 26}" y="{ey - 14}" width="52" height="14" rx="4" fill="SKINCOLOR"/>')
            s.append(f'<rect x="{x - 26}" y="{ey - 4}" width="52" height="8" rx="4" fill="{EYE}"/>')
        else:
            dy = 8 if e == "sad" else 0
            s.append(f'<ellipse cx="{x}" cy="{ey + dy}" rx="17" ry="25" fill="{EYE}"/>')
            hx, hy = (-4, -14) if e == "thinking" else (5, -9)
            s.append(f'<circle cx="{x + hx}" cy="{ey + dy + hy}" r="6.5" fill="#ffffff"/>')
    return "".join(s)


def _brows(e):
    tilt = {"neutral": 0, "happy": -4, "sad": 12, "scared": 14, "shocked": -2, "worried": 14,
            "angry": -16, "thinking": 0, "suspicious": -8}[e]
    y = {"shocked": -78, "scared": -72, "angry": -48, "suspicious": -50}.get(e, -62)
    s = []
    for side in (-1, 1):
        rot = tilt * side
        yy = y
        if e == "thinking" and side == 1:
            rot, yy = -10, y - 16
        s.append(f'<rect x="{side * 56 - 26}" y="{yy - 7}" width="52" height="14" rx="7" fill="{EYE}" '
                 f'transform="rotate({rot} {side * 56} {yy})"/>')
    return "".join(s)


def _mouth(e):
    y = 78
    return {
        "neutral": f'<rect x="-18" y="{y - 5}" width="36" height="10" rx="5" fill="{EYE}"/>',
        "happy": f'<path d="M -32 {y - 8} Q 0 {y + 36} 32 {y - 8} Z" fill="{EYE}"/>'
                 f'<path d="M -18 {y + 10} Q 0 {y + 22} 18 {y + 10} Z" fill="#e86b7b"/>',
        "sad": f'<path d="M -24 {y + 12} Q 0 {y - 12} 24 {y + 12}" fill="none" stroke="{EYE}" stroke-width="10" stroke-linecap="round"/>',
        "scared": f'<path d="M -30 {y + 4} l 10 -10 l 10 10 l 10 -10 l 10 10 l 10 -10" fill="none" stroke="{EYE}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>',
        "shocked": f'<ellipse cx="0" cy="{y + 8}" rx="20" ry="28" fill="{EYE}"/>',
        "worried": f'<path d="M -24 {y + 6} Q -8 {y - 6} 4 {y + 2} T 26 {y}" fill="none" stroke="{EYE}" stroke-width="9" stroke-linecap="round"/>',
        "angry": f'<path d="M -28 {y + 10} L -10 {y} L 10 {y} L 28 {y + 10}" fill="none" stroke="{EYE}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>',
        "thinking": f'<rect x="4" y="{y - 5}" width="30" height="10" rx="5" fill="{EYE}" transform="rotate(-12 20 {y})"/>',
        "suspicious": f'<path d="M -22 {y + 4} Q 8 {y + 6} 28 {y - 10}" fill="none" stroke="{EYE}" stroke-width="9" stroke-linecap="round"/>',
    }[e]


def _hair_back(style, color):
    if style == "long":
        return f'<rect x="-175" y="-240" width="350" height="500" rx="165" fill="{color}"/>'
    if style == "bun":
        return f'<circle cx="0" cy="-238" r="64" fill="{color}"/>'
    return ""


def _hair_front(style, color):
    dark = _shade(color, 0.8)
    if style in ("bowl", "long", "bun"):
        return (f'<path d="M -150 -40 L -150 -70 A 150 150 0 0 1 150 -70 L 150 -40 '
                f'Q 120 -60 70 -66 L 30 -100 L -10 -64 Q -90 -62 -150 -40 Z" fill="{color}"/>'
                f'<path d="M 60 -208 A 150 150 0 0 1 150 -70 L 150 -40 Q 120 -60 70 -66 Z" fill="{dark}"/>')
    if style == "spiky":  # yana taranmış dalgalı perçem
        return (f'<path d="M -150 -30 L -150 -70 A 150 150 0 0 1 150 -70 L 150 -30 Q 120 -90 60 -80 '
                f'Q 0 -70 -40 -120 Q -100 -70 -150 -30 Z" fill="{color}"/>'
                f'<path d="M -150 -90 Q -150 -300 60 -300 Q 40 -275 50 -255 Q 170 -280 205 -170 '
                f'Q 175 -180 160 -150 Q 120 -120 60 -150 Q -40 -190 -150 -90 Z" fill="{color}"/>'
                f'<path d="M 50 -255 Q 170 -280 205 -170 Q 175 -180 160 -150 Q 120 -120 60 -150 Q 110 -200 50 -255 Z" fill="{dark}"/>')
    if style == "curly":
        return "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color if x < 60 else dark}"/>' for x, y, r in
                       [(-140, -60, 50), (-120, -140, 58), (-55, -195, 62), (25, -205, 62), (100, -170, 60),
                        (145, -90, 52), (-20, -130, 70), (60, -120, 60)])
    if style == "cap":  # bere
        return (f'<rect x="-160" y="-250" width="320" height="185" rx="80" fill="{color}"/>'
                f'<rect x="-168" y="-105" width="336" height="58" rx="22" fill="{dark}"/>'
                f'<circle cx="0" cy="-262" r="34" fill="{_shade(color, 1.25)}"/>'
                + "".join(f'<rect x="{x}" y="-235" width="10" height="120" rx="5" fill="{dark}" opacity="0.5"/>'
                          for x in (-100, -50, 0, 50, 100)))
    return '<ellipse cx="-50" cy="-150" rx="34" ry="16" fill="#ffffff" opacity="0.25"/>'  # kel: parlama


def _accessory(acc):
    if acc == "glasses":
        return ('<g fill="none" stroke="#17152a" stroke-width="9">'
                '<rect x="-100" y="-50" width="88" height="76" rx="22"/><rect x="12" y="-50" width="88" height="76" rx="22"/>'
                '<line x1="-12" y1="-20" x2="12" y2="-20"/></g>')
    if acc == "headphones":
        return (f'<path d="M -150 -20 C -160 -300 160 -300 150 -20" fill="none" stroke="#2b2840" stroke-width="24"/>'
                f'<rect x="-182" y="-60" width="58" height="116" rx="26" fill="{CORAL}"/>'
                f'<rect x="124" y="-60" width="58" height="116" rx="26" fill="{_shade(CORAL, 0.8)}"/>')
    if acc == "beard":
        return '<path d="M -138 40 Q -120 200 0 205 Q 120 200 138 40 Q 90 120 0 118 Q -90 120 -138 40 Z" fill="#4a3426"/>'
    if acc == "mustache":
        return '<path d="M -56 62 Q -28 36 0 56 Q 28 36 56 62 Q 28 56 0 70 Q -28 56 -56 62 Z" fill="#4a3426"/>'
    return ""


def _talk_mouth(e):
    y = 78
    big = e in ("shocked", "scared")
    return (f'<ellipse cx="0" cy="{y + 6}" rx="{26 if big else 22}" ry="{30 if big else 20}" fill="{EYE}"/>'
            f'<ellipse cx="0" cy="{y + (20 if big else 15)}" rx="13" ry="7" fill="#e86b7b"/>')


def character(c, emotion="neutral", pose="stand", blink=False, uid="c", talk=False):
    """Ayak tabanı (0,0), boy ~1050 birim. SVG grubu döner."""
    skin = SKINS.get(c.get("skin"), SKINS["light"])
    skin_d = _shade(skin, 0.86)
    top = TOP_COLORS.get(c.get("top_color"), TOP_COLORS["navy"])
    top_d = _shade(top, 0.78)
    hair = HAIR_COLORS.get(c.get("hair_color"), HAIR_COLORS["black"])
    style = c.get("hair_style", "bowl")
    acc = c.get("accessory", "none")
    emotion = emotion if emotion in EMOTIONS else "neutral"
    pose = pose if pose in POSES else "stand"
    leg = "#211f33"
    p = []
    p.append(f'<rect x="-58" y="-330" width="30" height="310" rx="15" fill="{leg}"/>'
             f'<rect x="28" y="-330" width="30" height="310" rx="15" fill="{leg}"/>'
             f'<ellipse cx="-52" cy="-16" rx="42" ry="18" fill="#ebe6dc"/>'
             f'<ellipse cx="52" cy="-16" rx="42" ry="18" fill="#d6d0c4"/>')
    arms = {
        "stand": [((-105, -540), (-160, -420), (-150, -320)), ((105, -540), (160, -420), (150, -320))],
        "phone": [((-105, -540), (-160, -420), (-150, -320)), ((105, -540), (175, -420), (70, -470))],
        "point": [((-105, -540), (-160, -420), (-150, -320)), ((105, -540), (230, -580), (330, -630))],
        "hands_up": [((-105, -540), (-200, -660), (-215, -800)), ((105, -540), (200, -660), (215, -800))],
    }[pose]

    def arm(a, b, e, col):
        d = f"M {a[0]} {a[1]} Q {b[0]} {b[1]} {e[0]} {e[1]}"
        return (f'<path d="{d}" fill="none" stroke="{col}" stroke-width="38" stroke-linecap="round"/>'
                f'<circle cx="{e[0]}" cy="{e[1]}" r="22" fill="{skin}"/>')

    p.append(arm(*arms[0], top_d))
    coat = ('M -110 -585 Q 0 -605 110 -585 L 175 -330 Q 180 -300 150 -300 L -150 -300 '
            'Q -180 -300 -175 -330 Z')
    p.append(f'<clipPath id="cl{uid}"><path d="{coat}"/></clipPath>')
    p.append(f'<path d="{coat}" fill="{top}"/>')
    p.append(f'<rect x="30" y="-620" width="200" height="340" fill="{top_d}" clip-path="url(#cl{uid})"/>')
    p.append(f'<path d="M -45 -592 L 0 -520 L 45 -592 Z" fill="{skin_d}"/>')
    p.append(f'<rect x="-6" y="-515" width="12" height="200" rx="6" fill="{top_d}"/>'
             f'<circle cx="-30" cy="-470" r="8" fill="{top_d}"/><circle cx="-30" cy="-400" r="8" fill="{top_d}"/>')
    if acc == "scarf":
        p.append(f'<path d="M -110 -610 Q 0 -560 110 -610 L 104 -556 Q 0 -515 -104 -556 Z" fill="{CORAL}"/>'
                 f'<rect x="40" y="-570" width="48" height="150" rx="16" fill="{_shade(CORAL, 0.8)}"/>')
    p.append(arm(*arms[1], top_d if pose == "stand" else _shade(top, 0.9)))
    if pose == "phone":
        p.append(f'<g transform="rotate(-10 60 -480)"><rect x="18" y="-575" width="96" height="170" rx="18" fill="#1f1d30"/>'
                 f'<rect x="28" y="-563" width="76" height="146" rx="10" fill="{TEAL}"/></g>'
                 f'<polygon points="70,-560 -60,-900 200,-900" fill="{TEAL}" opacity="0.10"/>'
                 f'<circle cx="80" cy="-455" r="22" fill="{skin}"/>')
    head = '<rect x="-145" y="-205" width="290" height="410" rx="145"/>'
    p.append('<g transform="translate(0,-800)">')
    p.append(_hair_back(style, hair))
    p.append(f'<rect x="-145" y="-205" width="290" height="410" rx="145" fill="{skin}"/>')
    p.append(f'<clipPath id="hd{uid}">{head}</clipPath>')
    p.append(f'<path d="M 60 -230 Q 110 0 40 230 L 200 230 L 200 -230 Z" fill="{skin_d}" clip-path="url(#hd{uid})"/>')
    blush_o = 0.55 if emotion == "happy" else 0.28
    p.append(f'<ellipse cx="-88" cy="42" rx="26" ry="14" fill="{CORAL}" opacity="{blush_o}"/>'
             f'<ellipse cx="88" cy="42" rx="26" ry="14" fill="{CORAL}" opacity="{blush_o}"/>')
    p.append(_brows(emotion))
    p.append(_eyes(emotion, blink).replace("SKINCOLOR", skin))
    p.append(_talk_mouth(emotion) if talk else _mouth(emotion))
    if emotion in ("scared", "worried", "shocked"):
        p.append('<path d="M 120 -100 Q 104 -62 120 -52 Q 136 -62 120 -100 Z" fill="#9ad8f2"/>')
    if emotion == "angry":
        p.append(f'<g transform="translate(118,-150)"><rect x="-20" y="-5" width="40" height="10" rx="5" fill="{CORAL}"/>'
                 f'<rect x="-5" y="-20" width="10" height="40" rx="5" fill="{CORAL}"/></g>')
    p.append(_hair_front(style, hair))
    p.append(_accessory(acc))
    p.append('</g>')
    return "".join(p)


def _figure(look, ch, blink, x, y, sc, uid, close=False, night=False, talk=False):
    if ART == "v2":
        from . import cartoon2
        body = cartoon2.character(look, ch.get("emotion", "neutral"), ch.get("pose", "stand"), blink, uid, talk,
                                  rim=TEAL if night else "#ffd9a0")
    else:
        body = character(look, ch.get("emotion", "neutral"), ch.get("pose", "stand"), blink, uid, talk)
    s = []
    if not close:  # uzun çapraz yer gölgesi
        s.append(f'<polygon points="{x - 70 * sc},{y} {x + 70 * sc},{y} {x + 470 * sc},{y + 120 * sc} '
                 f'{x + 300 * sc},{y + 130 * sc}" fill="#05040f" opacity="{0.32 if night else 0.16}"/>')
    g = f'<g transform="translate({x},{y}) scale({sc})">{body}</g>'
    s.append(_silhouette(g))
    s.append(g)
    return "".join(s)


# ---------------------------------------------------------------- mekânlar
def _beam(x1, y1, w1, x2, y2, w2, color, op):
    return (f'<polygon points="{x1 - w1 / 2},{y1} {x1 + w1 / 2},{y1} {x2 + w2 / 2},{y2} {x2 - w2 / 2},{y2}" '
            f'fill="{color}" opacity="{op}"/>')


def _window(x, y, w, h, pal, night):
    s = [f'<rect x="{x - 18}" y="{y - 18}" width="{w + 36}" height="{h + 36}" rx="26" fill="{pal["wall2"]}"/>',
         f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="{pal["sky"]}"/>',
         f'<rect x="{x}" y="{y + h * 0.55}" width="{w}" height="{h * 0.45}" rx="16" fill="{pal["sky2"]}"/>']
    if night:
        s.append(f'<circle cx="{x + w * 0.68}" cy="{y + h * 0.3}" r="{w * 0.2}" fill="{pal["win"]}" opacity="0.18"/>'
                 f'<circle cx="{x + w * 0.68}" cy="{y + h * 0.3}" r="{w * 0.12}" fill="{pal["win"]}"/>')
        rnd = random.Random(x * 7 + y)
        for _ in range(6):
            s.append(f'<circle cx="{x + rnd.uniform(15, w - 15):.0f}" cy="{y + rnd.uniform(15, h * 0.5):.0f}" r="3.5" fill="#ffffff" opacity="0.8"/>')
    else:
        s.append(f'<circle cx="{x + w * 0.68}" cy="{y + h * 0.3}" r="{w * 0.13}" fill="#ffd36b"/>')
    s.append(f'<rect x="{x + w / 2 - 6}" y="{y}" width="12" height="{h}" fill="{pal["wall2"]}"/>'
             f'<rect x="{x}" y="{y + h / 2 - 6}" width="{w}" height="12" fill="{pal["wall2"]}"/>')
    return "".join(s)


def _room(pal, fy=1480):
    stripes = "".join(f'<rect x="{x}" y="0" width="28" height="{fy}" fill="#000000" opacity="0.035"/>'
                      for x in range(0, W, 72))
    planks = "".join(f'<rect x="0" y="{y}" width="{W}" height="4" fill="#000000" opacity="0.06"/>'
                     for y in range(fy + 90, H, 110))
    return (f'<rect width="{W}" height="{H}" fill="{pal["wall"]}"/>{stripes}'
            f'<rect x="0" y="{fy - 60}" width="{W}" height="60" fill="{pal["wall2"]}"/>'
            f'<rect x="0" y="{fy}" width="{W}" height="{H - fy}" fill="{pal["floor"]}"/>{planks}'
            f'<rect x="0" y="{fy}" width="{W}" height="26" fill="{pal["floor2"]}"/>')


def _poster(x, y, w, h, pal, kind=0):
    s = [f'<rect x="{x + 10}" y="{y + 10}" width="{w}" height="{h}" fill="#000000" opacity="0.18"/>',
         f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{pal["wall2"]}"/>',
         f'<rect x="{x + 14}" y="{y + 14}" width="{w - 28}" height="{h - 28}" fill="{["#2b3a6e", "#6b3e5e", "#2f5d50"][kind % 3]}"/>']
    cx, cy = x + w / 2, y + h * 0.45
    if kind % 3 == 0:  # gezegen
        s.append(f'<circle cx="{cx}" cy="{cy}" r="{w * 0.2}" fill="{AMBER}"/>'
                 f'<ellipse cx="{cx}" cy="{cy}" rx="{w * 0.36}" ry="{w * 0.08}" fill="none" stroke="#fff3d6" stroke-width="6"/>')
    elif kind % 3 == 1:  # dağ
        s.append(f'<polygon points="{x + 20},{y + h - 20} {cx - 10},{y + h * 0.3} {x + w - 20},{y + h - 20}" fill="{CORAL}"/>'
                 f'<circle cx="{x + w * 0.72}" cy="{y + h * 0.25}" r="{w * 0.08}" fill="#fff3d6"/>')
    else:  # soru işareti
        s.append(_text(cx, y + h * 0.7, "?", h * 0.6, fill=TEAL, font="Anton", weight="normal"))
    return "".join(s)


def _shelf(x, y, w, pal):
    rnd = random.Random(x + y)
    s = [f'<rect x="{x}" y="{y}" width="{w}" height="16" rx="4" fill="{pal["floor2"]}"/>']
    bx = x + 10
    while bx < x + w - 30:
        bw, bh = rnd.randint(18, 34), rnd.randint(70, 110)
        col = rnd.choice([AMBER, CORAL, TEAL, "#8f7fd6", "#e8e4dc"])
        s.append(f'<rect x="{bx}" y="{y - bh}" width="{bw}" height="{bh}" rx="3" fill="{col}" opacity="0.85"/>')
        bx += bw + 4
    return "".join(s)


def _wall_clock(cx, cy, r):
    return (f'<circle cx="{cx + 8}" cy="{cy + 8}" r="{r}" fill="#000000" opacity="0.18"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#2b2840"/><circle cx="{cx}" cy="{cy}" r="{r - 12}" fill="#fbf7ef"/>'
            f'<rect x="{cx - 4}" y="{cy - r * 0.6}" width="8" height="{r * 0.6}" rx="4" fill="{EYE}"/>'
            f'<rect x="{cx}" y="{cy - 4}" width="{r * 0.45}" height="8" rx="4" fill="{EYE}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="7" fill="{CORAL}"/>')


def _rug(cx, cy, rx, ry, col):
    return (f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{col}" opacity="0.85"/>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx - 30}" ry="{ry - 14}" fill="none" stroke="#fff3d6" stroke-width="5" opacity="0.35"/>')


def background(setting, night=False):
    pal = _pal(night)
    s = []
    if setting == "bedroom":
        s.append(_room(pal))
        s.append(_window(610, 330, 330, 430, pal, night))
        s.append(_poster(110, 380, 240, 330, pal, 0) + _shelf(90, 940, 330, pal))
        s.append(_rug(560, 1690, 380, 90, CORAL if night else "#d9774b"))
        s.append(_beam(775, 760, 330, 560, 1700, 620, pal["light"], 0.10 if night else 0.18))
        s.append(f'<rect x="-40" y="1240" width="560" height="270" rx="40" fill="{pal["furn"]}"/>'
                 f'<rect x="-40" y="1170" width="250" height="120" rx="50" fill="{_shade(pal["furn2"], 1.3)}"/>'
                 f'<rect x="-40" y="1300" width="590" height="80" rx="30" fill="{pal["furn2"]}"/>')
        s.append(f'<rect x="770" y="1290" width="180" height="210" rx="18" fill="{pal["furn2"]}"/>'
                 f'<rect x="850" y="1160" width="16" height="130" fill="{pal["floor2"]}"/>'
                 f'<path d="M 800 1170 L 830 1090 L 886 1090 L 916 1170 Z" fill="{pal["accent"]}"/>')
        if night:
            s.append(_beam(858, 1170, 110, 858, 1500, 420, AMBER, 0.13))
    elif setting == "living_room":
        s.append(_room(pal))
        s.append(_window(120, 330, 300, 430, pal, night))
        s.append(_beam(270, 760, 300, 480, 1700, 600, pal["light"], 0.09 if night else 0.16))
        s.append(_shelf(610, 900, 330, pal) + _rug(540, 1700, 420, 95, TEAL if night else "#2b9b98"))
        s.append(f'<rect x="620" y="420" width="260" height="200" rx="14" fill="{pal["wall2"]}"/>'
                 f'<rect x="645" y="445" width="210" height="150" rx="8" fill="{pal["furn2"]}"/>'
                 f'<circle cx="760" cy="520" r="40" fill="{pal["accent"]}" opacity="0.6"/>')
        s.append(f'<rect x="-40" y="1230" width="1160" height="150" rx="60" fill="{pal["furn2"]}"/>'
                 f'<rect x="-40" y="1320" width="1160" height="200" rx="40" fill="{pal["furn"]}"/>')
        s.append(f'<rect x="930" y="1080" width="90" height="160" rx="20" fill="{pal["floor2"]}"/>'
                 f'<circle cx="975" cy="1010" r="95" fill="#3f8f6a"/><circle cx="1010" cy="960" r="60" fill="#4ea57b"/>')
    elif setting == "kitchen":
        s.append(_room(pal, 1560))
        for i in range(0, W, 120):
            s.append(f'<rect x="{i + 6}" y="900" width="108" height="56" rx="8" fill="{pal["wall2"]}"/>'
                     f'<rect x="{i + 66}" y="968" width="108" height="56" rx="8" fill="{pal["wall2"]}"/>')
        s.append(_window(380, 330, 320, 380, pal, night))
        s.append(_wall_clock(170, 480, 85))
        s.append(f'<rect x="0" y="1250" width="{W}" height="310" fill="{pal["furn"]}"/>'
                 f'<rect x="0" y="1228" width="{W}" height="36" fill="{_shade(pal["furn2"], 1.4)}"/>'
                 f'<rect x="860" y="560" width="220" height="1000" rx="24" fill="{_shade(pal["wall2"], 0.9)}"/>'
                 f'<rect x="880" y="800" width="14" height="140" rx="7" fill="{pal["floor2"]}"/>')
        s.append(f'<rect x="530" y="0" width="12" height="220" fill="{pal["floor2"]}"/>'
                 f'<path d="M 470 290 Q 536 190 602 290 Z" fill="{pal["accent"]}"/>'
                 + _beam(536, 290, 130, 536, 1250, 560, pal["light"], 0.12))
    elif setting == "school":
        s.append(_room(pal, 1500))
        cols = [pal["furn"], pal["furn2"], _shade(pal["furn"], 1.2)]
        for i, x in enumerate(range(30, W, 170)):
            c = cols[i % 3]
            s.append(f'<rect x="{x}" y="640" width="156" height="860" rx="10" fill="{c}"/>'
                     f'<rect x="{x + 112}" y="1020" width="16" height="70" rx="8" fill="{_shade(c, 0.7)}"/>')
            for k in range(4):
                s.append(f'<rect x="{x + 34}" y="{680 + k * 26}" width="88" height="10" rx="5" fill="{_shade(c, 0.75)}"/>')
        s.append(f'<circle cx="540" cy="420" r="90" fill="{pal["wall2"]}"/><circle cx="540" cy="420" r="70" fill="#fbf7ef"/>'
                 f'<rect x="535" y="370" width="10" height="55" rx="5" fill="{EYE}"/><rect x="540" y="415" width="45" height="10" rx="5" fill="{EYE}"/>')
    elif setting == "classroom":
        s.append(_room(pal, 1500))
        s.append(f'<rect x="80" y="420" width="920" height="500" rx="20" fill="{_shade(pal["wall2"], 0.8)}"/>'
                 f'<rect x="110" y="450" width="860" height="440" rx="10" fill="#26493f"/>'
                 f'<path d="M 170 540 q 60 -40 120 0 t 120 0" stroke="#ffffff" stroke-width="7" fill="none" opacity="0.6"/>'
                 f'<rect x="170" y="620" width="300" height="10" rx="5" fill="#ffffff" opacity="0.4"/>')
        s.append(_wall_clock(930, 250, 70) + _poster(80, 150, 200, 230, pal, 1))
        s.append(f'<rect x="40" y="1360" width="400" height="44" rx="12" fill="{pal["furn2"]}"/>'
                 f'<rect x="640" y="1360" width="400" height="44" rx="12" fill="{pal["furn2"]}"/>')
    elif setting == "street":
        s.append(f'<rect width="{W}" height="{H}" fill="{pal["sky"]}"/>'
                 f'<rect y="700" width="{W}" height="800" fill="{pal["sky2"]}"/>')
        if night:
            r2 = random.Random(3)
            s.append("".join(f'<circle cx="{r2.uniform(0, W):.0f}" cy="{r2.uniform(60, 650):.0f}" r="{r2.uniform(2, 4.5):.1f}" '
                             f'fill="#ffffff" opacity="{r2.uniform(0.4, 0.9):.2f}"/>' for _ in range(40)))
            s.append(f'<circle cx="230" cy="300" r="70" fill="{pal["win"]}"/><circle cx="258" cy="282" r="62" fill="{pal["sky"]}"/>')
        rnd = random.Random(11)
        for layer, (base, op) in enumerate([(1180, 0.55), (1450, 1.0)]):
            x = -30
            while x < W:
                w = rnd.randint(150, 260)
                h = rnd.randint(420, 860) - layer * 120
                col = _shade(pal["furn"], 0.75 + layer * 0.25)
                s.append(f'<rect x="{x}" y="{base - h}" width="{w}" height="{h}" fill="{col}" opacity="{op}"/>')
                if layer == 1:
                    for wy in range(base - h + 50, base - 60, 110):
                        for wx in range(x + 26, x + w - 46, 70):
                            lit = (night and rnd.random() < 0.35) or (not night and rnd.random() < 0.1)
                            s.append(f'<rect x="{wx}" y="{wy}" width="36" height="54" rx="6" '
                                     f'fill="{AMBER if lit else _shade(col, 0.8)}"/>')
                x += w + rnd.randint(0, 20)
        s.append(f'<rect x="0" y="1450" width="{W}" height="{H - 1450}" fill="{pal["floor"]}"/>'
                 f'<rect x="0" y="1450" width="{W}" height="40" fill="{pal["floor2"]}"/>'
                 f'<rect x="884" y="880" width="18" height="580" fill="{pal["floor2"]}"/>'
                 f'<rect x="830" y="860" width="126" height="34" rx="16" fill="{pal["floor2"]}"/>'
                 f'<ellipse cx="893" cy="898" rx="40" ry="10" fill="{AMBER if night else "#ffffff"}"/>')
        if night:
            s.append(_beam(893, 900, 80, 893, 1700, 560, AMBER, 0.14))
        return _svg("".join(s))
    elif setting == "corridor":
        s.append(f'<rect width="{W}" height="{H}" fill="{pal["wall"]}"/>'
                 f'<polygon points="0,260 1080,260 760,720 320,720" fill="{pal["wall2"]}"/>'
                 f'<polygon points="320,720 760,720 760,1250 320,1250" fill="{_shade(pal["wall"], 0.85)}"/>'
                 f'<polygon points="0,1720 1080,1720 760,1250 320,1250" fill="{pal["floor"]}"/>'
                 f'<polygon points="40,520 220,620 220,1330 40,1510" fill="{pal["furn2"]}"/>'
                 f'<polygon points="1040,520 860,620 860,1330 1040,1510" fill="{pal["furn"]}"/>'
                 f'<rect x="495" y="930" width="90" height="320" fill="{_shade(pal["furn2"], 0.7)}"/>'
                 f'<circle cx="190" cy="980" r="10" fill="{AMBER}"/><circle cx="890" cy="980" r="10" fill="{AMBER}"/>')
        for i, (cx, w) in enumerate([(540, 300), (540, 150)]):
            yy = 300 + i * 240
            s.append(f'<rect x="{cx - w / 2}" y="{yy}" width="{w}" height="16" rx="8" fill="{pal["light"]}"/>'
                     + _beam(cx, yy + 16, w, cx, 1720 if i == 0 else 1250, w * 2.4, pal["light"], 0.08))
        return _svg("".join(s))
    elif setting == "elevator":
        s.append(_room(pal, 1580))
        s.append(f'<rect x="90" y="160" width="900" height="1420" rx="10" fill="{_shade(pal["wall2"], 0.85)}"/>'
                 f'<rect x="120" y="190" width="415" height="1390" fill="#9aa3b5"/>'
                 f'<rect x="545" y="190" width="415" height="1390" fill="#8c95a8"/>'
                 f'<rect x="440" y="70" width="200" height="66" rx="14" fill="#141225"/>'
                 f'<polygon points="540,84 564,120 516,120" fill="{AMBER}"/>')
    elif setting == "park":
        k = 0.55 if night else 1
        s.append(f'<rect width="{W}" height="{H}" fill="{pal["sky"]}"/>'
                 f'<ellipse cx="250" cy="1380" rx="720" ry="320" fill="{_shade("#5d9c6f", k)}"/>'
                 f'<ellipse cx="920" cy="1430" rx="620" ry="270" fill="{_shade("#4d8c60", k)}"/>'
                 f'<rect y="1460" width="{W}" height="{H - 1460}" fill="{_shade("#6fae7c", k)}"/>'
                 f'<rect x="830" y="880" width="56" height="590" rx="20" fill="{_shade("#6b4a33", k)}"/>'
                 f'<circle cx="858" cy="790" r="210" fill="{_shade("#3c7f50", k)}"/>'
                 f'<circle cx="930" cy="700" r="130" fill="{_shade("#4b9361", k)}"/>'
                 f'<circle cx="220" cy="330" r="80" fill="{pal["win"] if night else "#ffd36b"}"/>')
        return _svg("".join(s))
    elif setting == "rooftop":
        s.append(f'<rect width="{W}" height="{H}" fill="{pal["sky"]}"/>'
                 f'<circle cx="800" cy="380" r="100" fill="{pal["win"] if night else "#ffb36b"}"/>')
        rnd = random.Random(5)
        for x in range(-20, W, 110):
            h = rnd.randint(220, 640)
            s.append(f'<rect x="{x}" y="{1300 - h}" width="100" height="{h}" fill="{_shade(pal["furn"], 0.6)}"/>')
            for wy in range(1300 - h + 40, 1280, 90):
                if rnd.random() < 0.3:
                    s.append(f'<rect x="{x + 30}" y="{wy}" width="30" height="40" fill="{AMBER}" opacity="0.8"/>')
        s.append(f'<rect y="1300" width="{W}" height="{H - 1300}" fill="{pal["floor"]}"/>'
                 f'<rect y="1300" width="{W}" height="44" fill="{pal["floor2"]}"/>'
                 f'<rect x="60" y="1050" width="200" height="250" rx="24" fill="{pal["furn2"]}"/>'
                 f'<rect x="150" y="760" width="10" height="290" fill="{pal["furn2"]}"/>')
        return _svg("".join(s))
    else:  # plain: koyu, ışıklı stüdyo zemin
        c1, c2 = ("#2c3570", "#11153a") if night else ("#3a3f7a", "#161a44")
        return _svg(f'<defs><radialGradient id="g" cx="50%" cy="46%" r="68%"><stop offset="0" stop-color="{c1}"/>'
                    f'<stop offset="1" stop-color="{c2}"/></radialGradient></defs>'
                    f'<rect width="{W}" height="{H}" fill="url(#g)"/>'
                    + _beam(540, -40, 260, 540, 1500, 900, "#ffffff", 0.05))
    return _svg("".join(s))


# ---------------------------------------------------------------- nesne sahneleri
def _glow(cx, cy, r, color):
    return "".join(f'<circle cx="{cx}" cy="{cy}" r="{r * k:.0f}" fill="{color}" opacity="0.07"/>' for k in (1.0, 0.8, 0.6))


def object_layer(obj):
    t = obj.get("type", "none")
    text = obj.get("text", "") or ""
    s = []
    if t == "phone":
        s.append(_glow(540, 900, 620, TEAL))
        s.append(f'<rect x="266" y="376" width="580" height="1100" rx="76" fill="#05040f" opacity="0.4"/>'
                 f'<rect x="250" y="360" width="580" height="1100" rx="76" fill="#14122a"/>'
                 f'<rect x="276" y="420" width="528" height="990" rx="40" fill="#1f1d3a"/>'
                 f'<circle cx="345" cy="500" r="38" fill="{TEAL}"/>')
        sender = obj.get("sender") or "Bilinmeyen"
        s.append(_text(345, 514, sender[:1].upper(), 40, fill="#14122a", font="Anton", weight="normal"))
        s.append(_text(400, 497, sender[:16], 40, fill="#ffffff", anchor="start"))
        s.append(_text(400, 535, "çevrimiçi", 28, fill=TEAL, anchor="start", weight="600"))
        s.append('<rect x="300" y="570" width="480" height="3" fill="#ffffff" opacity="0.08"/>')
        lines = _wrap(text, 15)[:8]
        bh = 74 * len(lines) + 56
        s.append(f'<rect x="300" y="620" width="476" height="{bh}" rx="34" fill="{AMBER}"/>'
                 f'<path d="M 300 {620 + bh - 40} L 280 {620 + bh + 6} L 340 {620 + bh - 10} Z" fill="{AMBER}"/>')
        for i, ln in enumerate(lines):
            s.append(_text(330, 690 + i * 74, ln, 54, anchor="start", weight="bold", fill="#1b1730"))
        if obj.get("time"):
            s.append(_text(776, 620 + bh + 54, obj["time"], 36, fill="#8f8cb3", anchor="end"))
    elif t == "clock":
        tm = obj.get("time") or text or "03:17"
        s.append(_glow(540, 900, 600, CORAL))
        s.append(f'<rect x="186" y="696" width="740" height="430" rx="70" fill="#05040f" opacity="0.4"/>'
                 f'<rect x="170" y="680" width="740" height="430" rx="70" fill="#1a1830"/>'
                 f'<rect x="215" y="725" width="650" height="340" rx="40" fill="#0c0b18"/>')
        s.append(_text(540, 975, tm, 220, fill=CORAL, font="Anton", weight="normal"))
    elif t == "note":
        lines = _wrap(text, 12)[:6]
        s.append(_glow(540, 900, 600, AMBER))
        teeth = " ".join(f"L {x} {1250 if (x // 40) % 2 == 0 else 1280}" for x in range(880, 199, -40))
        s.append(f'<g transform="rotate(-4 540 900)"><rect x="218" y="538" width="680" height="760" fill="#05040f" opacity="0.35"/>'
                 f'<path d="M 200 520 L 880 520 {teeth} Z" fill="#f4ecd8"/>'
                 f'<rect x="200" y="520" width="680" height="16" fill="{CORAL}" opacity="0.8"/>')
        for i, ln in enumerate(lines):
            s.append(_text(540, 700 + i * 105, ln, 112, font="Caveat", weight="bold", fill="#2a2550"))
        s.append('</g>')
    elif t == "door":
        s.append(f'<rect width="{W}" height="{H}" fill="#0f1233"/>'
                 f'<rect x="300" y="430" width="480" height="1090" fill="{AMBER}"/>'
                 f'<polygon points="300,430 560,500 560,1460 300,1520" fill="#2b2f6a"/>'
                 f'<circle cx="525" cy="1000" r="16" fill="{AMBER}"/>'
                 f'<polygon points="560,1520 780,1520 1080,1920 380,1920" fill="{AMBER}" opacity="0.35"/>'
                 + _beam(670, 430, 220, 670, 1520, 220, "#ffffff", 0.15))
        if text:
            s.append(_text(670, 580, text[:6], 80, fill="#2b2f6a", font="Anton", weight="normal"))
    elif t == "elevator_buttons":
        s.append(_glow(540, 900, 600, AMBER))
        s.append('<rect x="346" y="316" width="420" height="1320" rx="50" fill="#05040f" opacity="0.4"/>'
                 '<rect x="330" y="300" width="420" height="1320" rx="50" fill="#c9a86a"/>'
                 '<rect x="360" y="330" width="360" height="1260" rx="36" fill="#b39257"/>')
        hl = (text or "8").strip()
        labels = [str(i) for i in range(7, 0, -1)]
        if hl not in labels:
            labels.insert(0, hl)
        for i, lb in enumerate(labels[:8]):
            y = 430 + i * 148
            on = lb == hl
            if on:
                s.append(f'<circle cx="540" cy="{y}" r="96" fill="{AMBER}" opacity="0.25"/>')
            s.append(f'<circle cx="540" cy="{y}" r="58" fill="{AMBER if on else "#8a6d3b"}"/>')
            s.append(_text(540, y + 25, lb, 66, fill="#2a1f0f" if on else "#e8d6ad", font="Anton", weight="normal"))
    elif t == "question":
        s.append(_glow(540, 860, 560, AMBER))
        s.append(_text(556, 1236, "?", 900, fill="#05040f", font="Anton", weight="normal", extra='opacity="0.4"'))
        s.append(_text(540, 1220, "?", 900, fill=AMBER, font="Anton", weight="normal"))
    elif t == "photo":
        s.append(_glow(540, 900, 600, AMBER))
        s.append('<g transform="rotate(4 540 900)"><rect x="236" y="496" width="640" height="800" fill="#05040f" opacity="0.4"/>'
                 '<rect x="220" y="480" width="640" height="800" fill="#f4ecd8"/><rect x="260" y="520" width="560" height="560" fill="#7d6a8a"/>'
                 '<rect x="260" y="880" width="560" height="200" fill="#5d4d6e"/>'
                 '<rect x="460" y="700" width="160" height="230" rx="80" fill="#2e2540"/><circle cx="540" cy="660" r="70" fill="#2e2540"/>')
        s.append(_text(540, 1200, (text or "")[:20], 64, font="Caveat", fill="#4a4060"))
        s.append('</g>')
    return "".join(s)


# ---------------------------------------------------------------- sahne
def render_scene(scene, cast, out_dir, idx, narrator=None):
    """scene: setting, night, shot, characters[{name,emotion,pose}], object{...}. Katman yollarını döner."""
    ensure_fonts()
    os.makedirs(out_dir, exist_ok=True)
    night = bool(scene.get("night"))
    obj = scene.get("object") or {"type": "none"}
    is_obj = scene.get("shot") == "object" and obj.get("type", "none") != "none"
    setting = "plain" if is_obj else scene.get("setting", "plain")
    bg_svg = background(setting if setting in SETTINGS else "plain", night)
    if is_obj:
        bg_svg = bg_svg.replace("</svg>", object_layer(obj) + "</svg>")
    if ART == "v2":
        from . import cartoon2
        bg_svg = bg_svg.replace("</svg>", cartoon2.atmosphere(night, f"a{idx}") + "</svg>")
    bg = os.path.join(out_dir, f"scene_{idx:02d}_bg.png")
    _png(bg_svg, bg)

    chars = [] if is_obj else [c for c in scene.get("characters", []) if c.get("name") in cast][:2]
    paths = {"bg": bg, "chars": None, "blink": None, "talk": None}
    if not chars:
        return paths
    close = scene.get("shot") == "closeup" and len(chars) == 1
    if close:
        places = [(540, 2500, 1.95)]
    elif len(chars) == 1:
        places = [(540, 1730, 1.08)]
    else:
        places = [(310, 1740, 0.95), (780, 1740, 0.95)]
    narrator = narrator or next(iter(cast), None)
    has_narr = any(ch["name"] == narrator for ch in chars)
    for kind in ("chars", "blink", "talk"):
        if kind == "talk" and not has_narr:
            continue
        g = []
        for k, ((x, y, sc), ch) in enumerate(zip(places, chars)):
            g.append(_figure(cast[ch["name"]], ch, kind == "blink", x, y, sc, f"{idx}_{k}", close, night,
                             talk=(kind == "talk" and ch["name"] == narrator)))
        p = os.path.join(out_dir, f"scene_{idx:02d}_{kind}.png")
        _png(_svg("".join(g)), p)
        paths[kind] = p
    return paths


def scene_variants(scene, cast, out_dir, idx, narrator=None):
    """Hızlı kurgu için sahnenin kesme varyantları: geniş <-> yakın plan dönüşümü."""
    base = render_scene(scene, cast, out_dir, idx, narrator)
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
    return [base, render_scene(alt, cast, out_dir, idx * 10 + 100, narrator)]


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
