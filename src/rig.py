"""Hareketli çizim (v3): kemikli (rig) karakter + kare kare animasyon.

Karakter parçalara bölünür: gövde, kafa, iki kol (omuz + dirsek), iki bacak (kalça + diz), eller, ayaklar.
Her parça bir eklem noktasının etrafında döner; poz bir sözlükle verilir:

    pose = {"x": 540, "y": 1700, "sc": 1.0, "face": 1,          # yer, ölçek, bakış yönü (1 sağ, -1 sol)
            "bob": 0, "lean": 0,                                  # gövde inip kalkma / öne eğilme (derece)
            "head": 0, "turn": 0,                                 # kafa eğimi (derece), kafa çevirme (-1..1)
            "lsh": 10, "lel": 10, "rsh": -10, "rel": -10,        # omuz / dirsek açıları
            "lhip": 0, "lkn": 0, "rhip": 0, "rkn": 0,            # kalça / diz açıları
            "emotion": "neutral", "blink": False, "mouth": 0.0,  # yüz; mouth 0..1 ağız açıklığı
            "prop": None}                                         # "phone" → sağ elde telefon

Hareketler (walk, idle, flinch, look_at_phone ...) zamana göre poz üreten fonksiyonlardır; animate()
bunları kare kare SVG'ye çevirir. Yüz detayları cartoon2 (v2) ile aynıdır.
"""
import math
import re

from . import cartoon2 as c2
from . import toon
from .cartoon import HAIR_COLORS, SKINS, TOP_COLORS, _shade, _hair_back, _hair_front, _accessory

INK = c2.INK
JEAN, JEAN_D = "#3a4a78", "#232c4a"

# eklem noktaları (ayak tabanı 0,0; yukarı negatif)
HIP_Y = -330
SHOULDER = (128, -548)
UPPER_ARM, FOREARM = 120, 112
THIGH, SHIN = 160, 150


def _ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def blend(p1, p2, t):
    """İki poz arasında yumuşak geçiş (sayısal alanlar karışır, diğerleri t>.5'te değişir)."""
    t = _ease(t)
    out = dict(p1)
    for k, v in p2.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and isinstance(p1.get(k), (int, float)):
            out[k] = lerp(p1[k], v, t)
        elif t > 0.5 or k not in p1:
            out[k] = v
    return out


# ---------------------------------------------------------------- parçalar
def _limb(x, y, a1, l1, a2, l2, w1, w2, col, col_d, cuff=None):
    """Kalçadan / omuzdan aşağı inen iki parçalı uzuv. Açılar derece, 0 = dümdüz aşağı, + = ileri (sağa).
    Düz renk + sert gölge şeridi + kalın mürekkep hat; cuff verilirse bilekte / paçada katlanmış bant."""
    r1 = math.radians(a1)
    kx, ky = x + math.sin(r1) * l1, y + math.cos(r1) * l1
    r2 = math.radians(a1 + a2)
    ex, ey = kx + math.sin(r2) * l2, ky + math.cos(r2) * l2
    seg = f"M {x:.1f} {y:.1f} L {kx:.1f} {ky:.1f} L {ex:.1f} {ey:.1f}"
    light = _shade(col, 1.22)
    s = (f'<path d="{seg}" stroke="{INK}" stroke-width="{w1 + 20}" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
         f'<path d="M {x:.1f} {y:.1f} L {kx:.1f} {ky:.1f}" stroke="{col}" stroke-width="{w1}" stroke-linecap="round" fill="none"/>'
         f'<path d="M {kx:.1f} {ky:.1f} L {ex:.1f} {ey:.1f}" stroke="{col}" stroke-width="{w2}" stroke-linecap="round" fill="none"/>'
         # gölge tarafı (sert)
         f'<path d="M {x + w2 * 0.28:.1f} {y:.1f} L {kx + w2 * 0.28:.1f} {ky:.1f} L {ex + w2 * 0.26:.1f} {ey:.1f}" stroke="{col_d}" '
         f'stroke-width="{w2 * 0.36:.0f}" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
         # ışık tarafı
         f'<path d="M {x - w2 * 0.26:.1f} {y + 10:.1f} L {kx - w2 * 0.26:.1f} {ky:.1f}" stroke="{light}" '
         f'stroke-width="{w2 * 0.14:.0f}" stroke-linecap="round" fill="none"/>'
         # dirsek / diz kırışığı
         f'<path d="M {kx - w2 * 0.3:.1f} {ky - 4:.1f} Q {kx:.1f} {ky + 8:.1f} {kx + w2 * 0.2:.1f} {ky - 2:.1f}" '
         f'stroke="{_shade(col, 0.5)}" stroke-width="5" stroke-linecap="round" fill="none"/>')
    if cuff:
        ux, uy = math.sin(r2), math.cos(r2)
        cx0, cy0 = ex - ux * 26, ey - uy * 26
        band = f"M {cx0:.1f} {cy0:.1f} L {ex - ux * 2:.1f} {ey - uy * 2:.1f}"
        s += (f'<path d="{band}" stroke="{INK}" stroke-width="{w2 + 22}" stroke-linecap="round" fill="none"/>'
              f'<path d="{band}" stroke="{cuff}" stroke-width="{w2 + 6}" stroke-linecap="round" fill="none"/>'
              f'<path d="M {cx0 + uy * (w2 * 0.2):.1f} {cy0 - ux * (w2 * 0.2):.1f} L {ex + uy * (w2 * 0.2):.1f} {ey - ux * (w2 * 0.2):.1f}" '
              f'stroke="{_shade(cuff, 0.75)}" stroke-width="{w2 * 0.3:.0f}" stroke-linecap="round" fill="none"/>')
    return s, (ex, ey), a1 + a2


