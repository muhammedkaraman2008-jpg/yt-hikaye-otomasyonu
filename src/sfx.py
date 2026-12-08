"""Kodla üretilen ses efektleri ve gizemli fon müziği (telif yok, internet gerekmez).

build_tracks(...) sahne zamanlarına göre iki ses izi üretir:
  sfx.wav   : geçiş vuuşları, yazı pop'u, telefon titreşimi, saat, bum, final gerilimi
  music.wav : alçak, gizemli ambiyans fon (kurgu sırasında anlatımın altında kısılır)
"""
import wave

import numpy as np

SR = 48000
RNG = np.random.default_rng(7)


# ---------------------------------------------------------------- yardımcılar
def _t(d):
    return np.arange(int(d * SR)) / SR


def _env(n, attack=0.005, release=None, curve=6.0):
    """Hızlı atak + üstel sönüm."""
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    d = t[-1] if release is None else release
    return a * np.exp(-curve * t / max(d, 1e-4))


def _lowpass(x, cutoff):
    """Tek kutuplu alçak geçiren; cutoff sabit sayı ya da örnek başına dizi olabilir."""
    cutoff = np.broadcast_to(np.asarray(cutoff, dtype=float), x.shape)
    a = 1 - np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    return y


def _norm(x, peak):
    m = np.max(np.abs(x)) or 1
    return x / m * peak


def _sweep(f0, f1, d):
    f = np.geomspace(f0, f1, int(d * SR))
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


# ---------------------------------------------------------------- efektler
def whoosh(d=0.42, peak=0.35):
    n = int(d * SR)
    noise = RNG.standard_normal(n)
    x = np.linspace(0, 1, n)
    cutoff = 300 + 4200 * np.sin(np.pi * x) ** 2
    y = _lowpass(noise, cutoff) - _lowpass(noise, cutoff * 0.25)
    return _norm(y * np.sin(np.pi * x) ** 1.5, peak)


def pop(peak=0.28):
    d = 0.09
    y = _sweep(900, 260, d) * _env(int(d * SR), 0.002, d, 5)
    return _norm(y, peak)


def boom(peak=0.75):
    d = 1.3
    n = int(d * SR)
    body = _sweep(95, 38, d) * _env(n, 0.004, d, 4.5)
    hit = _lowpass(RNG.standard_normal(n), 900) * _env(n, 0.001, 0.25, 8)
    y = np.tanh(2.2 * (body + 0.8 * _norm(hit, 1)))
    return _norm(y, peak)


def buzz(peak=0.30):
    """Telefon titreşimi: iki kısa vızz."""
    d = 1.0
    t = _t(d)
    tone = np.sign(np.sin(2 * np.pi * 165 * t)) * 0.6 + np.sin(2 * np.pi * 330 * t) * 0.4
    gate = ((t < 0.32) | ((t > 0.48) & (t < 0.8))).astype(float)
    gate = _lowpass(gate, 60)
    return _norm(_lowpass(tone, 1400) * gate, peak)


def tick(d, peak=0.22):
    """Saat tik-tak'ı, d saniye boyunca."""
    n = int(d * SR)
    y = np.zeros(n)
    k = 0
    for start in np.arange(0.05, d - 0.05, 0.5):
        f = 2600 if k % 2 == 0 else 1900
        c = int(0.03 * SR)
        s = int(start * SR)
        e = min(n, s + c)
        tt = np.arange(e - s) / SR
        y[s:e] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 160)
        k += 1
    return _norm(y, peak)


def beep(peak=0.18):
    """Dijital alarm: 3 kısa bip."""
    d = 0.75
    t = _t(d)
    gate = sum(((t > s) & (t < s + 0.09)).astype(float) for s in (0.0, 0.2, 0.4))
    return _norm(np.sin(2 * np.pi * 2100 * t) * _lowpass(gate, 300), peak)


def riser(d, peak=0.30):
    n = int(d * SR)
    x = np.linspace(0, 1, n)
    tone = _sweep(160, 1100, d) * 0.5 + _sweep(240, 1650, d) * 0.3
    air = _lowpass(RNG.standard_normal(n), 600 + 5000 * x) * 0.6
    return _norm((tone + air) * x ** 2.2, peak)


def sting(peak=0.6):
    """Cliffhanger vuruşu: derin bum + uyumsuz akor."""
    d = 2.2
    n = int(d * SR)
    t = _t(d)
    chord = sum(np.sin(2 * np.pi * f * t) for f in (110, 116.5, 164.8, 233.1))
    chord = _lowpass(chord, 1600) * _env(n, 0.01, d, 3.2)
    b = np.zeros(n)
    bm = boom(1.0)
    b[:len(bm)] = bm[:n]
    return _norm(np.tanh(1.5 * (0.7 * b + 0.5 * _norm(chord, 1))), peak)


