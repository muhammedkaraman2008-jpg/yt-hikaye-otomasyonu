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


# ---------------------------------------------------------------- duygu parametreleri
# Her duygu sayısal yüz parametrelerine çevrilir; iki duygu arasında bu sayılar karıştırılarak akıcı geçiş yapılır.
#  rx, ry: göz akı yarıçapı · ir: iris · pu: göz bebeği oranı · lid: üst kapak inişi · sl: kapak eğimi (iç uç)
#  bt: kaş eğimi · by: kaş yüksekliği · lx: bakış kayması · hp: gülen göz (0..1)
EMO = {
    "neutral":    dict(rx=40, ry=47, ir=33, pu=0.46, lid=0, sl=0, bt=0, by=-72, lx=0, hp=0),
    "happy":      dict(rx=40, ry=47, ir=33, pu=0.48, lid=0, sl=0, bt=-6, by=-76, lx=0, hp=1),
    "sad":        dict(rx=40, ry=46, ir=33, pu=0.46, lid=14, sl=-10, bt=16, by=-70, lx=0, hp=0),
    "worried":    dict(rx=41, ry=48, ir=31, pu=0.42, lid=10, sl=-11, bt=18, by=-76, lx=0, hp=0),
    "scared":     dict(rx=43, ry=51, ir=22, pu=0.36, lid=0, sl=0, bt=20, by=-88, lx=0, hp=0),
    "shocked":    dict(rx=45, ry=53, ir=18, pu=0.32, lid=0, sl=0, bt=-6, by=-94, lx=0, hp=0),
    "angry":      dict(rx=40, ry=45, ir=31, pu=0.44, lid=15, sl=14, bt=-20, by=-58, lx=0, hp=0),
    "suspicious": dict(rx=40, ry=45, ir=31, pu=0.44, lid=24, sl=0, bt=-12, by=-60, lx=8, hp=0),
    "thinking":   dict(rx=40, ry=47, ir=31, pu=0.44, lid=6, sl=0, bt=0, by=-74, lx=-9, hp=0),
}


def emo_params(pose):
    cur = EMO.get(pose.get("emotion", "neutral"), EMO["neutral"])
    prev = EMO.get(pose.get("emo_prev", ""), None)
    k = pose.get("emo_k", 1.0)
    if prev is None or k >= 1.0 and k <= 1.0:
        out = dict(cur)
    else:                                   # k 1'i aşabilir: gözler "patlayarak" açılıp yerine oturur
        out = {n: prev[n] + (cur[n] - prev[n]) * k for n in cur}
    out["by"] -= pose.get("brow_up", 0.0) * 9          # konuşurken kaşlar vurguyla kalkar
    return out


def _saccade(t, seed=0.3):
    """Bakışta küçük, hızlı kaymalar: her ~0.7 sn'de yeni bir noktaya 0.06 sn'de sıçrar."""
    seg = math.floor(t * 1.4 + seed)
    def pick(n):
        h = math.sin(n * 91.7 + seed * 13) * 43758.5
        return (h - math.floor(h)) * 2 - 1
    f = min(1.0, (t * 1.4 + seed - seg) / 0.09)
    x = pick(seg - 1) + (pick(seg) - pick(seg - 1)) * f
    y = pick(seg + 50 - 1) + (pick(seg + 50) - pick(seg + 50 - 1)) * f
    return x * 0.22, y * 4


