"""YouTube Data API v3 ile video yükleme (OAuth refresh token)."""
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


def upload(cfg, mp4, title, description, tags):
    yt = cfg["youtube"]
    token = _access_token()
    meta = {
        "snippet": {"title": title[:100], "description": description[:4900],
                    "tags": tags[:30], "categoryId": yt["category_id"],
                    "defaultLanguage": "tr", "defaultAudioLanguage": "tr"},
        "status": {"privacyStatus": yt["privacy"],
                   "selfDeclaredMadeForKids": yt["made_for_kids"]},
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
    return r.json()["id"]
