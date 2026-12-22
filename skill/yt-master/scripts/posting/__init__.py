"""Post finished videos to YouTube, Instagram and TikTok through their official APIs.

One interface (`Adapter.publish(post) -> Result`), one adapter per platform. Secrets never live in
the repo: app ids and secrets come from the environment (or ~/.config/yt-master/.env), and the
per-account tokens that the platforms rotate live in ~/.config/yt-master/<platform>.json (mode 600).
"""
from .base import Post, Result, PostingError  # noqa: F401


def get_adapter(platform):
    if platform == "youtube":
        from .youtube import YouTube
        return YouTube()
    if platform == "instagram":
        from .instagram import Instagram
        return Instagram()
    if platform == "tiktok":
        from .tiktok import TikTok
        return TikTok()
    raise PostingError(f"unknown platform: {platform}")


PLATFORMS = ("youtube", "instagram", "tiktok")
