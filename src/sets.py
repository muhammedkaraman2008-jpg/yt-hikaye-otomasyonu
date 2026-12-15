"""Detaylı, perspektifli mekânlar (v3). Her mekân zaman parametresi alır: ışık titremesi vb. kare kare değişir.

corridor(t, flick) → gece okul koridoru: perspektifli dolaplar, karo zemin, tavan lambaları, çıkış tabelası,
                     zeminde ışık yansımaları. flick(i, t) → i. lambanın parlaklığı (0..1).
"""
import math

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
            a, b = _pt(xw, lk_top, d0), _pt(xw, lk_top, d1)
            c, e = _pt(xw, lk_bot, d1), _pt(xw, lk_bot, d0)
            shade = "#3d4f9e" if k % 2 == 0 else "#36468e"
            if k == 5 and side == -1:
                shade = "#6b2d3d"        # tek kırmızı dolap (hikâye nesnesi)
            s.append(f'<polygon points="{a[0]:.1f},{a[1]:.1f} {b[0]:.1f},{b[1]:.1f} {c[0]:.1f},{c[1]:.1f} {e[0]:.1f},{e[1]:.1f}" '
                     f'fill="{shade}" stroke="#1a2050" stroke-width="{max(1.5, 6 * (1 - _persp(d0))):.1f}"/>')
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
    s.append('<polygon points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in p) + '" fill="#e9d9b0" opacity="0.85"/>')
    return "".join(s)


def figure_shadow(x, y, sc, glow=0.0):
    """Koridor sonunda beliren karanlık silüet (parlayan gözlerle)."""
    eyes = (f'<circle cx="-16" cy="-232" r="6" fill="#ff3b3b" opacity="{glow:.2f}"/>'
            f'<circle cx="16" cy="-232" r="6" fill="#ff3b3b" opacity="{glow:.2f}"/>'
            f'<circle cx="0" cy="-232" r="40" fill="#ff3b3b" opacity="{glow * 0.15:.2f}"/>') if glow else ""
    return (f'<g transform="translate({x:.1f},{y:.1f}) scale({sc:.3f})" opacity="0.92">'
            f'<path d="M -70 0 L -62 -170 Q -80 -190 -60 -200 L -46 -205 Q -60 -260 -30 -280 Q 0 -300 30 -280 '
            f'Q 60 -260 46 -205 L 60 -200 Q 80 -190 62 -170 L 70 0 Z" fill="#05050d"/>{eyes}</g>')
