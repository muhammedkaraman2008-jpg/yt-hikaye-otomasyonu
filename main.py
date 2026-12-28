"""Bir sonraki partı üret (ve isteğe bağlı yükle).

Kullanım:
  python main.py                 # yeni part üret + yükle (config'te upload: true ise)
  python main.py --no-upload     # sadece mp4 üret
  python main.py --demo          # API kullanmadan, kurgu motorunu test görselleriyle dener
"""
import argparse
import json
import os
import shutil
import sys

import yaml

from src import cartoon, gemini, meta, render, story


def load_cfg():
    with open("config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    return cfg


def produce(cfg, upload):
    if upload and cfg["youtube"]["upload"]:
        # YouTube izni bozuksa Gemini kotasını boşa harcamadan en başta dur
        from src import youtube
        tok = youtube._access_token()
        want = cfg["youtube"].get("channel_id")
        if want:
            ch = youtube.my_channel(tok)
            bad = None
            if ch is None:
                bad = "token'ın kanalı doğrulanamıyor (izin eksik)"
            elif ch[0] != want:
                bad = f"token '{ch[1]}' kanalına ait, Sıradaki Part'a değil"
            if bad:
                # Yanlış kanala yüklemek yerine video yine üretilir; elle paylaşılır
                print(f"UYARI: {bad}. Video üretilecek ama YÜKLENMEYECEK (bilgiler.txt ile elle paylaş).")
                if os.environ.get("ONLY_CHECK"):
                    raise SystemExit("Kontrol: token yanlış kanala ait / doğrulanamadı.")
                upload = False
            else:
                print(f"Kanal: {ch[1]} ✓")
    if upload and cfg["youtube"]["upload"]:
        print("YouTube izni: tamam" + (" (oynatma listesi izni de var)" if youtube.can_manage(tok)
                                       else " (sadece yükleme; oynatma listesi atlanacak)"))
        if os.environ.get("ONLY_CHECK"):
            import requests
            r = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
                             headers={"x-goog-api-key": os.environ.get("GEMINI_API_KEY", "")}, timeout=30)
            if r.status_code != 200:
                raise SystemExit(f"Gemini anahtarı çalışmıyor (HTTP {r.status_code})")
            print("Gemini anahtarı: tamam")
            return
    state = story.load_state() or story.new_series(cfg)
    if state["next_part"] > state["bible"].get("total_parts", cfg["series"]["total_parts"]):
        if not cfg["series"].get("auto_new_series", True):
            # Yeni seri yeni formatla başlayacak: format hazırlanana kadar eski formatla seri açma
            raise SystemExit("Seri bitti. Yeni seri otomatik BAŞLATILMADI (config: auto_new_series: false). "
                             "Yeni format hazır olunca açılacak.")
        if not story.next_season(cfg, state["bible"]["series_title"]):
            # Hazır sezon dosyası yoksa eski formatla rastgele seri açılmasın: yeni sezon hazırlanana kadar dur
            raise SystemExit("Seri bitti. Hazır yeni sezon yok (config: next_season); yeni seri BAŞLATILMADI.")
        print("Seri bitti, yeni seri başlatılıyor.")
        os.makedirs("state/archive", exist_ok=True)
        prev = state
        shutil.move(story.STATE, f"state/archive/series_{len(os.listdir('state/archive')) + 1}.json")
        state = story.new_series(cfg, prev)

    bible = state["bible"]
    print(f"Seri: {bible['series_title']}  |  Part {state['next_part']}")
    n = state["next_part"]
    work = f"output/part_{n:03d}"
    if os.environ.get("REUSE_SCRIPT") and os.path.exists(f"{work}/script.json"):
        with open(f"{work}/script.json", encoding="utf-8") as f:
            part = json.load(f)
    else:
        part = story.write_part(cfg, state)
    os.makedirs(work, exist_ok=True)
    with open(f"{work}/script.json", "w", encoding="utf-8") as f:
        json.dump(part, f, ensure_ascii=False, indent=2)
    if os.environ.get("ONLY_SCRIPT"):
        print(json.dumps(part, ensure_ascii=False, indent=2))
        return

    cast = {c["name"]: c for c in bible["characters"]}
    v3 = bible.get("art") == "v3"   # hazır sezon: hareketli çizim (src/anim.py)
    part["last"] = n >= bible.get("total_parts", cfg["series"]["total_parts"])
    part["series_title"] = bible["series_title"]
    if part["last"]:
        nxt = story.next_season(cfg, bible["series_title"])
        if nxt:
            first = (cfg["youtube"].get("publish_hours_tr") or [17])[0]
            part["next_series"] = nxt["series_title"]
            part["next_when"] = f"Yarın {first:02d}:00"
        if "fi̇nal" not in part["yt_title"].lower() and "final" not in part["yt_title"].lower():
            t = part["yt_title"].replace(f"Part {n}", f"Part {n} FİNAL")
            part["yt_title"] = t if t != part["yt_title"] else part["yt_title"] + " | FİNAL"
        part["yt_title"] = part["yt_title"][:100]
    layers = []
    for i, sc in enumerate(part["scenes"]):
        print(f"  sahne {i + 1}/{len(part['scenes'])}: {sc['shot']} / {sc['setting']} / {sc['caption']}")
        if not v3:
            layers.append(cartoon.scene_variants(sc, cast, work, i))
    part["layers"] = layers

    # Seslendirme + kurgu + kalite kontrolü. Ses modeli bazen metinde olmayan sözler ekler;
    # kontrol geçmezse ses yeniden alınır (iki kez tek istek, son çare sahne sahne), en fazla 3 deneme.
    from src import qa
    texts = [sc["narration"] for sc in part["scenes"]]
    wavs = [f"{work}/scene_{i:02d}.wav" for i in range(len(texts))]
    spd = cfg["voice"].get("syllables_per_sec")
    for attempt in range(3):
        ok = False
        if attempt < 2:  # tek istek: bütün sahneler aynı ses tonunda (ayrı isteklerde ses kalınlaşıp incelebiliyor)
            try:
                ok = gemini.tts_part(cfg["models"]["tts"], texts, cfg["voice"]["name"], wavs, spd)
            except gemini.GeminiError:
                raise  # tüm ses modelleri uzun süre meşgul: sahne sahne denemek de boşa kota yakar
            except RuntimeError as e:
                print("  tek parça seslendirme başarısız:", str(e)[:200])
        print("  seslendirme:", "tek istekte yapıldı" if ok else "sahne sahne yapılıyor")
        if not ok:
            for t, w in zip(texts, wavs):
                gemini.tts(cfg["models"]["tts"], t, cfg["voice"]["name"], w, syll_per_sec=spd, spoken=t)

        if not part.get("cover_png"):  # kapak videonun ilk karesine de gömülür (Shorts akışı kapak olarak kare seçer)
            try:
                from src import thumb
                part["cover_png"] = thumb.make(bible, n, part["yt_title"], f"{work}/kapak.png")
            except Exception as e:
                print("Kapak çizilemedi:", str(e)[:200])
        if v3:
            from src import anim
            mp4 = anim.render_part(cfg, part, bible, work, f"{work}/part_{n:03d}.mp4")
        else:
            mp4 = render.render(cfg, part, work, f"{work}/part_{n:03d}.mp4")
        print("Video hazır:", mp4)

        ok, ratio, extra = qa.check(cfg, part, mp4, work)
        print(f"Kalite kontrolü: benzerlik {ratio:.2f}" + (f", fazla okunan: {extra}" if extra else ""))
        if ok:
            break
        print(f"  kalite kontrolü geçilemedi, ses yeniden alınıyor (deneme {attempt + 2}/3)")
    else:
        raise SystemExit("Kalite kontrolü 3 denemede de geçilemedi; video YÜKLENMEDİ. Ayrıntı: " + f"{work}/qa.txt")

    # Elle paylaşım için başlık / açıklama / etiketler videonun yanına yazılır
    desc, tags = meta.build(cfg, state, part, n)
    with open(f"{work}/bilgiler.txt", "w", encoding="utf-8") as f:
        f.write(f"BAŞLIK:\n{part['yt_title']}\n\nAÇIKLAMA:\n{desc}\n\nETİKETLER:\n{', '.join(tags)}\n")
    print(f"Paylaşım bilgileri: {work}/bilgiler.txt")
    try:  # elle paylaşım paketi için de aynı kapak
        from src import thumb
        thumb.make(bible, n, part["yt_title"], f"{work}/kapak.png")
    except Exception as e:
        print("Kapak çizilemedi:", str(e)[:200])

    if upload and cfg["youtube"]["upload"]:
        from src import youtube
        tok = youtube._access_token()
        want = cfg["youtube"].get("channel_id")
        if want:
            ch = youtube.my_channel(tok)
            bad = None
            if ch is None:
                bad = "token'ın kanalı doğrulanamıyor (izin eksik)"
            elif ch[0] != want:
                bad = f"token '{ch[1]}' kanalına ait, Sıradaki Part'a değil"
            if bad:
                # Yanlış kanala yüklemek yerine video yine üretilir; elle paylaşılır
                print(f"UYARI: {bad}. Video üretilecek ama YÜKLENMEYECEK (bilgiler.txt ile elle paylaş).")
                if os.environ.get("ONLY_CHECK"):
                    raise SystemExit("Kontrol: token yanlış kanala ait / doğrulanamadı.")
                upload = False
            else:
                print(f"Kanal: {ch[1]} ✓")
        manage = youtube.can_manage(tok)
        if manage and not state.get("playlist_id"):
            try:  # serinin oynatma listesi: bir kez oluşturulur, eski partlar da eklenir
                pl = youtube.ensure_playlist(tok, f"{bible['series_title']} | Tüm Partlar",
                                             f"{bible['logline']}\n\nSeriyi Part 1'den sırayla izle.")
                state["playlist_id"] = pl
                print("Oynatma listesi oluşturuldu: https://www.youtube.com/playlist?list=" + pl)
                for p in sorted(state["parts"], key=lambda p: p["n"]):
                    if p.get("youtube_id"):
                        youtube.add_to_playlist(tok, pl, p["youtube_id"])
                story.save_state(state)
            except Exception as e:  # liste olmasa da video yüklensin
                print("Oynatma listesi oluşturulamadı:", str(e)[:200])
        desc, tags = meta.build(cfg, state, part, n)
        vid, slot = youtube.upload(cfg, mp4, part["yt_title"], desc, tags, after=state.get("last_publish_at"))
        if slot:
            state["last_publish_at"] = slot
        print("Yüklendi: https://youtube.com/shorts/" + vid)
        part["youtube_id"] = vid
        try:  # kapak olmasa da video yayında kalır
            from src import thumb
            png = thumb.make(bible, n, part["yt_title"], f"{work}/kapak.png")
            youtube.set_thumbnail(youtube._access_token(), vid, thumb.to_jpg(png, f"{work}/kapak.jpg"))
        except Exception as e:
            print("Kapak atlandı:", str(e)[:200])
        if manage and state.get("playlist_id"):
            try:
                youtube.add_to_playlist(youtube._access_token(), state["playlist_id"], vid)
                print("Oynatma listesine eklendi")
            except Exception as e:
                print("Oynatma listesine eklenemedi:", str(e)[:200])

    state["parts"].append({"n": n, "summary": part["summary"], "title": part["yt_title"],
                           "youtube_id": part.get("youtube_id")})
    state["next_part"] = n + 1
    story.save_state(state)


