"""Yeni sezon örneği: "Okulda Kimse Yok" Part 1, v3 hareketli çizimle, seslendirme + altyazı + efekt.

Kullanım: python scripts/sezon_ornek.py cikti.mp4 [--sessiz]
  GEMINI_API_KEY varsa sahneler Gemini TTS ile seslendirilir; --sessiz ya da anahtar yoksa süreler tahmin edilir.
"""
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import wave
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import cairosvg  # noqa: E402
from PIL import Image, ImageFilter  # noqa: E402
import numpy as np  # noqa: E402
import yaml  # noqa: E402

from src import cartoon, cartoon2, render, rig, sets, sfx  # noqa: E402

FPS = 15
SEASON = json.load(open("seasons/okulda_kimse_yok.json", encoding="utf-8"))
ARDA = SEASON["characters"][0]
TITLE = "Okulda Benden Başka Kimse Yoktu 😨 | Okulda Kimse Yok Part 1"
HOOK = "1200 ÖĞRENCİ. 1 KİŞİ."
QUESTION = "Sence 3. katta kim var?"

SCENES = [
    {"key": "hook", "caption": "1200 ÖĞRENCİ. 1 KİŞİ.",
     "narration": "Okulumuzda bin iki yüz öğrenci var. Bu sabah... sadece ben vardım."},
    {"key": "class", "caption": "ÇANTALAR YERİNDE",
     "narration": "Bütün sınıflar açıktı. Çantalar sıralarda duruyordu, sanki herkes bir anda kaybolmuştu. Koridorda duyduğum tek ses, kendi ayak seslerimdi."},
    {"key": "tea", "caption": "ÇAY HÂLÂ SICAK",
     "narration": "Öğretmenin çayı... hâlâ sıcaktı."},
    {"key": "call", "caption": "TELEFON KORİDORDA",
     "narration": "Annemi aradım. Açmadı. Ama telefonunun sesi geliyordu... koridorun sonundan."},
    {"key": "walk", "caption": "BENİM DOLABIM",
     "narration": "Sese doğru yavaş yavaş yürüdüm. Her adımda ses biraz daha yaklaştı. Benim dolabımın içinden geliyordu."},
    {"key": "locker", "caption": "ARKANI DÖNME",
     "narration": "Dolabı açtım. Annemin telefonuydu. Ekranda tek bir mesaj vardı: Arkanı dönme."},
    {"key": "bell", "caption": "BU BENİM SESİM",
     "narration": "Tam o anda zil çaldı. Hoparlörden bir ses geldi. Benim sesim."},
    {"key": "end", "caption": "3. KATA GEL",
     "narration": "Arda... seni bekliyorum. Üçüncü kata gel."},
]


def syllables(text):
    return len(re.findall(r"[aeıioöuüâîûAEIİOÖUÜ]", text))


# ---------------------------------------------------------------- kamera
FG = "<!--FG-->"


def cam(body, zoom, cx, cy, shake=0.0, t=0.0):
    sx = math.sin(t * 61) * shake + math.sin(t * 37) * shake * 0.5 + math.sin(t * 0.83) * 5 + math.sin(t * 1.7) * 2
    sy = math.cos(t * 53) * shake + math.sin(t * 0.61 + 1) * 4
    g = f'<g transform="translate({540 - cx * zoom + sx:.1f},{960 - cy * zoom + sy:.1f}) scale({zoom:.4f})">'
    if FG in body:                       # karakter var: arka plan / ön plan ayrı katman (alan derinliği için)
        bg, fg = body.split(FG, 1)
        m = re.search(r"<!--FLOOR ([\d.]+)-->", fg)
        floor = 960 - cy * zoom + sy + float(m.group(1)) * zoom if m else 9999
        return f'{g}{bg}</g><!--FG z={zoom:.3f} f={floor:.1f}-->{g}{fg.replace(FG, "")}</g><!--/FG-->'
    return f'{g}{body}</g>'


# ---------------------------------------------------------------- dudak senkronu
SPEAK = {"hook", "class", "call", "walk"}   # anlatıcı Arda'nın ağzı oynar (son sahnede konuşan "ses"tir)
ENV, WIDE = None, None                      # kare başına ses şiddeti / genişlik (main() doldurur)
CUR = {"key": "", "T": 0.0}


