#!/usr/bin/env python3
"""One-time TikTok account authorisation. Run it on YOUR machine.

    python3 auth.py tiktok

(YouTube uses auth_youtube.py. Instagram needs no script: its token comes from "Generate token"
in the Meta app, see POSTING.md.)

It prints a link. Open it, approve with the account you post from, and the platform sends your
browser to your redirect URL with ?code=... in the address bar. Copy that whole address back into
this terminal (the page itself may show an error, that's fine). The code works once, for a short
time. The token is saved to ~/.config/yt-master/<platform>.json with owner-only permissions.
Never paste the token, the app secret or that address into a chat.

App settings come from the environment or ~/.config/yt-master/.env:
    TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, TIKTOK_REDIRECT_URI, TIKTOK_SCOPES (default video.upload)
"""
import os, secrets, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from posting import config, http  # noqa: E402
from posting.base import PostingError  # noqa: E402


def need(*names):
    vals = [config.env(n) for n in names]
    missing = [n for n, v in zip(names, vals) if not v]
    if missing:
        sys.exit("missing in environment or ~/.config/yt-master/.env: " + ", ".join(missing))
    return vals


def ask_code(url, state):
    print("\n1. Open this link and approve:\n\n   " + url + "\n")
    back = input("2. Paste the full address your browser landed on: ").strip()
    q = urllib.parse.parse_qs(urllib.parse.urlparse(back.split("#")[0]).query)
    if q.get("state", [""])[0] != state:
        sys.exit("state does not match: start again (this protects against a forged link)")
    if "code" not in q:
        sys.exit("no code in that address: " + ", ".join(f"{k}={v[0]}" for k, v in q.items() if k != "state"))
    return q["code"][0]


def tiktok():
    key, secret, redirect = need("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REDIRECT_URI")
    scopes = config.env("TIKTOK_SCOPES", "user.info.basic,video.upload")
    state = secrets.token_urlsafe(16)
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": key, "redirect_uri": redirect, "response_type": "code",
        "scope": scopes, "state": state})
    code = ask_code(url, state)
    _, _, body = http.request("POST", "https://open.tiktokapis.com/v2/oauth/token/", form={
        "client_key": key, "client_secret": secret, "code": code,
        "grant_type": "authorization_code", "redirect_uri": redirect})
    if "refresh_token" not in body:
        sys.exit(f"code exchange failed: {body.get('error_description') or body}")
    now = time.time()
    config.write_tokens("tiktok", {
        "access_token": body["access_token"], "expires_at": now + int(body.get("expires_in", 86400)),
        "refresh_token": body["refresh_token"],
        "refresh_expires_at": now + int(body.get("refresh_expires_in", 365 * 86400)),
        "scope": body.get("scope", ""), "open_id": body.get("open_id", "")})
    print(f"saved {config.token_path('tiktok')} (scopes: {body.get('scope', '')}); "
          "run this again within a year")


def main():
    if len(sys.argv) != 2 or sys.argv[1] != "tiktok":
        sys.exit(__doc__)
    try:
        tiktok()
    except PostingError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
