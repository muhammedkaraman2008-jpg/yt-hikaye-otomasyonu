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
