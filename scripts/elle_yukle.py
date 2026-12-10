"""Releases'ta duran, daha önce üretilmiş bir partı YouTube'a yükler (hemen herkese açık).
Kullanım (GitHub Actions'ta): python scripts/elle_yukle.py 8"""
import copy
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import yaml  # noqa: E402

from src import youtube  # noqa: E402

STATE = "state/series.json"

n = int(sys.argv[1])
cfg = yaml.safe_load(open("config.yaml", encoding="utf-8"))
state = json.load(open(STATE, encoding="utf-8"))
part = next(p for p in state["parts"] if p["n"] == n)
already = part.get("youtube_id")
if already:
    print(f"Part {n} zaten kanalda: https://youtube.com/shorts/{already} (sadece oynatma listesi ayarlanacak)")

if not already:
    tags_json = subprocess.check_output(["gh", "release", "list", "--limit", "50", "--json", "tagName"])
    tag = next(t["tagName"] for t in json.loads(tags_json) if t["tagName"].startswith(f"part_{n:03d}-"))
    d = f"output/elle_{n:03d}"
    os.makedirs(d, exist_ok=True)
    subprocess.run(["gh", "release", "download", tag, "-D", d, "-p", "*.mp4", "-p", "bilgiler.txt", "--clobber"],
                   check=True)
    txt = open(f"{d}/bilgiler.txt", encoding="utf-8").read()
    title = txt.split("BAŞLIK:\n", 1)[1].split("\n", 1)[0].strip()
    desc = txt.split("AÇIKLAMA:\n", 1)[1].split("\n\nETİKETLER:", 1)[0].strip()
    tags = [t.strip() for t in txt.split("ETİKETLER:\n", 1)[1].split(",") if t.strip()]

    # Önceki partın linki (üretildiği sırada henüz bilinmiyorduysa) eklenir
    prev = next((p.get("youtube_id") for p in state["parts"] if p["n"] == n - 1), None)
    if prev and "Önceki part" not in desc:
        line = f"⏮️ Önceki part (Part {n - 1}): https://youtube.com/shorts/{prev}"
        desc = desc.replace("\n⏭️", f"\n{line}\n⏭️", 1) if "\n⏭️" in desc else desc + "\n" + line

    mp4 = next(f"{d}/{f}" for f in os.listdir(d) if f.endswith(".mp4"))
    now_cfg = copy.deepcopy(cfg)
    now_cfg["youtube"]["publish_hours_tr"] = []  # zamanlama yok: hemen yayında
    print("Yükleniyor:", title)
    vid, _ = youtube.upload(now_cfg, mp4, title, desc, tags)
    print("Yayında: https://youtube.com/shorts/" + vid)
    part["youtube_id"] = vid
else:
    vid = already

# Kapak: videonun kapak karesi (video yoksa Releases'tan indirilir)
try:
    d = f"output/elle_{n:03d}"
    if not os.path.isdir(d) or not any(f.endswith(".mp4") for f in os.listdir(d)):
        os.makedirs(d, exist_ok=True)
        rel = json.loads(subprocess.check_output(["gh", "release", "list", "--limit", "50", "--json", "tagName"]))
        tg = next(t["tagName"] for t in rel if t["tagName"].startswith(f"part_{n:03d}-"))
        subprocess.run(["gh", "release", "download", tg, "-D", d, "-p", "*.mp4", "--clobber"], check=True)
    mp4 = next(f"{d}/{f}" for f in os.listdir(d) if f.endswith(".mp4"))
    youtube.set_thumbnail(youtube._access_token(), vid, youtube.cover_from_video(mp4, f"{d}/kapak.jpg"))
except Exception as e:
    print("Kapak atlandı:", str(e)[:200])

tok = youtube._access_token()
if youtube.can_manage(tok):
    try:
        if not state.get("playlist_id"):
            b = state["bible"]
            state["playlist_id"] = youtube.ensure_playlist(
                tok, f"{b['series_title']} | Tüm Partlar", f"{b['logline']}\n\nSeriyi Part 1'den sırayla izle.")
            print("Oynatma listesi oluşturuldu: https://www.youtube.com/playlist?list=" + state["playlist_id"])
            for p in sorted(state["parts"], key=lambda p: p["n"]):
                if p.get("youtube_id"):
                    youtube.add_to_playlist(tok, state["playlist_id"], p["youtube_id"])
        elif not already:  # zaten yüklü part listede var; tekrar ekleme
            youtube.add_to_playlist(tok, state["playlist_id"], vid)
    except Exception as e:  # liste olmasa da video yayında
        print("Oynatma listesi atlandı:", str(e)[:200])
with open(STATE, "w", encoding="utf-8") as f:
    json.dump(state, f, ensure_ascii=False, indent=2)
