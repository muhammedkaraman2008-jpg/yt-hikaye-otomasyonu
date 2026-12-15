"""Kanal raporu (sadece okur, hiçbir şeyi değiştirmez).

Kanal bilgisi, açıklama, anahtar kelimeler, oynatma listeleri ve her videonun izlenme / beğeni / yorum /
süre / yüklenme saati (TR) bilgisini yazdırır; output/kanal_rapor.json olarak da kaydeder.
"""
import datetime as dt
import json
import os
import re
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.youtube import _access_token  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"


def get(tok, path, **params):
    r = requests.get(f"{API}/{path}", params=params, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    r.raise_for_status()
    return r.json()


def secs(iso):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    h, mi, s = (int(x or 0) for x in m.groups()) if m else (0, 0, 0)
    return h * 3600 + mi * 60 + s


def main():
    tok = _access_token()
    ch = get(tok, "channels", part="snippet,statistics,brandingSettings,contentDetails,status", mine="true")["items"][0]
    sn, st, br = ch["snippet"], ch["statistics"], ch.get("brandingSettings", {})
    print("=== KANAL ===")
    print("Ad:", sn["title"], "| handle:", sn.get("customUrl"), "| ülke:", sn.get("country"))
    print("Abone:", st.get("subscriberCount"), "| toplam izlenme:", st.get("viewCount"), "| video:", st.get("videoCount"))
    print("Açıklama:", repr(sn.get("description", "")))
    print("Anahtar kelimeler:", repr(br.get("channel", {}).get("keywords", "")))
    print("Banner var mı:", bool(br.get("image", {}).get("bannerExternalUrl")))
    print("Fragman (unsubscribedTrailer):", br.get("channel", {}).get("unsubscribedTrailer"))
    print("Çocuklara özel:", ch.get("status", {}).get("madeForKids"))

    print("\n=== OYNATMA LİSTELERİ ===")
    pls = get(tok, "playlists", part="snippet,contentDetails", mine="true", maxResults=50)["items"]
    for p in pls:
        print("-", p["snippet"]["title"], "|", p["contentDetails"]["itemCount"], "video")

    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, page = [], None
    while True:
        kw = dict(part="contentDetails", playlistId=uploads, maxResults=50)
        if page:
            kw["pageToken"] = page
        d = get(tok, "playlistItems", **kw)
        ids += [i["contentDetails"]["videoId"] for i in d["items"]]
        page = d.get("nextPageToken")
        if not page:
            break
    vids = []
    for i in range(0, len(ids), 50):
        d = get(tok, "videos", part="snippet,statistics,contentDetails,status", id=",".join(ids[i:i + 50]))
        vids += d["items"]
    vids.sort(key=lambda v: v["snippet"]["publishedAt"])
    print(f"\n=== VİDEOLAR ({len(vids)}) ===")
    print("yayın (TR)        | sn | izlenme | beğeni | yorum | gizlilik | başlık")
    rows = []
    for v in vids:
        s, stt = v["snippet"], v.get("statistics", {})
        t = dt.datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00")) + dt.timedelta(hours=3)
        row = {"id": v["id"], "tr": t.strftime("%m-%d %a %H:%M"), "sn": secs(v["contentDetails"]["duration"]),
               "views": int(stt.get("viewCount", 0)), "likes": int(stt.get("likeCount", 0)),
               "comments": int(stt.get("commentCount", 0)), "privacy": v["status"]["privacyStatus"],
               "title": s["title"], "tags": s.get("tags", []), "desc": s.get("description", "")[:300]}
        rows.append(row)
        print(f"{row['tr']} | {row['sn']:>2} | {row['views']:>7} | {row['likes']:>6} | {row['comments']:>5} | "
              f"{row['privacy']:<8} | {row['title']}")
    if rows:
        print("\nÖrnek açıklama (son video):", repr(rows[-1]["desc"]))
        print("Örnek etiketler (son video):", rows[-1]["tags"])
    os.makedirs("output", exist_ok=True)
    with open("output/kanal_rapor.json", "w") as f:
        json.dump({"channel": {"title": sn["title"], "desc": sn.get("description"), "stats": st,
                               "keywords": br.get("channel", {}).get("keywords")},
                   "playlists": [p["snippet"]["title"] for p in pls], "videos": rows}, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
