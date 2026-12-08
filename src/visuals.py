"""Karakter referans görselleri (seri başına bir kez) ve sahne görselleri."""
import os
import re

from . import gemini

CHAR_DIR = "state/characters"


def slug(name):
    tr = str.maketrans("çğıöşüÇĞİÖŞÜ ", "cgiosuCGIOSU_")
    return re.sub(r"[^A-Za-z0-9_]", "", name.translate(tr)).lower() or "char"


def ensure_characters(cfg, bible):
    os.makedirs(CHAR_DIR, exist_ok=True)
    paths = {}
    for c in bible["characters"]:
        p = os.path.join(CHAR_DIR, slug(c["name"]) + ".png")
        if not os.path.exists(p):
            prompt = (f"Character reference sheet, single full-body front view of one character "
                      f"standing on a plain light background. {c['look_en']}. {cfg['style']}")
            gemini.image(cfg["models"]["image"], prompt, p)
        paths[c["name"]] = p
    return paths


def scene_image(cfg, scene, char_paths, out_path):
    refs = [char_paths[n] for n in scene.get("characters", []) if n in char_paths][:3]
    keep = ""
    if refs:
        keep = ("Use the attached reference image(s) for the character(s): keep face, hair, "
                "body shape and clothing exactly the same. ")
    prompt = f"{keep}Scene: {scene['image_prompt_en']}. {cfg['style']}"
    return gemini.image(cfg["models"]["image"], prompt, out_path, ref_images=refs)
