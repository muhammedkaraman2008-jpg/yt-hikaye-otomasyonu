"""Yükleme öncesi kalite kontrolü: videonun sesi yazıya dökülür ve senaryoyla karşılaştırılır."""
import base64
import difflib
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
        {"text": "Bu Türkçe ses kaydında söylenenleri kelimesi kelimesine yaz. Sadece metni yaz."}]}]})
    return "".join(p.get("text", "") for p in gemini._parts(r))


def check(cfg, part, mp4, work):
    """(geçti_mi, benzerlik, fazla_okunan_kelimeler) döner."""
    script = " ".join(s["narration"] for s in part["scenes"])
    heard = transcribe(cfg, mp4, f"{work}/qa.mp3")
    a, b = _norm(script), _norm(heard)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    extra = [" ".join(b[j1:j2]) for op, i1, i2, j1, j2 in sm.get_opcodes() if op in ("insert", "replace") and j2 - j1 >= 4]
    ratio = sm.ratio()
    ok = ratio >= cfg.get("qa", {}).get("min_similarity", 0.85) and not extra
    with open(f"{work}/qa.txt", "w", encoding="utf-8") as f:
        f.write(f"benzerlik={ratio:.3f}\nfazla={extra}\n\nDUYULAN:\n{heard}\n")
    return ok, ratio, extra
