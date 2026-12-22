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
        for k in ("TIKTOK_MODE", "IG_USER_ID", "IG_USERNAME", "YT_CLIENT_ID", "YT_CLIENT_SECRET", "TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET"):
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


class InstagramTest(Base):
    def setUp(self):
        super().setUp()
        os.environ["IG_ACCESS_TOKEN"] = "TOK"
        self.addCleanup(os.environ.pop, "IG_ACCESS_TOKEN", None)

    def test_reel_resumable_upload_flow(self):
        f = self.fake([
            ("GET", "/me/assigned_instagram_accounts", {"data": [{"id": "42", "username": "foxpost_ig"}]}),
            ("POST", "graph.facebook.com/v26.0/42/media", {"id": "C1"}),
            ("POST", "rupload.facebook.com/ig-api-upload/C1", {"success": True}),
            ("GET", "/C1", {"status_code": "IN_PROGRESS"}),
            ("GET", "/C1", {"status_code": "FINISHED"}),
            ("POST", "/42/media_publish", {"id": "M1"}),
            ("GET", "/M1", {"permalink": "https://www.instagram.com/reel/abc/"}),
        ])
        res = Instagram(sleep=lambda s: None).publish(
            Post(id="p", platform="instagram", file=self.video, caption="Hi #fox"))
        self.assertEqual((res.remote_id, res.url), ("M1", "https://www.instagram.com/reel/abc/"))
        form = f.calls[1][2]["form"]
        self.assertEqual((form["media_type"], form["upload_type"]), ("REELS", "resumable"))
        up = f.calls[2][2]["headers"]
        self.assertEqual((up["Authorization"], up["file_size"], up["offset"]), ("OAuth TOK", "1234", "0"))

    def test_processing_error_is_reported(self):
        os.environ["IG_USER_ID"] = "42"
        self.addCleanup(os.environ.pop, "IG_USER_ID", None)
        self.fake([("POST", "/42/media", {"id": "C1"}),
                   ("POST", "rupload", {"success": True}),
                   ("GET", "/C1", {"status_code": "ERROR", "status": "bad codec"})])
        with self.assertRaises(PostingError) as e:
            Instagram(sleep=lambda s: None).publish(Post(id="p", platform="instagram", file=self.video))
        self.assertIn("bad codec", str(e.exception))

    def test_two_accounts_need_a_choice(self):
        self.fake([("GET", "assigned_instagram_accounts",
                    {"data": [{"id": "1", "username": "a"}, {"id": "2", "username": "b"}]})])
        with self.assertRaises(PostingError):
            Instagram().user_id()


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
