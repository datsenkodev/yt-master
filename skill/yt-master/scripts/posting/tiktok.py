"""TikTok Content Posting API.

Two modes (post.options["mode"], default from TIKTOK_MODE, else "inbox"):
- "inbox" (scope video.upload): the video lands in the TikTok app's inbox; the account owner taps
  the notification, adds the caption and posts it publicly. No audit needed. At most 5 pending
  uploads per 24 hours.
- "direct" (scope video.publish): posts straight away. Until TikTok audits the app, every post is
  SELF_ONLY (only you can see it) and the account must be set to private. TikTok's guidelines say
  the audit does not accept tools that only post to accounts you or your team manage.
Tokens: access 24 h, refresh 365 days; TikTok may rotate the refresh token, so it is saved back.
Rate limit: 6 requests per minute per token.
"""
import time

from . import config, http
from .base import Adapter, PostingError, Result

API = "https://open.tiktokapis.com"
MB = 1024 * 1024
MIN_CHUNK, MAX_CHUNK = 5 * MB, 64 * MB


def chunk_plan(size, chunk=10 * MB):
    """(chunk_size, count) by TikTok's rules: 5-64 MB chunks, the last one absorbs the remainder
    (up to 128 MB), files under 5 MB go whole, at most 1000 chunks."""
    if size <= 0:
        raise PostingError("tiktok: empty file")
    if size < MIN_CHUNK:
        return size, 1
    chunk = max(MIN_CHUNK, min(chunk, MAX_CHUNK))
    if size < chunk:
        return size, 1
    count = size // chunk
    if count > 1000:
        raise PostingError("tiktok: file too large for 1000 chunks")
    return chunk, count


class TikTok(Adapter):
    name = "tiktok"
    poll_every = 10
    poll_max = 600

    def __init__(self, clock=time.time, sleep=time.sleep):
        self.clock, self.sleep = clock, sleep

    def _mode(self, post):
        m = post.options.get("mode") or config.env("TIKTOK_MODE", "inbox")
        if m not in ("inbox", "direct"):
            raise PostingError(f"tiktok: unknown mode {m}")
        return m

    def ready(self):
        t = config.read_tokens("tiktok") or {}
        out = [] if t.get("refresh_token") else ["tiktok: no account token (run auth.py tiktok)"]
        if not (config.env("TIKTOK_CLIENT_KEY") or t.get("client_key")):
            out.append("tiktok: TIKTOK_CLIENT_KEY missing")
        if not (config.env("TIKTOK_CLIENT_SECRET") or t.get("client_secret")):
            out.append("tiktok: TIKTOK_CLIENT_SECRET missing")
        return out

    def describe(self, post):
        if self._mode(post) == "inbox":
            return "TikTok upload to your inbox; you finish the post in the app"
        return f"TikTok direct post as {self._privacy(post)}"

    @staticmethod
    def _privacy(post):
        return post.options.get("privacy_level", "SELF_ONLY")

    def _token(self):
        t = config.read_tokens("tiktok")
        if not t:
            raise PostingError("tiktok: not authorised (run auth.py tiktok)")
        now = self.clock()
        if t.get("access_token") and t.get("expires_at", 0) - now > 300:
            return t["access_token"]
        _, _, body = http.request("POST", f"{API}/v2/oauth/token/", form={
            "client_key": config.env("TIKTOK_CLIENT_KEY", t.get("client_key")),
            "client_secret": config.env("TIKTOK_CLIENT_SECRET", t.get("client_secret")),
            "grant_type": "refresh_token", "refresh_token": t["refresh_token"]})
        if "access_token" not in body:
            raise PostingError(f"tiktok: token refresh failed: {body.get('error_description') or body}")
        t.update(access_token=body["access_token"], expires_at=now + int(body.get("expires_in", 86400)),
                 refresh_token=body.get("refresh_token", t["refresh_token"]))
        if body.get("refresh_expires_in"):
            t["refresh_expires_at"] = now + int(body["refresh_expires_in"])
        config.write_tokens("tiktok", t)
        return t["access_token"]

    @staticmethod
    def _check(body, step):
        err = (body or {}).get("error") or {}
        if err.get("code") not in (None, "", "ok"):
            raise PostingError(f"tiktok {step}: {err.get('code')}: {err.get('message', '')}")
        return body.get("data") or {}

    def publish(self, post):
        size = post.check_file()
        mode = self._mode(post)
        token = self._token()
        auth = {"Authorization": f"Bearer {token}"}
        chunk, count = chunk_plan(size)
        source = {"source": "FILE_UPLOAD", "video_size": size,
                  "chunk_size": chunk, "total_chunk_count": count}

        if mode == "inbox":
            _, _, body = http.request("POST", f"{API}/v2/post/publish/inbox/video/init/",
                                      json_body={"source_info": source}, headers=auth)
        else:
            _, _, info = http.request("POST", f"{API}/v2/post/publish/creator_info/query/",
                                      json_body={}, headers=auth)
            info = self._check(info, "creator_info")
            privacy = self._privacy(post)
            if privacy not in info.get("privacy_level_options", []):
                raise PostingError(f"tiktok: privacy {privacy} not allowed for this account; "
                                   f"allowed: {info.get('privacy_level_options')}")
            o = post.options
            post_info = {"title": (post.caption or post.title)[:2200], "privacy_level": privacy,
                         "disable_comment": bool(o.get("disable_comment", False)),
                         "disable_duet": bool(o.get("disable_duet", False)),
                         "disable_stitch": bool(o.get("disable_stitch", False)),
                         "brand_content_toggle": False,
                         "is_aigc": bool(o.get("is_aigc", False))}
            _, _, body = http.request("POST", f"{API}/v2/post/publish/video/init/",
                                      json_body={"post_info": post_info, "source_info": source},
                                      headers=auth)
        data = self._check(body, "init")
        publish_id, upload_url = data.get("publish_id"), data.get("upload_url")
        if not publish_id or not upload_url:
            raise PostingError(f"tiktok: init returned no upload url: {body}")

        with open(post.file, "rb") as fh:
            for i in range(count):
                start = i * chunk
                end = size if i == count - 1 else start + chunk  # last chunk takes the rest
                fh.seek(start)
                piece = fh.read(end - start)
                http.request("PUT", upload_url, data=piece, headers={
                    "Content-Type": "video/mp4", "Content-Length": str(len(piece)),
                    "Content-Range": f"bytes {start}-{end - 1}/{size}"}, want="raw")

        status = self._wait(publish_id, auth, mode)
        if mode == "inbox":
            return Result(publish_id, "", "waiting in your TikTok inbox: open the notification to post it")
        ids = status.get("publicaly_available_post_id") or status.get("publicly_available_post_id") or []
        note = "visible only to you (unaudited app)" if self._privacy(post) == "SELF_ONLY" else ""
        return Result(str(ids[0]) if ids else publish_id, "", note)

    def _wait(self, publish_id, auth, mode):
        done = {"SEND_TO_USER_INBOX"} if mode == "inbox" else {"PUBLISH_COMPLETE"}
        waited = 0
        while True:
            _, _, body = http.request("POST", f"{API}/v2/post/publish/status/fetch/",
                                      json_body={"publish_id": publish_id}, headers=auth)
            data = self._check(body, "status")
            st = data.get("status")
            if st in done:
                return data
            if st == "FAILED":
                raise PostingError(f"tiktok: post failed: {data.get('fail_reason', '')}")
            if waited >= self.poll_max:
                raise PostingError(f"tiktok: still {st} after {waited}s; publish_id {publish_id}")
            self.sleep(self.poll_every)
            waited += self.poll_every
