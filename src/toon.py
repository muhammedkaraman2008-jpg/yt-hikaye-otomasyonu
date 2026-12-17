"""Çizgi film kafası (v4): düz renk + sert gölge (cel shading) + kalın mürekkep hatlar.

Kafa (0,0) merkezlidir; yaklaşık -205 (tepe) ile +200 (çene) arasındadır. Işık sol üstten gelir:
gölge yüzün sağ tarafına ve saçın alnına düşer, sağ kenarda soğuk bir kenar ışığı (rim) vardır.
rig.figure() bu modülü kullanır; dış arayüz face(c, pose, uid, skin, hair, rim).
"""
import math

from . import cartoon2 as c2
from .cartoon import _accessory, _shade

INK = "#1a1528"

HEAD = ("M 0 -205 C 118 -205 166 -125 163 -15 C 161 95 114 190 0 199 "
        "C -114 190 -161 95 -163 -15 C -166 -125 -118 -205 0 -205 Z")


def _ink(w):
    return f'stroke="{INK}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"'


# ---------------------------------------------------------------- gözler
def eyes(e, blink, iris, skin, uid, look=0.0):
    s = []
    ey = -2
    for side in (-1, 1):
        x = side * 62
        if blink or e == "happy":
            curve = -22 if e == "happy" else 10
            s.append(f'<path d="M {x - 36} {ey + 4} Q {x} {ey + curve} {x + 36} {ey + 4}" fill="none" {_ink(12)}/>')
            continue
        rx, ry, ir = 40, 47, 33
        lid, slant = 0, 0
        if e == "shocked":
            rx, ry, ir = 44, 52, 18
        elif e == "scared":
            rx, ry, ir = 42, 50, 21
        elif e in ("sad", "worried"):
            lid, slant = 12, -side * 10        # iç uç yukarı
        elif e == "suspicious":
            lid = 24
        elif e == "angry":
            lid, slant = 14, side * 14         # iç uç aşağı
        lx = x + look * 14 + (8 if e == "suspicious" else 0) + (-9 if e == "thinking" else 0)
        cy = ey + 6
        cid = f"e{uid}{'L' if side < 0 else 'R'}"
        sclera = f'<ellipse cx="{x}" cy="{ey}" rx="{rx}" ry="{ry}"'
        s.append(f'<clipPath id="{cid}">{sclera}/></clipPath>{sclera} fill="#fdfbf6"/>')
        g = [f'<g clip-path="url(#{cid})">',
             f'<circle cx="{lx:.1f}" cy="{cy}" r="{ir}" fill="{iris}"/>',
             f'<circle cx="{lx:.1f}" cy="{cy + ir * 0.42:.1f}" r="{ir * 0.62:.1f}" fill="{_shade(iris, 1.45)}" opacity="0.75"/>',
             f'<circle cx="{lx:.1f}" cy="{cy}" r="{ir - 2}" fill="none" stroke="{_shade(iris, 0.45)}" stroke-width="5"/>',
             f'<circle cx="{lx:.1f}" cy="{cy}" r="{ir * 0.46:.1f}" fill="{INK}"/>',
             # üst kapağın gözün üstüne düşen gölgesi (sert)
             f'<ellipse cx="{x}" cy="{ey - ry * 0.98:.1f}" rx="{rx * 1.1:.1f}" ry="{ry * 0.42 + lid:.1f}" fill="{_shade(skin, 0.6)}" opacity="0.28"/>',
             f'<circle cx="{lx + ir * 0.38:.1f}" cy="{cy - ir * 0.4:.1f}" r="{max(5.0, ir * 0.3):.1f}" fill="#ffffff"/>',
             f'<circle cx="{lx - ir * 0.38:.1f}" cy="{cy + ir * 0.38:.1f}" r="{max(2.5, ir * 0.13):.1f}" fill="#ffffff"/>']
        if lid:
            g.append(f'<path d="M {x - rx - 4} {ey - ry - 4} L {x + rx + 4} {ey - ry - 4} '
                     f'L {x + rx + 4} {ey - ry + lid + slant * side:.1f} L {x - rx - 4} {ey - ry + lid - slant * side:.1f} Z" '
                     f'fill="{skin}"/>')
        g.append("</g>")
        s.append("".join(g))
        s.append(f'<path d="M {x - rx * 0.92:.1f} {ey + ry * 0.35:.1f} Q {x - rx * 0.6:.1f} {ey + ry * 1.02:.1f} {x} {ey + ry + 1} '
                 f'Q {x + rx * 0.6:.1f} {ey + ry * 1.02:.1f} {x + rx * 0.92:.1f} {ey + ry * 0.35:.1f}" fill="none" '
                 f'stroke="{INK}" stroke-width="4" stroke-linecap="round" opacity="0.8"/>')
        # kalın üst kirpik + dış köşede küçük kıvrım
        top = ey - ry + lid
        ix, ox = x - side * rx, x + side * rx
        s.append(f'<path d="M {ix + side * 2} {ey + 2 - (slant if lid else 0) * 0} '
                 f'Q {ix - side * 2} {top - 4} {x} {top - 5} Q {ox + side * 2} {top - 2} {ox + side * 6} {ey - 6} '
                 f'L {ox + side * 20} {ey - 18}" fill="none" {_ink(12)}/>')
    return "".join(s)