def _shoe(x, y, ang):
    return (f'<g transform="translate({x:.1f},{y:.1f}) rotate({ang * 0.6:.1f})">'
            f'<path d="M -38 -28 Q -44 8 -34 12 L 78 12 Q 96 8 88 -10 Q 66 -26 34 -32 Q 0 -44 -38 -28 Z" '
            f'fill="#f6f3ec" stroke="{INK}" stroke-width="10" stroke-linejoin="round"/>'
            f'<path d="M 40 -30 Q 70 -22 86 -8 L 88 -2 Q 60 -10 36 -12 Z" fill="#d8d1c4"/>'
            f'<path d="M -6 -10 Q 24 -2 52 -18" fill="none" stroke="#e8505b" stroke-width="9" stroke-linecap="round"/>'
            f'<path d="M 6 -34 L 14 -22 M 22 -36 L 28 -24" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>'
            f'<path d="M -44 6 L 94 6 Q 98 26 80 26 L -34 26 Q -48 24 -44 6 Z" fill="#c9c1b2" '
            f'stroke="{INK}" stroke-width="9" stroke-linejoin="round"/></g>')


def _hand(x, y, ang, skin):
    d = _shade(skin, 0.78)
    return (f'<g transform="translate({x:.1f},{y:.1f}) rotate({-ang:.1f})">'
            f'<path d="M -26 -6 Q -32 32 -2 38 Q 28 36 27 0 Q 24 -22 0 -22 Q -22 -22 -26 -6 Z" fill="{skin}" '
            f'stroke="{INK}" stroke-width="9" stroke-linejoin="round"/>'
            f'<path d="M 14 -4 Q 14 24 26 4" fill="{d}"/>'
            f'<ellipse cx="22" cy="-2" rx="10" ry="16" fill="{skin}" stroke="{INK}" stroke-width="8" transform="rotate(32 22 -2)"/>'
            f'<path d="M -12 26 L -10 36 M 2 28 L 2 38" stroke="{_shade(skin, 0.6)}" stroke-width="4" stroke-linecap="round"/></g>'
            )


