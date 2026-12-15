# PC'de hareketli animasyon kurulumu (RTX 4060 8 GB)

Gerekenler: Windows 10/11, güncel NVIDIA sürücüsü, en az 16 GB RAM, ~60 GB boş disk.

## 1) FramePack — resmi hareketlendirir (ilk kurulacak)

1. https://github.com/lllyasviel/FramePack sayfasında **"Windows one-click package"** bağlantısından
   zip'i indir (CUDA 12.6 + PyTorch 2.6 olan).
2. Zip'i `C:\AI\FramePack` içine çıkar (yolda Türkçe karakter / boşluk olmasın).
3. Önce **`update.bat`**, sonra **`run.bat`** çalıştır.
   İlk açılışta modelleri kendi indirir (~30 GB, bir kere).
4. Tarayıcıda açılan sayfada:
   - Resmi yükle (Gemini'de çizdirdiğin sahne).
   - Prompt (İngilizce, kısa): `The boy slowly turns his head toward the door, scared, breathing heavily, subtle camera push-in`
   - Video uzunluğu: 5 sn. **"GPU Inference Preserved Memory"**: 6 yap (8 GB kart için).
   - Generate. 4060'ta 5 sn'lik klip ≈ 5–10 dk.
5. Çıkan mp4'ler `outputs` klasöründe.

## 2) ComfyUI — kareleri kendin çiz (Gemini'ye gerek kalmaz)

1. https://www.comfy.org/download → **ComfyUI Desktop (Windows, NVIDIA)** kur, klasör olarak `C:\AI\ComfyUI` seç.
2. Açılınca **Workflow → Browse Templates → "SDXL"** (veya "Flux Schnell") şablonunu aç;
   eksik modeli sorarsa **Download** de.
3. Çözünürlük: **768 x 1344** (dikey, Shorts).
4. Prompt kalıbı (karakterler her sahnede aynı kalsın diye tarifleri sabit tut):
   `cinematic 3D animated film still, Pixar style, night school corridor, a 15-year-old boy with messy black hair and a grey hoodie holding a glowing phone, scared expression, volumetric light, vertical composition`

## 3) Akış

senaryo + ses (bizim sistem) → her sahne için 1 kare (ComfyUI/Gemini) →
FramePack ile 5 sn klip → bizim render altyazı + ses + müzik ekleyip yükler.
45 sn'lik video ≈ 7–8 klip ≈ 40–60 dk PC süresi.

Sorun çıkarsa (kırmızı hata, "CUDA out of memory") ekran görüntüsünü at.
