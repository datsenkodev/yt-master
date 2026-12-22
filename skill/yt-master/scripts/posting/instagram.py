"""Instagram API with Unified Login (graph.facebook.com): publish a Reel from a local file.

Meta closed Instagram Login to new apps, so this uses Unified Login: the Meta app belongs to a
business portfolio, the Instagram account is a professional (Creator or Business) account, and
the token is a Business Integration System User token made with "Generate token" in the App
Dashboard (Standard Access, no App Review for an account you own). Permissions: instagram_basic,
instagram_content_publish.

Flow: POST /{ig-id}/media (media_type=REELS, upload_type=resumable) -> upload the file to
rupload.facebook.com -> poll status_code -> POST /{ig-id}/media_publish. No public hosting needed.
A post can instead pass options.video_url to let Instagram fetch a public URL.
Limit: 100 API posts per account per rolling 24 hours.

Settings (environment or ~/.config/yt-master/.env): IG_ACCESS_TOKEN, optional IG_USER_ID
(otherwise read from /me/assigned_instagram_accounts), optional IG_API_VERSION.
"""
import time

from . import config, http
from .base import Adapter, PostingError, Result

RUPLOAD = "https://rupload.facebook.com/ig-api-upload"


class Instagram(Adapter):
    name = "instagram"
    poll_every = 20      # Meta suggests checking about once a minute for up to 5 minutes
    poll_max = 600

    def __init__(self, sleep=time.sleep):
        self.sleep = sleep
        self._user_id = None

    @property
    def base(self):
        return f"https://graph.facebook.com/{config.env('IG_API_VERSION', 'v26.0')}"

    def ready(self):
        return [] if config.env("IG_ACCESS_TOKEN") else [
            "instagram: IG_ACCESS_TOKEN missing (Generate token in the Meta app, see POSTING.md)"]

    def describe(self, post):
        return f"Instagram Reel from {post.file} ({len(post.caption)} caption chars)"

    def _auth(self):
        token = config.env("IG_ACCESS_TOKEN")
        if not token:
            raise PostingError("instagram: IG_ACCESS_TOKEN missing")
        return {"Authorization": f"Bearer {token}"}

    def user_id(self):
        if self._user_id:
            return self._user_id
        uid = config.env("IG_USER_ID")
        if not uid:
            _, _, body = http.request("GET", f"{self.base}/me/assigned_instagram_accounts",
                                      params={"fields": "id,username"}, headers=self._auth())
            accounts = body.get("data") or []
            want = config.env("IG_USERNAME")
            if want:
                accounts = [a for a in accounts if a.get("username") == want]
            if len(accounts) != 1:
                names = [a.get("username", a.get("id")) for a in body.get("data") or []]
                raise PostingError(f"instagram: expected one Instagram account on this token, found "
                                   f"{names or 'none'}; set IG_USER_ID or IG_USERNAME")
            uid = accounts[0]["id"]
        self._user_id = str(uid)
        return self._user_id

    def publish(self, post):
        size = post.check_file()
        if len(post.caption) > 2200:
            raise PostingError(f"{post.id}: Instagram caption over 2200 characters")
        auth = self._auth()
        ig = self.user_id()
        params = {"media_type": "REELS", "caption": post.caption,
                  "share_to_feed": "true" if post.options.get("share_to_feed", True) else "false"}
        if "thumb_offset_ms" in post.options:
            params["thumb_offset"] = str(post.options["thumb_offset_ms"])
        if post.options.get("video_url"):
            params["video_url"] = post.options["video_url"]
        else:
            params["upload_type"] = "resumable"
        _, _, body = http.request("POST", f"{self.base}/{ig}/media", form=params, headers=auth)
        container = body.get("id")
        if not container:
            raise PostingError(f"instagram: no container id: {body}")

        if params.get("upload_type") == "resumable":
            with open(post.file, "rb") as fh:
                _, _, up = http.request("POST", f"{RUPLOAD}/{container}", data=fh, headers={
                    "Authorization": auth["Authorization"].replace("Bearer", "OAuth", 1),
                    "offset": "0", "file_size": str(size), "Content-Length": str(size)})
            if up.get("success") is False:
                raise PostingError(f"instagram: upload refused: {up}")

        self._wait(container, auth)
        _, _, body = http.request("POST", f"{self.base}/{ig}/media_publish",
                                  form={"creation_id": container}, headers=auth)
        media_id = body.get("id")
        if not media_id:
            raise PostingError(f"instagram: publish returned no media id: {body}")
        _, _, info = http.request("GET", f"{self.base}/{media_id}",
                                  params={"fields": "permalink"}, headers=auth)
        return Result(media_id, info.get("permalink", ""))

    def _wait(self, container, auth):
        waited = 0
        while True:
            _, _, body = http.request("GET", f"{self.base}/{container}",
                                      params={"fields": "status_code,status"}, headers=auth)
            code = body.get("status_code")
            if code == "FINISHED":
                return
            if code in ("ERROR", "EXPIRED"):
                raise PostingError(f"instagram: video processing {code}: {body.get('status', '')}")
            if waited >= self.poll_max:
                raise PostingError(f"instagram: still {code} after {waited}s; container {container}")
            self.sleep(self.poll_every)
            waited += self.poll_every

    def publishing_limit(self):
        _, _, body = http.request("GET", f"{self.base}/{self.user_id()}/content_publishing_limit",
                                  params={"fields": "quota_usage,config"}, headers=self._auth())
        return body
