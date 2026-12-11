"""Kanaldaki partların kapaklarını yeni çizilen temiz kapaklarla değiştirir.
Kullanım: python scripts/kapaklari_yenile.py hepsi   |   python scripts/kapaklari_yenile.py 3 5 8"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from src import thumb, youtube  # noqa: E402

state = json.load(open("state/series.json", encoding="utf-8"))
want = None if (len(sys.argv) < 2 or sys.argv[1] == "hepsi") else {int(x) for x in " ".join(sys.argv[1:]).replace(",", " ").split()}
os.makedirs("output/kapaklar", exist_ok=True)
tok = youtube._access_token()
ok = bad = 0
for p in sorted(state["parts"], key=lambda p: p["n"]):
    if (want and p["n"] not in want) or not p.get("youtube_id"):
        continue
    png = thumb.make(state["bible"], p["n"], p["title"], f"output/kapaklar/part_{p['n']:03d}.png")
    print(f"Part {p['n']}: ", end="")
    if youtube.set_thumbnail(tok, p["youtube_id"], thumb.to_jpg(png, png[:-4] + ".jpg")):
        ok += 1
    else:
        bad += 1
print(f"Bitti: {ok} kapak güncellendi, {bad} hata")
sys.exit(1 if bad and not ok else 0)
