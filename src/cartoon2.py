"""Gelişmiş çizim (v2): aynı karakter kurgusu, çok daha detaylı ve sinematik çizim.

v1 ile aynı koordinat düzeni (ayak tabanı 0,0, kafa merkezi y=-800) kullanılır; böylece sahne yerleşimi,
göz kırpma ve konuşma katmanları değişmeden çalışır. Farklar:
  * yumuşak ışık-gölge geçişleri (gradient), sahneye göre renkli kenar ışığı (rim light)
  * irisli, çift parlamalı gözler, göz kapağı / kirpik çizgisi, burun, dudak, kulak, boyun
  * kapüşonlu üst, ip, cep, kıvrım çizgileri; kot pantolon, spor ayakkabı, başparmaklı eller
  * saçta parlama şeritleri
"""
import hashlib

from .cartoon import (ACCESSORIES, CORAL, EMOTIONS, HAIR_COLORS, POSES, SKINS, TEAL, TOP_COLORS,
                      _hair_back, _hair_front, _shade)

INK = "#1a1528"
IRIS = ["#6b4226", "#3f6fa8", "#4f7a3a", "#8a5a2b", "#2f2a2a"]


def _grad(gid, c1, c2, x2=1, y2=0):
    return (f'<linearGradient id="{gid}" x1="0" y1="0" x2="{x2}" y2="{y2}">'
            f'<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>')


def _iris_color(name):
    return IRIS[int(hashlib.md5(name.encode()).hexdigest(), 16) % len(IRIS)]


# ---------------------------------------------------------------- yüz
def _eyes(e, blink, iris, skin, uid):
    s = []
    ex, ey = 58, -6
    for side in (-1, 1):
        x = side * ex
        if blink or e == "happy":
            # kapalı / gülen göz: kirpik eğrisi
            curve = -16 if e == "happy" else 8
            s.append(f'<path d="M {x - 30} {ey} Q {x} {ey + curve} {x + 30} {ey}" fill="none" stroke="{INK}" '
                     f'stroke-width="9" stroke-linecap="round"/>')
            continue
        rx, ry = 36, 33
        ir, pr = 23, 10
        lid = 0  # üst göz kapağının ne kadar indiği
        look = 0
        if e == "shocked":
            rx, ry, ir, pr = 40, 40, 17, 7
        elif e == "scared":
            rx, ry, ir, pr = 38, 37, 18, 8
        elif e in ("sad", "worried"):
            lid = 8
        elif e == "suspicious":
            lid, look = 15, side * 0 + 8
        elif e == "angry":
            lid = 12
        elif e == "thinking":
            look = -8
        cid = f"ey{uid}{'L' if side < 0 else 'R'}"
        s.append(f'<clipPath id="{cid}"><ellipse cx="{x}" cy="{ey}" rx="{rx}" ry="{ry}"/></clipPath>')
        s.append(f'<ellipse cx="{x}" cy="{ey}" rx="{rx}" ry="{ry}" fill="#fbf8f2"/>')
        g = f'<g clip-path="url(#{cid})">'
        g += (f'<circle cx="{x + look}" cy="{ey + 3}" r="{ir}" fill="url(#ir{uid})"/>'
              f'<circle cx="{x + look}" cy="{ey + 3}" r="{pr}" fill="{INK}"/>'
              f'<circle cx="{x + look + 7}" cy="{ey - 5}" r="{max(4, ir * 0.3):.1f}" fill="#ffffff"/>'
              f'<circle cx="{x + look - 6}" cy="{ey + 9}" r="2.6" fill="#ffffff" opacity="0.85"/>')
        # göz kapağının gölgesi
        g += f'<rect x="{x - rx}" y="{ey - ry}" width="{rx * 2}" height="{ry * 0.55 + lid}" fill="{_shade(skin, 0.7)}" opacity="0.35"/>'
        if lid:
            g += f'<rect x="{x - rx}" y="{ey - ry}" width="{rx * 2}" height="{lid + 6}" fill="{skin}"/>'
        g += "</g>"
        s.append(g)
        # kirpik çizgisi (üst kapak)
        top = ey - ry + lid
        s.append(f'<path d="M {x - rx - 4} {ey - 2} Q {x - rx + 2} {top - 4} {x} {top - 3} '
                 f'Q {x + rx - 2} {top - 4} {x + rx + 4} {ey - 2}" fill="none" stroke="{INK}" '
                 f'stroke-width="8" stroke-linecap="round"/>')
        s.append(f'<path d="M {x - rx + 8} {ey + ry - 2} Q {x} {ey + ry + 6} {x + rx - 8} {ey + ry - 2}" '
                 f'fill="none" stroke="{_shade(skin, 0.72)}" stroke-width="4" stroke-linecap="round" opacity="0.7"/>')
    return "".join(s)


