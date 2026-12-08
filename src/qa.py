"""Yükleme öncesi kalite kontrolü: videonun sesi yazıya dökülür ve senaryoyla karşılaştırılır."""
import base64
import difflib
import json
import re
import subprocess

from . import gemini


def _norm(t):
    t = t.replace("İ", "i").replace("I", "ı").lower()
    return re.sub(r"[^a-zçğıöşü0-9 ]", " ", t).split()


def transcribe(cfg, media, tmp_mp3):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", media, "-vn", "-ac", "1", "-ar", "16000",
                    "-b:a", "48k", tmp_mp3], check=True)
    with open(tmp_mp3, "rb") as f:
        b = base64.b64encode(f.read()).decode()
    r = gemini._call(cfg["models"]["text"], {"contents": [{"parts": [
        {"inlineData": {"mimeType": "audio/mp3", "data": b}},
        {"text": "Bu Türkçe ses kaydında söylenenleri kelimesi kelimesine yaz. "
                 "Açıklama, giriş cümlesi veya yorum ekleme; sadece duyulan konuşmayı yaz."}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": {
            "type": "OBJECT", "properties": {"transcript": {"type": "STRING"}}, "required": ["transcript"]}}})
    raw = "".join(p.get("text", "") for p in gemini._parts(r))
    try:
        return json.loads(raw)["transcript"]
    except (ValueError, KeyError, TypeError):
        return raw


# Yazıya döken modelin kendi eklediği giriş/kapanış cümleleri (seslendirmede yok)
CHATTER = ("metin", "kayıt", "kaydında", "kaydındaki", "şekildedir", "şöyledir", "tabii", "işte", "transkript")


def _is_chatter(words):
    return any(w in CHATTER for w in words)


def check(cfg, part, mp4, work):
    """(geçti_mi, benzerlik, fazla_okunan_kelimeler) döner."""
    script = " ".join(s["narration"] for s in part["scenes"])
    heard = transcribe(cfg, mp4, f"{work}/qa.mp3")
    a, b = _norm(script), _norm(heard)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    ops = sm.get_opcodes()
    extra = []
    for k, (op, i1, i2, j1, j2) in enumerate(ops):
        if op not in ("insert", "replace") or j2 - j1 < 4:
            continue
        # baştaki/sondaki "Tabii, kayıttaki metin şöyledir" tarzı model yorumunu sayma
        if (k == 0 or k == len(ops) - 1) and _is_chatter(b[j1:j2]):
            continue
        extra.append(" ".join(b[j1:j2]))
    ratio = sm.ratio()
    ok = ratio >= cfg.get("qa", {}).get("min_similarity", 0.85) and not extra
    with open(f"{work}/qa.txt", "w", encoding="utf-8") as f:
        f.write(f"benzerlik={ratio:.3f}\nfazla={extra}\n\nDUYULAN:\n{heard}\n")
    return ok, ratio, extra
