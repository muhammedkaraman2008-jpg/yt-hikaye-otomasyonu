"""v4 hareketli çizim motoru: Gemini'nin yazdığı sahne planını kare kare animasyona çevirir.

Sezon dosyası "art": "v3" olan serilerde main.py bunu kullanır (eski seriler cartoon + render ile devam eder).
Her sahne: mekân (setting), çekim (shot), en fazla 2 karakter (her birinin duygusu ve hareketi), nesne yakın çekimi,
ışık ve efekt. Karakterlerin ağzı seslendirmeye göre oynar (dudak senkronu), kamera çekime göre kadrajlar,
ilk sahnede 0.5 sn "flaş ileri" + sert zoom hook'u vardır.
"""
import io
import math
import os
import re
import subprocess
import tempfile
import wave
from multiprocessing import Pool
from xml.sax.saxutils import escape

import cairosvg
import numpy as np
from PIL import Image, ImageFilter

from . import cartoon, cartoon2, render, rig, sets, sfx

FPS = 15
SETTINGS = ["corridor", "classroom", "office", "library", "canteen", "stairs"]
SHOTS = ["wide", "medium", "close", "object"]
OBJECTS = ["none", "phone", "locker", "speaker", "tea", "note", "photo", "calendar", "door", "key", "clock"]
ACTIONS = ["idle", "talk", "point", "walk_in", "walk_toward", "phone", "flinch", "look_back", "run"]
LIGHTS = ["normal", "flicker", "dark"]
EFFECTS = ["none", "shake", "flash_red", "flash_white"]
EMOTIONS = ["neutral", "happy", "sad", "worried", "scared", "shocked", "angry", "suspicious", "thinking"]

# mekân: ayak çizgisi, ölçek, cilalı zemin yansıması
STAGE = {"corridor": (1600, 0.72, True), "classroom": (1800, 0.95, False), "office": (1820, 0.9, False),
         "library": (1800, 0.9, False), "canteen": (1830, 0.9, False), "stairs": (1830, 0.85, False)}
RIMS = {"corridor": "#7fd8ff", "classroom": "#ffd58a", "office": "#ffd58a", "library": "#ffc070",
        "canteen": "#cfffe0", "stairs": "#9fb0ff"}

FG = "<!--FG-->"
G = {"plan": [], "scenes": [], "cast": {}, "narrator": "", "env": None, "wide": None}   # Pool işçilerine fork ile geçer


# ---------------------------------------------------------------- yardımcılar
def _clean(s, n=60):
    return escape(str(s or "").strip())[:n]


def cam(body, zoom, cx, cy, shake=0.0, t=0.0):
    zoom = max(1.0, zoom)
    hw, hh = 540 / zoom, 960 / zoom                     # kadraj mekânın dışına taşmasın
    cx, cy = min(max(cx, hw), 1080 - hw), min(max(cy, hh), 1920 - hh)
    sx = math.sin(t * 61) * shake + math.sin(t * 37) * shake * 0.5 + math.sin(t * 0.83) * 5 + math.sin(t * 1.7) * 2
    sy = math.cos(t * 53) * shake + math.sin(t * 0.61 + 1) * 4
    g = f'<g transform="translate({540 - cx * zoom + sx:.1f},{960 - cy * zoom + sy:.1f}) scale({zoom:.4f})">'
    if FG in body:
        bg, fg = body.split(FG, 1)
        m = re.search(r"<!--FLOOR ([\d.]+)-->", fg)
        floor = 960 - cy * zoom + sy + float(m.group(1)) * zoom if m else 9999
        return f'{g}{bg}</g><!--FG z={zoom:.3f} f={floor:.1f}-->{g}{fg.replace(FG, "")}</g><!--/FG-->'
    return f'{g}{body}</g>'