def _phone(x, y, ang, lit):
    glow = (f'<circle cx="0" cy="-40" r="170" fill="url(#phglow)" opacity="{0.55 * lit:.2f}"/>' if lit else "")
    return (f'<g transform="translate({x:.1f},{y:.1f}) rotate({-ang + 180:.1f})">{glow}'
            f'<rect x="-34" y="-110" width="68" height="120" rx="12" fill="#14121c"/>'
            f'<rect x="-27" y="-102" width="54" height="102" rx="7" fill="{"#7ff0e8" if lit else "#203040"}"/>'
            + (f'<rect x="-20" y="-88" width="40" height="9" rx="4" fill="#ffffff" opacity="0.85"/>'
               f'<rect x="-20" y="-72" width="28" height="9" rx="4" fill="#ffffff" opacity="0.6"/>' if lit else "")
            + '</g>')


def _outline(svg, w=11):
    """Saç gibi çok parçalı şekillere mürekkep dış hattı ekler (parlama/şeffaf parçalar hariç)."""
    return re.sub(r'<(path|circle|rect|ellipse) (?![^>]*opacity)(?![^>]*stroke=)',
                  lambda m: f'<{m.group(1)} stroke="#1a1528" stroke-width="{w}" stroke-linejoin="round" ', svg)


def _face_v3(c, pose, uid, skin, hair, rim):
    """Kafa (0,0 merkezli). turn: -1..1 arası yüz özelliklerini yana kaydırır (3/4 görünüm hissi)."""
    turn = pose.get("turn", 0.0)
    emo = pose.get("emotion", "neutral")
    style = c.get("hair_style", "bowl")
    acc = c.get("accessory", "none")
    iris = c2._iris_color(c.get("name", "x"))
    head = ("M -145 -60 A 145 145 0 0 1 145 -60 L 145 70 Q 140 170 60 200 Q 0 218 -60 200 "
            "Q -140 170 -145 70 Z")
    fx = turn * 52              # yüz özelliklerinin kayması
    squash = 1 - abs(turn) * 0.18
    p = [f'<radialGradient id="ir{uid}" cx="0.5" cy="0.4" r="0.6"><stop offset="0" stop-color="{_shade(iris, 1.45)}"/>'
         f'<stop offset="1" stop-color="{_shade(iris, 0.65)}"/></radialGradient>',
         c2._grad(f"sk{uid}", _shade(skin, 1.06), _shade(skin, 0.78)),
         c2._grad(f"hr{uid}", _shade(hair, 1.25), _shade(hair, 0.75), 0, 1)]
    p.append(_hair_back(style, hair).replace(f'fill="{hair}"', f'fill="url(#hr{uid})"'))
    for side in (-1, 1):  # kulaklar: dönülen taraftaki kulak kaybolur
        vis = 1 - max(0.0, turn * side) * 1.4
        if vis > 0.1:
            p.append(f'<ellipse cx="{side * 146 - turn * 22:.1f}" cy="20" rx="{26 * vis:.1f}" ry="38" fill="{skin}" stroke="#1a1528" stroke-width="10"/>'
                     f'<ellipse cx="{side * 148 - turn * 22:.1f}" cy="22" rx="{12 * vis:.1f}" ry="20" fill="{_shade(skin, 0.7)}" opacity="0.6"/>')
    p.append(f'<path d="{head}" fill="url(#sk{uid})" stroke="#1a1528" stroke-width="13" stroke-linejoin="round"/>')
    p.append(f'<clipPath id="hd{uid}"><path d="{head}"/></clipPath>')
    shade_x = 70 - turn * 90
    p.append(f'<g clip-path="url(#hd{uid})">'
             f'<path d="M {shade_x} -230 Q {shade_x + 55} 0 {shade_x - 20} 240 L 260 240 L 260 -230 Z" fill="{_shade(skin, 0.7)}" opacity="0.42"/>'
             f'<path d="M 128 -120 Q 160 40 110 210 L 200 210 L 200 -120 Z" fill="{rim}" opacity="0.3"/>'
             f'<ellipse cx="0" cy="-120" rx="140" ry="60" fill="#000000" opacity="0.10"/></g>')
    f = [f'<ellipse cx="-92" cy="50" rx="30" ry="15" fill="#ff6b6b" opacity="0.25"/>'
         f'<ellipse cx="92" cy="50" rx="30" ry="15" fill="#ff6b6b" opacity="0.25"/>',
         c2._brows(emo, hair), c2._eyes(emo, pose.get("blink", False), iris, skin, uid), c2._nose(skin)]
    m = pose.get("mouth", 0.0)
    if m > 0.15:
        rx, ry = 18 + 8 * m, 8 + 24 * m
        f.append(f'<ellipse cx="0" cy="92" rx="{rx:.1f}" ry="{ry:.1f}" fill="#5a1f2e"/>'
                 f'<rect x="{-rx + 6:.1f}" y="{92 - ry:.1f}" width="{(rx - 6) * 2:.1f}" height="8" rx="4" fill="#fbf8f2"/>'
                 f'<ellipse cx="0" cy="{92 + ry * 0.5:.1f}" rx="{rx * 0.55:.1f}" ry="{ry * 0.3:.1f}" fill="#e86b7b"/>')
    else:
        f.append(c2._mouth(emo, False, skin))
    if emo in ("scared", "worried", "shocked"):
        f.append('<path d="M 122 -104 Q 104 -62 122 -50 Q 140 -62 122 -104 Z" fill="#9ad8f2"/>')
    if acc == "glasses":
        f.append(_accessory(acc))
    p.append(f'<g transform="translate({fx:.1f},0) scale({squash:.3f},1)">{"".join(f)}</g>')
    p.append(f'<g transform="translate({fx * 0.35:.1f},0)">'
             + _outline(_hair_front(style, hair).replace(f'fill="{hair}"', f'fill="url(#hr{uid})"'))
             + (f'<path d="M -110 -150 Q -40 -230 60 -205" fill="none" stroke="#ffffff" stroke-width="10" '
                f'stroke-linecap="round" opacity="0.22"/>' if style not in ("cap", "bald") else "")
             + (_accessory(acc) if acc in ("headphones", "beard", "mustache") else "") + '</g>')
    return "".join(p)