def lipsync(path, n):
    """Seslendirmeden kare başına ağız açıklığı (RMS) ve genişliği (sıfır geçiş oranı: s/ş/i gibi sesler geniş)."""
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
    for i, e in enumerate(np.clip(env, 0, 1.2)):      # hızlı açılır, biraz yavaş kapanır
        v = v + (e - v) * (0.75 if e > v else 0.45)
        out[i] = 0.0 if v < 0.12 else min(1.0, v)
    return out, np.clip((wide - 0.06) / 0.18, 0, 1)


def speech(T):
    if CUR["key"] not in SPEAK:
        return 0.0, 0.0
    if ENV is None:                                   # sessiz önizleme: yapay konuşma
        return rig.talk(T) * 0.7, 0.3 + 0.3 * math.sin(T * 7)
    i = min(len(ENV) - 1, int(T * FPS))
    return float(ENV[i]), float(WIDE[i])


def fig(pose, **kw):
    pose.update(kw)
    m, w = speech(CUR["T"])
    if m > 0:
        pose.update(mouth=max(pose.get("mouth", 0.0), m), mw=w, brow_up=m * 0.8,
                    head=pose.get("head", 0) + m * 2.5 - 1.2)
    return FG + f'<!--FLOOR {pose.get("y", 1700)}-->' + rig.figure(ARDA, pose, uid="ar", rim=kw.get("rim", "#7fd8ff"))


# ---------------------------------------------------------------- sahneler (u: sahne içi zaman, D: süre, T: mutlak)
def s_hook(u, D, T):
    """Hook: 0.5 sn 'flaş ileri' (karanlık koridor + kırmızı gözler), sonra Arda'nın yüzüne sert zoom."""
    dark = (lambda i, tt: 0.1)
    if u < 0.5:
        body = sets.corridor(T, dark) + sets.figure_shadow(540, 1700, 3.2, 1.0)
        over = ('<rect width="1080" height="1920" fill="#ff1e3c" opacity="0.22"/>'
                + "".join(f'<rect x="0" y="{(i * 337 + int(T * 900)) % 1920}" width="1080" height="{18 + i * 6}" '
                          f'fill="#ffffff" opacity="0.10"/>' for i in range(4)))
        return cam(body, 1.6 + u * 0.4, 540 + math.sin(T * 90) * 6, 900, 18, T), over
    v = u - 0.5
    p = rig.idle(T, emotion="shocked")
    p.update(turn=0.6 * math.sin(v * 2.4), look=0.95 * math.sin(v * 2.4 + 0.45), blink=False)   # gözler önden gider
    p["hair"] += -6 * math.cos(v * 2.4)
    flick = (lambda i, tt: sets.default_flick(i, tt) if i != 1 else (0.2 if math.sin(tt * 19) > 0.4 else 1.0))
    body = sets.corridor(T, flick) + fig(p, x=540, y=1540, sc=0.7)
    z = rig.lerp(1.0, 2.5, rig._ease(v / 0.45)) + 0.12 * max(0.0, v - 0.45) / D   # sert zoom + yavaş itiş
    shake = 14 * math.exp(-v * 4)
    return cam(body, z, 540, rig.lerp(1150, 1000, rig._ease(v / 0.45)), shake, T), ""


def s_class(u, D, T):
    k = u / D
    sc, spd, st = 0.95, 0.85, 0.8
    v = rig.walk_speed(spd, st, sc)
    stop = min(D * 0.5, 420 / v)            # kadrajın hemen dışından girer
    x0 = 300 - v * stop
    w = rig.walk(T, speed=spd, stride=st, emotion="neutral")
    if u < stop:
        p, x = w, x0 + v * u
    else:
        e = (u - stop) / 0.35
        ee = min(1.0, e)
        x = 300 + v * 0.35 * (ee - ee * ee / 2)                      # sabit yavaşlamayla durur
        p = rig.blend(w, rig.idle(T, emotion="worried"), e)
        p = rig.look_turn(p, T, T - u + stop + 0.25, 0.7)                  # çaya doğru döner
    p = rig.emote(p, T, T - u + stop * 0.6, "neutral", "worried", 0.3, pop=False)   # boş sınıfı fark eder
    p["blink"] = max(float(p.get("blink") or 0), rig.blinker(T, 0.7))
    body = sets.classroom(T) + fig(p, x=x, y=1800, sc=sc, rim="#ffd58a")
    return cam(body, rig.lerp(1.05, 1.15, k), 540, 1100, t=T), ""


def s_tea(u, D, T):
    k = u / D
    return cam(sets.tea_closeup(T), rig.lerp(1.0, 1.25, rig._ease(k)), 540, 1050, t=T), ""


