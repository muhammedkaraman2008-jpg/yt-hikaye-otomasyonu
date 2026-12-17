"""Seri kurgusu (bir kez) ve her part için sahne sahne senaryo üretimi."""
import json
import os

from . import cartoon, gemini

STATE = "state/series.json"


def _enum(values, desc=""):
    d = {"type": "STRING", "enum": list(values)}
    if desc:
        d["description"] = desc
    return d


BIBLE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "series_title": {"type": "STRING", "description": "Kısa, akılda kalıcı seri adı (1-3 kelime)"},
        "logline": {"type": "STRING"},
        "characters": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "name": {"type": "STRING"},
            "role": {"type": "STRING"},
            "skin": _enum(cartoon.SKINS),
            "hair_style": _enum(cartoon.HAIR_STYLES),
            "hair_color": _enum(cartoon.HAIR_COLORS),
            "top_color": _enum(cartoon.TOP_COLORS, "Her karakterde FARKLI olsun"),
            "accessory": _enum(cartoon.ACCESSORIES)},
            "required": ["name", "role", "skin", "hair_style", "hair_color", "top_color", "accessory"]}},
        "arc": {"type": "ARRAY", "items": {"type": "STRING"},
                "description": "Her part için bir cümle: o partta ne oluyor ve hangi merak sorusuyla bitiyor."},
    },
    "required": ["series_title", "logline", "characters", "arc"],
}

SCENE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "narration": {"type": "STRING"},
        "caption": {"type": "STRING"},
        "shot": _enum(["wide", "closeup", "object"],
                      "wide: mekân + 1-2 karakter; closeup: tek karakter yakın plan (duygu anı); object: nesne tam ekran"),
        "setting": _enum(cartoon.SETTINGS),
        "night": {"type": "BOOLEAN"},
        "characters": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "name": {"type": "STRING"},
            "emotion": _enum(cartoon.EMOTIONS),
            "pose": _enum(cartoon.POSES)},
            "required": ["name", "emotion", "pose"]}},
        "object": {"type": "OBJECT", "properties": {
            "type": _enum(cartoon.OBJECTS),
            "text": {"type": "STRING", "description": "telefon mesajı / not yazısı / kat numarası / foto altı"},
            "sender": {"type": "STRING", "description": "telefon mesajını gönderen"},
            "time": {"type": "STRING", "description": "saat (ör. 03:17)"}},
            "required": ["type"]},
        "effect": _enum(cartoon.EFFECTS, "şok anlarında shake veya flash_red"),
    },
    "required": ["narration", "caption", "shot", "setting", "night", "characters", "object", "effect"],
}

PART_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "hook_caption": {"type": "STRING"},
        "scenes": {"type": "ARRAY", "items": SCENE_SCHEMA},
        "summary": {"type": "STRING"},
        "yt_title": {"type": "STRING"},
        "yt_description": {"type": "STRING"},
        "yt_tags": {"type": "ARRAY", "items": {"type": "STRING"}},
        "viewer_question": {"type": "STRING"},
    },
    "required": ["hook_caption", "scenes", "summary", "yt_title", "yt_description", "yt_tags", "viewer_question"],
}


def next_season(cfg):
    """Sıradaki sezonun hazır dosyası (config: series.next_season) varsa içeriği."""
    path = cfg["series"].get("next_season")
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return None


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
{s['language']} dilinde, {s['total_parts']} parttan oluşan, her partı ~{s['part_seconds']} saniyelik dikey
çizgi film olacak bir seri kurgula. Seri, UZUN BİR FİLMİN PARÇALARA BÖLÜNMÜŞ HALİ gibi hissettirmeli:
tek bir büyük gizem, her part bir öncekinin bittiği yerden devam ediyor.
Tür: {s['genre']}.
{('Ana fikir: ' + s['premise']) if s['premise'] else 'Ana fikri sen bul: Türkiye’de günlük hayatta geçen, herkesin kendini koyabileceği, tek cümlede merak uyandıran özgün bir olay.'}
Kurallar:
- En fazla 3 ana karakter, Türkçe isimler. Görünüşleri birbirinden çok farklı olsun.
- Her part yeni bir ipucu/olay versin ve bir cliffhanger ile bitsin; 10., 20. ve son partta büyük ters köşeler olsun.
- Aile dostu: kan/şiddet yok, gerilim ve gizem var.
- "arc" dizisi tam olarak {s['total_parts']} eleman içersin."""
    bible = gemini.text_json(cfg["models"]["text"], prompt, BIBLE_SCHEMA)
    state = {"bible": bible, "next_part": 1, "parts": []}
    save_state(state)
    return state


def write_part(cfg, state):
    s = cfg["series"]
    n = state["next_part"]
    bible = state["bible"]
    prev = "\n".join(f"Part {p['n']}: {p['summary']}" for p in state["parts"][-8:]) or "(ilk part)"
    beat = bible["arc"][n - 1] if n - 1 < len(bible["arc"]) else "Seriyi tatmin edici şekilde bitir."
    chars = "\n".join(f"- {c['name']}: {c['role']}" for c in bible["characters"])
    words = int(s["part_seconds"] * 1.8)
    last = n >= s["total_parts"]
    nxt = next_season(cfg)
    announce = (f' EN SON CÜMLE yeni seriyi duyursun, tam olarak: "Yarın yeni bir hikâye başlıyor: {nxt["series_title"]}."'
                if nxt else "")
    prompt = f"""Seri: "{bible['series_title']}" — {bible['logline']}