def figure(c, pose, uid="r", rim="#7fd8ff"):
    """Tek karakterin o anki pozu → SVG grubu (sahne koordinatlarında)."""
    skin = SKINS.get(c.get("skin"), SKINS["light"])
    top = TOP_COLORS.get(c.get("top_color"), TOP_COLORS["navy"])
    top_d = _shade(top, 0.62)
    hair = HAIR_COLORS.get(c.get("hair_color"), HAIR_COLORS["black"])
    bob = pose.get("bob", 0)
    lean = pose.get("lean", 0)
    p = [f'<defs>{c2._grad(f"tp{uid}", _shade(top, 1.12), top_d)}'
         f'<radialGradient id="phglow"><stop offset="0" stop-color="#9ff7f0" stop-opacity="1"/>'
         f'<stop offset="1" stop-color="#9ff7f0" stop-opacity="0"/></radialGradient></defs>']

    # bacaklar: arkadaki önce (sol bacak arka)
    legs = []
    for side, hip_x in (("l", -62), ("r", 62)):
        lift = 1 - pose.get(side + "up", 0) * 0.32     # kameraya doğru yürürken bacağı kaldırma
        s, (ex, ey), ang = _limb(hip_x * 0.6, HIP_Y + bob, pose.get(side + "hip", 0), THIGH * lift, pose.get(side + "kn", 0),
                                 SHIN * lift, 70, 60, JEAN if side == "r" else _shade(JEAN, 0.85), JEAN_D,
                                 cuff=_shade(JEAN, 1.35))
        legs.append(s + _shoe(ex, ey - 8, ang))
    p.append(legs[0])

    # üst gövde (eğilme kalçadan)
    up = [f'<g transform="rotate({lean:.1f} 0 {HIP_Y + bob:.1f}) translate(0,{bob:.1f})">']
    arms = []
    for side, sx in (("l", -SHOULDER[0]), ("r", SHOULDER[0])):
        col = top_d if side == "l" else _shade(top, 0.9)
        s, (hx, hy), ang = _limb(sx, SHOULDER[1] + 14, pose.get(side + "sh", 0), UPPER_ARM,
                                 pose.get(side + "el", 0), FOREARM, 56, 50, col, _shade(col, 0.72),
                                 cuff=_shade(col, 0.82))
        hand = _hand(hx, hy, ang, skin)
        if side == "r" and pose.get("prop") == "phone":
            hand = _phone(hx, hy, ang, pose.get("lit", 1.0)) + hand
        arms.append(s + hand)
    up.append(arms[0])
    coat = ('M -100 -608 Q 0 -622 100 -608 Q 152 -596 160 -540 L 154 -420 Q 152 -360 162 -308 '
            'Q 164 -290 146 -288 L -146 -288 Q -164 -290 -162 -308 Q -152 -360 -154 -420 L -160 -540 '
            'Q -152 -596 -100 -608 Z')
    sh = _shade(top, 0.74)
    fold = _shade(top, 0.5)
    up.append(f'<clipPath id="cl{uid}"><path d="{coat}"/></clipPath><path d="{coat}" fill="{top}"/>'
              f'<g clip-path="url(#cl{uid})">'
              f'<path d="M 74 -640 Q 116 -460 96 -280 L 220 -280 L 220 -640 Z" fill="{sh}"/>'
              f'<ellipse cx="0" cy="-604" rx="122" ry="40" fill="{sh}"/>'
              f'<rect x="-200" y="-326" width="400" height="40" fill="{_shade(top, 0.86)}"/>'
              f'<path d="M -170 -326 L 170 -326" stroke="{INK}" stroke-width="6"/>'
              + "".join(f'<path d="M {x} -322 L {x} -292" stroke="{_shade(top, 0.68)}" stroke-width="4"/>' for x in range(-140, 150, 22))
              + f'<path d="M -88 -446 Q 0 -456 88 -446 L 110 -344 L -110 -344 Z" fill="{_shade(top, 0.9)}" stroke="{fold}" stroke-width="6" stroke-linejoin="round"/>'
              f'<path d="M -88 -446 Q -96 -396 -110 -344 M 88 -446 Q 96 -396 110 -344" fill="none" stroke="{_shade(top, 1.2)}" stroke-width="5" transform="translate(6,0)"/>'
              f'<path d="M -150 -520 Q -118 -492 -112 -450 M 148 -516 Q 122 -490 118 -452 M -40 -360 Q -10 -350 14 -362" '
              f'fill="none" stroke="{fold}" stroke-width="5" stroke-linecap="round"/>'
              f'<path d="M -150 -560 Q -120 -600 -70 -606" fill="none" stroke="{_shade(top, 1.25)}" stroke-width="8" stroke-linecap="round"/>'
              f'<path d="{coat}" fill="none" stroke="{rim}" stroke-width="22" opacity="0.5" transform="translate(-7,0)" clip-path="url(#rc{uid})"/></g>'
              f'<clipPath id="rc{uid}"><rect x="130" y="-640" width="100" height="360"/></clipPath>'
              f'<path d="{coat}" fill="none" stroke="{INK}" stroke-width="15" stroke-linejoin="round"/>'
              f'<rect x="-38" y="-652" width="76" height="80" rx="20" fill="{_shade(skin, 0.76)}" stroke="{INK}" stroke-width="9"/>'
              # kapüşon (ensede toplanmış)
              f'<path d="M -132 -598 Q -156 -684 -52 -672 Q 0 -630 52 -672 Q 156 -684 132 -598 Q 72 -564 0 -560 '
              f'Q -72 -564 -132 -598 Z" fill="{_shade(top, 0.9)}" stroke="{INK}" stroke-width="11" stroke-linejoin="round"/>'
              f'<path d="M -70 -640 Q 0 -588 70 -640 Q 0 -606 -70 -640 Z" fill="{_shade(top, 0.45)}"/>'
              f'<path d="M 60 -666 Q 128 -672 124 -606" fill="none" stroke="{sh}" stroke-width="16" stroke-linecap="round"/>')
    swing = pose.get("swing", 0.0)
    for dx in (-28, 28):   # ipler (gövde hareketine gecikmeli sallanır)
        x2 = dx * 1.18 + swing
        line = f"M {dx} -580 Q {dx * 1.05 + swing * 0.3:.1f} -530 {x2:.1f} -480"
        up.append(f'<path d="{line}" stroke="{INK}" stroke-width="14" stroke-linecap="round" fill="none"/>'
                  f'<path d="{line}" stroke="#f4f1ea" stroke-width="6" stroke-linecap="round" fill="none"/>'
                  f'<rect x="{x2 - 6:.1f}" y="-484" width="12" height="20" rx="4" fill="#c9c1b2" stroke="{INK}" stroke-width="5" '
                  f'transform="rotate({-swing * 0.8:.1f} {x2:.1f} -484)"/>')
    up.append(f'<g transform="translate(0,-800) rotate({pose.get("head", 0):.1f} 0 160)">'
              + toon.face(c, pose, uid, skin, hair, rim) + '</g>')
    up.append(arms[1])
    up.append("</g>")
    p.append(legs[1])
    p.extend(up)

    face = pose.get("face", 1)
    sc = pose.get("sc", 1.0)
    x, y = pose.get("x", 540) + pose.get("dx", 0.0) * sc, pose.get("y", 1700)
    sy = pose.get("sy", 1.0)                 # ezilip uzama (hacim korunur)
    sxx = 1 / math.sqrt(sy)
    jump = pose.get("jump", 0.0)             # ayakların yerden kesilmesi (px)
    shadow = (f'<ellipse cx="{x:.1f}" cy="{y + 6:.1f}" rx="{150 * sc * sxx * (1 - jump / 400):.1f}" ry="{26 * sc:.1f}" fill="#05040f" '
              f'opacity="{0.35 * (1 - jump / 300):.2f}"/>')
    return shadow + (f'<g transform="translate({x:.1f},{y - jump * sc:.1f}) scale({face * sc * sxx:.3f},{sc * sy:.3f})">'
                     f'{"".join(p)}</g>')