# ---------------------------------------------------------------- gözler
def eyes(P, blink, iris, skin, uid, look=0.0, t=0.0, fear=0.0, look_y=0.0):
    s = []
    ey = -2
    close = float(blink) if not isinstance(blink, bool) else (1.0 if blink else 0.0)
    rx, ry, ir = P["rx"], P["ry"], P["ir"]
    trem_x = math.sin(t * 41) * 2.2 * fear
    trem_y = math.cos(t * 47) * 1.6 * fear
    for side in (-1, 1):
        x = side * 62
        if P["hp"] > 0.5 or close > 0.86:
            curve = -22 if P["hp"] > 0.5 else 10
            s.append(f'<path d="M {x - 36} {ey + 4} Q {x} {ey + curve} {x + 36} {ey + 4}" fill="none" {_ink(12)}/>')
            continue
        lid = P["lid"] + close * (2 * ry - P["lid"]) * 0.9
        slant = P["sl"] * (1 - close)
        lx = x + look * 14 + P["lx"] + trem_x
        cy = ey + 6 + look_y + trem_y
        cid = f"e{uid}{'L' if side < 0 else 'R'}"
        sclera = f'<ellipse cx="{x}" cy="{ey}" rx="{rx:.1f}" ry="{ry:.1f}"'
        s.append(f'<clipPath id="{cid}">{sclera}/></clipPath>{sclera} fill="#fdfbf6"/>')
        g = [f'<g clip-path="url(#{cid})">',
             f'<circle cx="{lx:.1f}" cy="{cy:.1f}" r="{ir:.1f}" fill="{iris}"/>',
             f'<circle cx="{lx:.1f}" cy="{cy + ir * 0.42:.1f}" r="{ir * 0.62:.1f}" fill="{_shade(iris, 1.45)}" opacity="0.75"/>',
             f'<circle cx="{lx:.1f}" cy="{cy:.1f}" r="{ir - 2:.1f}" fill="none" stroke="{_shade(iris, 0.45)}" stroke-width="5"/>',
             f'<circle cx="{lx:.1f}" cy="{cy:.1f}" r="{ir * P["pu"]:.1f}" fill="{INK}"/>',
             f'<ellipse cx="{x}" cy="{ey - ry * 0.98:.1f}" rx="{rx * 1.1:.1f}" ry="{ry * 0.42 + lid:.1f}" fill="{_shade(skin, 0.6)}" opacity="0.28"/>',
             f'<circle cx="{lx + ir * 0.38:.1f}" cy="{cy - ir * 0.4:.1f}" r="{max(5.0, ir * 0.3):.1f}" fill="#ffffff"/>',
             f'<circle cx="{lx - ir * 0.38:.1f}" cy="{cy + ir * 0.38:.1f}" r="{max(2.5, ir * 0.13):.1f}" fill="#ffffff"/>']
        top = ey - ry + lid
        if lid > 0.5:   # göz kapağı (ten rengi) + kapağın kenarındaki kirpik çizgisi
            g.append(f'<path d="M {x - rx - 4:.1f} {ey - ry - 6:.1f} L {x + rx + 4:.1f} {ey - ry - 6:.1f} '
                     f'L {x + rx + 4:.1f} {top + slant * side:.1f} L {x - rx - 4:.1f} {top - slant * side:.1f} Z" '
                     f'fill="{skin}"/>')
        g.append("</g>")
        s.append("".join(g))
        s.append(f'<path d="M {x - rx * 0.92:.1f} {ey + ry * 0.35:.1f} Q {x - rx * 0.6:.1f} {ey + ry * 1.02:.1f} {x} {ey + ry + 1:.1f} '
                 f'Q {x + rx * 0.6:.1f} {ey + ry * 1.02:.1f} {x + rx * 0.92:.1f} {ey + ry * 0.35:.1f}" fill="none" '
                 f'stroke="{INK}" stroke-width="4" stroke-linecap="round" opacity="0.8"/>')
        ix, ox = x - side * rx, x + side * rx
        ti, to = top - slant * side * side * (1 if side > 0 else 1), top
        s.append(f'<path d="M {ix + side * 2:.1f} {min(ey + 2, top + 10):.1f} '
                 f'Q {ix - side * 2:.1f} {top - 4 - slant * 0.5:.1f} {x} {top - 5 + 4 * close:.1f} '
                 f'Q {ox + side * 2:.1f} {top - 2 + slant * 0.5:.1f} {ox + side * 6:.1f} {max(ey - 6, top):.1f} '
                 f'L {ox + side * 20:.1f} {max(ey - 18, top - 12):.1f}" fill="none" {_ink(12)}/>')
    return "".join(s)


def brows(P, hair, halo=None, thinking=False, t=0.0, fear=0.0):
    tilt, y = P["bt"], P["by"]
    col = INK if _lum(hair) < 0.25 else _shade(hair, 0.7)
    s = []
    for side in (-1, 1):
        rot, yy = tilt * side, y + math.sin(t * 37 + side) * 1.5 * fear
        if thinking and side == 1:
            rot, yy = -14, y - 18
        d = (f"M {side * 26} {yy + 6:.1f} Q {side * 60} {yy - 20:.1f} {side * 100} {yy - 2:.1f} "
             f"Q {side * 62} {yy - 4:.1f} {side * 26} {yy + 16:.1f} Z")
        tr = f'transform="rotate({rot:.1f} {side * 60} {yy:.1f})"'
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