def _brows(e, hair):
    tilt = {"neutral": 0, "happy": -5, "sad": 14, "scared": 16, "shocked": -4, "worried": 16,
            "angry": -18, "thinking": 0, "suspicious": -10}[e]
    y = {"shocked": -82, "scared": -78, "angry": -56, "suspicious": -58}.get(e, -68)
    col = _shade(hair, 0.85)
    s = []
    for side in (-1, 1):
        rot, yy = tilt * side, y
        if e == "thinking" and side == 1:
            rot, yy = -12, y - 16
        # iç uç kalın, dış uç ince (side ile aynalanır)
        pts = [(side * 22, yy + 2), (side * 54, yy - 12), (side * 92, yy + 2), (side * 54, yy + 2)]
        d = f"M {pts[0][0]} {pts[0][1]} Q {pts[1][0]} {pts[1][1] - 6} {pts[2][0]} {pts[2][1]} Q {pts[3][0]} {pts[3][1] - 4} {pts[0][0]} {pts[0][1] + 10} Z"
        s.append(f'<path d="{d}" fill="{col}" stroke="{col}" stroke-width="5" stroke-linejoin="round" '
                 f'transform="rotate({rot} {side * 56} {yy})"/>')
    return "".join(s)


def _nose(skin):
    d = _shade(skin, 0.74)
    return (f'<path d="M 6 4 Q 20 34 2 46" fill="none" stroke="{d}" stroke-width="6" stroke-linecap="round"/>'
            f'<ellipse cx="-4" cy="44" rx="9" ry="5" fill="{d}" opacity="0.5"/>')


def _mouth(e, talk, skin):
    y = 86
    lip = _shade(CORAL, 0.82)
    inside = "#5a1f2e"
    if talk:
        big = e in ("shocked", "scared")
        rx, ry = (24, 30) if big else (22, 19)
        return (f'<ellipse cx="0" cy="{y + 6}" rx="{rx}" ry="{ry}" fill="{inside}"/>'
                f'<rect x="{-rx + 6}" y="{y + 6 - ry}" width="{(rx - 6) * 2}" height="9" rx="4" fill="#fbf8f2"/>'
                f'<ellipse cx="0" cy="{y + 6 + ry * 0.5}" rx="{rx * 0.55}" ry="{ry * 0.3}" fill="#e86b7b"/>')
    return {
        "neutral": f'<path d="M -22 {y} Q 0 {y + 8} 22 {y}" fill="none" stroke="{lip}" stroke-width="8" stroke-linecap="round"/>',
        "happy": (f'<path d="M -36 {y - 6} Q 0 {y + 44} 36 {y - 6} Z" fill="{inside}"/>'
                  f'<path d="M -30 {y - 4} Q 0 {y + 6} 30 {y - 4} L 28 {y + 4} Q 0 {y + 12} -28 {y + 4} Z" fill="#fbf8f2"/>'
                  f'<path d="M -18 {y + 22} Q 0 {y + 34} 18 {y + 22} Z" fill="#e86b7b"/>'),
        "sad": f'<path d="M -26 {y + 12} Q 0 {y - 10} 26 {y + 12}" fill="none" stroke="{lip}" stroke-width="8" stroke-linecap="round"/>',
        "scared": (f'<path d="M -26 {y + 4} Q 0 {y - 8} 26 {y + 4} Q 22 {y + 30} 0 {y + 30} Q -22 {y + 30} -26 {y + 4} Z" fill="{inside}"/>'
                   f'<path d="M -20 {y + 2} Q 0 {y - 5} 20 {y + 2} L 18 {y + 9} Q 0 {y + 4} -18 {y + 9} Z" fill="#fbf8f2"/>'),
        "shocked": (f'<ellipse cx="0" cy="{y + 10}" rx="21" ry="29" fill="{inside}"/>'
                    f'<ellipse cx="0" cy="{y + 26}" rx="12" ry="8" fill="#e86b7b"/>'),
        "worried": f'<path d="M -26 {y + 6} Q -10 {y - 6} 2 {y + 2} T 28 {y}" fill="none" stroke="{lip}" stroke-width="8" stroke-linecap="round"/>',
        "angry": (f'<path d="M -30 {y + 8} Q 0 {y - 6} 30 {y + 8} L 26 {y + 14} Q 0 {y + 4} -26 {y + 14} Z" fill="{inside}"/>'
                  f'<path d="M -26 {y + 6} Q 0 {y - 3} 26 {y + 6} L 24 {y + 10} Q 0 {y + 2} -24 {y + 10} Z" fill="#fbf8f2"/>'),
        "thinking": f'<path d="M -6 {y + 2} Q 12 {y - 6} 30 {y - 4}" fill="none" stroke="{lip}" stroke-width="8" stroke-linecap="round"/>',
        "suspicious": f'<path d="M -24 {y + 4} Q 8 {y + 8} 30 {y - 10}" fill="none" stroke="{lip}" stroke-width="8" stroke-linecap="round"/>',
    }[e]


