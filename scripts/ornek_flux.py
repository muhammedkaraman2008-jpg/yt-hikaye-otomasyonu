"""Ücretsiz FLUX (Pollinations) ile örnek sahne görselleri. Çıktı: output/flux/*.jpg"""
import os
import time
import urllib.parse

import requests

STYLE = ("Vertical cinematic film still from a high-end 3D animated mystery thriller movie, Pixar quality, "
         "stylized but highly detailed characters, expressive large eyes, soft skin shading, detailed hair and fabric. "
         "Teal and orange color grading, volumetric light, shallow depth of field, slight film grain, suspenseful mood. "
         "Family friendly. No text, no watermark.")
ARDA = "a 16-year-old Turkish boy with messy spiky chestnut-brown hair, brown eyes and a navy blue hoodie"
ZEYNEP = "a 16-year-old Turkish girl with curly voluminous black hair, round glasses and a mustard yellow hoodie"
KAAN = "a blonde 16-year-old boy with a mustard knit beanie, red headphones around his neck and a red hoodie"
SCENES = {
    "1_koridor": (f"A dark empty school corridor at night with rows of metal lockers and flickering ceiling lights. "
                  f"Foreground: {ARDA} holds his glowing phone, shocked face lit by the blue screen. Next to him {ZEYNEP} "
                  f"looks worried. Far behind in the shadows {KAAN} watches them suspiciously. One locker door is "
                  f"slightly open with light spilling out."),
    "2_gece_0317": (f"Close-up: {ARDA} sitting up in bed in his dark bedroom at 3 AM, face lit only by the cold blue glow "
                    f"of his phone, eyes wide in shock. A digital clock on the nightstand shows 03:17 in red. "
                    f"Rain on the window, moonlight."),
    "3_saat_kulesi": (f"Inside an old abandoned clock tower at night, a giant stopped clock face glowing in moonlight, "
                      f"dust in the air. {ZEYNEP} and {ARDA} climb the wooden stairs with a flashlight, scared."),
}
os.makedirs("output/flux", exist_ok=True)
ok = 0
for name, scene in SCENES.items():
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(f"{STYLE} {scene}")
           + "?width=768&height=1344&model=flux&nologo=true&seed=1717")
    for attempt in range(4):
        try:
            r = requests.get(url, timeout=240)
            if r.ok and r.headers.get("content-type", "").startswith("image"):
                open(f"output/flux/{name}.jpg", "wb").write(r.content)
                print("OK", name, len(r.content) // 1024, "KB")
                ok += 1
                break
            print("deneme", attempt + 1, name, r.status_code, r.text[:200])
        except requests.RequestException as e:
            print("deneme", attempt + 1, name, str(e)[:200])
        time.sleep(20)
print(ok, "görsel")
