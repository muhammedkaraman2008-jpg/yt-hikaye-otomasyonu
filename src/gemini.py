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


def _call(model, body, retries=4):
    url = f"{BASE}/{model}:generateContent"
    for i in range(retries):
        r = requests.post(url, json=body, timeout=300,
                          headers={"x-goog-api-key": _key(), "Content-Type": "application/json"})
        if r.status_code in (429, 500, 502, 503, 504) and i < retries - 1:
            time.sleep(10 * (i + 1))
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


def tts(model, text, voice, out_wav):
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
            return out_wav
    raise RuntimeError("Gemini ses döndürmedi")
