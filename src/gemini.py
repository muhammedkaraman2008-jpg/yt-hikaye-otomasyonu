"""Gemini REST istemcisi: metin (JSON), görsel ve Türkçe seslendirme."""
import base64
import json
import os
import time
import wave

import requests

BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def _key():
    # Bulut oturumunda proxy gerçek anahtarı ekler; GitHub Actions'ta secret'tan gelir.
    return os.environ.get("GEMINI_API_KEY", "proxy-injected")


def _call(model, body, retries=3):
    """model tek isim ya da liste olabilir; biri yoğun/erişilemezse sıradakine geçer."""
    models = model if isinstance(model, (list, tuple)) else [model]
    err = None
    for m in models:
        try:
            return _call_one(m, body, retries)
        except RuntimeError as e:
            err = e
            print(f"  [gemini] {m} başarısız, sıradaki model deneniyor: {str(e)[:120]}")
    raise err


def _call_one(model, body, retries):
    url = f"{BASE}/{model}:generateContent"
    for i in range(retries):
        try:
            r = requests.post(url, json=body, timeout=150,
                              headers={"x-goog-api-key": _key(), "Content-Type": "application/json"})
        except requests.RequestException as e:
            if i < retries - 1:
                continue
            raise RuntimeError(f"Gemini {model} bağlantı/zaman aşımı: {e}")
        if r.status_code in (429, 500, 502, 503, 504) and i < retries - 1:
            time.sleep(8 * (i + 1))
            continue
        if not r.ok:
            raise RuntimeError(f"Gemini {model} {r.status_code}: {r.text[:500]}")
        return r.json()


def _parts(resp):
    try:
        return resp["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError):
        raise RuntimeError(f"Beklenmeyen Gemini yanıtı: {json.dumps(resp)[:500]}")


def text_json(model, prompt, schema=None):
    cfg = {"responseMimeType": "application/json", "temperature": 1.0}
    if schema:
        cfg["responseSchema"] = schema
    resp = _call(model, {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                         "generationConfig": cfg})
    txt = "".join(p.get("text", "") for p in _parts(resp))
    return json.loads(txt)


def image(model, prompt, out_path, ref_images=(), aspect="9:16"):
    parts = []
    for ref in ref_images:
        with open(ref, "rb") as f:
            parts.append({"inlineData": {"mimeType": "image/png",
                                         "data": base64.b64encode(f.read()).decode()}})
    parts.append({"text": prompt})
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseModalities": ["IMAGE"],
                                 "imageConfig": {"aspectRatio": aspect}}}
    for attempt in range(3):
        resp = _call(model, body)
        for p in _parts(resp):
            data = p.get("inlineData") or p.get("inline_data")
            if data:
                with open(out_path, "wb") as f:
                    f.write(base64.b64decode(data["data"]))
                return out_path
    raise RuntimeError("Gemini görsel döndürmedi")


def _dur(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def tighten(wav, syll_per_sec=5.5, text=""):
    """Uzun duraklamaları kısaltır, sonra konuşmayı hedef hece hızına getirir (perde bozulmaz).
    Türkçede ünlü sayısı = hece sayısı; böylece hangi ses modeli kullanılırsa kullanılsın tempo sabit kalır."""
    import os
    import subprocess
    tmp = wav + ".tmp.wav"
    trim = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
            "silenceremove=stop_periods=-1:stop_duration=0.28:stop_threshold=-42dB:stop_silence=0.18")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af", trim, "-ar", "24000", "-ac", "1", tmp],
                   check=True)
    syll = sum(ch in "aeıioöuüAEIİOÖUÜâîû" for ch in text) or 1
    rate = syll / _dur(tmp)  # şu anki hece/sn
    tempo = max(0.9, min(1.6, syll_per_sec / rate)) if text else 1.0
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-af", f"atempo={tempo:.3f}",
                    "-ar", "24000", "-ac", "1", wav], check=True)
    os.remove(tmp)
    return tempo


def tts(model, text, voice, out_wav, syll_per_sec=None, spoken=""):
    body = {"contents": [{"role": "user", "parts": [{"text": text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    resp = _call(model, body)
    for p in _parts(resp):
        data = p.get("inlineData") or p.get("inline_data")
        if data:
            pcm = base64.b64decode(data["data"])
            rate = 24000
            mime = data.get("mimeType", "")
            if "rate=" in mime:
                rate = int(mime.split("rate=")[1].split(";")[0])
            with wave.open(out_wav, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes(pcm)
            if syll_per_sec:
                tighten(out_wav, syll_per_sec, spoken)
            return out_wav
    raise RuntimeError("Gemini ses döndürmedi")


def _syll(text):
    return sum(ch in "aeıioöuüAEIİOÖUÜâîû" for ch in text) or 1


def split_by_pauses(wav, texts):
    """Tek parça seslendirmeyi sahnelere böler: sessiz aralıklardan, hece oranına en yakın olanları seçer.
    Bölünemezse None döner."""
    import numpy as np
    with wave.open(wav) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(float) / 32768
    hop = int(sr * 0.02)
    n = len(x) // hop
    if n < 10:
        return None
    rms = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9
    db = 20 * np.log10(rms / rms.max())
    quiet = db < -38
    voiced = np.where(~quiet)[0]
    if len(voiced) == 0:
        return None
    first, last = voiced[0], voiced[-1]
    gaps = []  # (orta nokta, uzunluk) — kare cinsinden
    i = first
    while i <= last:
        if quiet[i]:
            j = i
            while j <= last and quiet[j]:
                j += 1
            if j - i >= 10:  # ≥ 0.2 sn
                gaps.append(((i + j) // 2, j - i))
            i = j
        else:
            i += 1
    k = len(texts) - 1
    if len(gaps) < k:
        return None
    syl = [_syll(t) for t in texts]
    cum = np.cumsum(syl)[:-1] / sum(syl)
    span = last - first
    cuts, start = [], 0
    for b, frac in enumerate(cum):
        target = first + frac * span
        remaining = k - b - 1
        cand = gaps[start:len(gaps) - remaining]
        # hedefe yakın ve uzun duraklamayı tercih et
        best = min(range(len(cand)), key=lambda q: abs(cand[q][0] - target) - 3 * cand[q][1])
        cuts.append(cand[best][0])
        start += best + 1
    bounds = [0] + [c * hop for c in cuts] + [len(x)]
    segs = [x[a:b] for a, b in zip(bounds, bounds[1:])]
    for s, t in zip(segs, texts):  # makul konuşma hızı mı?
        rate = _syll(t) / max(len(s) / sr, 0.1)
        if not 2.0 <= rate <= 10.0:
            return None
    return segs, sr


def tts_part(model, texts, voice, out_wavs, syll_per_sec=None):
    """Bütün sahneleri TEK istekte seslendirir (kota 8 kat az harcanır), sonra sahnelere böler.
    Bölme güvenilir değilse False döner; çağıran sahne sahne seslendirmeye geçer."""
    import numpy as np
    full = out_wavs[0] + ".full.wav"
    tts(model, "\n\n".join(t.strip() for t in texts), voice, full)
    res = split_by_pauses(full, texts)
    if not res:
        return False
    segs, sr = res
    for s, path, t in zip(segs, out_wavs, texts):
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes((np.clip(s, -1, 1) * 32767).astype("<i2").tobytes())
        if syll_per_sec:
            tighten(path, syll_per_sec, t)
    return True
