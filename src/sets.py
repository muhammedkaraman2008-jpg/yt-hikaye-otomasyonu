"""Detaylı, perspektifli mekânlar (v3). Her mekân zaman parametresi alır: ışık titremesi vb. kare kare değişir.

corridor(t, flick) → gece okul koridoru: perspektifli dolaplar, karo zemin, tavan lambaları, çıkış tabelası,
                     zeminde ışık yansımaları. flick(i, t) → i. lambanın parlaklığı (0..1).
"""
import math
import re

INK = "#1a1528"


def _inkify(svg, w=6):
    """Dış hattı olmayan dolu şekillere mürekkep çizgisi ekler (şeffaf/ışık parçaları hariç)."""
    return re.sub(r'<(rect|polygon|circle|ellipse|path) (?![^>]*opacity)(?![^>]*stroke=)(?![^>]*fill="none")(?![^>]*url\()',
                  lambda m: f'<{m.group(1)} stroke="{INK}" stroke-width="{w}" stroke-linejoin="round" ', svg)


def dust(t, box, n=34, seed=1, col="#fff4cf"):
    """Işık hüzmesinde süzülen toz zerreleri. box = (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    out = []
    for i in range(n):
        a = math.sin(i * 12.9898 + seed) * 43758.5453
        b = math.sin(i * 78.233 + seed * 3) * 12345.678
        fx, fy = a - math.floor(a), b - math.floor(b)
        x = x0 + (fx * (x1 - x0) + math.sin(t * 0.7 + i) * 18) % (x1 - x0)
        y = y0 + (fy * (y1 - y0) - t * (10 + 14 * fx)) % (y1 - y0)
        r = 2 + 4 * fy
        op = 0.25 + 0.45 * (0.5 + 0.5 * math.sin(t * 2.3 + i * 1.7))
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{col}" opacity="{op:.2f}"/>')
    return "".join(out)

VX, VY = 540, 760          # kaçış noktası


def _lerp(a, b, t):
    return a + (b - a) * t


def _persp(d):
    """d: 0 (kamera) .. 1 (koridor sonu) → kaçış noktasına yaklaşma oranı (perspektif sıkışması)."""
    return 1 - 1 / (1 + d * 6)


def _pt(x, y, d):
    k = _persp(d)
    return _lerp(x, VX, k), _lerp(y, VY, k)


def default_flick(i, t):
    if i == 2:   # bozuk lamba
        n = math.sin(t * 37) + math.sin(t * 23.3) + math.sin(t * 11.1)
        return 0.15 if n > 1.2 else (0.55 if n > 0.6 else 1.0)
    return 1.0


def corridor(t=0.0, flick=default_flick, uid="cr"):
    s = [f'<defs>'
         f'<linearGradient id="wl{uid}" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#1b2150"/><stop offset="1" stop-color="#2c3577"/></linearGradient>'
         f'<linearGradient id="wr{uid}" x1="1" y1="0" x2="0" y2="0"><stop offset="0" stop-color="#171c45"/><stop offset="1" stop-color="#29316e"/></linearGradient>'
         f'<linearGradient id="fl{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a2a48"/><stop offset="1" stop-color="#121226"/></linearGradient>'
         f'<linearGradient id="cl{uid}" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#252b5c"/><stop offset="1" stop-color="#0d0f26"/></linearGradient>'
         f'<radialGradient id="lg{uid}"><stop offset="0" stop-color="#fff4cf" stop-opacity="0.9"/><stop offset="1" stop-color="#fff4cf" stop-opacity="0"/></radialGradient>'
         f'<radialGradient id="ex{uid}"><stop offset="0" stop-color="#3dff8a" stop-opacity="0.7"/><stop offset="1" stop-color="#3dff8a" stop-opacity="0"/></radialGradient>'
         f'<linearGradient id="bm{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff1c2" stop-opacity="0.32"/><stop offset="1" stop-color="#fff1c2" stop-opacity="0"/></linearGradient>'
         f'</defs>']
    W, H = 1080, 1920
    top, bot = -60, 1980           # yakın kenar (ekran dışına taşar)
    L, R = -160, 1240
    far = 0.985
    fl, ft = _pt(L, top, far), _pt(R, bot, far)
    # tavan / zemin / duvarlar
    s.append(f'<polygon points="{L},{top} {R},{top} {_pt(R, top, far)[0]:.0f},{_pt(R, top, far)[1]:.0f} {fl[0]:.0f},{fl[1]:.0f}" fill="url(#cl{uid})"/>')
    s.append(f'<polygon points="{L},{bot} {R},{bot} {ft[0]:.0f},{ft[1]:.0f} {_pt(L, bot, far)[0]:.0f},{_pt(L, bot, far)[1]:.0f}" fill="url(#fl{uid})"/>')
    s.append(f'<polygon points="{L},{top} {fl[0]:.0f},{fl[1]:.0f} {_pt(L, bot, far)[0]:.0f},{_pt(L, bot, far)[1]:.0f} {L},{bot}" fill="url(#wl{uid})"/>')
    s.append(f'<polygon points="{R},{top} {_pt(R, top, far)[0]:.0f},{_pt(R, top, far)[1]:.0f} {ft[0]:.0f},{ft[1]:.0f} {R},{bot}" fill="url(#wr{uid})"/>')
    # koridor sonu: kapı + çıkış tabelası
    ex0, ey0 = _pt(L, top, far)
    ex1, ey1 = _pt(R, bot, far)
    w, h = ex1 - ex0, ey1 - ey0
    s.append(f'<rect x="{ex0:.0f}" y="{ey0:.0f}" width="{w:.0f}" height="{h:.0f}" fill="#0a0b1c"/>')
    dx, dw, dh = ex0 + w * 0.3, w * 0.4, h * 0.62
    s.append(f'<rect x="{dx:.1f}" y="{ey1 - dh:.1f}" width="{dw:.1f}" height="{dh:.1f}" fill="#141634" stroke="#2b2f63" stroke-width="2"/>'
             f'<rect x="{dx + dw * 0.12:.1f}" y="{ey1 - dh * 0.9:.1f}" width="{dw * 0.3:.1f}" height="{dh * 0.3:.1f}" fill="#3a4a8a" opacity="0.6"/>')
    s.append(f'<circle cx="{ex0 + w / 2:.1f}" cy="{ey0 + h * 0.18:.1f}" r="{w * 0.5:.1f}" fill="url(#ex{uid})"/>'
             f'<rect x="{ex0 + w * 0.34:.1f}" y="{ey0 + h * 0.12:.1f}" width="{w * 0.32:.1f}" height="{h * 0.1:.1f}" rx="2" fill="#29e07a"/>')
    # zemin karoları: kaçış çizgileri + yatay çizgiler
    for i in range(-6, 7):
        x = 540 + i * 200
        x2, y2 = _pt(x, bot, far)
        s.append(f'<line x1="{x}" y1="{bot}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#3a3a64" stroke-width="3" opacity="0.5"/>')
    for k in range(1, 26):
        d = k / 26 * far
        (x1, y), (x2, _) = _pt(L, bot, d), _pt(R, bot, d)
        s.append(f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" stroke="#3a3a64" stroke-width="{max(1, 4 * (1 - _persp(d))):.1f}" opacity="0.5"/>')
    # süpürgelik
    for xw in (L, R):
        a, b = _pt(xw, bot - 60, 0), _pt(xw, bot - 60, far)
        s.append(f'<line x1="{a[0]:.0f}" y1="{a[1]:.0f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="#0e1030" stroke-width="10"/>')
    # dolaplar: iki duvarda sıra sıra
    lk_top, lk_bot = 560, 1700
    n = 14
    for side, xw in ((-1, L), (1, R)):
        for k in range(n):
            d0, d1 = 0.02 + k * 0.067, 0.02 + (k + 1) * 0.067 - 0.006
            if d1 > 0.95:
                break
            if (side, k) in ((1, 3), (-1, 9)):          # sınıf kapısı
                s.append(_door(xw, d0, d1, "9-B" if side > 0 else "10-A"))
                continue
            if (side, k) == (1, 6):                      # boşluk: yangın tüpü + afiş
                s.append(_wall_bay(xw, d0, d1))
                continue
            a, b = _pt(xw, lk_top, d0), _pt(xw, lk_top, d1)
            c, e = _pt(xw, lk_bot, d1), _pt(xw, lk_bot, d0)
            shade = "#3d4f9e" if k % 2 == 0 else "#36468e"
            if k == 5 and side == -1:
                shade = "#6b2d3d"        # tek kırmızı dolap (hikâye nesnesi)
            s.append(f'<polygon points="{a[0]:.1f},{a[1]:.1f} {b[0]:.1f},{b[1]:.1f} {c[0]:.1f},{c[1]:.1f} {e[0]:.1f},{e[1]:.1f}" '
                     f'fill="{shade}" stroke="{INK}" stroke-width="{max(2, 9 * (1 - _persp(d0))):.1f}" stroke-linejoin="round"/>')
            hl = 0.012
            q1, q2 = _pt(xw, lk_top + 14, d0 + hl), _pt(xw, lk_top + 14, d1 - hl)
            s.append(f'<line x1="{q1[0]:.1f}" y1="{q1[1]:.1f}" x2="{q2[0]:.1f}" y2="{q2[1]:.1f}" stroke="#8a9ad8" '
                     f'stroke-width="{max(1, 6 * (1 - _persp(d0))):.1f}" opacity="0.55" stroke-linecap="round"/>')
            g1, g2 = _pt(xw, lk_bot - 40, d0), _pt(xw, lk_bot - 40, d1)
            s.append(f'<polygon points="{g1[0]:.1f},{g1[1]:.1f} {g2[0]:.1f},{g2[1]:.1f} {c[0]:.1f},{c[1]:.1f} {e[0]:.1f},{e[1]:.1f}" '
                     f'fill="#0b0d26" opacity="0.35"/>')
            # numara etiketi
            nx, ny = _pt(xw, lk_top + 170, (d0 + d1) / 2)
            nw = max(1.5, 26 * (1 - _persp(d0)))
            s.append(f'<rect x="{nx - nw:.1f}" y="{ny - nw * 0.4:.1f}" width="{nw * 2:.1f}" height="{nw * 0.8:.1f}" rx="2" fill="#d8dcf0" opacity="0.75"/>')
            # havalandırma çizgileri + kulp
            for v in range(3):
                yy = lk_top + 70 + v * 26
                p1, p2 = _pt(xw, yy, d0 + 0.012), _pt(xw, yy, d1 - 0.012)
                s.append(f'<line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="#1a2050" '
                         f'stroke-width="{max(1, 7 * (1 - _persp(d0))):.1f}" stroke-linecap="round"/>')
            hx, hy = _pt(xw, 1120, d1 - 0.015)
            s.append(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="{max(1.5, 14 * (1 - _persp(d1))):.1f}" fill="#c9cde8" opacity="0.8"/>')
    # tavan lambaları + ışık hüzmeleri + zemindeki yansıma
    for i, d in enumerate((0.08, 0.22, 0.38, 0.55, 0.72, 0.86)):
        br = flick(i, t)
        a, b = _pt(330, top + 40, d), _pt(750, top + 40, d)
        th = max(3, 34 * (1 - _persp(d)))
        s.append(f'<rect x="{a[0]:.1f}" y="{a[1]:.1f}" width="{b[0] - a[0]:.1f}" height="{th:.1f}" rx="{th / 2:.1f}" '
                 f'fill="#fff4cf" opacity="{0.25 + 0.75 * br:.2f}"/>')
        if br > 0.3:
            fa, fb = _pt(100, bot, d + 0.03), _pt(980, bot, d + 0.03)
            s.append(f'<polygon points="{a[0]:.1f},{a[1] + th:.1f} {b[0]:.1f},{b[1] + th:.1f} {fb[0]:.1f},{fb[1]:.1f} {fa[0]:.1f},{fa[1]:.1f}" '
                     f'fill="url(#bm{uid})" opacity="{0.55 * br:.2f}"/>')
            cx, cy = _pt(540, bot, d + 0.03)
            s.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{(fb[0] - fa[0]) * 0.32:.1f}" ry="{(fb[0] - fa[0]) * 0.05:.1f}" '
                     f'fill="url(#lg{uid})" opacity="{0.35 * br:.2f}"/>')
    # duvardaki ilan panosu
    p = [_pt(R, 620, 0.10), _pt(R, 620, 0.16), _pt(R, 880, 0.16), _pt(R, 880, 0.10)]
    s.append('<polygon points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in p) + f'" fill="#e9d9b0" stroke="{INK}" stroke-width="6"/>')
    # duvar-zemin birleşiminde yumuşak gölge
    for xw in (L, R):
        a, b = _pt(xw, bot, 0), _pt(xw, bot, far)
        s.append(f'<line x1="{a[0]:.0f}" y1="{a[1] - 30:.0f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="#05061a" stroke-width="70" opacity="0.35"/>')
    s.append(_wall_top(L, R, t))
    s.append(floor_glints(L, R, bot, far, (0.08, 0.22, 0.38, 0.55, 0.72, 0.86), flick, t))
    # yerde unutulmuş eşyalar: dağılmış kâğıtlar + devrilmiş çanta (herkes bir anda kaybolmuş)
    papers = [(250, 1560, -18), (330, 1610, 24), (760, 1500, 8), (690, 1640, -30), (470, 1380, 15)]
    for i, (x, y, r) in enumerate(papers):
        k = 1 - _persp((1700 - y) / 2600)
        s.append(f'<g transform="translate({x},{y}) rotate({r}) scale({k:.2f},{k * 0.45:.2f})">'
                 f'<rect x="-46" y="-60" width="92" height="120" fill="#f1ede2" stroke="{INK}" stroke-width="7"/>'
                 + "".join(f'<line x1="-30" y1="{-36 + j * 20}" x2="30" y2="{-36 + j * 20}" stroke="#9aa0c0" stroke-width="5"/>' for j in range(4))
                 + '</g>')
    s.append(f'<g transform="translate(170,1520) rotate(-74) scale(0.9)">'
             f'<rect x="-70" y="-60" width="140" height="120" rx="34" fill="#c9434b" stroke="{INK}" stroke-width="10"/>'
             f'<rect x="-50" y="0" width="100" height="48" rx="12" fill="#a8353d" stroke="{INK}" stroke-width="7"/>'
             f'<path d="M -40 -60 Q 0 -110 40 -60" fill="none" stroke="{INK}" stroke-width="20"/>'
             f'<path d="M -40 -60 Q 0 -110 40 -60" fill="none" stroke="#c9434b" stroke-width="10"/></g>')
    s.append(dust(t, (260, 420, 820, 1500), n=40, seed=3))
    return "".join(s)


def _quad(xw, y0, y1, d0, d1, fill, w=6, extra=""):
    a, b, c, e = _pt(xw, y0, d0), _pt(xw, y0, d1), _pt(xw, y1, d1), _pt(xw, y1, d0)
    k = 1 - _persp(d0)
    return (f'<polygon points="{a[0]:.1f},{a[1]:.1f} {b[0]:.1f},{b[1]:.1f} {c[0]:.1f},{c[1]:.1f} {e[0]:.1f},{e[1]:.1f}" '
            f'fill="{fill}" stroke="{INK}" stroke-width="{max(1.2, w * k):.1f}" stroke-linejoin="round" {extra}/>')


def _door(xw, d0, d1, label):
    """Perspektifte ahşap sınıf kapısı: kasa, camlı üst panel (içi karanlık), kulp, numara levhası."""
    m = (d1 - d0) * 0.1
    s = [_quad(xw, 360, 1920, d0 - m * 0.4, d1 + m * 0.4, "#2a2440", 9),
         _quad(xw, 400, 1900, d0 + m * 0.2, d1 - m * 0.2, "#8a5a3a", 8),
         _quad(xw, 470, 900, d0 + m * 1.6, d1 - m * 1.6, "#141a33", 6),
         _quad(xw, 470, 600, d0 + m * 1.6, d1 - m * 4, "#3a4a7a", 0, 'opacity="0.5"'),
         _quad(xw, 1000, 1800, d0 + m * 1.6, d1 - m * 1.6, "#7a4e32", 5),
         _quad(xw, 300, 345, d0 + m * 2.5, d1 - m * 2.5, "#e8e4d8", 5)]
    hx, hy = _pt(xw, 1180, d1 - m * 2)
    k = 1 - _persp(d1)
    s.append(f'<rect x="{hx - 4 * k:.1f}" y="{hy - 16 * k:.1f}" width="{max(2, 12 * k):.1f}" height="{max(3, 40 * k):.1f}" rx="3" '
             f'fill="#d8d8e8" stroke="{INK}" stroke-width="{max(1, 4 * k):.1f}"/>')
    tx, ty = _pt(xw, 335, (d0 + d1) / 2)
    s.append(f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="middle" font-family="Anton" font-size="{max(6, 40 * k):.1f}" '
             f'fill="#2a1520">{label}</text>')
    return "".join(s)


def _wall_bay(xw, d0, d1):
    """Dolaplar arası boşluk: kırmızı yangın tüpü kutusu + üstünde afiş."""
    m = (d1 - d0)
    k = 1 - _persp(d0)
    s = [_quad(xw, 1150, 1640, d0 + m * 0.25, d1 - m * 0.25, "#b8333d", 7),
         _quad(xw, 1190, 1600, d0 + m * 0.33, d1 - m * 0.33, "#e04048", 4),
         _quad(xw, 1260, 1300, d0 + m * 0.34, d1 - m * 0.34, "#f2efe8", 0),
         _quad(xw, 620, 1000, d0 + m * 0.15, d1 - m * 0.15, "#f4d35e", 7),
         _quad(xw, 680, 760, d0 + m * 0.25, d1 - m * 0.25, "#c9434b", 0),
         _quad(xw, 800, 960, d0 + m * 0.25, d1 - m * 0.25, "#34418a", 0, 'opacity="0.6"')]
    tx, ty = _pt(xw, 1560, (d0 + d1) / 2)
    s.append(f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="middle" font-family="Anton" font-size="{max(5, 30 * k):.1f}" fill="#ffffff">YANGIN</text>')
    return "".join(s)


def _wall_top(L, R, t):
    """Dolapların üstündeki duvar: öğrenci afişleri, duvar saati, KÜTÜPHANE tabelası."""
    s = []
    cols = ["#f4d35e", "#7fc8a9", "#f28c8c", "#9db4ff", "#ffffff"]
    for i, d in enumerate((0.05, 0.19, 0.33, 0.47, 0.6)):
        xw = L if i % 2 == 0 else R
        dd = d + (0.03 if xw == R else 0)
        s.append(_quad(xw, 330 + (i % 3) * 30, 520, dd, dd + 0.045, cols[i], 7))
        s.append(_quad(xw, 370 + (i % 3) * 30, 420 + (i % 3) * 30, dd + 0.008, dd + 0.037, "#1a1528", 0, 'opacity="0.35"'))
    # saat (sol duvar)
    cx, cy = _pt(L, 420, 0.27)
    k = 1 - _persp(0.27)
    r = 60 * k
    ang = (t * 6) % 360
    s.append(f'<g transform="translate({cx:.1f},{cy:.1f}) scale(0.55,1)">'
             f'<circle r="{r:.1f}" fill="#f6f3ec" stroke="{INK}" stroke-width="{9 * k:.1f}"/>'
             f'<line x1="0" y1="0" x2="0" y2="{-r * 0.55:.1f}" stroke="{INK}" stroke-width="{7 * k:.1f}" stroke-linecap="round" transform="rotate(95)"/>'
             f'<line x1="0" y1="0" x2="0" y2="{-r * 0.8:.1f}" stroke="{INK}" stroke-width="{5 * k:.1f}" stroke-linecap="round" transform="rotate(2)"/>'
             f'<line x1="0" y1="0" x2="0" y2="{-r * 0.85:.1f}" stroke="#e8505b" stroke-width="{3 * k:.1f}" transform="rotate({ang:.0f})"/></g>')
    # tavandan sarkan tabela
    a, b = _pt(380, 150, 0.42), _pt(700, 150, 0.42)
    k = 1 - _persp(0.42)
    h = 70 * k
    s.append(f'<line x1="{a[0] + 20 * k:.1f}" y1="{a[1] - 120 * k:.1f}" x2="{a[0] + 20 * k:.1f}" y2="{a[1]:.1f}" stroke="{INK}" stroke-width="{4 * k:.1f}"/>'
             f'<line x1="{b[0] - 20 * k:.1f}" y1="{b[1] - 120 * k:.1f}" x2="{b[0] - 20 * k:.1f}" y2="{b[1]:.1f}" stroke="{INK}" stroke-width="{4 * k:.1f}"/>'
             f'<rect x="{a[0]:.1f}" y="{a[1]:.1f}" width="{b[0] - a[0]:.1f}" height="{h:.1f}" rx="{6 * k:.1f}" fill="#2f6e8f" stroke="{INK}" stroke-width="{6 * k:.1f}"/>'
             f'<text x="{(a[0] + b[0]) / 2:.1f}" y="{a[1] + h * 0.72:.1f}" text-anchor="middle" font-family="Anton" font-size="{h * 0.6:.1f}" fill="#f6f3ec">KÜTÜPHANE →</text>')
    return "".join(s)


def floor_glints(L, R, bot, far, lamps, flick, t):
    """Cilalı zeminde tavan lambalarının ayna yansıması: lambanın zemindeki simetriği, uzayıp sönen bir şerit."""
    s = []
    for i, d in enumerate(lamps):
        br = flick(i, t)
        if br < 0.3:
            continue
        a, b = _pt(330, bot - 40, d), _pt(750, bot - 40, d)
        k = 1 - _persp(d)
        th = max(3, 34 * k)
        s.append(f'<rect x="{a[0]:.1f}" y="{a[1] - th:.1f}" width="{b[0] - a[0]:.1f}" height="{th:.1f}" rx="{th / 2:.1f}" '
                 f'fill="#fff4cf" opacity="{0.28 * br:.2f}"/>'
                 f'<rect x="{a[0] + (b[0] - a[0]) * 0.1:.1f}" y="{a[1] - th * 0.2:.1f}" width="{(b[0] - a[0]) * 0.8:.1f}" '
                 f'height="{th * 3:.1f}" rx="{th:.1f}" fill="#fff4cf" opacity="{0.08 * br:.2f}"/>')
    return "".join(s)

def figure_shadow(x, y, sc, glow=0.0):
    """Koridor sonunda beliren karanlık silüet (parlayan gözlerle)."""
    eyes = (f'<circle cx="-16" cy="-232" r="6" fill="#ff3b3b" opacity="{glow:.2f}"/>'
            f'<circle cx="16" cy="-232" r="6" fill="#ff3b3b" opacity="{glow:.2f}"/>'
            f'<circle cx="0" cy="-232" r="40" fill="#ff3b3b" opacity="{glow * 0.15:.2f}"/>') if glow else ""
    return (f'<g transform="translate({x:.1f},{y:.1f}) scale({sc:.3f})" opacity="0.92">'
            f'<path d="M -70 0 L -62 -170 Q -80 -190 -60 -200 L -46 -205 Q -60 -260 -30 -280 Q 0 -300 30 -280 '
            f'Q 60 -260 46 -205 L 60 -200 Q 80 -190 62 -170 L 70 0 Z" fill="#05050d"/>{eyes}</g>')


# ---------------------------------------------------------------- sınıf
def classroom(t=0.0, flick=default_flick, uid="cl", board="18 ARALIK"):
    """Sabah ışığında boş sınıf: tahta, pencereler, sıralarda bırakılmış çantalar, öğretmen masasında çay."""
    s = [f'<defs>'
         f'<linearGradient id="bw{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfd8e8"/><stop offset="1" stop-color="#9aa8c4"/></linearGradient>'
         f'<linearGradient id="fw{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8a6a50"/><stop offset="1" stop-color="#4a3528"/></linearGradient>'
         f'<linearGradient id="sun{uid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff2c8" stop-opacity="0.55"/><stop offset="1" stop-color="#fff2c8" stop-opacity="0"/></linearGradient>'
         f'</defs>']
    # duvarlar / zemin
    s.append(f'<rect width="1080" height="1100" fill="url(#bw{uid})"/>')
    s.append(f'<rect y="1080" width="1080" height="840" fill="url(#fw{uid})"/>')
    for k in range(9):    # parke çizgileri
        y = 1080 + k * k * 11
        s.append(f'<line x1="0" y1="{y}" x2="1080" y2="{y}" stroke="#3a2a20" stroke-width="{1 + k * 0.5:.1f}" opacity="0.5"/>')
    s.append('<rect y="1050" width="1080" height="34" fill="#6d7a96"/>')   # süpürgelik
    # tahta
    s.append('<rect x="150" y="330" width="780" height="420" rx="10" fill="#6b4a32" stroke="#1a1528" stroke-width="10"/>'
             '<rect x="170" y="350" width="740" height="380" rx="6" fill="#244a3a"/>'
             '<rect x="170" y="730" width="740" height="18" fill="#8a6a50"/>'
             f'<text x="540" y="470" text-anchor="middle" font-family="Caveat" font-size="96" fill="#f2f2e8" opacity="0.9">{board}</text>'
             '<text x="540" y="580" text-anchor="middle" font-family="Caveat" font-size="64" fill="#f2f2e8" opacity="0.7">Ödev: sayfa 47</text>'
             '<rect x="240" y="736" width="40" height="10" rx="4" fill="#ffffff"/>')
    # duvar haritası (sol üst köşe, tahtanın solu)
    s.append(_inkify('<rect x="-20" y="380" width="150" height="230" rx="4" fill="#e9dcb8"/>'
                     '<path d="M 10 430 Q 40 410 70 440 Q 100 430 110 470 Q 80 500 90 540 Q 50 560 30 520 Q 0 500 10 430 Z" fill="#8fbf8a"/>', 7))
    s.append('<rect x="-20" y="380" width="150" height="230" fill="#4a90c0" opacity="0.15"/>')
    # duvar saati: 08:12'de
    s.append('<circle cx="540" cy="200" r="70" fill="#fbf8f0" stroke="#1a1528" stroke-width="12"/>'
             '<line x1="540" y1="200" x2="540" y2="150" stroke="#2a2a3a" stroke-width="9" stroke-linecap="round" transform="rotate(66 540 200)"/>'
             '<line x1="540" y1="200" x2="540" y2="160" stroke="#2a2a3a" stroke-width="6" stroke-linecap="round" transform="rotate(72 540 200)"/>'
             '<line x1="540" y1="200" x2="540" y2="140" stroke="#ff5a5a" stroke-width="3" transform="rotate(%d 540 200)"/>' % (int(t * 6) * 6 % 360))
    # pencereler (sağ) + güneş hüzmeleri
    for x in (960, ):
        s.append(f'<rect x="{x}" y="260" width="140" height="560" fill="#bfe3f2"/>'
                 f'<circle cx="{x + 90}" cy="420" r="90" fill="#6fae5a"/><circle cx="{x + 40}" cy="470" r="70" fill="#5c9a4c"/>'
                 f'<rect x="{x + 70}" y="480" width="22" height="200" fill="#6b4a32"/>'
                 f'<rect x="{x}" y="620" width="140" height="200" fill="#8fc07a"/>'
                 f'<rect x="{x}" y="260" width="140" height="560" fill="#fff3c4" opacity="0.35"/>'
                 f'<rect x="{x}" y="260" width="140" height="560" fill="none" stroke="#e8e2d0" stroke-width="16"/>'
                 f'<line x1="{x}" y1="540" x2="{x + 140}" y2="540" stroke="#e8e2d0" stroke-width="12"/>')
    s.append(f'<polygon points="960,260 1080,260 600,1500 120,1500" fill="url(#sun{uid})"/>')
    # sıralar (3 sıra, perspektif) + çantalar
    rows = [(1170, 0.62), (1380, 0.8), (1640, 1.0)]
    bag_cols = ["#c9434b", "#34418a", "#3c8f6a", "#e9a93a", "#7d4fb0", "#2f2a2a"]
    bi = 0
    for y, sc in rows:
        for cx in (200, 540, 880):
            w, h = 260 * sc, 34 * sc
            # sıranın arkasındaki sandalye
            s.append(_inkify(f'<g transform="translate({cx},{y - 30 * sc:.0f}) scale({sc:.2f})">'
                             f'<rect x="-80" y="-120" width="160" height="80" rx="14" fill="#2f6e8f"/>'
                             f'<rect x="-70" y="-40" width="12" height="70" fill="#5a5f70"/>'
                             f'<rect x="58" y="-40" width="12" height="70" fill="#5a5f70"/></g>', 7))
            s.append(_inkify(f'<g transform="translate({cx},{y})">'
                     f'<rect x="{-w / 2:.0f}" y="0" width="{w:.0f}" height="{h:.0f}" rx="6" fill="#c89a6a"/>'
                     f'<rect x="{-w / 2:.0f}" y="{h:.0f}" width="{w:.0f}" height="{10 * sc:.0f}" fill="#8a6440"/>'
                     f'<rect x="{-w / 2 + 14 * sc:.0f}" y="{h:.0f}" width="{12 * sc:.0f}" height="{150 * sc:.0f}" fill="#5a5f70"/>'
                     f'<rect x="{w / 2 - 26 * sc:.0f}" y="{h:.0f}" width="{12 * sc:.0f}" height="{150 * sc:.0f}" fill="#5a5f70"/>'
                     f'<rect x="{-w / 2 + 8:.0f}" y="3" width="{w - 16:.0f}" height="{5 * sc:.0f}" rx="2" fill="#e8c090"/></g>', 6 * sc + 2))
            col = bag_cols[bi % len(bag_cols)]
            bi += 1
            bx = cx + (40 if bi % 2 else -50) * sc
            s.append(_inkify(f'<g transform="translate({bx:.0f},{y - 70 * sc:.0f}) scale({sc:.2f})">'
                     f'<rect x="-48" y="0" width="96" height="74" rx="22" fill="{col}"/>'
                     f'<rect x="-34" y="30" width="68" height="34" rx="10" fill="#000000" opacity="0.18"/>'
                     f'<rect x="-40" y="4" width="80" height="22" rx="10" fill="{col}"/>'
                     f'<circle cx="0" cy="26" r="5" fill="#d8c070"/>'
                     f'<path d="M -26 0 Q 0 -30 26 0" fill="none" stroke="{INK}" stroke-width="16"/>'
                     f'<path d="M -26 0 Q 0 -30 26 0" fill="none" stroke="{col}" stroke-width="8"/></g>', 7))
    # öğretmen masası + buharı tüten çay
    s.append(_inkify('<rect x="680" y="920" width="340" height="150" fill="#5e4129"/>'
                     '<rect x="700" y="940" width="140" height="56" rx="6" fill="#6e4d31"/>'
                     '<rect x="660" y="880" width="380" height="40" rx="8" fill="#7a5638"/>', 8))
    s.append(tea(860, 878, 0.55, t, uid + "t"))
    s.append(dust(t, (260, 300, 960, 1300), n=36, seed=7, col="#fff6d8"))
    return "".join(s)


def tea(x, y, sc, t, uid="te"):
    """İnce belli çay bardağı + tabak + yükselen buhar (zamanla dalgalanır)."""
    steam = ""
    for k in range(3):
        ph = t * 1.6 + k * 1.3
        sx = -20 + k * 20
        op = 0.35 + 0.25 * math.sin(ph)
        steam += (f'<path d="M {sx} -190 C {sx + 25 * math.sin(ph):.1f} -250 {sx - 25 * math.sin(ph + 1):.1f} -300 '
                  f'{sx + 10 * math.sin(ph + 2):.1f} -370" fill="none" stroke="#ffffff" stroke-width="12" '
                  f'stroke-linecap="round" opacity="{op:.2f}"/>')
    return (f'<g transform="translate({x},{y}) scale({sc})">{steam}'
            f'<ellipse cx="0" cy="0" rx="120" ry="24" fill="#e9e4da" stroke="{INK}" stroke-width="7"/><ellipse cx="0" cy="-6" rx="80" ry="14" fill="#c9c2b4"/>'
            f'<path d="M -55 -180 Q -70 -110 -38 -70 Q -60 -30 -45 -8 L 45 -8 Q 60 -30 38 -70 Q 70 -110 55 -180 Z" '
            f'fill="#b5461f" opacity="0.92"/>'
            f'<path d="M -55 -180 Q -70 -110 -38 -70 Q -60 -30 -45 -8 L 45 -8 Q 60 -30 38 -70 Q 70 -110 55 -180 Z" '
            f'fill="none" stroke="#ffffff" stroke-width="5" opacity="0.6"/>'
            f'<ellipse cx="0" cy="-180" rx="55" ry="10" fill="#ffffff" opacity="0.5"/>'
            f'<path d="M -40 -160 Q -50 -110 -26 -76" fill="none" stroke="#ffffff" stroke-width="7" opacity="0.5"/>'
            f'<path d="M -55 -180 Q -70 -110 -38 -70 Q -60 -30 -45 -8 L 45 -8 Q 60 -30 38 -70 Q 70 -110 55 -180" '
            f'fill="none" stroke="{INK}" stroke-width="7" stroke-linejoin="round"/>'
            f'<ellipse cx="0" cy="-180" rx="55" ry="10" fill="none" stroke="{INK}" stroke-width="6"/>'
            f'<path d="M 40 -150 Q 48 -110 30 -80" fill="none" stroke="#7a2a10" stroke-width="12" opacity="0.5"/></g>')


# ---------------------------------------------------------------- yakın planlar
def tea_closeup(t=0.0, uid="tc"):
    return ('<rect width="1080" height="1920" fill="#3a2a22"/>'
            '<rect y="1150" width="1080" height="770" fill="#6e4b31"/>'
            '<rect x="120" y="260" width="360" height="520" rx="8" fill="#4d3a30" stroke="#1a1528" stroke-width="10"/>'
            '<rect x="140" y="280" width="320" height="480" fill="#ffe3a8" opacity="0.25"/>'
            '<rect y="1150" width="1080" height="16" fill="#8d6646" stroke="#1a1528" stroke-width="8"/>'
            '<ellipse cx="540" cy="1000" rx="600" ry="500" fill="#ffd38a" opacity="0.10"/>'
            + tea(540, 1330, 2.2, t, uid))


def phone_closeup(t=0.0, message="Arkanı dönme.", sender="Annem", uid="pc", typing=1.0):
    shown = message[:max(0, int(len(message) * typing))]
    return (f'<defs><radialGradient id="pg{uid}"><stop offset="0" stop-color="#7ff0e8" stop-opacity="0.45"/>'
            f'<stop offset="1" stop-color="#7ff0e8" stop-opacity="0"/></radialGradient></defs>'
            '<rect width="1080" height="1920" fill="#0b0b18"/>'
            f'<circle cx="540" cy="960" r="760" fill="url(#pg{uid})"/>'
            '<rect x="250" y="420" width="580" height="1100" rx="70" fill="#16141e" stroke="#3a3650" stroke-width="12"/>'
            '<rect x="236" y="600" width="14" height="120" rx="6" fill="#3a3650"/>'
            '<rect x="278" y="450" width="524" height="1040" rx="50" fill="#0f1a24"/>'
            '<rect x="470" y="470" width="140" height="30" rx="15" fill="#16141e"/>'
            f'<text x="540" y="600" text-anchor="middle" font-family="Baloo 2" font-weight="bold" font-size="46" fill="#ffffff">{sender}</text>'
            '<text x="540" y="650" text-anchor="middle" font-family="Baloo 2" font-size="32" fill="#7d8ca0">şimdi</text>'
            + _bubble(shown))


def _bubble(shown):
    """Mesaj balonu: uzun mesaj satırlara bölünür, balon boyu satır sayısına göre uzar."""
    lines = _wrap_words(shown, 15) or [""]
    h = 70 + 66 * len(lines)
    txt = "".join(f'<text x="340" y="{842 + i * 66}" font-family="Baloo 2" font-weight="bold" font-size="52" '
                  f'fill="#ffffff">{ln}</text>' for i, ln in enumerate(lines))
    return (f'<rect x="310" y="760" width="460" height="{h}" rx="36" fill="#2b3a4c" stroke="#7ff0e8" stroke-width="3"/>'
            f'<path d="M 330 {760 + h - 10} L 310 {800 + h - 10} L 370 {768 + h - 10} Z" fill="#2b3a4c"/>' + txt)


def locker_closeup(t=0.0, open_=0.0, uid="lc"):
    """Kırmızı dolap (Arda'nın). open_: 0 kapalı .. 1 açık; içinde titreyen telefon."""
    w = 560 * (1 - open_ * 0.85)
    buzz = math.sin(t * 70) * 6 if open_ > 0.5 else 0
    inside = (f'<rect x="260" y="300" width="560" height="1400" fill="#1a0f14"/>'
              f'<rect x="300" y="760" width="480" height="18" fill="#3a2a30"/>'
              f'<g transform="translate({540 + buzz:.1f},700) rotate(-8)"><rect x="-70" y="-130" width="140" height="250" rx="22" fill="#16141e" stroke="#3a3650" stroke-width="8"/>'
              f'<rect x="-58" y="-116" width="116" height="222" rx="14" fill="#7ff0e8"/>'
              f'<rect x="-40" y="-60" width="80" height="14" rx="7" fill="#ffffff" opacity="0.8"/></g>'
              f'<circle cx="540" cy="700" r="260" fill="#7ff0e8" opacity="{0.18 * open_:.2f}"/>')
    door = (f'<g><rect x="260" y="300" width="{w:.0f}" height="1400" fill="#7a2a3a" stroke="{INK}" stroke-width="14"/>'
            f'<rect x="276" y="316" width="{max(10, w - 32):.0f}" height="20" fill="#9a4050"/>'
            + "".join(f'<rect x="{300 + i * 0}" y="{380 + i * 40}" width="{max(10, w - 80):.0f}" height="14" rx="7" fill="#4a1622"/>'
                      for i in range(5))
            + f'<rect x="{260 + w - 70:.0f}" y="960" width="24" height="110" rx="12" fill="#d8d8e8" stroke="{INK}" stroke-width="7"/>'
            f'<rect x="300" y="620" width="{max(10, w - 80):.0f}" height="90" rx="8" fill="#f2efe8" opacity="0.9"/>'
            f'<text x="{260 + w / 2:.0f}" y="685" text-anchor="middle" font-family="Anton" font-size="64" fill="#2a1520" '
            f'opacity="{1 - open_:.2f}">ARDA 1147</text></g>')
    return ('<rect width="1080" height="1920" fill="#202650"/>'
            '<rect x="0" y="300" width="250" height="1400" fill="#36468e" stroke="#1a1528" stroke-width="14"/>'
            '<rect x="830" y="300" width="250" height="1400" fill="#3d4f9e" stroke="#1a1528" stroke-width="14"/>'
            + inside + door)


def speaker_closeup(t=0.0, talking=1.0, uid="sp"):
    waves = "".join(f'<path d="M {700 + k * 70} {760 - k * 50} Q {760 + k * 90} 960 {700 + k * 70} {1160 + k * 50}" '
                    f'fill="none" stroke="#ff4d5e" stroke-width="16" stroke-linecap="round" '
                    f'opacity="{max(0.0, talking * (0.9 - k * 0.25) * (0.6 + 0.4 * math.sin(t * 12 - k))):.2f}"/>'
                    for k in range(3))
    return ('<rect width="1080" height="1920" fill="#232a5c"/>'
            '<rect y="0" width="1080" height="120" fill="#151a40" stroke="#1a1528" stroke-width="10"/>'
            '<rect x="420" y="0" width="12" height="700" fill="#5a5f70" stroke="#1a1528" stroke-width="6"/>'
            '<rect x="528" y="0" width="12" height="700" fill="#5a5f70" stroke="#1a1528" stroke-width="6"/>'
            '<g transform="rotate(-6 540 960)">'
            '<rect x="250" y="700" width="460" height="520" rx="40" fill="#e8e4d8" stroke="#1a1528" stroke-width="14"/>'
            '<rect x="270" y="714" width="420" height="20" rx="10" fill="#ffffff" opacity="0.6"/>'
            '<rect x="290" y="740" width="380" height="440" rx="24" fill="#2a2a34"/>'
            + "".join(f'<circle cx="{330 + (i % 6) * 60}" cy="{790 + (i // 6) * 60}" r="14" fill="#14141a"/>' for i in range(42))
            + '</g>' + waves
            + '<circle cx="540" cy="960" r="520" fill="#ff1e3c" opacity="0.06"/>')


# ---------------------------------------------------------------- v4 sezon mekânları (önden görünüm odalar)
def _room(wall, wall_d, floor, floor_d, uid, trim="#6d7a96", floor_y=1150):
    """Önden görünen oda kabuğu: arka duvar, parke zemin (perspektif çizgili), süpürgelik."""
    s = [f'<defs><linearGradient id="rw{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{wall}"/>'
         f'<stop offset="1" stop-color="{wall_d}"/></linearGradient>'
         f'<linearGradient id="rf{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{floor}"/>'
         f'<stop offset="1" stop-color="{floor_d}"/></linearGradient></defs>',
         f'<rect width="1080" height="{floor_y}" fill="url(#rw{uid})"/>',
         f'<rect y="{floor_y}" width="1080" height="{1920 - floor_y}" fill="url(#rf{uid})"/>']
    for k in range(10):
        y = floor_y + k * k * 9
        s.append(f'<line x1="0" y1="{y}" x2="1080" y2="{y}" stroke="{floor_d}" stroke-width="{1 + k * 0.6:.1f}" opacity="0.6"/>')
    for i in range(-5, 7):
        s.append(f'<line x1="{540 + i * 90}" y1="{floor_y}" x2="{540 + i * 300}" y2="1920" stroke="{floor_d}" stroke-width="3" opacity="0.4"/>')
    s.append(f'<rect y="{floor_y - 34}" width="1080" height="34" fill="{trim}" stroke="{INK}" stroke-width="6"/>')
    s.append(f'<rect y="{floor_y}" width="1080" height="60" fill="#000000" opacity="0.18"/>')
    return s


def _window(x, y, w, h, night):
    sky = "#1b2350" if night else "#bfe3f2"
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{sky}" stroke="{INK}" stroke-width="10"/>']
    if night:
        out.append(f'<circle cx="{x + w * 0.7}" cy="{y + h * 0.25}" r="{w * 0.12}" fill="#f4f1d8"/>')
    else:
        out.append(f'<circle cx="{x + w * 0.65}" cy="{y + h * 0.4}" r="{w * 0.3}" fill="#6fae5a" stroke="{INK}" stroke-width="6"/>'
                   f'<rect x="{x + w * 0.6}" y="{y + h * 0.55}" width="{w * 0.1}" height="{h * 0.45}" fill="#6b4a32"/>')
    out.append(f'<line x1="{x + w / 2}" y1="{y}" x2="{x + w / 2}" y2="{y + h}" stroke="#e8e2d0" stroke-width="12"/>'
               f'<line x1="{x}" y1="{y + h / 2}" x2="{x + w}" y2="{y + h / 2}" stroke="#e8e2d0" stroke-width="12"/>'
               f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{INK}" stroke-width="10"/>')
    return "".join(out)


def office(t=0.0, flick=default_flick, uid="of", calendar="18 ARALIK 2009", night=False):
    """Müdür odası: ahşap masa, deri koltuk, duvarda takvim (eski tarihte kalmış), dosya dolabı, bayrak direği yok."""
    s = _room("#d9c9a8", "#b8a27c", "#7a5638", "#4a3322", uid, trim="#8a6a50")
    s.append(_window(720, 300, 280, 420, night))
    s.append(_inkify('<rect x="70" y="380" width="200" height="700" rx="6" fill="#7d8494"/>'
                     '<rect x="90" y="410" width="160" height="200" rx="4" fill="#8f97a8"/>'
                     '<rect x="90" y="630" width="160" height="200" rx="4" fill="#8f97a8"/>'
                     '<rect x="90" y="850" width="160" height="200" rx="4" fill="#8f97a8"/>', 8))
    for yy in (500, 720, 940):
        s.append(f'<rect x="145" y="{yy}" width="50" height="14" rx="6" fill="#d8d8e8" stroke="{INK}" stroke-width="5"/>')
    # takvim
    s.append(_inkify('<rect x="380" y="330" width="260" height="300" rx="8" fill="#f6f3ec"/>'
                     '<rect x="380" y="330" width="260" height="70" rx="8" fill="#c9434b"/>', 9))
    s.append(f'<text x="510" y="380" text-anchor="middle" font-family="Anton" font-size="40" fill="#ffffff">TAKVİM</text>'
             f'<text x="510" y="520" text-anchor="middle" font-family="Anton" font-size="{56 if len(calendar) < 12 else 40}" fill="#2a1520">{calendar}</text>')
    # koltuk + masa
    s.append(_inkify('<rect x="420" y="760" width="240" height="300" rx="40" fill="#5a2a2a"/>'
                     '<rect x="160" y="980" width="760" height="70" rx="10" fill="#8a5a3a"/>'
                     '<rect x="190" y="1050" width="700" height="300" fill="#6e4429"/>'
                     '<rect x="230" y="1090" width="280" height="90" rx="6" fill="#7d4f31"/>'
                     '<rect x="570" y="1090" width="280" height="90" rx="6" fill="#7d4f31"/>', 9))
    s.append(_inkify('<rect x="250" y="930" width="160" height="56" rx="6" fill="#e9e4da"/>'
                     '<rect x="700" y="900" width="70" height="86" rx="10" fill="#34418a"/>', 7))
    s.append(f'<rect x="340" y="1128" width="40" height="12" rx="6" fill="#d8c070" stroke="{INK}" stroke-width="4"/>')
    s.append(dust(t, (300, 300, 1000, 1100), n=26, seed=11, col="#fff6d8"))
    return "".join(s)


def library(t=0.0, flick=default_flick, uid="lb", night=False):
    """Kütüphane: tavana kadar raflar, renkli kitap sırtları, okuma masası, tek yanık abajur."""
    s = _room("#3d3550", "#2a2440", "#6a4a34", "#3a281c", uid, trim="#4a3a2a")
    cols = ["#c9434b", "#34418a", "#3c8f6a", "#e9a93a", "#7d4fb0", "#d8d1c4", "#2f6e8f"]
    for sx in (40, 560):
        s.append(f'<rect x="{sx}" y="180" width="480" height="950" fill="#5a3b26" stroke="{INK}" stroke-width="10"/>')
        for r in range(5):
            y = 200 + r * 185
            s.append(f'<rect x="{sx + 10}" y="{y + 160}" width="460" height="18" fill="#7a5638" stroke="{INK}" stroke-width="5"/>')
            x = sx + 20
            i = 0
            while x < sx + 450:
                w = 22 + (i * 7 + r * 5) % 18
                h = 110 + (i * 13 + r * 9) % 45
                tilt = -8 if (i + r) % 9 == 4 else 0
                s.append(f'<rect x="{x}" y="{y + 160 - h}" width="{w}" height="{h}" fill="{cols[(i + r * 3) % len(cols)]}" '
                         f'stroke="{INK}" stroke-width="4" transform="rotate({tilt} {x} {y + 160})"/>')
                x += w + 3
                i += 1
    # abajur ışığı
    br = flick(1, t)
    s.append(f'<ellipse cx="540" cy="1250" rx="420" ry="200" fill="#ffd38a" opacity="{0.22 * br:.2f}"/>')
    s.append(_inkify('<rect x="200" y="1180" width="680" height="56" rx="8" fill="#8a5a3a"/>'
                     '<rect x="230" y="1236" width="26" height="240" fill="#5e4129"/>'
                     '<rect x="824" y="1236" width="26" height="240" fill="#5e4129"/>'
                     '<rect x="700" y="1040" width="12" height="140" fill="#5a5f70"/>'
                     '<path d="M 640 1050 L 772 1050 L 740 980 L 672 980 Z" fill="#3c8f6a"/>'
                     '<rect x="330" y="1150" width="150" height="32" rx="4" fill="#e9e4da"/>', 8))
    s.append(dust(t, (250, 700, 850, 1250), n=30, seed=5, col="#ffe8b0"))
    return "".join(s)


def canteen(t=0.0, flick=default_flick, uid="ca", night=False):
    """Kantin: servis tezgâhı, menü panosu, uzun masalar, yarım kalmış tepsiler."""
    s = _room("#cfe0d4", "#a6bfae", "#9aa0a8", "#5e646e", uid, trim="#5f7a6a")
    s.append(_inkify('<rect x="120" y="200" width="840" height="240" rx="10" fill="#2a3a30"/>', 9))
    s.append('<text x="540" y="290" text-anchor="middle" font-family="Caveat" font-size="70" fill="#f2f2e8">MENÜ</text>'
             '<text x="540" y="380" text-anchor="middle" font-family="Caveat" font-size="52" fill="#f2f2e8" opacity="0.85">Tost · Ayran · Simit</text>')
    s.append(_inkify('<rect x="40" y="620" width="1000" height="80" rx="8" fill="#d8d1c4"/>'
                     '<rect x="60" y="700" width="960" height="420" fill="#8f9aa8"/>'
                     '<rect x="120" y="560" width="120" height="70" rx="10" fill="#e9a93a"/>'
                     '<rect x="820" y="540" width="90" height="90" rx="10" fill="#f6f3ec"/>', 9))
    for i in range(4):
        s.append(f'<rect x="{120 + i * 230}" y="760" width="180" height="300" rx="6" fill="#7d8898" stroke="{INK}" stroke-width="6"/>')
    for y, sc in ((1290, 0.8), (1560, 1.0)):
        s.append(_inkify(f'<g transform="translate(540,{y}) scale({sc})">'
                         '<rect x="-470" y="0" width="940" height="50" rx="10" fill="#e8c090"/>'
                         '<rect x="-440" y="50" width="24" height="200" fill="#5a5f70"/>'
                         '<rect x="416" y="50" width="24" height="200" fill="#5a5f70"/>'
                         '<rect x="-300" y="-26" width="170" height="30" rx="6" fill="#7fb0d8"/>'
                         '<rect x="120" y="-26" width="170" height="30" rx="6" fill="#7fb0d8"/>'
                         '<rect x="-250" y="-60" width="60" height="40" rx="10" fill="#f2c27a"/>'
                         '<rect x="170" y="-70" width="34" height="50" rx="6" fill="#ffffff"/></g>', 7))
    return "".join(s)


def stairs(t=0.0, flick=default_flick, uid="st", night=True, door_text="3. KAT"):
    """Merdiven boşluğu: yukarı çıkan basamaklar, tırabzan, en üstte kilitli demir kapı (3. kat)."""
    s = _room("#2c3470", "#1b2150", "#3a3a5a", "#1c1c30", uid, trim="#141838", floor_y=1500)
    # basamaklar (sağ alttan sol yukarı)
    for i in range(11):
        x0 = 980 - i * 70
        y0 = 1500 - i * 80
        s.append(f'<polygon points="{x0},{y0} {x0 - 520},{y0} {x0 - 560},{y0 + 30} {x0 - 40},{y0 + 30}" fill="#5a5f80" stroke="{INK}" stroke-width="6"/>'
                 f'<rect x="{x0 - 560}" y="{y0 + 30}" width="520" height="50" fill="#41466a" stroke="{INK}" stroke-width="6"/>')
    # tırabzan
    s.append(f'<path d="M 1000 1380 L 300 580" stroke="{INK}" stroke-width="30" stroke-linecap="round"/>'
             f'<path d="M 1000 1380 L 300 580" stroke="#c9a45a" stroke-width="16" stroke-linecap="round"/>')
    for i in range(9):
        x = 960 - i * 80
        y = 1335 - i * 91
        s.append(f'<line x1="{x}" y1="{y}" x2="{x - 40}" y2="{y + 150}" stroke="{INK}" stroke-width="14"/>'
                 f'<line x1="{x}" y1="{y}" x2="{x - 40}" y2="{y + 150}" stroke="#8a8fa8" stroke-width="6"/>')
    # demir kapı (üst sahanlık)
    s.append(_inkify('<rect x="90" y="180" width="320" height="520" rx="6" fill="#4a5060"/>'
                     '<rect x="120" y="210" width="260" height="460" rx="4" fill="#5d6474"/>', 12))
    for x in range(140, 380, 40):
        s.append(f'<line x1="{x}" y1="215" x2="{x}" y2="665" stroke="#3a3f4c" stroke-width="10"/>')
    s.append(_inkify('<rect x="330" y="420" width="60" height="80" rx="10" fill="#c9a45a"/>'
                     '<path d="M 340 420 Q 360 370 380 420" fill="none" stroke="#c9a45a" stroke-width="12"/>', 6))
    s.append(f'<rect x="150" y="120" width="200" height="56" rx="6" fill="#e8e4d8" stroke="{INK}" stroke-width="7"/>'
             f'<text x="250" y="163" text-anchor="middle" font-family="Anton" font-size="40" fill="#2a1520">{door_text}</text>')
    br = flick(0, t)
    s.append(f'<rect x="560" y="80" width="200" height="26" rx="13" fill="#fff4cf" opacity="{0.25 + 0.75 * br:.2f}" stroke="{INK}" stroke-width="5"/>'
             f'<polygon points="560,106 760,106 900,900 420,900" fill="#fff1c2" opacity="{0.12 * br:.2f}"/>')
    s.append(dust(t, (450, 150, 900, 900), n=24, seed=9))
    return "".join(s)


# ---------------------------------------------------------------- v4 nesne yakın çekimleri
def note_closeup(t=0.0, text="3. kata gel", uid="nc"):
    """Buruşuk kâğıt not, el yazısı."""
    lines = _wrap_words(text, 16)
    txt = "".join(f'<text x="540" y="{820 + i * 110}" text-anchor="middle" font-family="Caveat" font-size="96" '
                  f'fill="#2a2a6a">{ln}</text>' for i, ln in enumerate(lines))
    return ('<rect width="1080" height="1920" fill="#5e4129"/>'
            '<ellipse cx="540" cy="960" rx="700" ry="600" fill="#ffd38a" opacity="0.12"/>'
            f'<g transform="rotate(-4 540 960)"><path d="M 200 560 L 880 540 L 900 1380 L 190 1400 Z" fill="#f4efe0" '
            f'stroke="{INK}" stroke-width="12" stroke-linejoin="round"/>'
            '<path d="M 200 560 L 880 540 L 860 620 L 220 640 Z" fill="#000000" opacity="0.04"/>'
            + "".join(f'<line x1="230" y1="{700 + k * 110}" x2="860" y2="{690 + k * 110}" stroke="#9db4d8" stroke-width="4"/>' for k in range(6))
            + txt + '</g>')


def _wrap_words(text, n):
    out, cur = [], ""
    for w in text.split():
        if len(cur) + len(w) + 1 > n and cur:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        out.append(cur)
    return out[:5]


def photo_closeup(t=0.0, text="Bugün 1. gün", uid="ph"):
    """Polaroid fotoğraf: içinde okul koridorunda bir çocuk silüeti; altında el yazısı."""
    return ('<rect width="1080" height="1920" fill="#3a2a22"/>'
            f'<g transform="rotate(5 540 960)"><rect x="230" y="480" width="620" height="800" fill="#f6f3ec" stroke="{INK}" stroke-width="12"/>'
            '<rect x="270" y="520" width="540" height="560" fill="#2c3570"/>'
            '<polygon points="270,1080 810,1080 600,760 480,760" fill="#1b2150"/>'
            f'<path d="M 520 1000 L 526 900 Q 510 890 520 880 L 530 876 Q 520 840 540 826 Q 560 840 550 876 '
            f'L 560 880 Q 570 890 554 900 L 560 1000 Z" fill="#0a0a18"/>'
            f'<text x="540" y="1200" text-anchor="middle" font-family="Caveat" font-size="80" fill="#2a2a6a">{text}</text></g>')


def calendar_closeup(t=0.0, text="18 ARALIK 2009", uid="cc"):
    parts = text.split()
    day = parts[0] if parts else "18"
    rest = " ".join(parts[1:]) or "ARALIK"
    return ('<rect width="1080" height="1920" fill="#d9c9a8"/>'
            f'<rect x="240" y="460" width="600" height="860" rx="20" fill="#f6f3ec" stroke="{INK}" stroke-width="14"/>'
            f'<rect x="240" y="460" width="600" height="190" rx="20" fill="#c9434b" stroke="{INK}" stroke-width="14"/>'
            f'<text x="540" y="590" text-anchor="middle" font-family="Anton" font-size="90" fill="#ffffff">{rest.upper()}</text>'
            f'<text x="540" y="1060" text-anchor="middle" font-family="Anton" font-size="330" fill="#2a1520">{day}</text>'
            f'<circle cx="380" cy="440" r="24" fill="#8a8fa8" stroke="{INK}" stroke-width="8"/>'
            f'<circle cx="700" cy="440" r="24" fill="#8a8fa8" stroke="{INK}" stroke-width="8"/>')


def door_closeup(t=0.0, text="3. KAT", knock=0.0, uid="dc"):
    """Kilitli demir kapı yakın plan; knock>0 iken kapı titrer (içeriden tıklatma)."""
    j = math.sin(t * 60) * 6 * knock
    bars = "".join(f'<line x1="{x}" y1="420" x2="{x}" y2="1560" stroke="#3a3f4c" stroke-width="18"/>' for x in range(300, 800, 70))
    return ('<rect width="1080" height="1920" fill="#1b2150"/>'
            f'<g transform="translate({j:.1f},0)"><rect x="200" y="320" width="680" height="1340" rx="10" fill="#4a5060" stroke="{INK}" stroke-width="16"/>'
            f'<rect x="250" y="380" width="580" height="1220" rx="6" fill="#5d6474"/>{bars}'
            f'<rect x="700" y="900" width="110" height="150" rx="18" fill="#c9a45a" stroke="{INK}" stroke-width="10"/>'
            f'<path d="M 720 900 Q 755 800 790 900" fill="none" stroke="{INK}" stroke-width="30"/>'
            f'<path d="M 720 900 Q 755 800 790 900" fill="none" stroke="#c9a45a" stroke-width="16"/>'
            f'<circle cx="755" cy="975" r="16" fill="{INK}"/></g>'
            f'<rect x="340" y="200" width="400" height="100" rx="10" fill="#e8e4d8" stroke="{INK}" stroke-width="10"/>'
            f'<text x="540" y="275" text-anchor="middle" font-family="Anton" font-size="76" fill="#2a1520">{text}</text>')


def key_closeup(t=0.0, text="", uid="kc"):
    swing = math.sin(t * 2.2) * 8
    return ('<rect width="1080" height="1920" fill="#2a2440"/>'
            '<circle cx="540" cy="900" r="420" fill="#ffd38a" opacity="0.10"/>'
            f'<g transform="rotate({swing:.1f} 540 520)"><line x1="540" y1="300" x2="540" y2="600" stroke="{INK}" stroke-width="10"/>'
            f'<circle cx="540" cy="700" r="110" fill="none" stroke="{INK}" stroke-width="56"/>'
            f'<circle cx="540" cy="700" r="110" fill="none" stroke="#e0b44a" stroke-width="36"/>'
            f'<rect x="512" y="800" width="56" height="560" rx="14" fill="#e0b44a" stroke="{INK}" stroke-width="12"/>'
            f'<rect x="568" y="1180" width="110" height="50" fill="#e0b44a" stroke="{INK}" stroke-width="12"/>'
            f'<rect x="568" y="1270" width="80" height="50" fill="#e0b44a" stroke="{INK}" stroke-width="12"/>'
            + (f'<rect x="620" y="560" width="230" height="110" rx="12" fill="#f6f3ec" stroke="{INK}" stroke-width="9"/>'
               f'<text x="735" y="635" text-anchor="middle" font-family="Caveat" font-size="58" fill="#2a2a6a">{text[:10]}</text>' if text else "")
            + '</g>')


def clock_closeup(t=0.0, text="03:17", uid="ck"):
    try:
        hh, mm = (int(x) for x in text.split(":")[:2])
    except ValueError:
        hh, mm = 3, 17
    ah, am = (hh % 12) * 30 + mm * 0.5, mm * 6
    sec = (t * 6) % 360
    return ('<rect width="1080" height="1920" fill="#232a5c"/>'
            f'<circle cx="540" cy="900" r="400" fill="#f6f3ec" stroke="{INK}" stroke-width="26"/>'
            + "".join(f'<line x1="540" y1="540" x2="540" y2="{580 if k % 3 else 610}" stroke="{INK}" stroke-width="{10 if k % 3 else 18}" '
                      f'transform="rotate({k * 30} 540 900)"/>' for k in range(12))
            + f'<line x1="540" y1="900" x2="540" y2="680" stroke="{INK}" stroke-width="30" stroke-linecap="round" transform="rotate({ah:.1f} 540 900)"/>'
            f'<line x1="540" y1="900" x2="540" y2="590" stroke="{INK}" stroke-width="18" stroke-linecap="round" transform="rotate({am:.1f} 540 900)"/>'
            f'<line x1="540" y1="960" x2="540" y2="560" stroke="#e8505b" stroke-width="7" transform="rotate({sec:.1f} 540 900)"/>'
            f'<circle cx="540" cy="900" r="22" fill="{INK}"/>'
            f'<text x="540" y="1460" text-anchor="middle" font-family="Anton" font-size="140" fill="#ff4d5e">{text}</text>')