def lipsync(path, n):
    """Seslendirmeden kare başına ağız açıklığı (RMS) ve genişliği (sıfır geçiş oranı)."""
    with wave.open(path) as w:
        sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16 if sw == 2 else np.int32)
    x = raw.reshape(-1, ch).mean(axis=1).astype(np.float32) / 32768
    hop = sr / FPS
    env, wide = np.zeros(n, np.float32), np.zeros(n, np.float32)
    for i in range(n):
        a, b = int(i * hop - hop * 0.3), int(i * hop + hop * 0.8)
        seg = x[max(0, a):max(0, min(len(x), b))]
        if len(seg) > 10:
            env[i] = math.sqrt(float(np.mean(seg * seg)))
            wide[i] = float(np.mean(np.abs(np.diff(np.sign(seg))) > 0))
    env /= max(1e-6, float(np.percentile(env[env > 0], 92)) if np.any(env > 0) else 1)
    out, v = np.zeros(n, np.float32), 0.0
    for i, e in enumerate(np.clip(env, 0, 1.2)):
        v = v + (e - v) * (0.75 if e > v else 0.45)
        out[i] = 0.0 if v < 0.12 else min(1.0, v)
    return out, np.clip((wide - 0.06) / 0.18, 0, 1)


def _speech(T):
    if G["env"] is None:
        return rig.talk(T) * 0.7, 0.3 + 0.3 * math.sin(T * 7)
    i = min(len(G["env"]) - 1, int(T * FPS))
    return float(G["env"][i]), float(G["wide"][i])


# ---------------------------------------------------------------- karakter hareketleri
def _pose(ch, slot, n, u, D, T, stage):
    """Bir karakterin o anki pozu ve konumu: (pose, x, y, sc)."""
    y, sc, _ = stage
    act = ch.get("action", "idle")
    emo = ch.get("emotion", "neutral") if ch.get("emotion") in EMOTIONS else "neutral"
    seed = slot * 1.37 + len(ch.get("name", "")) * 0.11
    x = 540 if n == 1 else (300 if slot == 0 else 780)
    face = 1 if (n == 1 or slot == 0) else -1
    toward = 0.0 if n == 1 else 0.35 * face           # iki kişi birbirine döner
    t0 = T - u
    Tk = T + seed                                     # iki karakter aynı anda nefes almasın
    if act == "walk_in":
        spd, st = 0.85, 0.8
        v = rig.walk_speed(spd, st, sc)
        side = -1 if x <= 540 else 1                   # kadrajın en yakın kenarından girer
        stop = min(D * 0.5, 460 / v)
        w = rig.walk(Tk, speed=spd, stride=st, emotion="neutral", face=-side)
        dd = v * 0.35 * 0.5                            # yavaşlarken alınan yol
        if u < stop:
            p, xx = w, x + side * (dd + v * (stop - u))
        else:
            e = (u - stop) / 0.35
            ee = min(1.0, e)
            xx = x + side * (dd - v * 0.35 * (ee - ee * ee / 2))
            p = rig.blend(w, rig.idle(Tk, emotion=emo, face=-side), e)
            p = rig.look_turn(p, T, t0 + stop + 0.25, toward or -0.3 * side)
        p = rig.emote(p, T, t0 + stop * 0.7, "neutral", emo, 0.3, pop=emo in ("shocked", "scared"))
        x = xx
    elif act == "walk_toward":
        k = u / D
        p = rig.walk_toward(Tk * 0.7, emotion=emo)
        if emo in ("scared", "worried"):
            p["head"] += math.sin(T * 47) * 0.8
        if u > D * 0.6:
            p = rig.look_turn(p, T, t0 + D * 0.6, -0.35)
        y, sc = rig.lerp(y - 280 * sc, y, k), rig.lerp(sc * 0.72, sc, k)
    elif act == "run":
        side = -1 if slot == 0 else 1                  # kadrajın içinde bir yandan öbürüne koşar
        p = rig.run(Tk, emotion=emo, face=-side)
        x = x + side * 300 * (1 - 2 * rig._ease(u / D)) * (1 if n == 1 else 0.4)
    elif act == "phone":
        base = rig.raise_phone(Tk, t0 + 0.1, prop="phone", lit=1.0, emotion=emo, face=face)
        p = base
        if emo in ("shocked", "scared") and u > D * 0.45:
            p = rig.flinch(T, t0 + D * 0.45, **base)
            p["emotion"] = emo
    elif act == "flinch":
        at = min(D * 0.35, 0.8)
        p = rig.idle(Tk, emotion="worried", face=face)
        if u > at:
            p = rig.flinch(T, t0 + at, **p)
            p["emotion"] = "shocked" if emo not in ("scared", "shocked") else emo
            p = rig.look_turn(p, T, t0 + at + 0.35, 0.7 * face)
    elif act == "look_back":
        p = rig.idle(Tk, emotion=emo, face=face)
        p = rig.look_turn(p, T, t0 + D * 0.4, -0.6 * face, dur=0.7, frm=toward)
        p = rig.emote(p, T, t0 + D * 0.4, "worried", emo if emo != "neutral" else "scared", 0.25)
    elif act == "point":                               # bir şeyi/birini gösterir: kol kalkar, biraz aşar, oturur
        p = rig.idle(Tk, emotion=emo, face=face)
        a = rig._back((u - 0.25) / 0.35, 1.4)
        p.update(rsh=rig.lerp(p["rsh"], 96, a), rel=rig.lerp(p["rel"], 6, a), lean=p.get("lean", 0) + 3 * a,
                 turn=toward or 0.25 * face, look=(toward or 0.25 * face) * 1.3)
        p = rig.emote(p, T, t0 + 0.2, "neutral", emo, 0.3, pop=emo in ("shocked", "scared"))
    else:                                              # idle / talk
        p = rig.idle(Tk, emotion=emo, face=face)
        p.update(turn=toward, look=toward * 1.2)
        if act == "talk":                              # konuşurken el hareketi
            g = math.sin(T * 2.3 + seed)
            p.update(rsh=p["rsh"] + 18 + 14 * g, rel=p["rel"] + 30 + 20 * g)
        p = rig.emote(p, T, t0 + 0.1, "neutral", emo, 0.3, pop=emo in ("shocked", "scared"))
    if not p.get("blink"):
        p["blink"] = rig.blinker(T, seed)
    return p, x, y, sc


