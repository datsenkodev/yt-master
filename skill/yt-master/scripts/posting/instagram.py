"""Instagram API with Instagram Login (graph.instagram.com): publish a Reel.

Needs a professional (Creator or Business) Instagram account; no Facebook Page. Standard Access is
enough for an account you own, so no App Review. Flow: host the file at a public URL ->
POST /{ig-user-id}/media (media_type=REELS) -> poll status_code -> POST /{ig-user-id}/media_publish.
Limit: 100 API posts per account per rolling 24 hours (Meta's page also says 50 for carousels).
Tokens: long-lived user token, 60 days, refreshed here once it is over 24 hours old and has
under 30 days left.
"""
import time

from . import config, http
from .base import Adapter, PostingError, Result
from .hosting import SupabaseHost

REFRESH_URL = "https://graph.instagram.com/refresh_access_token"
DAY = 86400


class Instagram(Adapter):
    name = "instagram"
    poll_every = 20      # seconds; Meta suggests checking about once a minute for up to 5 minutes
    poll_max = 600

    def __init__(self, host=None, clock=time.time, sleep=time.sleep):
        self.host = host or SupabaseHost()
        self.clock, self.sleep = clock, sleep

    @property
    def base(self):
        return f"https://graph.instagram.com/{config.env('IG_API_VERSION', 'v27.0')}"

    def ready(self):
        t = config.read_tokens("instagram") or {}
        out = [] if t.get("access_token") and t.get("user_id") else [
            "instagram: no account token (run auth.py instagram)"]
        if t.get("expires_at") and t["expires_at"] < self.clock():
            out.append("instagram: token expired (run auth.py instagram again)")
        out += [f"instagram hosting: {m} missing" for m in self.host.missing()]
        return out

    def describe(self, post):
        return f"Instagram Reel from {post.file} ({len(post.caption)} caption chars)"

    def _token(self):
        t = config.read_tokens("instagram")
        if not t:
            raise PostingError("instagram: not authorised (run auth.py instagram)")
        now = self.clock()
        if (now - t.get("issued_at", now) > DAY and t.get("expires_at", 0) - now < 30 * DAY
                and t.get("expires_at", 0) > now):
            _, _, body = http.request("GET", REFRESH_URL, params={
                "grant_type": "ig_refresh_token", "access_token": t["access_token"]})
            if body.get("access_token"):
                t.update(access_token=body["access_token"], issued_at=now,
                         expires_at=now + int(body.get("expires_in", 60 * DAY)))
                config.write_tokens("instagram", t)
        return t

    def publish(self, post):
        post.check_file()
        if len(post.caption) > 2200:
            raise PostingError(f"{post.id}: Instagram caption over 2200 characters")
        t = self._token()
        auth = {"Authorization": f"Bearer {t['access_token']}"}
        hosted, url = (None, post.options["video_url"]) if post.options.get("video_url") \
            else self.host.put(post.file)
        try:
            params = {"media_type": "REELS", "video_url": url, "caption": post.caption,
                      "share_to_feed": "true" if post.options.get("share_to_feed", True) else "false"}
            if "thumb_offset_ms" in post.options:
                params["thumb_offset"] = str(post.options["thumb_offset_ms"])
            _, _, body = http.request("POST", f"{self.base}/{t['user_id']}/media",
                                      form=params, headers=auth)
            container = body.get("id")
            if not container:
                raise PostingError(f"instagram: no container id: {body}")
            self._wait(container, auth)
            _, _, body = http.request("POST", f"{self.base}/{t['user_id']}/media_publish",
                                      form={"creation_id": container}, headers=auth)
            media_id = body.get("id")
            if not media_id:
                raise PostingError(f"instagram: publish returned no media id: {body}")
            _, _, info = http.request("GET", f"{self.base}/{media_id}",
                                      params={"fields": "permalink"}, headers=auth)
            return Result(media_id, info.get("permalink", ""))
        finally:
            if hosted:
                try:
                    self.host.remove(hosted)
                except PostingError:
                    pass  # the signed link expires in an hour anyway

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
        t = self._token()
        _, _, body = http.request("GET", f"{self.base}/{t['user_id']}/content_publishing_limit",
                                  params={"fields": "quota_usage,config"},
                                  headers={"Authorization": f"Bearer {t['access_token']}"})
        return body
