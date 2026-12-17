# yt-master — project status (2026-12-04)

## Goal
One YouTube link in → 9:16 clip candidates with titles/descriptions/tags → user confirms → scheduled in Postiz with no further manual work.

## Components

| Part | State |
|---|---|
| Skill `yt-master` (`skill/yt-master`) | Committed (67f71ba), pushed to origin/main. Installed at `~/.claude/skills/yt-master`. |
| Ingest (yt-dlp / local file) | Works for local files. YouTube URLs blocked by the environment proxy (403). |
| Clip finding (ClipsAI) | **Blocked.** Transcription fails: whisperx VAD / pyannote 3.1.1 mismatch (`parameter 'onset' does not exist`). |
| Cut to 9:16 (ffmpeg) | Works. Verified 1080x1920 output. |
| "In this town" 3D shorts (`studio/src/town`) | Phase 1 works (2026-12-17): blocky 3D characters, Main Street and town square, 11 moves, 7 camera shots, Kokoro voice, word-by-word captions. First story `town1` rendered (46 s). Story writer: prompt + checker tested; Gemini mode not tested (no key). |
| Scheduler (`scripts/schedule.py`) | Dry run tested locally. Live send not tested (Postiz API not yet reachable). |
| Postiz on Railway | Deployed. Public API still returns 502 while Postiz redeploys after the Redis change. |

## Railway (project `yt-master-postiz`, env `production`)

| Service | State |
|---|---|
| postgres | Online |
| redis | Online. Now password-protected (`REDIS_PASSWORD` secret, `--requirepass`). |
| temporal (auto-setup 1.29.7) | Online. Uses deprecated image; migrate to `temporalio/server` later. |
| elasticsearch 7.17 | Online after `RAILWAY_RUN_UID=0` fix and restart. Password-protected (`ELASTIC_PASSWORD` secret). |
| postiz | Redeploying with `REDIS_URL` now including the Redis password. |

Public URL: https://postiz-production-3f7f04f6.up.railway.app

## Security notes (honest assessment)
- **Shared credentials in the Default environment.** Railway and Hugging Face tokens are saved there and injected into any session on that environment. Rotate them when this work is done, or use a dedicated environment.
- **Postiz public API key** must go in through the secure form only. Never paste it into chat or commit it.
- **Redis/Postgres/Elasticsearch passwords** are generated secrets in Railway. They are not in the repo. Railway support no longer covers Redis because its variables and start command were edited by hand.
- **Postiz registration** is disabled (`DISABLE_REGISTRATION=true`). The first owner account must be created right after the service is reachable. Until then, anyone who finds the URL can register first.
- **Temporal** still runs an unpinned, deprecated image.
- **Transcription** is not working, so no clips can be produced yet.

## Open items
1. Confirm Postiz API returns non-502 and the owner account is created (user action).
2. Fix transcription (whisperx VAD / pyannote version) or switch the clip finder.
3. Generate a Postiz public API key in the UI and store it via secure form.
4. Connect a YouTube channel in Postiz (Google OAuth, user action).
5. Migrate Temporal to `temporalio/server`.
6. Rotate Railway and Hugging Face tokens after the test run.
7. Live end-to-end test: one clip scheduled via `schedule.py plan --send`.

## Not in the repo (on purpose)
Railway variables, API keys, Hugging Face token, Postiz owner credentials.