def _figure(c, p, x, y, sc, speaking, T, uid, rim):
    if speaking:
        m, w = _speech(T)
        if m > 0:
            p.update(mouth=max(p.get("mouth", 0.0), m), mw=w, brow_up=m * 0.8, head=p.get("head", 0) + m * 2.5 - 1.2)
    p.update(x=x, y=y, sc=sc)
    return f'<!--FLOOR {y:.0f}-->' + rig.figure(c, p, uid=uid, rim=rim)


# ---------------------------------------------------------------- mekân ve nesneler
def _flick(mode):
    if mode == "dark":
        return lambda i, tt: 0.12
    if mode == "flicker":
        return lambda i, tt: sets.default_flick(i, tt) if i != 1 else (0.2 if math.sin(tt * 19) > 0.4 else 1.0)
    return sets.default_flick


def _set(sc, T):
    st = sc.get("setting") if sc.get("setting") in STAGE else "corridor"
    fl, night = _flick(sc.get("lights", "normal")), bool(sc.get("night"))
    if st == "corridor":
        return sets.corridor(T, fl)
    if st == "classroom":
        return sets.classroom(T, fl)
    if st == "office":
        return sets.office(T, fl, night=night)
    if st == "library":
        return sets.library(T, fl, night=night)
    if st == "canteen":
        return sets.canteen(T, fl, night=night)
    return sets.stairs(T, fl, night=night)


def _object(sc, u, D, T):
    o = sc.get("object") or {}
    typ, txt = o.get("type", "none"), _clean(o.get("text"), 70)
    if typ == "phone":
        return sets.phone_closeup(T, message=txt or "...", sender=_clean(o.get("sender"), 18) or "Bilinmeyen",
                                  typing=min(1.0, max(0.0, (u - 0.2) / 0.9)))
    if typ == "locker":
        return sets.locker_closeup(T, rig._ease((u - 0.25) / 0.5))
    if typ == "speaker":
        return sets.speaker_closeup(T, talking=1.0 if u > 0.3 else 0.4)
    if typ == "tea":
        return sets.tea_closeup(T)
    if typ == "note":
        return sets.note_closeup(T, txt or "3. kata gel")
    if typ == "photo":
        return sets.photo_closeup(T, txt or "")
    if typ == "calendar":
        return sets.calendar_closeup(T, txt or "18 ARALIK 2009")
    if typ == "door":
        return sets.door_closeup(T, txt or "3. KAT", knock=1.0 if D * 0.4 < u < D * 0.4 + 0.8 else 0.0)
    if typ == "key":
        return sets.key_closeup(T, txt)
    return sets.clock_closeup(T, txt if re.match(r"^\d{1,2}:\d{2}$", txt or "") else "03:17")


