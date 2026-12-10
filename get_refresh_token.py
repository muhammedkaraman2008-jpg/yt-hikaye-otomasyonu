"""YouTube yükleme izni için refresh token alır. KENDİ BİLGİSAYARINDA bir kez çalıştır.

1) Google Cloud Console'da OAuth istemcisi (Desktop app) oluşturup JSON'u indir,
   bu dosyanın yanına client_secret.json adıyla koy.
2) python get_refresh_token.py
3) Tarayıcıda kanalın hesabıyla giriş yap ve izin ver.
4) Ekrana yazılan üç değeri GitHub'da Secrets'a ekle.
"""
import http.server
import json
import secrets
import urllib.parse
import webbrowser

import requests

# upload: video yükleme; youtube: kanalı doğrulama + oynatma listesi
SCOPE = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube"
PORT = 8765

with open("client_secret.json") as f:
    c = json.load(f)
c = c.get("installed") or c.get("web")
redirect = f"http://127.0.0.1:{PORT}"
state = secrets.token_urlsafe(16)
url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
    "client_id": c["client_id"], "redirect_uri": redirect, "response_type": "code",
    "scope": SCOPE, "access_type": "offline", "prompt": "consent", "state": state})

code = {}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if q.get("state", [""])[0] == state and "code" in q:
            code["v"] = q["code"][0]
        self.send_response(200)
        self.end_headers()
        self.wfile.write("Tamam, bu sekmeyi kapatabilirsin.".encode())

    def log_message(self, *a):
        pass


print("Tarayıcı açılıyor... Açılmazsa bu adrese git:\n", url)
webbrowser.open(url)
srv = http.server.HTTPServer(("127.0.0.1", PORT), H)
while "v" not in code:
    srv.handle_request()

tok = requests.post("https://oauth2.googleapis.com/token", data={
    "code": code["v"], "client_id": c["client_id"], "client_secret": c["client_secret"],
    "redirect_uri": redirect, "grant_type": "authorization_code"}).json()
print("\nGitHub > Settings > Secrets and variables > Actions'a ekle:")
print("YT_CLIENT_ID     =", c["client_id"])
print("YT_CLIENT_SECRET =", c["client_secret"])
print("YT_REFRESH_TOKEN =", tok.get("refresh_token", f"ALINAMADI: {tok}"))
