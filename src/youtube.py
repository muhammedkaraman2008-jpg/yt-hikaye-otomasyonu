"""YouTube Data API v3 ile video yükleme (OAuth refresh token)."""
import datetime as dt
import json
import os

import requests


def _access_token():
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["YT_CLIENT_ID"],
        "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


TR = dt.timezone(dt.timedelta(hours=3))  # Türkiye: yaz saati yok, hep UTC+3


def next_slot(hours, now=None, margin_min=10, after=None):
    """Şu andan en az margin_min dakika sonraki ilk tam yayın saati (Türkiye saatiyle).
    after: önceki partın yayın saati; aynı saate iki part düşmesin diye ondan sonrası seçilir."""
    now = now or dt.datetime.now(TR)
    for d in range(5):
        day = (now + dt.timedelta(days=d)).date()
        for h in sorted(hours):
            t = dt.datetime(day.year, day.month, day.day, h, 0, tzinfo=TR)
            if t >= now + dt.timedelta(minutes=margin_min) and (after is None or t > after):
                return t
    raise RuntimeError("yayın saati bulunamadı")


def upload(cfg, mp4, title, description, tags, after=None):
    yt = cfg["youtube"]
    token = _access_token()
    status = {"privacyStatus": yt["privacy"], "selfDeclaredMadeForKids": yt["made_for_kids"]}
    hours = yt.get("publish_hours_tr")
    if yt["privacy"] == "public" and hours:
        # Video gizli yüklenir, YouTube onu tam saatte kendisi herkese açar
        prev = dt.datetime.fromisoformat(after) if after else None
        slot = next_slot(hours, after=prev)
        status["privacyStatus"] = "private"
        status["publishAt"] = slot.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        print("Yayın saati:", slot.strftime("%d.%m %H:%M"), "(TR)")
    meta = {
        "snippet": {"title": title[:100], "description": description[:4900],
                    "tags": tags[:30], "categoryId": yt["category_id"],
                    "defaultLanguage": "tr", "defaultAudioLanguage": "tr"},
        "status": status,
    }
    size = os.path.getsize(mp4)
    init = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
        data=json.dumps(meta), timeout=60)
    init.raise_for_status()
    with open(mp4, "rb") as f:
        r = requests.put(init.headers["Location"], data=f, timeout=1800,
                         headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4"})
    r.raise_for_status()
    return r.json()["id"], (slot.isoformat() if status.get("publishAt") else None)


def cover_from_video(mp4, out_jpg, at=0.3):
    """Videonun kapak karesinden (seri adı + PART yazısı) 2 MB altı JPEG kapak çıkarır."""
    import subprocess
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(at), "-i", mp4, "-frames:v", "1",
                    "-q:v", "3", out_jpg], check=True)
    return out_jpg


def set_thumbnail(token, video_id, jpg):
    """Özel kapak yükler. Kanal telefonla doğrulanmamışsa YouTube 403 verir; o zaman sadece uyarı basılır."""
    with open(jpg, "rb") as f:
        r = requests.post("https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
                          params={"videoId": video_id}, data=f, timeout=120,
                          headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"})
    if r.ok:
        print("Kapak yüklendi")
        return True
    print(f"Kapak yüklenemedi ({r.status_code}): {r.text[:300]}")
    return False


# ---------------------------------------------------------------- oynatma listesi
# "youtube" izni gerekir (sadece youtube.upload yetmez). İzin yoksa bu kısım atlanır, yükleme yine yapılır.
API = "https://www.googleapis.com/youtube/v3"


def scopes(token):
    r = requests.get("https://oauth2.googleapis.com/tokeninfo", params={"access_token": token}, timeout=30)
    return r.json().get("scope", "").split() if r.ok else []


def my_channel(token):
    """Token'ın ait olduğu kanal (id, ad). 'youtube' veya 'youtube.readonly' izni yoksa None."""
    r = requests.get(f"{API}/channels", params={"part": "snippet", "mine": "true"},
                     headers={"Authorization": f"Bearer {token}"}, timeout=30)
    if r.status_code == 403:
        return None
    r.raise_for_status()
    items = r.json().get("items", [])
    return (items[0]["id"], items[0]["snippet"]["title"]) if items else ("", "(kanal yok)")


def can_manage(token):
    return any(s.endswith("/auth/youtube") or s.endswith("/auth/youtube.force-ssl") for s in scopes(token))


def ensure_playlist(token, title, description):
    """Seri listesi yoksa herkese açık oluşturur; liste kimliğini döner.
    Aynı adla liste zaten varsa (önceki yarım kalan denemeden) onu kullanır."""
    h = {"Authorization": f"Bearer {token}"}
    page = None
    for _ in range(10):
        q = requests.get(f"{API}/playlists", params={"part": "snippet", "mine": "true", "maxResults": 50,
                                                     **({"pageToken": page} if page else {})},
                         headers=h, timeout=60)
        q.raise_for_status()
        for it in q.json().get("items", []):
            if it["snippet"]["title"] == title[:150]:
                return it["id"]
        page = q.json().get("nextPageToken")
        if not page:
            break
    r = requests.post(f"{API}/playlists", params={"part": "snippet,status"},
                      headers={"Authorization": f"Bearer {token}"},
                      json={"snippet": {"title": title[:150], "description": description[:4900],
                                        "defaultLanguage": "tr"},
                            "status": {"privacyStatus": "public"}}, timeout=60)
    r.raise_for_status()
    return r.json()["id"]


def add_to_playlist(token, playlist_id, video_id):
    r = requests.post(f"{API}/playlistItems", params={"part": "snippet"},
                      headers={"Authorization": f"Bearer {token}"},
                      json={"snippet": {"playlistId": playlist_id,
                                        "resourceId": {"kind": "youtube#video", "videoId": video_id}}},
                      timeout=60)
    r.raise_for_status()
