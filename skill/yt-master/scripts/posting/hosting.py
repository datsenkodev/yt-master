"""Instagram fetches the video from a public URL, so it has to sit somewhere for a few minutes.

SupabaseHost uploads to a private Storage bucket, hands Instagram a signed link that expires in an
hour, and deletes the file once the post is published. Needs SUPABASE_URL,
SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_SECRET_KEY) and SUPABASE_BUCKET (default "yt-master-posting").
"""
import os, uuid

from . import config, http
from .base import PostingError


class SupabaseHost:
    def __init__(self):
        self.url = (config.env("SUPABASE_URL") or "").rstrip("/")
        self.key = config.env("SUPABASE_SERVICE_ROLE_KEY") or config.env("SUPABASE_SECRET_KEY")
        self.bucket = config.env("SUPABASE_BUCKET", "yt-master-posting")

    def missing(self):
        out = []
        if not self.url:
            out.append("SUPABASE_URL")
        if not self.key:
            out.append("SUPABASE_SERVICE_ROLE_KEY")
        return out

    def _h(self, extra=None):
        h = {"apikey": self.key, "Authorization": f"Bearer {self.key}"}
        h.update(extra or {})
        return h

    def put(self, path):
        if self.missing():
            raise PostingError("video hosting not set up: " + ", ".join(self.missing()))
        name = f"{uuid.uuid4().hex}/{os.path.basename(path)}"
        size = os.path.getsize(path)
        with open(path, "rb") as fh:
            http.request("POST", f"{self.url}/storage/v1/object/{self.bucket}/{name}", data=fh,
                         headers=self._h({"Content-Type": "video/mp4", "Content-Length": str(size),
                                          "x-upsert": "true"}))
        _, _, body = http.request("POST", f"{self.url}/storage/v1/object/sign/{self.bucket}/{name}",
                                  json_body={"expiresIn": 3600}, headers=self._h())
        signed = body.get("signedURL") or body.get("signedUrl")
        if not signed:
            raise PostingError(f"supabase: no signed URL returned: {body}")
        return name, f"{self.url}/storage/v1{signed}"

    def remove(self, name):
        http.request("DELETE", f"{self.url}/storage/v1/object/{self.bucket}",
                     json_body={"prefixes": [name]}, headers=self._h())
