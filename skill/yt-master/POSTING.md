# Posting through the official APIs

`scripts/post.py` posts finished videos to YouTube, Instagram and TikTok with no browser.
One interface (`posting/base.py`), one adapter per platform (`posting/youtube.py`,
`posting/instagram.py`, `posting/tiktok.py`). Python standard library only: nothing to install.

```bash
python3 scripts/post.py --check                       # which platforms are set up
python3 scripts/post.py --job jobs/my-job.json        # dry run
python3 scripts/post.py --job jobs/my-job.json --send # needs "approved": true in the job
python3 -m unittest discover -s tests                 # offline tests, fake HTTP
```

A job lists posts (see `jobs/example.json`). Every post that goes out gets `remote_id`, `url`
and `posted_at` written back, so running `--send` again never posts it twice. It stops at the
first failure.

## What each platform allows (checked 21 Dec 2026)

| | YouTube | Instagram | TikTok |
|---|---|---|---|
| Public posts from your own app | Yes. Since 2 Nov 2026 uploads from unverified API projects are no longer forced private. | Yes, for an account you own: Standard Access, no App Review. | **Inbox mode:** yes, you tap the notification in TikTok and post. **Direct mode:** only "only me" (SELF_ONLY) and the account must be private, until TikTok audits the app, and the audit does not accept tools for your own accounts. |
| Account needed | Your channel | Professional (Creator or Business). No Facebook Page with Instagram Login. | Any; for direct mode it must be private while unaudited. |
| Limits | Upload ≈100 quota units; `videos.insert` has its own daily bucket (see Cloud Console). | 100 API posts per rolling 24 h (Meta's page also says 50 for carousels). | 6 requests/min per token; inbox: at most 5 pending uploads per 24 h. |
| Video hosting | Uploaded from your disk. | **Needs a public URL.** `post.py` puts the file in a private Supabase Storage bucket, hands Instagram a 1-hour signed link, deletes it after posting. | Uploaded from your disk in 5-64 MB chunks. |
| Tokens | Refresh token, long-lived once the OAuth app is "In production" (7 days in "Testing"). | 60 days, renewed automatically by `post.py` when used; re-run `auth.py instagram` if unused for 60 days. | Access 24 h, refresh 365 days (renewed and saved by `post.py`). |

## Where secrets live (never in the repo)

`~/.config/yt-master/.env` (or real environment variables, which win):

```
YT_CLIENT_ID=
YT_CLIENT_SECRET=
IG_APP_ID=
IG_APP_SECRET=
IG_REDIRECT_URI=
SUPABASE_URL=
SUPABASE_SERVICE_ROLE_KEY=
SUPABASE_BUCKET=yt-master-posting
TIKTOK_CLIENT_KEY=
TIKTOK_CLIENT_SECRET=
TIKTOK_REDIRECT_URI=
TIKTOK_SCOPES=user.info.basic,video.upload
TIKTOK_MODE=inbox
```

Account tokens are written by the auth scripts to `~/.config/yt-master/{youtube,instagram,tiktok}.json`
with mode 600. Set `YT_MASTER_CONFIG_DIR` to keep all of it somewhere else, such as a secret volume
on a server. `chmod 600 ~/.config/yt-master/.env`.

## One-time authorisation (on your own machine)

```bash
python3 scripts/auth_youtube.py   # opens a browser, local redirect on 127.0.0.1:8765
python3 scripts/auth.py instagram # prints a link; paste back the address you land on
python3 scripts/auth.py tiktok
```

## Sources

- Instagram content publishing: https://developers.facebook.com/docs/instagram-platform/content-publishing/
- Instagram platform overview (access levels): https://developers.facebook.com/documentation/instagram-platform/overview
- Business Login for Instagram (tokens): https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/business-login
- TikTok direct post: https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post
- TikTok inbox upload: https://developers.tiktok.com/docs/en/content-posting-api-reference-upload-video
- TikTok content sharing guidelines (audit): https://developers.tiktok.com/docs/en/content-sharing-guidelines
- TikTok media transfer (chunks): https://developers.tiktok.com/docs/en/content-posting-api-media-transfer-guide
- TikTok tokens: https://developers.tiktok.com/docs/en/oauth-user-access-token-management
- YouTube Data API revision history: https://developers.google.com/youtube/v3/revision_history