# ---------------------------------------------------------------- hareketler
# Animasyon ilkeleri: hazırlık (anticipation), aşma ve oturma (overshoot), ezilip uzama (squash & stretch),
# ikincil hareket (saç tutamı "hair", kapüşon ipleri "swing"), ağırlık aktarımı ("dx"), gözlerin kafadan önce
# dönmesi ("look"). Pozlar sözlüktür; sahneler bunları zamana göre üretir ve blend() ile birbirine bağlar.
BASE = {"bob": 0, "lean": 0, "head": 0, "turn": 0, "lsh": -9, "lel": 6, "rsh": 9, "rel": -6,
        "lhip": 0, "lkn": 0, "rhip": 0, "rkn": 0, "mouth": 0.0, "blink": False, "emotion": "neutral",
        "hair": 0.0, "swing": 0.0, "dx": 0.0, "sy": 1.0, "jump": 0.0}

LEG = THIGH + SHIN


def _back(t, s=1.9):
    """Hedefi biraz aşıp geri oturan yumuşatma."""
    t = max(0.0, min(1.0, t)) - 1
    return 1 + (s + 1) * t ** 3 + s * t ** 2


def _out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def idle(t, **kw):
    """Bekleme: nefes, yavaş ağırlık aktarımı (kalça yana kayar, gövde dengeler), kafada küçük oynamalar."""
    br = math.sin(t * 2 * math.pi / 3.2)
    sw = math.sin(t * 2 * math.pi / 6.1)
    p = dict(BASE, **kw)
    p["tm"] = t
    p.update(bob=br * 4 + p.get("bob", 0), lean=p.get("lean", 0) + sw * 1.6,
             head=p.get("head", 0) + math.sin(t * 1.3) * 1.8 - sw * 1.2, dx=sw * 7,
             lsh=p["lsh"] - br * 2.5, rsh=p["rsh"] + br * 2.5, lel=p["lel"] + br, rel=p["rel"] - br,
             lhip=sw * 2.5, rhip=sw * 2.5, lkn=-max(0.0, sw) * 6, rkn=-max(0.0, -sw) * 6,
             hair=math.sin(t * 1.9) * 3 - sw * 2, swing=-sw * 4)
    return p


