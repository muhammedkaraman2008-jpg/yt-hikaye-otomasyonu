"""Seri kurgusu (bir kez) ve her part için sahne sahne senaryo üretimi."""
import json
import os

from . import gemini

STATE = "state/series.json"

BIBLE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "series_title": {"type": "STRING"},
        "logline": {"type": "STRING"},
        "characters": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "name": {"type": "STRING"},
            "role": {"type": "STRING"},
            "look_en": {"type": "STRING", "description": "Very specific visual description in English for an illustrator: age, hair, face, clothing with colors. Must stay identical in every image."}},
            "required": ["name", "role", "look_en"]}},
        "arc": {"type": "ARRAY", "items": {"type": "STRING"},
                "description": "One sentence per part describing what happens, in order."},
    },
    "required": ["series_title", "logline", "characters", "arc"],
}

PART_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "hook_caption": {"type": "STRING"},
        "scenes": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "narration": {"type": "STRING"},
            "caption": {"type": "STRING"},
            "characters": {"type": "ARRAY", "items": {"type": "STRING"}},
            "image_prompt_en": {"type": "STRING"}},
            "required": ["narration", "caption", "characters", "image_prompt_en"]}},
        "summary": {"type": "STRING"},
        "yt_title": {"type": "STRING"},
        "yt_description": {"type": "STRING"},
        "yt_tags": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["hook_caption", "scenes", "summary", "yt_title", "yt_description", "yt_tags"],
}


def load_state():
    if os.path.exists(STATE):
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    return None


def save_state(state):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def new_series(cfg):
    s = cfg["series"]
    prompt = f"""Sen viral YouTube Shorts hikâye serileri yazan bir senaristsin.
{s['language']} dilinde, {s['total_parts']} parttan oluşan, her partı ~{s['part_seconds']} saniyelik
dikey çizgi film videosu olacak bir seri kurgula.
Tür: {s['genre']}. {('Ana fikir: ' + s['premise']) if s['premise'] else 'Ana fikri sen bul: günlük hayattan, herkesin kendini bulabileceği, merak uyandıran bir olay.'}
Kurallar: en fazla 3 ana karakter; her part bir merak boşluğuyla (cliffhanger) bitsin;
izleyici bir sonraki partı izlemeden duramasın; şiddet/korku sahneleri hafif, aile dostu olsun.
"arc" dizisi tam olarak {s['total_parts']} eleman içersin. "look_en" alanı İngilizce olsun."""
    bible = gemini.text_json(cfg["models"]["text"], prompt, BIBLE_SCHEMA)
    state = {"bible": bible, "next_part": 1, "parts": []}
    save_state(state)
    return state


def write_part(cfg, state):
    s = cfg["series"]
    n = state["next_part"]
    bible = state["bible"]
    prev = "\n".join(f"Part {p['n']}: {p['summary']}" for p in state["parts"][-6:]) or "(ilk part)"
    beat = bible["arc"][n - 1] if n - 1 < len(bible["arc"]) else "Seriyi tatmin edici şekilde bitir."
    chars = "\n".join(f"- {c['name']} ({c['role']})" for c in bible["characters"])
    words = int(s["part_seconds"] * 2.4)
    prompt = f"""Seri: {bible['series_title']} — {bible['logline']}
Karakterler:
{chars}
Önceki partlar:
{prev}

Şimdi PART {n} / {s['total_parts']} senaryosunu yaz. Bu partta olacak: {beat}

Kurallar:
- {s['language']}, toplam anlatım ~{words} kelime, tam {s['scenes_per_part']} sahne.
- İlk sahne ilk 2 saniyede merak uyandırsın (n>1 ise çok kısa "geçen partta" hatırlatmasıyla başla).
- Anlatım birinci tekil şahıs ya da sıcak bir anlatıcı ağzından, kısa ve vurucu cümleler.
- "caption": o sahnenin ekranda çıkacak 2-4 kelimelik BÜYÜK HARF vurucu yazısı.
- "characters": sahnede görünen karakter adları (yukarıdaki listeden, yoksa boş dizi).
- "image_prompt_en": sahnenin İngilizce görsel tarifi (mekân, karakterin duygusu/pozu, nesneler). Yazı/harf içermesin.
- Son sahne güçlü bir cliffhanger + "Part {n + 1} geliyor" çağrısı olsun{' (son part ise seriyi bağla ve kanala abone olmaya çağır)' if n >= s['total_parts'] else ''}.
- "hook_caption": videonun ilk saniyesinde çıkacak 2-4 kelimelik merak yazısı.
- "yt_title": '{bible['series_title']} | Part {n}' formatına yakın, merak uyandıran, 70 karakteri aşmayan başlık, #shorts ile.
- "summary": bu partta olanların 1-2 cümlelik özeti (sonraki partlar için hafıza)."""
    part = gemini.text_json(cfg["models"]["text"], prompt, PART_SCHEMA)
    part["n"] = n
    return part