def creak(peak=0.25):
    """Kapı gıcırtısı benzeri sürtünme."""
    d = 1.1
    t = _t(d)
    f = 180 + 120 * np.sin(2 * np.pi * 1.3 * t) + 40 * RNG.standard_normal(len(t)).cumsum() / SR * 30
    y = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * (0.5 + 0.5 * np.sin(2 * np.pi * 23 * t))
    y = _lowpass(y, 2200) * np.sin(np.pi * t / d)
    return _norm(y, peak)


# ---------------------------------------------------------------- müzik
def drone(d, peak=0.16):
    """Gizemli ambiyans: Am - F - Dm - E akorları arasında yavaşça gezinen pad + alçak nabız."""
    t = _t(d)
    chords = [(55.0, 110.0, 130.8, 164.8), (43.65, 87.3, 130.8, 174.6),
              (36.7, 73.4, 116.5, 174.6), (41.2, 82.4, 123.5, 155.6)]
    seg = 7.0
    y = np.zeros_like(t)
    for k, ch in enumerate(chords * int(d // (seg * 4) + 1)):
        s0 = k * seg
        if s0 > d:
            break
        w = np.clip(1 - np.abs((t - (s0 + seg / 2)) / (seg * 0.75)), 0, 1) ** 1.5
        for j, f in enumerate(ch):
            det = 1 + 0.002 * (j - 1.5)
            y += w * (np.sin(2 * np.pi * f * det * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)) / (1 + j * 0.6)
    lfo = 0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t)
    air = _lowpass(RNG.standard_normal(len(t)), 500) * 0.25
    pulse = np.zeros_like(t)
    for s in np.arange(0.4, d, 1.6):  # yavaş kalp atışı
        i = int(s * SR)
        tt = np.arange(min(int(0.35 * SR), len(t) - i)) / SR
        pulse[i:i + len(tt)] += np.sin(2 * np.pi * 52 * tt) * np.exp(-tt * 14) * 0.9
    y = _lowpass(y * lfo + air, 1200) + pulse * 0.5
    fade = np.clip(t / 1.5, 0, 1) * np.clip((d - t) / 1.5, 0, 1)
    return _norm(y * fade, peak)


# ---------------------------------------------------------------- iz oluşturma
def _place(track, clip, at):
    i = int(at * SR)
    if i >= len(track):
        return
    e = min(len(track), i + len(clip))
    track[i:e] += clip[:e - i]


def _write(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def build_tracks(scenes, scene_starts, scene_durs, cut_times, total, sfx_path, music_path, cta_at=None):
    """scene_starts/durs: saniye; cut_times: sahne içi kesmelerin zamanları."""
    trk = np.zeros(int((total + 0.5) * SR))
    W, P, B = whoosh(), pop(), boom()
    _place(trk, B * 0.8, 0.0)  # hook: ilk saniyede vurucu bum
    for i, (sc, t0, d) in enumerate(zip(scenes, scene_starts, scene_durs)):
        if i > 0:
            _place(trk, W, max(0, t0 - 0.2))
        _place(trk, P, t0 + 0.02)
        obj = (sc.get("object") or {}).get("type", "none") if sc.get("shot") == "object" else "none"
        if obj == "phone":
            _place(trk, buzz(), t0 + 0.15)
        elif obj == "clock":
            _place(trk, beep(), t0 + 0.1)
            _place(trk, tick(max(0.5, d - 0.9)), t0 + 0.9)
        elif obj == "door":
            _place(trk, creak(), t0 + 0.1)
        elif obj in ("question", "photo", "note"):
            _place(trk, W * 0.6, t0)
        if sc.get("effect") in ("shake", "flash_red", "flash_white") and i > 0:
            _place(trk, B, t0)
    for c in cut_times:
        _place(trk, whoosh(0.3, 0.16), max(0, c - 0.12))
    if cta_at is not None:  # "abone ol" çıkarken çift pop
        _place(trk, pop(0.32), cta_at)
        _place(trk, pop(0.26), cta_at + 0.25)
    last_t0, last_d = scene_starts[-1], scene_durs[-1]
    _place(trk, riser(max(1.0, last_d - 0.3)), last_t0)
    _place(trk, sting(), last_t0 + last_d - 0.25)
    _write(sfx_path, trk)
    _write(music_path, drone(total + 0.5))