def brows(e, hair, halo=None):
    tilt = {"neutral": 0, "happy": -6, "sad": 16, "scared": 18, "shocked": -6, "worried": 18,
            "angry": -20, "thinking": 0, "suspicious": -12}.get(e, 0)
    y = {"shocked": -90, "scared": -86, "angry": -58, "suspicious": -60}.get(e, -72)
    col = INK if _lum(hair) < 0.25 else _shade(hair, 0.7)
    s = []
    for side in (-1, 1):
        rot, yy = tilt * side, y
        if e == "thinking" and side == 1:
            rot, yy = -14, y - 18
        d = (f"M {side * 26} {yy + 6} Q {side * 60} {yy - 20} {side * 100} {yy - 2} "
             f"Q {side * 62} {yy - 4} {side * 26} {yy + 16} Z")
        tr = f'transform="rotate({rot} {side * 60} {yy})"'
        if halo:   # saçın üstünde okunması için ince ten rengi hale
            s.append(f'<path d="{d}" fill="{halo}" stroke="{halo}" stroke-width="18" stroke-linejoin="round" {tr}/>')
        s.append(f'<path d="{d}" fill="{col}" stroke="{col}" stroke-width="6" stroke-linejoin="round" {tr}/>')
    return "".join(s)


def _lum(h):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b


def nose(skin):
    d = _shade(skin, 0.68)
    return (f'<path d="M 4 28 Q 22 50 4 60" fill="none" stroke="{d}" stroke-width="7" stroke-linecap="round"/>'
            f'<ellipse cx="-6" cy="38" rx="7" ry="4" fill="#ffffff" opacity="0.45"/>')


def mouth(e, m, skin, uid="x"):
    y = 104
    if m > 0.15:   # konuşma
        rx, ry = 20 + 8 * m, 8 + 24 * m
        return (f'<clipPath id="mo{uid}"><ellipse cx="0" cy="{y}" rx="{rx:.1f}" ry="{ry:.1f}"/></clipPath>'
                f'<ellipse cx="0" cy="{y}" rx="{rx:.1f}" ry="{ry:.1f}" fill="#4a1526"/>'
                f'<g clip-path="url(#mo{uid})"><rect x="-60" y="{y - ry - 2:.1f}" width="120" height="10" fill="#fbf8f2"/>'
                f'<ellipse cx="0" cy="{y + ry * 0.75:.1f}" rx="{rx * 0.7:.1f}" ry="{ry * 0.45:.1f}" fill="#e2626f"/></g>'
                f'<ellipse cx="0" cy="{y}" rx="{rx:.1f}" ry="{ry:.1f}" fill="none" {_ink(6)}/>')
    base = c2._mouth(e, False, skin).replace(f'cy="86', f'cy="{y}')
    base = base.replace('stroke-width="8"', f'stroke-width="9"').replace(f'stroke="{_shade(c2.CORAL, 0.82)}"', f'stroke="{INK}"')
    # açık ağızlara dış hat
    if e in ("shocked", "scared", "happy", "angry"):
        base = base.replace('fill="#5a1f2e"/>', f'fill="#4a1526" {_ink(6)}/>', 1)
    return f'<g transform="translate(0,{y - 86})">{base}</g>'


