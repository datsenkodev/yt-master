#!/usr/bin/env python3
"""One-time YouTube authorisation. Run this on YOUR machine, not in a shared session.

    # YT_CLIENT_ID / YT_CLIENT_SECRET (Google Cloud OAuth client, type "Desktop app") in the
    # environment or in ~/.config/yt-master/.env
    python3 auth_youtube.py

Opens a browser, asks you to approve the youtube.upload scope, and saves the refresh token to
~/.config/yt-master/youtube.json with owner-only permissions.
"""
import http.server, json, os, secrets, sys, urllib.parse, urllib.request, webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from posting import config  # noqa: E402  (reads ~/.config/yt-master/.env too)

PORT = 8765
REDIRECT = f"http://127.0.0.1:{PORT}/"
SCOPE = "https://www.googleapis.com/auth/youtube.upload"
OUT = config.token_path("youtube")


def main():
    cid, secret = config.env("YT_CLIENT_ID"), config.env("YT_CLIENT_SECRET")
    if not cid or not secret:
        sys.exit("set YT_CLIENT_ID and YT_CLIENT_SECRET first")

    state = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPE,
        "access_type": "offline", "prompt": "consent", "state": state})
    result = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] != state or "code" not in q:
                self.send_response(400); self.end_headers(); self.wfile.write(b"bad request")
                return
            result["code"] = q["code"][0]
            self.send_response(200); self.end_headers()
            self.wfile.write(b"Authorised. You can close this tab.")

        def log_message(self, *args):
            pass

    print("Opening browser. If it does not open, visit:\n", url)
    webbrowser.open(url)
    with http.server.HTTPServer(("127.0.0.1", PORT), Handler) as srv:
        srv.handle_request()

    body = urllib.parse.urlencode({
        "code": result["code"], "client_id": cid, "client_secret": secret,
        "redirect_uri": REDIRECT, "grant_type": "authorization_code"}).encode()
    with urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=body)) as r:
        tok = json.load(r)
    if "refresh_token" not in tok:
        sys.exit("no refresh token returned; revoke the app in your Google account and run again")

    config.write_tokens("youtube", {"client_id": cid, "client_secret": secret,
                                    "refresh_token": tok["refresh_token"]})
    print("saved", OUT)


if __name__ == "__main__":
    main()
