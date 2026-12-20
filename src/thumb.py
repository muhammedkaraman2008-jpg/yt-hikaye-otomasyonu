"""Shorts kapağı: videodan kare almak yerine ayrı, temiz bir kapak çizer.

Kapakta: partın mekânı (gece), olaydaki karakter(ler) yakın planda, üstte büyük merak başlığı,
altta seri adı ve kocaman PART numarası. Altyazı / etiket kalabalığı yok.
"""
import re
from xml.sax.saxutils import escape

from . import cartoon
from .cartoon import AMBER, CORAL, EYE, H, TEAL, W

# Başlıktaki kelimelere göre mekân (yoksa gece sokağı)
_PLACES = [
    (("kule", "saat", "çatı", "telsiz"), "rooftop"),
    (("dolap", "dolab", "kütüphane", "okul", "merdiven", "müdür", "koridor"), "corridor"),
    (("sınıf", "çanta", "ders"), "classroom"),
    (("oda", "gece", "uyku", "yatak", "numara", "mesaj", "telefon"), "bedroom"),
    (("park", "bahçe"), "park"),
    (("asansör",), "elevator"),
]


def _upper_tr(s):
    return s.replace("i", "İ").replace("ı", "I").upper()


def _place(text):
    low = text.replace("İ", "i").lower()
    for keys, setting in _PLACES:
        if any(k in low for k in keys):
            return setting
    return "street"


def _headline(title):
    """'El Yazısını Kim Taklit Etti? | 03:17 Mesajları Part 8' -> 'EL YAZISINI KİM TAKLİT ETTİ?'"""
    t = title.split("|")[0].strip()
    t = re.sub(r"\s*part\s*\d+\s*$", "", t, flags=re.I)
    t = re.sub(r"[^\w\s.,!?…'’:;\-–()%&]", "", t).strip()   # emoji kapak fontunda kutu olarak çıkıyordu
    return _upper_tr(t)


def _inner(svg):
    return svg[svg.index(">") + 1: svg.rindex("</svg>")]


def _box_text(lines, y0, size, fg, bg, tilt, line_h=None):
    """Kâğıt şerit üstünde kalın yazı (videodaki yazı bantlarıyla aynı stil)."""
    line_h = line_h or int(size * 1.18)
    out = []
    for i, ln in enumerate(lines):
        y = y0 + i * line_h
        w = min(W - 40, int(len(ln) * size * 0.52) + 90)
        x = (W - w) // 2
        out.append(f'<g transform="rotate({tilt} 540 {y})">'
                   f'<rect x="{x + 12}" y="{y - size * 0.86 + 12}" width="{w}" height="{size * 1.08}" rx="10" '
                   f'fill="#05040f" opacity="0.45"/>'
                   f'<rect x="{x}" y="{y - size * 0.86}" width="{w}" height="{size * 1.08}" rx="10" fill="{bg}"/>'
                   f'<text x="540" y="{y}" font-family="Anton" font-size="{size}" fill="{fg}" '
                   f'text-anchor="middle" letter-spacing="2">{escape(ln)}</text></g>')
    return "".join(out)


# yeni çizim (v3) mekânları
_PLACES_V3 = [
    (("merdiven", "kat", "çatı"), "stairs"),
    (("kütüphane", "kitap"), "library"),
    (("kantin", "çay", "yemek"), "canteen"),
    (("müdür", "oda", "hademe", "anahtar"), "office"),
    (("sınıf", "sıra", "tahta", "ders", "çanta", "çekmece", "fotoğraf"), "classroom"),
]


def _place_v3(text):
    low = text.replace("İ", "i").lower()
    for keys, setting in _PLACES_V3:
        if any(k in low for k in keys):
            return setting
    return "corridor"


def _v3_scene(cast, who, head):
    """Yeni sezon çizimi: sets mekânı + rig karakterleri (videodakiyle aynı görünüş)."""
    from . import anim, cartoon2, rig
    st = _place_v3(head)
    bg = anim._set({"setting": st, "lights": "normal", "night": True}, 0.4)
    rim = anim.RIMS.get(st, "#7fd8ff")
    if len(who) == 1:
        places = [(540, 2250, 1.5, "shocked", True)]
    else:
        places = [(310, 1990, 1.1, "shocked", True), (790, 2010, 1.05, "suspicious", False)]
    figs = []
    for k, ((x, y, sc, emo, phone), nm) in enumerate(zip(places, who)):
        pose = rig.phone_look(0.3, emotion=emo) if phone else rig.idle(1.1, emotion=emo, turn=-0.3, look=-0.4)
        pose.update(x=x, y=y, sc=sc, face=-1 if (k and not phone) else 1)
        figs.append(rig.figure(cast[nm], pose, uid=f"th{k}", rim=rim))
    return bg + cartoon2.atmosphere(True, "tha") + "".join(figs)