def walk(t, speed=1.0, stride=1.0, **kw):
    """Yandan yürüme: değme anında gövde en alçakta, geçiş anında en yüksekte; öne giden kolun dirseği bükülür,
    arkadaki ayak parmak ucundan kalkar, saç ve ipler gecikmeli sallanır."""
    ph = t * 2 * math.pi * speed
    s, c = math.sin(ph), math.cos(ph)
    hip = 27 * stride
    p = dict(BASE, **kw)
    p["tm"] = t
    p.update(lhip=hip * s, rhip=-hip * s,
             lkn=-max(0.0, -c) * 48 * stride - 4, rkn=-max(0.0, c) * 48 * stride - 4,
             lsh=-24 * s * stride - 4, rsh=24 * s * stride + 4,
             lel=10 + 26 * max(0.0, -s) * stride, rel=10 + 26 * max(0.0, s) * stride,
             bob=abs(s) * 15 * stride - 8 * stride, lean=4 + 2 * stride,
             head=math.sin(ph * 2) * 1.5 - 1, hair=-math.sin(ph * 2 - 0.9) * 6 - 4, swing=-math.sin(ph - 0.8) * 7,
             sy=1 - abs(s) * 0.015)
    if p.get("prop") == "phone":   # telefonlu kol sabit
        p.update(rsh=-18, rel=150)
    return p