# ---------------------------------------------------------------- saç
def _locks(tips, sweep=14):
    """Alt kenar noktaları (uç, çentik, uç, ...) → yumuşak tutamlı yol parçası."""
    d = []
    for (x0, y0), (x1, y1) in zip(tips, tips[1:]):
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        down = y1 > y0
        cx = mx + (sweep if down else -sweep * 0.3)
        cy = my + (-10 if down else 10)
        d.append(f"Q {cx:.1f} {cy:.1f} {x1} {y1}")
    return " ".join(d)


def hair(style, color, uid, skin, sway=0.0):
    """(arka, ön, alın gölgesi) üçlüsü döner."""
    dark, light = _shade(color, 0.62), _shade(color, 2.4 if _lum(color) < 0.2 else 1.35)
    if style == "bald":
        back = ""
        front = "".join(
            f'<path d="M {s * 150} -10 Q {s * 178} -60 {s * 150} -110 Q {s * 140} -70 {s * 128} -40 Q {s * 132} -18 {s * 150} -10 Z" '
            f'fill="{color}" {_ink(8)}/>' for s in (-1, 1))
        front += '<path d="M -90 -150 Q -40 -190 20 -186" fill="none" stroke="#ffffff" stroke-width="16" stroke-linecap="round" opacity="0.35"/>'
        return back, front, ""
    if style == "long":
        back = (f'<path d="M -170 -40 C -200 -230 200 -230 170 -40 C 196 80 190 220 150 300 '
                f'Q 120 270 110 300 Q 90 250 96 120 L -96 120 Q -90 250 -110 300 Q -120 270 -150 300 '
                f'C -190 220 -196 80 -170 -40 Z" fill="{_shade(color, 0.8)}" {_ink(12)}/>')
        tips = [(170, -10), (128, -96), (96, -40), (40, -120), (-10, -60), (-60, -118), (-110, -70), (-150, -98), (-172, -10)]
    elif style in ("bowl", "spiky"):
        back = (f'<path d="M -174 10 C -196 -150 -124 -244 0 -248 C 128 -250 198 -150 174 10 '
                f'C 166 -30 154 -58 142 -62 L -142 -62 C -154 -58 -166 -30 -174 10 Z" fill="{_shade(color, 0.85)}" {_ink(12)}/>')
        tips = [(168, -16), (140, -96), (118, -56), (84, -112), (56, -66), (22, -120), (-6, -72), (-38, -124),
                (-70, -76), (-100, -116), (-130, -60), (-150, -94), (-170, -16)]
    else:
        from .cartoon import _hair_back, _hair_front
        out = _hair_front(style, color)
        import re
        out = re.sub(r'<(path|circle|rect|ellipse) (?![^>]*opacity)',
                     lambda m: f'<{m.group(1)} {_ink(11)} ', out)
        return _hair_back(style, color), out, ""
    dome = f"M {tips[-1][0]} {tips[-1][1]} C -180 -170 -110 -238 0 -240 C 112 -242 184 -170 {tips[0][0]} {tips[0][1]}"
    path = f"{dome} {_locks(tips)} Z"
    cid = f"hf{uid}"
    # tepe tutamı
    cow = (f'<path d="M -20 -232 Q -6 -300 58 -296 Q 20 -280 18 -236 Q 40 -284 92 -270 Q 50 -258 40 -228 Z" '
           f'fill="{color}" {_ink(10)} transform="rotate({sway:.1f} 10 -232)"/>')
    strands = "".join(f'<path d="M {x0} {y0} Q {x0 + 18} {(y0 + y1) / 2} {x1} {y1}" fill="none" stroke="{dark}" '
                      f'stroke-width="6" stroke-linecap="round"/>'
                      for x0, y0, x1, y1 in ((-60, -200, -84, -110), (10, -214, 0, -120), (80, -196, 96, -110),
                                             (-120, -150, -128, -80)))
    if style == "long":
        cow = ""
    front = (cow + f'<clipPath id="{cid}"><path d="{path}"/></clipPath>'
             f'<path d="{path}" fill="{color}"/>'
             f'<g clip-path="url(#{cid})">'
             # sağ tarafta sert gölge
             f'<path d="M 70 -260 C 130 -200 150 -120 120 -20 L 260 -20 L 260 -260 Z" fill="{dark}"/>'
             f'{strands}'
             # parlama: kırık ince yaylar
             f'<path d="M -128 -138 Q -96 -176 -52 -194" fill="none" stroke="{light}" stroke-width="12" stroke-linecap="round" opacity="0.45"/>'
             f'<path d="M -28 -202 Q 10 -210 46 -204" fill="none" stroke="{light}" stroke-width="12" stroke-linecap="round" opacity="0.45"/>'
             f'<path d="M 64 -198 L 78 -192" stroke="{light}" stroke-width="10" stroke-linecap="round" opacity="0.4"/>'
             f'</g><path d="{path}" fill="none" {_ink(12)}/>')
    # saçın alna düşen gölgesi: alt kenarın 18px aşağı kaydırılmışı
    shadow = f'<path d="{path}" transform="translate(6,20)" fill="{_shade(skin, 0.8)}"/>'
    return back, front, shadow