def make(bible, n, title, out_png):
    """bible: seri kurgusu (karakterler), n: part numarası, title: YouTube başlığı. PNG yolunu döner."""
    cartoon.ensure_fonts()
    head = _headline(title)
    cast = {c["name"]: c for c in bible["characters"]}
    names = list(cast)
    # Başlıkta adı geçen karakterler öne çıkar; yoksa ana karakter
    who = [nm for nm in names if nm.lower() in title.lower()] or names[:1]
    lead = names[0]
    if lead not in who and len(who) < 2:
        who = [lead] + who
    who = who[:2]

    v3 = bible.get("art") == "v3"
    s = [_v3_scene(cast, who, head) if v3 else _inner(cartoon.background(_place(head.lower()), night=True))]
    # karakterlerin üstüne/altına okunurluk için koyu geçiş
    s.append('<defs><linearGradient id="tg" x1="0" y1="0" x2="0" y2="1">'
             '<stop offset="0" stop-color="#0b0a1a" stop-opacity="0.85"/>'
             '<stop offset="0.32" stop-color="#0b0a1a" stop-opacity="0"/>'
             '<stop offset="0.62" stop-color="#0b0a1a" stop-opacity="0"/>'
             '<stop offset="1" stop-color="#0b0a1a" stop-opacity="0.9"/></linearGradient>'
             '<radialGradient id="sp" cx="0.5" cy="0.55" r="0.5">'
             f'<stop offset="0" stop-color="{AMBER}" stop-opacity="0.35"/>'
             f'<stop offset="1" stop-color="{AMBER}" stop-opacity="0"/></radialGradient></defs>'
             f'<rect width="{W}" height="{H}" fill="url(#sp)"/>')
    if len(who) == 1:
        places = [(540, 2350, 1.7, "shocked", "phone")]
    else:
        places = [(330, 2280, 1.35, "shocked", "phone"), (790, 2320, 1.3, "suspicious", "stand")]
    for k, ((x, y, sc, emo, pose), nm) in enumerate(zip(places, who) if not v3 else []):
        s.append(cartoon._figure(cast[nm], {"emotion": emo, "pose": pose}, False, x, y, sc,
                                 f"thumb{k}", close=True, night=True))
    s.append(f'<rect width="{W}" height="{H}" fill="url(#tg)"/>')

    # Üst: merak başlığı (en fazla 3 satır)
    lines = cartoon._wrap(head, 13)
    if len(lines) > 3:
        lines = cartoon._wrap(head, 16)[:4]
    longest = max(len(ln) for ln in lines)
    size = 118 if longest <= 11 and len(lines) <= 3 else (100 if longest <= 13 else 86)
    s.append(_box_text(lines, 250, size, EYE, AMBER, -3))
    # Alt: seri adı + PART
    series = _upper_tr(bible.get("series_title", ""))
    if series:
        s.append(_box_text([series], 1500, 84, "#ffffff", TEAL, 2))
    s.append(f'<g transform="rotate(-4 540 1700)">'
             f'<rect x="180" y="1590" width="720" height="250" rx="18" fill="#05040f" opacity="0.45" '
             f'transform="translate(14 14)"/>'
             f'<rect x="180" y="1590" width="720" height="250" rx="18" fill="{CORAL}"/>'
             f'<text x="540" y="1800" font-family="Anton" font-size="220" fill="#ffffff" text-anchor="middle" '
             f'letter-spacing="6">PART {n}</text></g>')
    cartoon._png(cartoon._svg("".join(s), bg="#0b0a1a"), out_png)
    return out_png


def to_jpg(png, jpg):
    """YouTube kapak sınırı 2 MB: JPEG'e çevir."""
    import subprocess
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", png, "-q:v", "3", jpg], check=True)
    return jpg
