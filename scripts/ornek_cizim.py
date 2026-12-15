"""Yapay zekâ çizim stili için örnek görseller (video değil). Çıktı: output/ornek/*.png"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import gemini  # noqa: E402

MODELS = ["gemini-3-pro-image-preview", "gemini-3.1-flash-image-preview", "gemini-2.5-flash-image",
          "gemini-flash-image-latest"]
STYLES = {
    "A_3d_animasyon": ("Cinematic 3D animated movie still in the style of a modern Pixar/DreamWorks feature, "
                       "stylized expressive characters, detailed environment, moody night lighting, volumetric light "
                       "rays, teal and amber color grading, shallow depth of field, mystery thriller atmosphere"),
    "B_cizgi_roman": ("Highly detailed 2D anime-style illustration, cinematic composition, dramatic lighting, "
                      "rich painted background, deep blue night palette with warm amber highlights, "
                      "suspenseful mystery thriller mood, Makoto Shinkai inspired sky and light"),
}
CAST = ("Arda: 16-year-old Turkish boy, messy spiky brown hair, navy blue hoodie. "
        "Zeynep: 16-year-old Turkish girl, curly black hair, round glasses, mustard yellow jacket. "
        "Kaan: 16-year-old Turkish boy, blonde hair under a knit beanie, red jacket, red headphones around neck.")
SCENES = {
    "1_gece_mesaj": ("Arda sitting up in bed in his dark bedroom at night, his face lit only by the glowing phone screen "
                     "he is staring at in shock; a digital clock on the nightstand shows 03:17; rain on the window"),
    "2_koridor": ("Arda and Zeynep standing in an empty school corridor at night next to rows of lockers, one locker "
                  "door slightly open with light coming out; Kaan watching them suspiciously from the far end of "
                  "the corridor in the shadows"),
}
os.makedirs("output/ornek", exist_ok=True)
ok = 0
for sk, style in STYLES.items():
    for sc, desc in SCENES.items():
        out = f"output/ornek/{sk}_{sc}.png"
        prompt = (f"{style}. Vertical 9:16 frame. Scene: {desc}. Characters: {CAST} "
                  "Family friendly, no gore. No text, no letters, no watermark, no captions.")
        try:
            gemini.image(MODELS, prompt, out, aspect="9:16")
            print("OK", out)
            ok += 1
        except Exception as e:
            print("HATA", out, str(e)[:400])
print(f"{ok} görsel üretildi")
sys.exit(0 if ok else 1)