def demo(cfg):
    """API'siz kurgu testi: düz renkli görseller + sessiz ses ile sadece montajı dener."""
    import subprocess
    import wave
    work = "output/demo"
    os.makedirs(work, exist_ok=True)
    part = {"n": 1, "hook_caption": "Kapı neden açıktı?", "scenes": []}
    texts = [("Gece yarısı eve döndüğümde kapı aralıktı.", "kapı aralık"),
             ("Içeri girdim, ışıklar yanıyordu ama kimse yoktu.", "kimse yok"),
             ("Mutfak masasında bana yazılmış bir not duruyordu.", "gizemli not"),
             ("Notta tek bir cümle vardı: Sakın arkana bakma. Part 2 geliyor!", "arkana bakma")]
    colors = ["0x5B4B8A", "0xE8DCC8", "0xF2C14E", "0x2E294E"]
    for i, (nar, cap) in enumerate(texts):
        part["scenes"].append({"narration": nar, "caption": cap, "characters": [], "image_prompt_en": ""})
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        f"color=c={colors[i]}:s=1080x1920,drawgrid=w=120:h=120:t=2:c=white@0.3",
                        "-frames:v", "1", f"{work}/scene_{i:02d}.png"], check=True)
        with wave.open(f"{work}/scene_{i:02d}.wav", "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
            w.writeframes(b"\x00\x00" * int(24000 * (1.5 + len(nar) / 25)))
    print("Demo:", render.render(cfg, part, work, f"{work}/demo.mp4"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    cfg = load_cfg()
    if a.demo:
        demo(cfg)
    else:
        produce(cfg, upload=not a.no_upload)