# ---------------------------------------------------------------- vücut
def _hand(x, y, skin, flip=1):
    d = _shade(skin, 0.8)
    return (f'<g transform="translate({x},{y}) scale({flip},1)">'
            f'<ellipse cx="0" cy="0" rx="25" ry="28" fill="{skin}"/>'
            f'<ellipse cx="-20" cy="-8" rx="10" ry="16" fill="{skin}" transform="rotate(-25 -20 -8)"/>'
            f'<path d="M -10 14 Q 4 22 18 12" fill="none" stroke="{d}" stroke-width="4" stroke-linecap="round"/></g>')


def character(c, emotion="neutral", pose="stand", blink=False, uid="c", talk=False, rim="#7fd8ff"):
    skin = SKINS.get(c.get("skin"), SKINS["light"])
    skin_d = _shade(skin, 0.78)
    top = TOP_COLORS.get(c.get("top_color"), TOP_COLORS["navy"])
    top_d = _shade(top, 0.62)
    hair = HAIR_COLORS.get(c.get("hair_color"), HAIR_COLORS["black"])
    style = c.get("hair_style", "bowl")
    acc = c.get("accessory", "none") if c.get("accessory") in ACCESSORIES else "none"
    emotion = emotion if emotion in EMOTIONS else "neutral"
    pose = pose if pose in POSES else "stand"
    iris = _iris_color(c.get("name", "x"))
    jean, jean_d = "#3a4a78", "#26304f"

    p = ["<defs>",
         _grad(f"sk{uid}", _shade(skin, 1.06), skin_d),
         _grad(f"tp{uid}", _shade(top, 1.12), top_d),
         _grad(f"jn{uid}", jean, jean_d),
         _grad(f"hr{uid}", _shade(hair, 1.25), _shade(hair, 0.75), 0, 1),
         f'<radialGradient id="ir{uid}" cx="0.5" cy="0.4" r="0.6"><stop offset="0" stop-color="{_shade(iris, 1.45)}"/>'
         f'<stop offset="1" stop-color="{_shade(iris, 0.65)}"/></radialGradient>',
         "</defs>"]

    # bacaklar (kot) + ayakkabılar
    for x0 in (-62, 22):
        p.append(f'<path d="M {x0} -340 L {x0 + 40} -340 L {x0 + 38} -30 L {x0 + 2} -30 Z" fill="url(#jn{uid})"/>'
                 f'<path d="M {x0 + 20} -300 L {x0 + 20} -60" stroke="{jean_d}" stroke-width="3" opacity="0.6"/>')
    for x0, flip in ((-50, -1), (50, 1)):
        p.append(f'<g transform="translate({x0},-10) scale({flip},1)">'
                 f'<path d="M -34 -30 Q -36 6 0 8 L 46 8 Q 60 4 50 -14 Q 30 -24 18 -34 Z" fill="#f2efe8"/>'
                 f'<rect x="-36" y="0" width="88" height="10" rx="5" fill="#c9c3b6"/>'
                 f'<path d="M -10 -26 L 12 -16" stroke="{CORAL}" stroke-width="6" stroke-linecap="round"/></g>')

    arms = {
        "stand": [((-112, -545), (-165, -430), (-150, -330)), ((112, -545), (165, -430), (150, -330))],
        "phone": [((-112, -545), (-165, -430), (-150, -330)), ((112, -545), (180, -430), (74, -470))],
        "point": [((-112, -545), (-165, -430), (-150, -330)), ((112, -545), (235, -585), (330, -632))],
        "hands_up": [((-112, -545), (-205, -665), (-215, -800)), ((112, -545), (205, -665), (215, -800))],
    }[pose]

    def arm(a, b, e, col, flip):
        d = f"M {a[0]} {a[1]} Q {b[0]} {b[1]} {e[0]} {e[1]}"
        return (f'<path d="{d}" fill="none" stroke="{col}" stroke-width="46" stroke-linecap="round"/>'
                f'<path d="{d}" fill="none" stroke="{_shade(col, 0.75)}" stroke-width="46" stroke-linecap="round" '
                f'stroke-dasharray="0 1000 0" opacity="0"/>'
                + _hand(e[0], e[1], skin, flip))

    p.append(arm(*arms[0], top_d, -1))
    # gövde: kapüşonlu üst
    coat = ('M -118 -590 Q 0 -612 118 -590 Q 150 -560 168 -470 L 182 -330 Q 184 -296 150 -294 '
            'L -150 -294 Q -184 -296 -182 -330 L -168 -470 Q -150 -560 -118 -590 Z')
    p.append(f'<clipPath id="cl{uid}"><path d="{coat}"/></clipPath>')
    p.append(f'<path d="{coat}" fill="url(#tp{uid})"/>')
    p.append(f'<g clip-path="url(#cl{uid})">'
             f'<rect x="-200" y="-330" width="400" height="40" fill="{top_d}" opacity="0.5"/>'          # bel lastiği
             f'<path d="M -90 -420 Q 0 -400 90 -420 L 96 -340 L -96 -340 Z" fill="{top_d}" opacity="0.45"/>'  # kanguru cep
             f'<path d="M -60 -520 Q -40 -460 -70 -380" fill="none" stroke="{top_d}" stroke-width="5" opacity="0.6"/>'
             f'<path d="M 80 -540 Q 60 -470 90 -390" fill="none" stroke="{top_d}" stroke-width="5" opacity="0.6"/>'
             f'<path d="M 120 -620 L 220 -620 L 220 -280 L 150 -280 Q 175 -450 120 -620 Z" fill="{rim}" opacity="0.18"/>'
             f'</g>')
    # boyun + kapüşon
    p.append(f'<rect x="-40" y="-640" width="80" height="70" rx="20" fill="{skin_d}"/>')
    p.append(f'<path d="M -120 -600 Q -130 -650 -60 -640 Q 0 -560 60 -640 Q 130 -650 120 -600 Q 60 -560 0 -555 Q -60 -560 -120 -600 Z" '
             f'fill="{_shade(top, 0.85)}"/>')
    p.append(f'<path d="M -26 -575 L -32 -470" stroke="#f2efe8" stroke-width="7" stroke-linecap="round"/>'
             f'<path d="M 26 -575 L 32 -470" stroke="#f2efe8" stroke-width="7" stroke-linecap="round"/>')
    if acc == "scarf":
        p.append(f'<path d="M -118 -612 Q 0 -560 118 -612 L 112 -556 Q 0 -515 -112 -556 Z" fill="{CORAL}"/>'
                 f'<rect x="40" y="-570" width="50" height="160" rx="16" fill="{_shade(CORAL, 0.8)}"/>')
    p.append(arm(*arms[1], _shade(top, 0.9) if pose != "stand" else top_d, 1))
    if pose == "phone":
        p.append(f'<g transform="rotate(-10 60 -480)"><rect x="16" y="-578" width="100" height="176" rx="18" fill="#17151f"/>'
                 f'<rect x="26" y="-566" width="80" height="150" rx="10" fill="{TEAL}"/>'
                 f'<rect x="38" y="-540" width="56" height="12" rx="6" fill="#ffffff" opacity="0.8"/>'
                 f'<rect x="38" y="-520" width="40" height="12" rx="6" fill="#ffffff" opacity="0.6"/></g>'
                 f'<polygon points="70,-560 -80,-930 220,-930" fill="{TEAL}" opacity="0.13"/>'
                 + _hand(84, -455, skin, 1))

    # kafa
    head = ("M -145 -60 A 145 145 0 0 1 145 -60 L 145 70 Q 140 170 60 200 Q 0 218 -60 200 "
            "Q -140 170 -145 70 Z")
    p.append('<g transform="translate(0,-800)">')
    p.append(_hair_back(style, hair).replace(f'fill="{hair}"', f'fill="url(#hr{uid})"'))
    # kulaklar
    for side in (-1, 1):
        p.append(f'<ellipse cx="{side * 148}" cy="20" rx="26" ry="38" fill="{skin_d if side > 0 else skin}"/>'
                 f'<ellipse cx="{side * 150}" cy="22" rx="12" ry="20" fill="{_shade(skin, 0.7)}" opacity="0.6"/>')
    p.append(f'<path d="{head}" fill="url(#sk{uid})"/>')
    p.append(f'<clipPath id="hd{uid}"><path d="{head}"/></clipPath>')
    p.append(f'<g clip-path="url(#hd{uid})">'
             f'<path d="M 70 -230 Q 125 0 50 240 L 220 240 L 220 -230 Z" fill="{_shade(skin, 0.7)}" opacity="0.45"/>'
             f'<path d="M 128 -120 Q 160 40 110 210 L 200 210 L 200 -120 Z" fill="{rim}" opacity="0.32"/>'
             f'<ellipse cx="0" cy="-120" rx="140" ry="60" fill="#000000" opacity="0.10"/>'  # saç gölgesi
             f'</g>')
    blush = 0.5 if emotion == "happy" else 0.25
    p.append(f'<ellipse cx="-92" cy="50" rx="30" ry="15" fill="{CORAL}" opacity="{blush}"/>'
             f'<ellipse cx="92" cy="50" rx="30" ry="15" fill="{CORAL}" opacity="{blush}"/>')
    p.append(_brows(emotion, hair))
    p.append(_eyes(emotion, blink, iris, skin, uid))
    p.append(_nose(skin))
    p.append(_mouth(emotion, talk, skin))
    if emotion in ("scared", "worried", "shocked"):
        p.append('<path d="M 122 -104 Q 104 -62 122 -50 Q 140 -62 122 -104 Z" fill="#9ad8f2"/>'
                 '<ellipse cx="117" cy="-66" rx="4" ry="7" fill="#ffffff" opacity="0.8"/>')
    if emotion == "angry":
        p.append(f'<g transform="translate(118,-150)"><rect x="-20" y="-5" width="40" height="10" rx="5" fill="{CORAL}"/>'
                 f'<rect x="-5" y="-20" width="10" height="40" rx="5" fill="{CORAL}"/></g>')
    hf = _hair_front(style, hair).replace(f'fill="{hair}"', f'fill="url(#hr{uid})"')
    p.append(hf)
    # saç parlaması
    if style not in ("cap", "bald"):
        p.append(f'<path d="M -110 -150 Q -40 -230 60 -205" fill="none" stroke="#ffffff" stroke-width="10" '
                 f'stroke-linecap="round" opacity="0.22"/>'
                 f'<path d="M -80 -120 Q -30 -175 20 -168" fill="none" stroke="#ffffff" stroke-width="6" '
                 f'stroke-linecap="round" opacity="0.18"/>')
    from .cartoon import _accessory
    p.append(_accessory(acc))
    if acc == "glasses":  # cam yansıması
        p.append('<path d="M -88 -36 L -60 -44" stroke="#ffffff" stroke-width="6" stroke-linecap="round" opacity="0.5"/>'
                 '<path d="M 24 -36 L 52 -44" stroke="#ffffff" stroke-width="6" stroke-linecap="round" opacity="0.5"/>')
    p.append("</g>")
    return "".join(p)


# ---------------------------------------------------------------- sahne atmosferi
def atmosphere(night, uid="at"):
    """Arka planın üstüne: vinyet, sis, renk tonu ve ışık hüzmesinde toz. Karakterlerin arkasında kalır."""
    tone = "#1b1f5c" if night else "#f6d7a8"
    return (f'<defs><radialGradient id="vg{uid}" cx="0.5" cy="0.45" r="0.75">'
            f'<stop offset="0.55" stop-color="#000000" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="#05040f" stop-opacity="{0.7 if night else 0.35}"/></radialGradient>'
            f'<linearGradient id="fg{uid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0.55" stop-color="{tone}" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="{tone}" stop-opacity="{0.45 if night else 0.2}"/></linearGradient></defs>'
            f'<rect width="1080" height="1920" fill="{tone}" opacity="{0.16 if night else 0.06}"/>'
            f'<rect width="1080" height="1920" fill="url(#fg{uid})"/>'
            f'<rect width="1080" height="1920" fill="url(#vg{uid})"/>')