# ---------------------------------------------------------------- sahne → kare
def scene_body(i, sc, u, D, T):
    """(gövde svg, üst katman svg, ışık rengi, yansıma)."""
    cast = G["cast"]
    shot = sc.get("shot") if sc.get("shot") in SHOTS else "wide"
    chars = [c for c in (sc.get("characters") or []) if c.get("name") in cast][:2]
    if shot != "object" and not chars and not sc.get("shadow"):
        shot = "wide"
    ue, De = u, D                                   # efektler sahnenin kendi zamanıyla
    has_obj = (sc.get("object") or {}).get("type", "none") in OBJECTS[1:]
    obj_shot = shot == "object" or (not chars and has_obj)
    if not obj_shot and chars and has_obj and i > 0 and u > D * 0.55:   # karakter + nesne: sonda nesneye kesme
        obj_shot, u, D = True, u - D * 0.55, D * 0.45
    st = sc.get("setting") if sc.get("setting") in STAGE else "corridor"
    night = bool(sc.get("night")) or sc.get("lights") == "dark"
    k = u / D
    over = ""
    cut_u = None
    if obj_shot:
        body = _object(sc, u, D, T)
        zoom, cx, cy = rig.lerp(1.0, 1.14, rig._ease(k)), 540, 960
        tint, gloss = (1, 1, 1), False
    else:
        stage = STAGE[st]
        body = _set(sc, T)
        if sc.get("shadow"):                         # koridorun sonunda karanlık siluet belirir
            glow = rig._ease((u - 0.4) / 0.8)
            body += (sets.figure_shadow(540, 905, 0.5, glow) if st == "corridor"
                     else sets.figure_shadow(860, stage[0] - 260, 0.9, glow))
            over += f'<rect width="1080" height="1920" fill="#ff1e3c" opacity="{0.12 * glow:.2f}"/>'
        figs, focus, others = [], None, []
        spk = sc.get("speaker", "")
        anyone = any(c["name"] == spk for c in chars)
        for slot, ch in enumerate(chars):
            p, x, y, s = _pose(ch, slot, len(chars), u, D, T, stage)
            c = cast[ch["name"]]
            speaking = ch["name"] == spk or (not anyone and slot == 0 and ch["name"] == G["narrator"])
            if not speaking and anyone and ch.get("action") in ("idle", "talk", None):   # dinleyen: başını sallar
                p["head"] = p.get("head", 0) + 3.5 * max(0.0, math.sin(T * 3.1 + slot)) ** 3
            figs.append((y, _figure(c, p, x, y, s, speaking, T, f"c{slot}", RIMS[st])))
            if focus is None or speaking:
                if focus is not None:
                    others.append(focus)
                focus = (x, y, s, p.get("face", 1))
            else:
                others.append((x, y, s, p.get("face", 1)))
        if figs:
            body += FG + "".join(f for _, f in sorted(figs, key=lambda a: a[0]))
        two = len(chars) == 2
        # sahne içi kesmeler: ~2 sn'de bir çekim değişir (geniş → yakın → orta); iki kişide karşılıklı yakın planlar
        Dc = D * 0.55 if (has_obj and i > 0) else D
        nseg = 1 if (i == 0 or Dc < 2.6 or not chars) else (2 if Dc < 5 else 3)
        seg = min(nseg - 1, int(u / (Dc / nseg)))
        if nseg > 1:
            cyc = {"wide": ["wide", "close", "medium"], "medium": ["medium", "close", "close" if two else "wide"],
                   "close": ["close", "medium", "close"]}[shot]
            shot = cyc[seg]
            k = min(1.0, (u - seg * Dc / nseg) / (Dc / nseg))
            if two and seg == 2 and others:
                focus = others[0]                     # karşı çekim: dinleyenin tepkisi
        x, y, s, face = focus or (540, stage[0], stage[1], 1)
        cut_u = u - seg * Dc / nseg if nseg > 1 and seg > 0 else None
        if shot == "close" and chars:
            zoom = 1.8 / s * rig.lerp(1.0, 1.08, rig._ease(k))
            cx, cy = x + 40 * s * face, y - 770 * s
        elif shot == "medium" and chars:
            zoom = (0.95 if two else 1.15) / s * rig.lerp(1.0, 1.06, k)
            cx, cy = (540 if two else x * 0.7 + 540 * 0.3), y - (480 if two else 540) * s
        else:
            zoom, cx, cy = rig.lerp(1.04, 1.14, k), 540, 1000 if st != "corridor" else 1060
        tint = (0.6, 0.66, 0.9) if sc.get("lights") == "dark" else ((0.78, 0.85, 1.05) if night else (1.04, 1.0, 0.92))
        if sc.get("shadow"):
            tint = (0.95, 0.72, 0.86)
        gloss = stage[2]
    if i > 0:                                        # geçiş: yeni çekim hafif büyük açılıp yerine oturur
        zoom *= 1 + 0.18 * (1 - rig._ease(ue / 0.25)) ** 2
        if cut_u is not None and not obj_shot:
            zoom *= 1 + 0.08 * (1 - rig._ease(cut_u / 0.2)) ** 2
    shake = 0.0
    eff = sc.get("effect", "none")
    if eff in ("shake", "flash_red", "flash_white"):
        shake = 12 * math.exp(-ue * 3)
    if eff == "flash_red" and ue < 0.3:
        over += f'<rect width="1080" height="1920" fill="#ff1e3c" opacity="{0.35 * (1 - ue / 0.3):.2f}"/>'
    if eff == "flash_white" and ue < 0.15:
        over += '<rect width="1080" height="1920" fill="#ffffff" opacity="0.5"/>'
    if any(c.get("action") == "flinch" for c in (sc.get("characters") or [])):
        at = min(De * 0.35, 0.8)
        if ue > at and not obj_shot:
            shake = max(shake, 10 * math.exp(-(ue - at) * 3))
    if i == 0:                                       # hook: 0.5 sn flaş ileri, sonra sert zoom
        if u < 0.5:
            dark = (lambda j, tt: 0.1)
            fb = sets.corridor(T, dark) + sets.figure_shadow(540, 1700, 3.2, 1.0)
            fo = ('<rect width="1080" height="1920" fill="#ff1e3c" opacity="0.22"/>'
                  + "".join(f'<rect x="0" y="{(j * 337 + int(T * 900)) % 1920}" width="1080" height="{18 + j * 6}" '
                            f'fill="#ffffff" opacity="0.10"/>' for j in range(4)))
            return cam(fb, 1.6 + u * 0.4, 540 + math.sin(T * 90) * 6, 900, 18, T), fo, (0.86, 0.9, 1.06), False, True
        v = u - 0.5
        e = rig._ease(v / 0.45)
        zoom = rig.lerp(max(1.0, zoom * 0.45), zoom, e)
        cx, cy = rig.lerp(540, cx, e), rig.lerp(1100, cy, e)
        shake = max(shake, 14 * math.exp(-v * 4))
    return cam(body, zoom, cx, cy, shake, T), over, tint, gloss and not obj_shot, night


