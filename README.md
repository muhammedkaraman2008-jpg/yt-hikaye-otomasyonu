# YT Hikâye Otomasyonu

Part part ilerleyen, 2D çizgi film tarzında Türkçe hikâye Shorts'ları üretir ve YouTube'a yükler.

**Akış (her çalıştırmada bir part):**
1. Seri yoksa Gemini serinin kurgusunu yazar (karakterler, 30 partlık olay örgüsü) → `state/series.json`
2. Karakter referans görselleri bir kez çizilir → `state/characters/` (her sahnede aynı karakter)
3. Sıradaki partın senaryosu yazılır: önceki partların özetiyle devam eder, sonunda cliffhanger
4. Her sahne için görsel + Türkçe seslendirme (Gemini)
5. ffmpeg kurgu: hafif zoom, sese göre süre, büyük renkli başlık yazısı, altyazı, PART rozeti, müzik
6. YouTube'a yükleme (başlık/açıklama/etiketler otomatik)
7. Seri hafızası repoya geri kaydedilir

## Kurulum
1. **Gemini anahtarı:** https://aistudio.google.com/apikey → GitHub Secret `GEMINI_API_KEY`
2. **YouTube izni:** Google Cloud Console → yeni proje → "YouTube Data API v3"ü etkinleştir →
   OAuth consent screen (External, kendini test kullanıcısı ekle, sonra **Publish app**, yoksa token 7 günde düşer) →
   Credentials → OAuth client ID → *Desktop app* → JSON'u `client_secret.json` olarak indir →
   bilgisayarında `pip install requests && python get_refresh_token.py` →
   çıkan `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` değerlerini GitHub Secrets'a ekle.
3. (İsteğe bağlı) telifsiz bir müziği `assets/music.mp3` olarak ekle.
4. GitHub → Actions → "Otomatik part üret ve yükle" → **Run workflow** ile ilk denemeyi yap.
   Sonrasında her gün kendisi çalışır; videolar 12:00, 16:00 ve 20:00'de (TR) yayına girer.

## Ayarlar
`config.yaml`: tür, ana fikir, part süresi, sahne sayısı, ses, stil, gizlilik (ilk denemelerde `unlisted` önerilir).

## Yerel çalıştırma
```
pip install -r requirements.txt
python main.py --demo        # API'siz kurgu testi
python main.py --no-upload   # gerçek part üret, yükleme yapma
```

Not: YouTube API günlük kotası (10.000 birim) bir yükleme başına ~1.600 birim harcar → günde en fazla ~6 yükleme.