def s_call(u, D, T):
    t0 = T - u
    base = rig.raise_phone(T, t0, prop="phone", lit=1.0, emotion="worried")
    ring = D * 0.45
    if u > ring:
        p = rig.flinch(T, t0 + ring, **base)
        p["emotion"] = "shocked"
        p = rig.look_turn(p, T, t0 + ring + 0.35, 0.7)
        shake = 10 * math.exp(-(u - ring) * 3)
    else:
        p, shake = base, 0
        p["blink"] = rig.blinker(T)
    body = sets.corridor(T) + fig(p, x=400, y=1560, sc=0.72)
    return cam(body, rig.lerp(2.3, 2.5, u / D), 470, 1120, shake, T), ""


def s_walk(u, D, T):
    k = u / D
    p = rig.walk_toward(T * 0.7, emotion="scared", blink=rig.blinker(T))
    p["head"] += math.sin(T * 47) * 0.8                      # korkudan hafif titreme
    p = rig.look_turn(p, T, T - u + D * 0.6, -0.35) if u > D * 0.6 else p   # bir an omzunun üstünden bakar
    body = sets.corridor(T) + fig(p, x=540, y=rig.lerp(1300, 1560, k), sc=rig.lerp(0.5, 0.72, k))
    return cam(body, rig.lerp(1.5, 1.9, k), 540, 1150, t=T), ""


def s_locker(u, D, T):
    half = D * 0.45
    if u < half:
        op = rig._ease((u - 0.25) / 0.5)
        return cam(sets.locker_closeup(T, op), 1.0 + 0.08 * u / half, 540, 960, t=T), ""
    typing = min(1.0, (u - half) / 0.9)
    return cam(sets.phone_closeup(T, typing=typing), rig.lerp(1.0, 1.15, (u - half) / (D - half)), 540, 900, t=T), ""


def s_bell(u, D, T):
    shake = 8 * math.exp(-u * 2.5)
    over = '<rect width="1080" height="1920" fill="#ffffff" opacity="0.45"/>' if u < 0.12 else ""
    return cam(sets.speaker_closeup(T, talking=1.0 if u > D * 0.4 else 0.4), 1.0 + 0.1 * u / D, 540, 960, shake, T), over


def s_end(u, D, T):
    t0 = T - u
    p = rig.flinch(T, t0 + 0.15, **rig.idle(T, emotion="shocked"))
    p = rig.look_turn(p, T, t0 + 0.55, 0.75, dur=0.9)          # yavaş, isteksiz dönüş
    p.update(mouth=0.35 + 0.15 * math.sin(T * 9))
    glow = rig._ease((u - 0.6) / 0.6)
    flick = (lambda i, tt: 0.15 if i in (2, 3) else 1.0)
    body = sets.corridor(T, flick) + sets.figure_shadow(540, 905, 0.5, glow) + fig(p, x=380, y=1560, sc=0.72, rim="#ff5a6a")
    over = f'<rect width="1080" height="1920" fill="#ff1e3c" opacity="{0.14 * glow:.2f}"/>'
    shake = 12 * math.exp(-u * 3)
    return cam(body, rig.lerp(2.6, 2.9, rig._ease(u / D)), 425, 1010, shake, T), over


FUNCS = {"hook": s_hook, "class": s_class, "tea": s_tea, "call": s_call, "walk": s_walk,
         "locker": s_locker, "bell": s_bell, "end": s_end}
NIGHT = {"hook", "call", "walk", "end", "locker", "bell"}
# sahne ışığı: karaktere uygulanan renk (çarpan) ve cilalı zemin yansıması var mı
LIGHT = {"hook": ((0.86, 0.9, 1.06), True), "class": ((1.05, 1.0, 0.9), False), "call": ((0.76, 0.84, 1.05), True),
         "walk": ((0.76, 0.84, 1.05), True), "end": ((0.95, 0.72, 0.86), True)}


def frame_svg(args):
    i, plan = args
    T = i / FPS
    key, t0, d = next(((k, a, b) for k, a, b in plan if a <= T < a + b), plan[-1])
    u = min(max(0.0, T - t0), d)
    CUR.update(key=key, T=T)
    body, over = FUNCS[key](u, d, T)
    (lr, lg, lb), gloss = LIGHT.get(key, ((1, 1, 1), False))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920"><!--LIGHT {lr} {lg} {lb} {int(gloss)}-->'
           f'<rect width="1080" height="1920" fill="#05050d"/>{body}'
           f'{cartoon2.atmosphere(key in NIGHT, "at")}{over}</svg>')
    return svg


def _png(svg):
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode()))).convert("RGBA")