def frame_svg(i):
    T = i / FPS
    idx, t0, d = next(((j, a, b) for j, a, b in G["plan"] if a <= T < a + b), G["plan"][-1])
    u = min(max(0.0, T - t0), d)
    body, over, (lr, lg, lb), gloss, night = scene_body(idx, G["scenes"][idx], u, d, T)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920"><!--LIGHT {lr} {lg} {lb} {int(gloss)}-->'
            f'<rect width="1080" height="1920" fill="#05050d"/>{body}'
            f'{cartoon2.atmosphere(night, "at")}{over}</svg>')


def _png(svg):
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode()))).convert("RGBA")


_GRAIN = [np.random.default_rng(k).normal(0, 4.5, (1920, 1080, 1)).astype(np.float32) for k in range(6)]


def compose(svg, frame=0):
    """SVG → son kare: arka plan bulanıklığı + karaktere sahne ışığı + cilalı zemin yansıması + bloom + gren."""
    m = re.search(r"<!--FG z=([\d.]+) f=([\d.-]+)-->", svg)
    if m:
        head, rest = svg.split(m.group(0), 1)
        fgpart, over = rest.split("<!--/FG-->", 1)
        top = head[:head.index("<rect")]
        zoom, floor = float(m.group(1)), float(m.group(2))
        blur = min(max((zoom - 1.0) * 4.5, 1.5), 7.0)
        img = _png(head + "</svg>").filter(ImageFilter.GaussianBlur(blur))
        fg = np.asarray(_png(top + fgpart + "</svg>")).astype(np.float32)
        lm = re.search(r"<!--LIGHT ([\d.]+) ([\d.]+) ([\d.]+) (\d)-->", svg)
        tint = np.array([float(lm.group(j)) for j in (1, 2, 3)], np.float32) if lm else np.ones(3, np.float32)
        gloss = bool(lm and lm.group(4) == "1")
        ys = np.arange(1920, dtype=np.float32)[:, None]
        h = 420 * zoom
        ground = 1 - 0.2 * np.clip((ys - (floor - h)) / h, 0, 1)
        fg[..., :3] = np.clip(fg[..., :3] * tint * ground[..., None], 0, 255)
        if gloss and 40 < floor < 1880:
            f = int(floor)
            H = min(f, 1920 - f, int(900 * zoom))
            refl = np.zeros_like(fg)
            part = fg[f - H:f][::-1].copy()
            fade = np.clip(1 - np.arange(H, dtype=np.float32) / (H * 0.55), 0, 1)[:, None] * 0.34
            part[..., 3] *= fade
            part[..., :3] *= 0.8
            refl[f:f + H] = part
            img.alpha_composite(Image.fromarray(refl.astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)))
        img.alpha_composite(Image.fromarray(fg.astype(np.uint8)))
        img.alpha_composite(_png(top + over))
    else:
        img = _png(svg)
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    bright = a * (np.clip((lum - 170) / 85, 0, 1))[..., None]
    small = Image.fromarray(bright.astype(np.uint8)).resize((270, 480), Image.BILINEAR)
    glow = np.asarray(small.filter(ImageFilter.GaussianBlur(9)).resize((1080, 1920), Image.BILINEAR), np.float32)
    a = 255 - (255 - a) * (255 - glow * 0.55) / 255
    a = (a - 128) * 1.06 + 128
    a += _GRAIN[frame % len(_GRAIN)]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _draw(args):
    i, out = args
    compose(frame_svg(i), i).save(f"{out}/f{i:05d}.png")


