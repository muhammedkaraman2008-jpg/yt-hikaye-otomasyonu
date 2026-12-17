"""Kanal optimizasyonu (bir kerelik): anahtar kelimeler, kanal açıklaması, fragman, zayıf partların başlıkları.

Kullanıcı onayıyla (2026-12-15) çalıştırıldı. Tekrar çalıştırmak zararsızdır (aynı değerleri yazar).
"""
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.youtube import _access_token  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"

DESCRIPTION = """Her part bir sırla biter. 🌙

Sıradaki Part'ta gizem ve gerilim hikâyelerini animasyonla, part part anlatıyoruz. Her videonun sonunda bir soru kalıyor: cevabı sıradaki partta, tahminin yorumlarda 👇

📺 Şu an yayında: 03:17 Mesajları
🆕 Yakında yeni sezon: Okulda Kimse Yok
🕓 Her gün 3 yeni part: 17:00 · 19:00 · 21:00
▶️ Her videonun açıklamasında Part 1 linki var, seriyi baştan izle
🔔 Abone ol, hiçbir partı kaçırma

Tüm hikâyeler ve karakterler kurgudur."""

KEYWORDS = ('gizem "gizemli hikaye" "korku hikayesi" "animasyon hikaye" "türkçe hikaye" gerilim "kısa dizi" '
            '"okul gizemi" "part part hikaye" "sıradaki part" "03:17 mesajları" "okulda kimse yok" "gizemli mesaj"')

TRAILER = "MGlCcEmPa5E"  # 03:17 Mesajları Part 1

TITLES = {
    "ny4hv14TDKI": "20 Yıllık Yıllıkta Benim Fotoğrafım Vardı | 03:17 Mesajları Part 2",
    "NDd2Pm7ZQ74": "Günlükteki Yazı Benim Değildi… | 03:17 Mesajları Part 8",
    "5P_C4uMdJ9U": "Müdürün Kasasında Zeynep'in Ses Kaydı! | 03:17 Mesajları Part 10",
    "rq5iSVzNJzM": "Şaltere Dokundum, Bütün Şehir Karardı | 03:17 Mesajları Part 14",
    "2V5TEpGpGy8": "Asansörde Olmayan Bir Düğme Vardı | 03:17 Mesajları Part 17",
    "uJf0I_IVvbk": "Çocukluk Anılarım Sahte Çıktı | 03:17 Mesajları Part 22",
}


def main():
    tok = _access_token()
    h = {"Authorization": f"Bearer {tok}"}
    ch = requests.get(f"{API}/channels", params={"part": "brandingSettings", "mine": "true"}, headers=h,
                      timeout=30).json()["items"][0]
    bs = ch["brandingSettings"]
    bs.setdefault("channel", {})
    bs["channel"].update(description=DESCRIPTION, keywords=KEYWORDS, unsubscribedTrailer=TRAILER)
    bs["channel"].setdefault("country", "TR")
    bs["channel"].setdefault("defaultLanguage", "tr")
    r = requests.put(f"{API}/channels", params={"part": "brandingSettings"}, headers=h,
                     json={"id": ch["id"], "brandingSettings": {"channel": bs["channel"]}}, timeout=30)
    print("Kanal ayarları:", r.status_code, "" if r.ok else r.text[:400])

    for vid, title in TITLES.items():
        v = requests.get(f"{API}/videos", params={"part": "snippet", "id": vid}, headers=h, timeout=30).json()["items"]
        if not v:
            print(vid, "bulunamadı")
            continue
        sn = v[0]["snippet"]
        old = sn["title"]
        body = {"id": vid, "snippet": {"title": title[:100], "description": sn.get("description", ""),
                                       "tags": sn.get("tags", []), "categoryId": sn["categoryId"],
                                       "defaultLanguage": sn.get("defaultLanguage", "tr")}}
        r = requests.put(f"{API}/videos", params={"part": "snippet"}, headers=h, json=body, timeout=30)
        print(f"{old!r} → {title!r}:", r.status_code, "" if r.ok else r.text[:300])


if __name__ == "__main__":
    main()
