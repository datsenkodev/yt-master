"""Offline tests for the posting module: no network, fake HTTP.

    python3 -m unittest discover -s skill/yt-master/tests
"""
import json, os, sys, tempfile, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

import post as cli  # noqa: E402
from posting import config, http, Post, PostingError  # noqa: E402
from posting.instagram import Instagram  # noqa: E402
from posting.tiktok import TikTok, chunk_plan, MB  # noqa: E402
from posting.youtube import YouTube  # noqa: E402


class FakeHTTP:
    """Answers requests from a list of (method, url-substring, response) in order."""

    def __init__(self, script):
        self.script, self.calls = list(script), []

    def __call__(self, method, url, **kw):
        self.calls.append((method, url, kw))
        if not self.script:
            raise AssertionError(f"unexpected request {method} {url}")
        m, frag, resp = self.script.pop(0)
        assert m == method and frag in url, f"expected {m} *{frag}*, got {method} {url}"
        status, headers, body = resp if isinstance(resp, tuple) else (200, {}, resp)
        if isinstance(body, Exception):
            raise body
        return status, headers, body


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        env = {"YT_MASTER_CONFIG_DIR": self.tmp.name}
        self.env = mock.patch.dict(os.environ, env, clear=False)
        self.env.start()
        for k in ("TIKTOK_MODE", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEY",
                  "YT_CLIENT_ID", "YT_CLIENT_SECRET", "TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET"):
            os.environ.pop(k, None)
        config._loaded = False
        self.video = os.path.join(self.tmp.name, "clip.mp4")
        with open(self.video, "wb") as fh:
            fh.write(b"\0" * 1234)

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def fake(self, script):
        f = FakeHTTP(script)
        p = mock.patch.object(http, "request", f)
        p.start()
        self.addCleanup(p.stop)
        return f


class ChunkPlan(unittest.TestCase):
    def test_small_file_goes_whole(self):
        self.assertEqual(chunk_plan(3 * MB), (3 * MB, 1))

    def test_remainder_rides_on_last_chunk(self):
        self.assertEqual(chunk_plan(25 * MB + 7), (10 * MB, 2))

    def test_exactly_five_mb(self):
        self.assertEqual(chunk_plan(5 * MB), (5 * MB, 1))


class ConfigTest(Base):
    def test_env_file_and_token_permissions(self):
        with open(os.path.join(self.tmp.name, ".env"), "w") as fh:
            fh.write("# comment\nIG_APP_ID='123'\n")
        self.assertEqual(config.env("IG_APP_ID"), "123")
        config.write_tokens("x", {"a": 1})
        self.assertEqual(config.read_tokens("x"), {"a": 1})
        self.assertEqual(os.stat(config.token_path("x")).st_mode & 0o777, 0o600)

    def test_redact_hides_tokens(self):
        self.assertNotIn("SECRET", http._redact("https://x/y?access_token=SECRET&a=1"))


class YouTubeTest(Base):
    def test_upload_public_short(self):
        config.write_tokens("youtube", {"client_id": "c", "client_secret": "s", "refresh_token": "r"})
        f = self.fake([
            ("POST", "oauth2.googleapis.com", {"access_token": "AT"}),
            ("POST", "upload/youtube/v3/videos", (200, {"Location": "https://up/session"}, {})),
            ("PUT", "https://up/session", {"id": "VID"}),
        ])
        res = YouTube().publish(Post(id="a", platform="youtube", file=self.video, title="T", caption="D"))
        self.assertEqual(res.url, "https://youtube.com/shorts/VID")
        meta = f.calls[1][2]["json_body"]
        self.assertEqual(meta["status"]["privacyStatus"], "public")
        self.assertNotIn("publishAt", meta["status"])

    def test_scheduled_is_private_until_then(self):
        meta = YouTube().metadata(Post(id="a", platform="youtube", file="x", title="T",
                                       publish_at="2026-12-22T18:00:00Z"))
        self.assertEqual(meta["status"]["privacyStatus"], "private")
        self.assertEqual(meta["status"]["publishAt"], "2026-12-22T18:00:00Z")


class FakeHost:
    def __init__(self):
        self.removed = []

    def missing(self):
        return []

    def put(self, path):
        return "n/clip.mp4", "https://host/signed"

    def remove(self, name):
        self.removed.append(name)