# ---------------------------------------------------------------- ses efektleri
def _effects(scenes, plan, total, path_sfx, path_music):
    starts = [a for _, a, _ in plan]
    durs = [b for _, _, b in plan]
    trk = np.zeros(int((total + 0.5) * sfx.SR))
    sfx._place(trk, sfx.sting(0.6), 0.0)                 # flaş ileri
    sfx._place(trk, sfx.whoosh(0.45), 0.35)
    sfx._place(trk, sfx.boom() * 0.9, 0.5)                 # sert zoom
    for j, (sc, t0, d) in enumerate(zip(scenes, starts, durs)):
        if j > 0:
            sfx._place(trk, sfx.whoosh(), max(0, t0 - 0.2))
        typ = (sc.get("object") or {}).get("type", "none")
        if typ == "phone":
            for r in range(2):
                sfx._place(trk, sfx.buzz(0.22), t0 + 0.15 + r * 0.45)
        elif typ in ("locker", "door"):
            sfx._place(trk, sfx.creak(0.35), t0 + 0.25)
            if typ == "door":
                for r in range(3):                       # kapı tıklatma
                    sfx._place(trk, sfx.pop(0.5), t0 + d * 0.4 + r * 0.22)
        elif typ == "speaker":
            tt = np.arange(int(1.6 * sfx.SR)) / sfx.SR     # okul zili
            bell = (np.sign(np.sin(2 * np.pi * 22 * tt)) * 0.5 + 0.5) * np.sin(2 * np.pi * 1450 * tt) * np.exp(-tt * 0.9) * 0.35
            sfx._place(trk, bell, t0)
        elif typ == "clock":
            sfx._place(trk, sfx.tick(max(0.5, d - 0.6)), t0 + 0.3)
        elif typ in ("note", "photo", "calendar", "key"):
            sfx._place(trk, sfx.whoosh(0.3, 0.16), t0 + 0.05)
        acts = [c.get("action") for c in (sc.get("characters") or [])]
        if "flinch" in acts:
            sfx._place(trk, sfx.sting(0.5), t0 + min(d * 0.35, 0.8))
        if sc.get("effect") in ("shake", "flash_red", "flash_white") and j > 0:
            sfx._place(trk, sfx.boom(), t0)
        if sc.get("shadow"):
            sfx._place(trk, sfx.boom() * 0.7, t0 + 0.4)
        if j > 0 and any(a in ("walk_in", "walk_toward") for a in acts):
            for s_ in range(int(d / 0.55)):              # ayak sesleri
                sfx._place(trk, sfx.pop(0.18), t0 + 0.1 + s_ * 0.55)
    lt0, ld = starts[-1], durs[-1]
    sfx._place(trk, sfx.riser(1.2), max(0, lt0 - 1.2))
    sfx._place(trk, sfx.boom(), lt0 + 0.15)
    sfx._write(path_sfx, trk)
    sfx._write(path_music, sfx.drone(total + 0.5))
    return starts