def walk_speed(speed=1.0, stride=1.0, sc=1.0):
    """Ayak kaymasın diye yürüme döngüsüne uyan ilerleme hızı (px/sn)."""
    half = 2 * LEG * math.sin(math.radians(27 * stride)) * 0.92
    return half * 2 * speed * sc


def run(t, **kw):
    ph = t * 2 * math.pi * 1.8
    s = math.sin(ph)
    p = dict(BASE, **kw)
    p["tm"] = t
    p.update(lhip=48 * s + 10, rhip=-48 * s + 10, lkn=-(1 + math.cos(ph)) * 45, rkn=-(1 - math.cos(ph)) * 45,
             lsh=-50 * s, rsh=50 * s, lel=80, rel=80, bob=-abs(math.cos(ph)) * 26 + 10, lean=12,
             hair=-math.sin(ph * 2) * 10 - 10, swing=-math.sin(ph - 0.6) * 12, sy=1 + abs(s) * 0.03)
    return p


def phone_look(t, **kw):
    """Telefonu yüze kaldırıp bakma."""
    p = idle(t, **kw)
    p.update(rsh=-18, rel=158, prop="phone", head=6 + p["head"])
    return p


def raise_phone(t, start, **kw):
    """Telefonu kaldırma: önce kol hafif iner (hazırlık), sonra kalkıp yerine oturur, kafa telefona eğilir."""
    p = idle(t, **kw)
    k = t - start
    a = _back((k - 0.08) / 0.35, 1.2)
    p.update(prop="phone", rsh=lerp(p["rsh"] + 6 * min(1.0, k / 0.08), -18, a), rel=lerp(p["rel"], 158, a),
             head=p["head"] + 6 * _out(k / 0.5))
    return p


def flinch(t, start, **kw):
    """Korkuyla irkilme: 0.07 sn çömelme (hazırlık) → sıçrama + uzama → kollar yüze → titreyerek oturma."""
    p = dict(BASE, **kw)
    k = t - start
    if k < 0:
        return p
    ant = 0.07
    if k < ant:
        a = k / ant
        p.update(sy=1 - 0.08 * a, bob=p.get("bob", 0) + 12 * a, lean=p.get("lean", 0) + 3 * a)
        return p
    kk = k - ant
    a = _back(kk / 0.16, 1.6)
    trem = math.sin(k * 52) * 1.6 * min(1.0, max(0.0, (k - 0.35) * 3)) * math.exp(-max(0.0, k - 1.5) * 0.6)
    p.update(sy=1 + 0.1 * math.exp(-kk * 8) * math.cos(kk * 22),
             jump=34 * math.sin(min(math.pi, kk / 0.22 * math.pi)) if kk < 0.22 else 0.0,
             lean=-9 * a + trem * 0.6, bob=-10 * a * math.exp(-kk * 3), head=-7 * a + trem,
             dx=-18 * _out(kk / 0.25),
             lsh=lerp(p.get("lsh", -9), -150, a), lel=lerp(p.get("lel", 0), -34, a),
             hair=16 * math.exp(-kk * 4) * math.sin(kk * 17) + trem * 2, swing=12 * math.exp(-kk * 4) * math.sin(kk * 14),
             blink=False)
    emote(p, t, start + ant * 0.5, kw.get("emotion", "neutral") if kw.get("emotion") != "shocked" else "worried", "shocked", 0.14)
    if p.get("prop") != "phone":
        p.update(rsh=lerp(p.get("rsh", 9), 150, a), rel=lerp(p.get("rel", 0), 34, a))
    return p


