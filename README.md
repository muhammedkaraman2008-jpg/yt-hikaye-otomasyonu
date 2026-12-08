# Sıradaki Part: YT Hikâye Otomasyonu

Part part ilerleyen, kodla çizilmiş 2D çizgi film tarzında Türkçe gizem hikâyesi Shorts'ları üretir ve
YouTube'a yükler. Tamamen GitHub Actions'ta çalışır, bilgisayarın açık olması gerekmez.

**Akış (her çalıştırmada bir part):**
1. YouTube izni en başta kontrol edilir (bozuksa Gemini kotası harcanmadan durur).
2. Seri yoksa Gemini serinin kurgusunu yazar: karakterler, 30 partlık olay örgüsü → `state/series.json`.
3. Sıradaki partın senaryosu yazılır: önceki partların özetiyle devam eder, sonunda cliffhanger.
4. Sahneler vektörle çizilir (`src/cartoon.py`): aynı karakterler, aynı görünüş, göz kırpma, konuşan ağız.
5. Seslendirme tek Gemini isteğiyle yapılır ve sahnelere bölünür (olmazsa sahne sahne).
6. Kurgu (`src/render.py`): ilk 1,5 sn kapak (seri adı + PART), yazılar, altyazı, ortada
   "Abone ol" hatırlatması, kapanış kartı, kodla üretilen ses efektleri ve müzik (`src/sfx.py`).
7. Kalite kontrolü (`src/qa.py`): ses yazıya dökülüp senaryoyla karşılaştırılır; tutmazsa yüklenmez.
8. YouTube'a yükleme (`src/youtube.py`): açıklama seri linkleri ve etiketlerle (`src/meta.py`),
   public ise tam 12:00 / 16:00 / 20:00'de (TR) yayına girecek şekilde zamanlanır.
9. Seri hafızası depoya geri kaydedilir. Seri 30 partta bitince yeni seri kendiliğinden başlar.

## Gerekli GitHub Secrets
`GEMINI_API_KEY`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`

YouTube izni: Google Cloud projesi → YouTube Data API v3 → Google Auth Platform (External, **In production**) →
Web application client (redirect: `https://developers.google.com/oauthplayground`) →
OAuth Playground'da kendi client bilgileriyle `youtube.upload` izni → refresh token.
Ana sayfa / gizlilik sayfası `docs/` klasöründen GitHub Pages ile yayınlanır.

## Elle çalıştırma
GitHub → Actions → "Otomatik part üret ve yükle" → **Run workflow**.
"Sadece YouTube iznini kontrol et" işaretlenirse video üretmeden izni dener.

## Ayarlar (`config.yaml`)
Tür, ana fikir, part süresi, sahne sayısı, ses ve konuşma hızı, renkler, gizlilik, yayın saatleri.

## Kanal görselleri
`kanal/`: profil resmi, banner, filigran ve kanal metinleri (`python kanal/marka.py` ile yeniden çizilir).

## Yerel çalıştırma
```
pip install -r requirements.txt
python main.py --no-upload   # gerçek part üret, yükleme yapma
```

Notlar: YouTube API günlük kotası 10.000 birim, bir yükleme ~1.600 birim (günde 3 yükleme rahat).
Depo public olduğu için GitHub Actions süresi sınırsızdır; anahtarlar Secrets'ta gizli kalır.