# ---------------------------------------------------------------- dışa açık
def render_part(cfg, part, bible, work, out_mp4, silent=False):
    """part["scenes"] + work/scene_XX.wav → out_mp4 (altyazı, efekt, müzik, kapak karesi dahil)."""
    cartoon.ensure_fonts()
    scenes = part["scenes"]
    wavs = [os.path.join(work, f"scene_{i:02d}.wav") for i in range(len(scenes))]
    durs = [render.wav_duration(w) for w in wavs]
    tail = render.TAIL
    plan, t = [], 0.0
    for i, d in enumerate(durs):
        plan.append((i, t, d + render.PAD))
        t += d + render.PAD
    plan[-1] = (plan[-1][0], plan[-1][1], plan[-1][2] + tail)
    total = t + tail
    n = int(total * FPS)
    voice = os.path.join(work, "voice.wav")
    render._concat_wavs(wavs, voice, tail)
    G.update(plan=plan, scenes=scenes, cast={c["name"]: c for c in bible["characters"]},
             narrator=bible["characters"][0]["name"], env=None, wide=None)
    if not silent:
        G["env"], G["wide"] = lipsync(voice, n)
    tmp = tempfile.mkdtemp(dir=work)
    with Pool() as pool:
        pool.map(_draw, [(i, tmp) for i in range(n)], chunksize=8)
    starts = _effects(scenes, plan, total, os.path.join(work, "sfx.wav"), os.path.join(work, "music.wav"))
    ass = os.path.join(work, "subs.ass")
    cta = render.cta_time(starts)
    render.build_ass(cfg, scenes, durs, part["n"], part.get("hook_caption", ""), ass, tail,
                     last_part=part.get("last", False), series=part.get("series_title", ""), cta_at=cta,
                     question=part.get("viewer_question", ""), next_series=part.get("next_series", ""),
                     next_when=part.get("next_when", ""))
    music = cfg["video"].get("music")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{tmp}/f%05d.png",
           "-i", voice, "-i", os.path.join(work, "sfx.wav")]
    cmd += (["-stream_loop", "-1", "-i", music] if music and os.path.exists(music)
            else ["-i", os.path.join(work, "music.wav")])
    cover = part.get("cover_png")
    cover = cover if cover and os.path.exists(cover) else None
    if cover:
        cmd += ["-i", cover]
    mv, sv = cfg["video"].get("music_volume", 0.5), cfg["video"].get("sfx_volume", 0.8)
    af = (f"[1:a]aresample=48000,acompressor=threshold=0.125:ratio=3:attack=5:release=60:makeup=1.6,asplit=2[v][vk];"
          f"[3:a]aresample=48000,volume={mv}[m];[m][vk]sidechaincompress=threshold=0.015:ratio=6:attack=20:release=400[md];"
          f"[2:a]aresample=48000,volume={sv}[s];[v][s][md]amix=inputs=3:duration=first:normalize=0,"
          f"alimiter=limit=0.9,loudnorm=I=-14:TP=-1.5[a]")
    vf = (f"[0:v]fps=30,noise=alls=6:allf=t,"
          f"drawbox=x=0:y=0:w=iw:h=ih:color=0x0b0a1a@0.6:t=fill:enable='gte(t,{total - tail:.2f})',"
          f"subtitles={ass}:fontsdir={render.FONT_DIR}")
    vf += (f"[sb];[4:v]scale=1080:1920[cv];[sb][cv]overlay=0:0:enable='lt(t,0.1)'[vv]" if cover else "[vv]")
    cmd += ["-filter_complex", f"{vf};{af}", "-map", "[vv]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out_mp4]
    subprocess.run(cmd, check=True)
    subprocess.run(["rm", "-rf", tmp])
    print(f"  animasyon: {total:.1f} sn, {n} kare")
    return out_mp4