def look_turn(p, t, start, target, dur=0.45, frm=0.0):
    """Kafa çevirme: gözler 0.12 sn önce gider, kafa hedefi biraz aşıp oturur, dönüşün başında göz kırpılır."""
    k = t - start
    head = frm + (target - frm) * _back((k - 0.12) / dur, 1.3)
    eyes = frm + (target - frm) * _out(k / 0.18)
    p.update(turn=head, look=max(-1.2, min(1.2, eyes * 1.25)))
    if 0.1 < k < 0.2 and p.get("emotion") not in ("shocked", "scared"):   # şokta göz kırpılmaz
        p["blink"] = True
    p["hair"] = p.get("hair", 0) - (target - frm) * 14 * math.exp(-max(0.0, k - 0.15) * 5) * math.sin(max(0.0, k - 0.12) * 14)
    return p


def blinker(t, seed=0.0):
    """Doğal göz kırpma (0 açık .. 1 kapalı): hızlı kapanır, kısa kalır, daha yavaş açılır; bazen çift kırpar."""
    period = 3.1 + (seed % 1.0) * 1.3
    ph = (t + seed) % period
    def one(x):
        if x < 0 or x > 0.2:
            return 0.0
        if x < 0.05:
            return x / 0.05
        if x < 0.09:
            return 1.0
        return 1 - (x - 0.09) / 0.11
    v = one(ph)
    if int((t + seed) / period) % 3 == 1:
        v = max(v, one(ph - 0.26))
    return v


def emote(p, t, start, frm, to, dur=0.22, pop=True):
    """Duygu geçişi: frm'den to'ya akarak geçer; pop ile gözler hedefi aşıp geri oturur."""
    k = t - start
    if k <= 0:
        p["emotion"] = frm
        return p
    p["emotion"], p["emo_prev"] = to, frm
    p["emo_k"] = _back(k / dur, 2.2) if pop else _ease(k / dur)
    return p


def talk(t, amp=1.0):
    return max(0.0, math.sin(t * 2 * math.pi * 4.3) * 0.7 + math.sin(t * 2 * math.pi * 7.1) * 0.3) * amp


def walk_toward(t, **kw):
    """Kameraya doğru (önden) yürüme: bacaklar sırayla kalkar, kalça ve omuzlar zıt yönde yatar, kollar salınır."""
    ph = t * 2 * math.pi * 0.95
    s = math.sin(ph)
    p = dict(BASE, **kw)
    p["tm"] = t
    p.update(lup=max(0.0, s) ** 0.8, rup=max(0.0, -s) ** 0.8, lhip=-4 + 6 * max(0.0, s), rhip=4 - 6 * max(0.0, -s),
             lkn=0, rkn=0,
             lsh=-10 - 14 * s, rsh=10 - 14 * s, lel=14 + 10 * max(0.0, s), rel=-14 - 10 * max(0.0, -s),
             bob=-abs(s) * 12 + 6, lean=s * 3, head=-s * 2.5, dx=s * 10,
             hair=-math.sin(ph * 2 - 0.8) * 5, swing=-math.sin(ph - 0.8) * 8)
    if p.get("prop") == "phone":
        p.update(rsh=12, rel=-30)
    return p