class InstagramTest(Base):
    def setUp(self):
        super().setUp()
        import time
        config.write_tokens("instagram", {"access_token": "T", "user_id": "42",
                                          "issued_at": time.time(), "expires_at": time.time() + 50 * 86400})

    def test_reel_flow_and_cleanup(self):
        host = FakeHost()
        f = self.fake([
            ("POST", "/42/media", {"id": "C1"}),
            ("GET", "/C1", {"status_code": "IN_PROGRESS"}),
            ("GET", "/C1", {"status_code": "FINISHED"}),
            ("POST", "/42/media_publish", {"id": "M1"}),
            ("GET", "/M1", {"permalink": "https://www.instagram.com/reel/abc/"}),
        ])
        ig = Instagram(host=host, sleep=lambda s: None)
        res = ig.publish(Post(id="p", platform="instagram", file=self.video, caption="Hi #fox"))
        self.assertEqual((res.remote_id, res.url), ("M1", "https://www.instagram.com/reel/abc/"))
        form = f.calls[0][2]["form"]
        self.assertEqual((form["media_type"], form["video_url"]), ("REELS", "https://host/signed"))
        self.assertEqual(host.removed, ["n/clip.mp4"])

    def test_processing_error_still_cleans_up(self):
        host = FakeHost()
        self.fake([("POST", "/42/media", {"id": "C1"}),
                   ("GET", "/C1", {"status_code": "ERROR", "status": "bad codec"})])
        with self.assertRaises(PostingError):
            Instagram(host=host, sleep=lambda s: None).publish(
                Post(id="p", platform="instagram", file=self.video))
        self.assertEqual(host.removed, ["n/clip.mp4"])

    def test_old_token_is_refreshed(self):
        import time
        now = time.time()
        config.write_tokens("instagram", {"access_token": "OLD", "user_id": "42",
                                          "issued_at": now - 40 * 86400, "expires_at": now + 20 * 86400})
        self.fake([("GET", "refresh_access_token", {"access_token": "NEW", "expires_in": 5184000})])
        self.assertEqual(Instagram(host=FakeHost())._token()["access_token"], "NEW")
        self.assertEqual(config.read_tokens("instagram")["access_token"], "NEW")


class TikTokTest(Base):
    def setUp(self):
        super().setUp()
        config.write_tokens("tiktok", {"refresh_token": "R1", "client_key": "k", "client_secret": "s"})

    def test_inbox_upload_and_rotated_refresh_token(self):
        f = self.fake([
            ("POST", "/v2/oauth/token/", {"access_token": "A", "expires_in": 86400, "refresh_token": "R2"}),
            ("POST", "/inbox/video/init/", {"data": {"publish_id": "P", "upload_url": "https://up/u"},
                                            "error": {"code": "ok"}}),
            ("PUT", "https://up/u", b""),
            ("POST", "/status/fetch/", {"data": {"status": "PROCESSING_UPLOAD"}, "error": {"code": "ok"}}),
            ("POST", "/status/fetch/", {"data": {"status": "SEND_TO_USER_INBOX"}, "error": {"code": "ok"}}),
        ])
        res = TikTok(sleep=lambda s: None).publish(Post(id="t", platform="tiktok", file=self.video))
        self.assertIn("inbox", res.note)
        self.assertEqual(config.read_tokens("tiktok")["refresh_token"], "R2")
        put = f.calls[2][2]
        self.assertEqual(put["headers"]["Content-Range"], "bytes 0-1233/1234")

    def test_direct_refuses_privacy_the_account_does_not_offer(self):
        self.fake([
            ("POST", "/v2/oauth/token/", {"access_token": "A", "expires_in": 86400}),
            ("POST", "/creator_info/query/", {"data": {"privacy_level_options": ["SELF_ONLY"]},
                                              "error": {"code": "ok"}}),
        ])
        post = Post(id="t", platform="tiktok", file=self.video,
                    options={"mode": "direct", "privacy_level": "PUBLIC_TO_EVERYONE"})
        with self.assertRaises(PostingError) as e:
            TikTok(sleep=lambda s: None).publish(post)
        self.assertIn("SELF_ONLY", str(e.exception))


class CliTest(Base):
    def job(self, approved):
        path = os.path.join(self.tmp.name, "job.json")
        with open(path, "w") as fh:
            json.dump({"approved": approved, "posts": [
                {"id": "y", "platform": "youtube", "file": "clip.mp4", "title": "T"}]}, fh)
        config.write_tokens("youtube", {"client_id": "c", "client_secret": "s", "refresh_token": "r"})
        return path

    def test_dry_run_sends_nothing(self):
        self.fake([])
        self.assertEqual(cli.run(self.job(True), send=False), 0)

    def test_unapproved_job_is_refused(self):
        self.fake([])
        self.assertEqual(cli.run(self.job(False), send=True), 2)

    def test_send_records_result_and_never_reposts(self):
        path = self.job(True)
        self.fake([
            ("POST", "oauth2", {"access_token": "AT"}),
            ("POST", "upload/youtube", (200, {"Location": "https://up/s"}, {})),
            ("PUT", "https://up/s", {"id": "V"}),
        ])
        self.assertEqual(cli.run(path, send=True), 0)
        saved = json.load(open(path))
        self.assertEqual(saved["posts"][0]["remote_id"], "V")
        self.assertEqual(saved["posts"][0]["file"], "clip.mp4")
        self.assertEqual(cli.run(path, send=True), 0)  # FakeHTTP is empty: a repost would raise


if __name__ == "__main__":
    unittest.main()