def compose(svg, frame=0):
    """SVG -> son kare: arka plan bulanıklığı (alan derinliği) + ışık parlaması (bloom) + hafif renk ayarı."""
    m = re.search(r"<!--FG z=([\d.]+) f=([\d.]+)-->", svg)
    if m:
        head, rest = svg.split(m.group(0), 1)
        fgpart, over = rest.split("<!--/FG-->", 1)
        top = head[:head.index("<rect")]                     # <svg ...> açılışı
        zoom, floor = float(m.group(1)), float(m.group(2))
        blur = min(max((zoom - 1.0) * 4.5, 1.5), 7.0)
        img = _png(head + "</svg>").filter(ImageFilter.GaussianBlur(blur))
        fg = np.asarray(_png(top + fgpart + "</svg>")).astype(np.float32)
        lm = re.search(r"<!--LIGHT ([\d.]+) ([\d.]+) ([\d.]+) (\d)-->", svg)
        tint = np.array([float(lm.group(i)) for i in (1, 2, 3)], np.float32) if lm else np.ones(3, np.float32)
        gloss = bool(lm and lm.group(4) == "1")
        # sahne ışığı: renk çarpanı + ayaklara doğru koyulaşma (zeminden yansıyan ışık azdır)
        ys = np.arange(1920, dtype=np.float32)[:, None]
        h = 420 * zoom
        ground = 1 - 0.2 * np.clip((ys - (floor - h)) / h, 0, 1)
        fg[..., :3] = np.clip(fg[..., :3] * tint * ground[..., None], 0, 255)
        if gloss and floor < 1880:                           # cilalı zeminde ayna yansıması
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
    a = 255 - (255 - a) * (255 - glow * 0.55) / 255            # screen karışımı
    a = (a - 128) * 1.06 + 128                                 # biraz kontrast
    a += _GRAIN[frame % len(_GRAIN)]                            # hareketli ince film greni
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


_GRAIN = [np.random.default_rng(k).normal(0, 4.5, (1920, 1080, 1)).astype(np.float32) for k in range(6)]


def draw(args):
    i, plan, out = args
    compose(frame_svg((i, plan)), i).save(f"{out}/f{i:05d}.png")


def pitch(wav):
    """Konuşmanın ortanca perdesi (Hz) — sahneler arası ses tutarlılığını kontrol için."""
    with wave.open(wav) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(float) / 32768
    n, f0 = int(sr * 0.04), []
    for i in range(0, len(x) - n, n):
        fr = x[i:i + n] - x[i:i + n].mean()
        if np.sqrt((fr ** 2).mean()) < 0.03:
            continue
        ac = np.correlate(fr, fr, "full")[n - 1:]
        lo, hi = int(sr / 300), int(sr / 70)
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.3 * ac[0]:
            f0.append(sr / k)
    return float(np.median(f0)) if f0 else 0.0


def voices(tmp, silent):
    """Bütün anlatımı TEK istekte okutur (sahneler arası ses değişmesin), sonra sahnelere böler."""
    cfg = yaml.safe_load(open("config.yaml"))
    texts = [sc["narration"] for sc in SCENES]
    wavs = [f"{tmp}/v{n}.wav" for n in range(len(SCENES))]
    spd = cfg["voice"].get("syllables_per_sec")
    if not silent and os.environ.get("GEMINI_API_KEY"):
        from src import gemini
        ok = False
        for attempt in range(3):
            try:
                ok = gemini.tts_part(cfg["models"]["tts"], texts, cfg["voice"]["name"], wavs, spd)
            except RuntimeError as e:
                print("  tek parça seslendirme hatası:", str(e)[:150])
            if ok:
                break
        print("  seslendirme:", "tek istekte" if ok else "sahne sahne (ses tonu değişebilir!)")
        if not ok:
            for t, w in zip(texts, wavs):
                gemini.tts(cfg["models"]["tts"], t, cfg["voice"]["name"], w, syll_per_sec=spd, spoken=t)
        print("  sahne perdeleri (Hz):", [round(pitch(w)) for w in wavs])
    else:
        for t, w in zip(texts, wavs):
            d = syllables(t) / 5.2 + 0.3
            with wave.open(w, "wb") as o:
                o.setnchannels(1); o.setsampwidth(2); o.setframerate(24000)
                o.writeframes(b"\x00\x00" * int(24000 * d))
    return cfg, wavs