# ---------------------------------------------------------------- kafa
def face(c, pose, uid, skin, hair_col, rim):
    turn = pose.get("turn", 0.0)
    emo = pose.get("emotion", "neutral")
    style = c.get("hair_style", "bowl")
    acc = c.get("accessory", "none")
    iris = c.get("iris") or c2._iris_color(c.get("name", "x"))
    fx = turn * 54
    squash = 1 - abs(turn) * 0.16
    back, front, hshadow = hair(style, hair_col, uid, skin, pose.get("hair", 0.0))
    shade = _shade(skin, 0.83)
    p = [back]
    for side in (-1, 1):                      # kulaklar
        vis = 1 - max(0.0, turn * side) * 1.4
        if vis > 0.1:
            ex = side * 160 - turn * 24
            p.append(f'<ellipse cx="{ex:.1f}" cy="24" rx="{28 * vis:.1f}" ry="40" fill="{skin if side < 0 else shade}" {_ink(10)}/>'
                     f'<path d="M {ex - side * 2 * vis:.1f} 6 Q {ex + side * 12 * vis:.1f} 24 {ex - side * 2 * vis:.1f} 44" '
                     f'fill="none" stroke="{_shade(skin, 0.62)}" stroke-width="6" stroke-linecap="round"/>')
    hid = f"hd{uid}"
    sx = 92 - turn * 100
    p.append(f'<clipPath id="rm{uid}"><rect x="{120 - turn * 60:.0f}" y="-240" width="200" height="480"/></clipPath>'
             f'<clipPath id="{hid}"><path d="{HEAD}"/></clipPath><path d="{HEAD}" fill="{skin}"/>'
             f'<g clip-path="url(#{hid})">'
             f'<path d="M {sx:.0f} -240 C {sx + 52:.0f} -90 {sx + 62:.0f} 60 {sx - 26:.0f} 240 L 300 240 L 300 -240 Z" fill="{shade}"/>'
             f'{hshadow}'
             f'<path d="M -70 175 Q 0 205 70 175 L 70 260 L -70 260 Z" fill="{shade}"/>'
             f'<path d="{HEAD}" fill="none" stroke="{rim}" stroke-width="20" opacity="0.55" transform="translate(-6,0)" '
             f'clip-path="url(#rm{uid})"/></g>'
             f'<path d="{HEAD}" fill="none" {_ink(13)}/>')
    f = [f'<ellipse cx="-96" cy="64" rx="30" ry="15" fill="#ff7a7a" opacity="0.32"/>'
         f'<ellipse cx="96" cy="64" rx="30" ry="15" fill="#ff7a7a" opacity="0.32"/>',
         eyes(emo, pose.get("blink", False), iris, skin, uid, pose.get("look", turn)), nose(skin),
         mouth(emo, pose.get("mouth", 0.0), skin, uid)]
    if emo in ("scared", "worried", "shocked"):
        f.append(f'<path d="M 132 -110 Q 112 -66 132 -52 Q 152 -66 132 -110 Z" fill="#a8e0f7" {_ink(5)}/>')
    if acc == "glasses":
        f.append(_accessory(acc))
    p.append(f'<g transform="translate({fx:.1f},0) scale({squash:.3f},1)">{"".join(f)}</g>')
    p.append(f'<g transform="translate({fx * 0.35:.1f},0)">{front}'
             + (_accessory(acc) if acc in ("headphones", "beard", "mustache") else "") + "</g>")
    # kaşlar saçın üstünde (çizgi film geleneği): ifade hiç kaybolmasın
    p.append(f'<g transform="translate({fx:.1f},0) scale({squash:.3f},1)">{brows(emo, hair_col, skin if style != "bald" else None)}</g>')
    return "".join(p)
