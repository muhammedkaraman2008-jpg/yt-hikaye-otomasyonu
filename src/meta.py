"""YouTube açıklaması ve etiketleri: yapay zekânın yazdığı kısma serinin linklerini ve sabit bilgileri ekler."""
import re

BASE_TAGS = ["sıradaki part", "hikaye", "türkçe hikaye", "gizem", "gerilim", "part part hikaye",
             "animasyon hikaye", "shorts hikaye", "gizemli hikaye", "dizi", "shorts"]


def _slug(s):
    s = s.replace("İ", "i").replace("I", "ı").lower()
    tr = str.maketrans("çğıöşü", "cgiosu")
    return re.sub(r"[^a-z0-9]", "", s.translate(tr))


def build(cfg, state, part, n):
    """(açıklama, etiketler) döner."""
    series = state["bible"]["series_title"]
    channel = cfg.get("youtube", {}).get("channel_name", "Sıradaki Part")
    hours = cfg.get("youtube", {}).get("publish_hours_tr") or []
    done = {p["n"]: p.get("youtube_id") for p in state.get("parts", [])}

    lines = []
    q = part.get("viewer_question", "").strip()
    if q:
        lines.append(f"{q} 👇 Tahminini yorumlara yaz!")
    lines += [part.get("yt_description", "").strip(), ""]
    if state.get("playlist_id"):
        lines.append(f"📺 Tüm partlar sırayla: https://www.youtube.com/playlist?list={state['playlist_id']}")
    if n > 1 and done.get(1):
        lines.append(f"▶️ Seriyi baştan izle (Part 1): https://youtube.com/shorts/{done[1]}")
    if n > 2 and done.get(n - 1):
        lines.append(f"⏮️ Önceki part (Part {n - 1}): https://youtube.com/shorts/{done[n - 1]}")
    if part.get("last"):
        lines.append(f"🏁 {series} serisinin FİNAL partı! İzlediğin için teşekkürler.")
        if part.get("next_series"):
            lines.append(f"🆕 Yeni seri: {part['next_series']}, {part.get('next_when', 'çok yakında').lower()} başlıyor!")
        else:
            lines.append("🆕 Yeni seri çok yakında.")
    else:
        lines.append(f"⏭️ Part {n + 1} sıradaki yayında!")
    lines.append("")
    when = ", ".join(f"{h:02d}:00" for h in hours)
    lines.append(f"🔔 {channel}: her gün yeni part" + (f" ({when})" if when else "") + ". Abone ol, kaçırma!")
    lines.append("Tüm hikâyeler ve karakterler kurgudur.")
    lines.append("")
    lines.append(f"#shorts #hikaye #gizem #{_slug(series)} #part{n}")
    desc = "\n".join(lines)

    tags, seen = [], set()
    for t in [series, f"{series} part {n}"] + list(part.get("yt_tags", [])) + BASE_TAGS:
        t = t.strip().lstrip("#")
        k = t.lower()
        if t and k not in seen and len(",".join(tags + [t])) <= 450:  # YouTube: etiketler toplam ~500 karakter
            seen.add(k)
            tags.append(t)
    return desc, tags