def effects(plan, total, path_sfx, path_music):
    trk = np.zeros(int((total + 0.5) * sfx.SR))
    t = {k: t0 for k, t0, _ in plan}
    sfx._place(trk, sfx.sting(0.6), 0.0)                  # flaş ileri
    sfx._place(trk, sfx.whoosh(0.45), 0.35)
    sfx._place(trk, sfx.boom() * 0.9, 0.5)                  # sert zoom'da bas vuruşu
    for k, t0, _ in plan[1:]:
        sfx._place(trk, sfx.whoosh(), max(0, t0 - 0.2))
    sfx._place(trk, sfx.creak(), t["class"] + 0.2)
    d_call = [d for k, _, d in plan if k == "call"][0]
    for r in range(3):                                   # telefon çalıyor (uzaktan)
        sfx._place(trk, sfx.buzz(0.22), t["call"] + d_call * 0.45 + r * 0.5)
    sfx._place(trk, sfx.sting(0.5), t["call"] + d_call * 0.45)
    sfx._place(trk, sfx.creak(0.35), t["locker"] + 0.25)
    sfx._place(trk, sfx.buzz(0.3), t["locker"] + 0.8)
    bell_t = t["bell"]
    tt = np.arange(int(1.6 * sfx.SR)) / sfx.SR             # okul zili
    bell = (np.sign(np.sin(2 * np.pi * 22 * tt)) * 0.5 + 0.5) * np.sin(2 * np.pi * 1450 * tt) * np.exp(-tt * 0.9) * 0.35
    sfx._place(trk, bell, bell_t)
    sfx._place(trk, sfx.boom(), t["end"] + 0.15)
    sfx._place(trk, sfx.riser(1.2), max(0, t["end"] - 1.2))
    sfx._write(path_sfx, trk)
    sfx._write(path_music, sfx.drone(total + 0.5))


def main(out, silent=False):
    cartoon.ensure_fonts()
    tmp = tempfile.mkdtemp()
    cfg, wavs = voices(tmp, silent)
    durs = [render.wav_duration(w) for w in wavs]
    tail = render.TAIL
    plan, t = [], 0.0
    for sc, d in zip(SCENES, durs):
        plan.append((sc["key"], t, d + render.PAD))
        t += d + render.PAD
    k, t0, d = plan[-1]
    plan[-1] = (k, t0, d + tail)
    total = t + tail
    n = int(total * FPS)
    os.makedirs(f"{tmp}/fr", exist_ok=True)
    voice = f"{tmp}/voice.wav"
    render._concat_wavs(wavs, voice, tail)
    global ENV, WIDE
    if not silent:
        ENV, WIDE = lipsync(voice, n)
        print("dudak senkronu: konuşan kare oranı", round(float(np.mean(ENV > 0)), 2), flush=True)
    with Pool() as pool:                              # ENV/WIDE fork ile işçilere geçer
        pool.map(draw, [(i, plan, f"{tmp}/fr") for i in range(n)], chunksize=8)
    ass = f"{tmp}/subs.ass"
    render.build_ass(cfg, SCENES, durs, 1, HOOK, ass, tail, series=SEASON["series_title"], question=QUESTION)
    effects(plan, total, f"{tmp}/sfx.wav", f"{tmp}/music.wav")
    from src import thumb
    cover = thumb.make(SEASON, 1, TITLE, f"{tmp}/kapak.png")
    subprocess.run(["cp", cover, os.path.splitext(out)[0] + "_kapak.png"])
    af = ("[1:a]aresample=48000,acompressor=threshold=0.125:ratio=3:attack=5:release=60:makeup=1.6,asplit=2[v][vk];"
          "[3:a]aresample=48000,volume=0.5[m];[m][vk]sidechaincompress=threshold=0.015:ratio=6:attack=20:release=400[md];"
          "[2:a]aresample=48000,volume=0.8[s];[v][s][md]amix=inputs=3:duration=first:normalize=0,"
          "alimiter=limit=0.9,loudnorm=I=-14:TP=-1.5[a]")
    vf = (f"[0:v]fps=30,noise=alls=6:allf=t,subtitles={ass}:fontsdir={render.FONT_DIR}[sb];"
          f"[4:v]scale=1080:1920[cv];[sb][cv]overlay=0:0:enable='lt(t,0.1)'[vv]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{tmp}/fr/f%05d.png",
                    "-i", voice, "-i", f"{tmp}/sfx.wav", "-i", f"{tmp}/music.wav", "-i", cover,
                    "-filter_complex", f"{vf};{af}", "-map", "[vv]", "-map", "[a]",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], check=True)
    print(out, f"{total:.1f} sn", n, "kare")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(a[0] if a else "okulda_kimse_yok_part1.mp4", silent="--sessiz" in sys.argv)