Karakterler:
{chars}
Şimdiye kadar:
{prev}

PART {n}/{s['total_parts']} senaryosunu yaz. Bu partta olacak: {beat}

KURALLAR
- {s['language']}, toplam anlatım ~{words} kelime, tam {s['scenes_per_part']} sahne. Sahne başına 1-2 kısa cümle.
- Anlatım: ana karakterin ağzından, birinci tekil şahıs, konuşur gibi, kısa ve vurucu.
- SAHNE 1 = HOOK (EN ÖNEMLİ KURAL): izleyicilerin çoğu ilk 2 saniyede kaydırıp geçiyor.
  İlk cümle EN FAZLA 8 KELİME, olayın tam ortasından, şok edici ya da garip bir anla başlasın
  (ör. "Telefonum yine 03:17'de titredi." / "Mesajda adım yazıyordu."). Giriş, selam, açıklama, özet YOK.
  {'Part 1 ise direkt olayın en garip anıyla başla.' if n == 1 else 'Önceki partı ÖZETLEME ama İZLEYİCİ SERİYİ BİLMİYOR: hook cümlesi cliffhangerın devamındaki ilk şok an olsun ve serinin ana fikrini de taşısın (ör. "03:17 mesajı bu kez Zeynep için geldi."). 2. cümle, seriyi hiç görmemiş birinin anlayacağı tek cümlelik bağlam versin (kim, hangi gizem).'}
- TEK BAŞINA ANLAŞILIR OLMALI: Shorts izleyicilerinin çoğu bu seriyi ilk kez görüyor. Karakter adını ilk geçişte
  kısaca tanıt ("en yakın arkadaşım Zeynep", "şüpheli sınıf arkadaşım Kaan"). Önceki partlara "hatırlarsınız" diye atıf yapma.
- Tempo hızlı: dolgu cümlesi yok, her cümle yeni bilgi versin. Toplam kelime sınırını AŞMA (kısa video sonuna kadar izlenir).
- Ortada en az bir yeni ipucu ve bir "ters köşe" cümlesi olsun.
- SON SAHNE: {'BU SERİNİN FİNALİ: seriyi bağla, son büyük sırrı aç, tatmin edici bitir.' + announce if last else f'cümle yarıda kesilir gibi güçlü bir cliffhanger ile bitir ("Part {n + 1} geliyor" deme; ekranda zaten yazıyor).'}
- "caption": sahnenin ekranda çıkacak 2-4 kelimelik vurucu yazısı (anlatımı tekrar etme, özetle).
- Görsel seçimler: karakter isimleri sadece yukarıdaki listeden. En az 2 "object" sahnesi
  (telefon mesajı, saat, not, kapı, foto, asansör düğmeleri, soru işareti) ve en az 1 "closeup" olsun.
  Duyguyu anlatımla uyumlu seç. Gece geçen sahnelerde night=true.
  Object sahnesinde characters boş dizi olsun. object kullanılmayan sahnede object.type="none".
- "hook_caption": ilk saniyede çıkacak 2-4 kelimelik ŞOK/merak yazısı (ör. "KENDİ NUMARAMDAN MESAJ").
- "yt_title": merak uyandıran başlık + " | {bible['series_title']} Part {n}" , 70 karakteri aşmasın.{' Bu FİNAL partı: başlıkta "FİNAL" kelimesi geçsin.' if last else ''}
- "yt_description": izleyiciyi yakalayan 2 cümlelik merak açıklaması (spoiler verme, hashtag ve link yazma).
- "yt_tags": bu partın konusuna özel 8-12 Türkçe arama kelimesi (ör. "gizemli mesaj", "okul hikayesi"); tekrar etme.
- "viewer_question": izleyiciyi yorum yazmaya çağıran, partın cliffhanger'ına bağlı EN FAZLA 6 KELİMELİK tahmin sorusu
  (ör. "Sence mesajı kim gönderdi?", "Sen olsan kapıyı açar mıydın?"). Cevabı tek kelimeyle yazılabilsin.
- "yt_title": somut bir nesne/olay/şok içersin ("Şehir Kararıyor!" gibi belirsiz değil, "Şaltere Dokundum, Bütün Şehir Karardı" gibi).
- "summary": bu partta olanların 1-2 cümlelik özeti (sonraki partlar için hafıza)."""
    part = gemini.text_json(cfg["models"]["text"], prompt, PART_SCHEMA)
    part["n"] = n
    return part
