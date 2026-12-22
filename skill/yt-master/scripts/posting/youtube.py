"""YouTube Data API v3: resumable upload with the youtube.upload scope.

Tokens: ~/.config/yt-master/youtube.json from auth_youtube.py ({client_id, client_secret,
refresh_token}). Since 2 Nov 2026 uploads from unverified API projects are no longer forced
private. Keep the Google Cloud OAuth app "In production": in "Testing" the refresh token dies
after 7 days.
"""
import os

from . import config, http
from .base import Adapter, PostingError, Result

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"


class YouTube(Adapter):
    name = "youtube"

    def _creds(self):
        c = config.read_tokens("youtube") or {}
        c["client_id"] = config.env("YT_CLIENT_ID", c.get("client_id"))
        c["client_secret"] = config.env("YT_CLIENT_SECRET", c.get("client_secret"))
        c["refresh_token"] = config.env("YT_REFRESH_TOKEN", c.get("refresh_token"))
        return c

    def ready(self):
        c = self._creds()
        return [f"youtube: {k} missing (run auth_youtube.py)" for k in
                ("client_id", "client_secret", "refresh_token") if not c.get(k)]

    def describe(self, post):
        when = f", public at {post.publish_at}" if post.publish_at else ""
        return f"YouTube upload '{post.title}' as {self._privacy(post)}{when}"

    @staticmethod
    def _privacy(post):
        return "private" if post.publish_at else (post.privacy or "public")

    def metadata(self, post):
        o = post.options
        status = {
            "privacyStatus": self._privacy(post),
            "selfDeclaredMadeForKids": bool(o.get("made_for_kids", False)),
        }
        if post.publish_at:
            status["publishAt"] = post.publish_at
        if "contains_synthetic_media" in o:
            status["containsSyntheticMedia"] = bool(o["contains_synthetic_media"])
        if not post.title or len(post.title) > 100:
            raise PostingError(f"{post.id}: YouTube title must be 1-100 characters")
        return {
            "snippet": {
                "title": post.title,
                "description": post.caption,
                "tags": post.tags,
                "categoryId": str(o.get("category_id", "24")),  # 24 = Entertainment
            },
            "status": status,
        }

    def _access_token(self):
        c = self._creds()
        _, _, body = http.request("POST", TOKEN_URL, form={
            "client_id": c["client_id"], "client_secret": c["client_secret"],
            "refresh_token": c["refresh_token"], "grant_type": "refresh_token"})
        if "access_token" not in body:
            raise PostingError(f"youtube: token refresh failed: {body}")
        return body["access_token"]

    def publish(self, post):
        size = post.check_file()
        token = self._access_token()
        _, headers, _ = http.request(
            "POST", UPLOAD_URL, params={"uploadType": "resumable", "part": "snippet,status"},
            json_body=self.metadata(post), headers={
                "Authorization": f"Bearer {token}",
                "X-Upload-Content-Length": str(size),
                "X-Upload-Content-Type": "video/mp4"})
        session = headers.get("Location") or headers.get("location")
        if not session:
            raise PostingError("youtube: no upload session returned")
        with open(post.file, "rb") as fh:
            _, _, body = http.request("PUT", session, data=fh, headers={
                "Content-Type": "video/mp4", "Content-Length": str(size)})
        vid = body.get("id")
        if not vid:
            raise PostingError(f"youtube: upload finished without a video id: {body}")
        return Result(vid, f"https://youtube.com/shorts/{vid}",
                      f"public at {post.publish_at}" if post.publish_at else "")