def mouth(e, m, skin, uid="x", w=0.0):
    y = 104
    if m > 0.12:   # konuşma: D biçimli ağız; m açıklık, w genişlik (ünlülere göre değişir)
        rx = 20 + 14 * m + 10 * w
        ry = 8 + 32 * m * (1 - 0.35 * w)
        sad = {"worried": 10, "sad": 12, "scared": 16, "shocked": 14}.get(e, 0)   # korkuda ağız köşeleri aşağı
        d = (f"M {-rx:.1f} {y + sad:.1f} Q 0 {y - ry * 0.45 - sad:.1f} {rx:.1f} {y + sad:.1f} "
             f"Q {rx * 0.9:.1f} {y + ry * 1.3:.1f} 0 {y + ry * 1.35:.1f} Q {-rx * 0.9:.1f} {y + ry * 1.3:.1f} {-rx:.1f} {y + sad:.1f} Z")
        return (f'<clipPath id="mo{uid}"><path d="{d}"/></clipPath><path d="{d}" fill="#4a1526"/>'
                f'<g clip-path="url(#mo{uid})"><rect x="-80" y="{y - ry:.1f}" width="160" height="{ry * 0.55 + 4:.1f}" fill="#fbf8f2"/>'
                f'<ellipse cx="0" cy="{y + ry * 1.25:.1f}" rx="{rx * 0.72:.1f}" ry="{ry * 0.55:.1f}" fill="#e2626f"/></g>'
                f'<path d="{d}" fill="none" {_ink(6)}/>')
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
    P = emo_params(pose)
    t = pose.get("tm", 0.0)
    fear = 1.0 if emo in ("scared", "shocked") else (0.4 if emo == "worried" else 0.0)
    look = pose.get("look", turn)
    sx_, sy_ = _saccade(t, len(c.get("name", "x")) * 0.37) if pose.get("saccade", True) else (0.0, 0.0)
    if emo == "shocked":                     # şokta bakış kilitlenir
        sx_, sy_ = sx_ * 0.2, sy_ * 0.2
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
         eyes(P, pose.get("blink", False), iris, skin, uid, look + sx_, t, fear, sy_), nose(skin),
         mouth(emo, pose.get("mouth", 0.0), skin, uid, pose.get("mw", 0.0))]
    if emo in ("scared", "worried", "shocked"):     # ter damlası yanaktan aşağı kayar, sonra yenisi belirir
        ph = (t * 0.45 + 0.3) % 1.0
        dy, op = ph * 90, min(1.0, ph * 6) * (1 - max(0.0, ph - 0.8) * 5)
        f.append(f'<g transform="translate(0,{dy:.1f})" opacity="{op:.2f}">'
                 f'<path d="M 132 -110 Q 112 -66 132 -52 Q 152 -66 132 -110 Z" fill="#a8e0f7" {_ink(5)}/>'
                 f'<ellipse cx="127" cy="-74" rx="4" ry="8" fill="#ffffff"/></g>')
    if acc == "glasses":
        f.append(_accessory(acc))
    if acc == "mustache":                    # gür, mürekkep hatlı bıyık (konuşunca hafif oynar)
        mo = pose.get("mouth", 0.0) * 6
        mc = _shade(hair_col, 0.8) if hair_col else "#4a3426"
        f.append(f'<path d="M -70 {84 + mo:.1f} Q -40 {52 + mo:.1f} 0 66 Q 40 {52 + mo:.1f} 70 {84 + mo:.1f} '
                 f'Q 38 {78 + mo:.1f} 0 82 Q -38 {78 + mo:.1f} -70 {84 + mo:.1f} Z" fill="{mc}" {_ink(8)}/>'
                 f'<path d="M -40 66 Q -20 60 -6 68 M 40 66 Q 20 60 6 68" stroke="#ffffff" stroke-width="4" '
                 f'opacity="0.3" fill="none" stroke-linecap="round"/>')
    p.append(f'<g transform="translate({fx:.1f},0) scale({squash:.3f},1)">{"".join(f)}</g>')
    p.append(f'<g transform="translate({fx * 0.35:.1f},0)">{front}'
             + (_accessory(acc) if acc in ("headphones", "beard") else "") + "</g>")
    # kaşlar saçın üstünde (çizgi film geleneği): ifade hiç kaybolmasın
    p.append(f'<g transform="translate({fx:.1f},0) scale({squash:.3f},1)">{brows(P, hair_col, skin if style != "bald" else None, emo == "thinking", t, fear)}</g>')
    return "".join(p)
