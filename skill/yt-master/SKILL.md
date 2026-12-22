---
name: yt-master
description: >-
  YouTube Shorts for a US audience. Two paths: make an "In this town" 3D story short from code
  (studio/), or turn a video file you own into Shorts. The clip path transcribes it,
  picks highlights, cuts them to 9:16 with burned-in subtitles, writes titles and descriptions, plans
  posting times, and after one confirmation uploads them to YouTube as private videos with a scheduled
  publish time. Use for "turn this video into shorts and post them", "clip this and schedule it",
  "yt-master <file>", "make an In this town short".
---

# yt-master

One video in. Scheduled Shorts out. Nothing uploads without a "yes".

## Audience: United States

Every Short is for US viewers. Write titles, descriptions, captions and narration in American English
(spelling and words: "forward", "color", "neighbor", "mom", "vacation"), use US references and units,
and plan times in US Eastern. The studio's story checker and voice step reject British spellings
(`studio/src/town/us-english.json`); `npm run story -- fix <id>` rewrites them.

Scripts live in `scripts/` next to this file. Use `YT_PY` for the Python with faster-whisper and yt-dlp
installed (default `python3`). Use `RUN=runs/<short-name>` for each job.

## Before you start

1. **Rights.** Ask once: "Is this video yours, or do you have rights to clip it?" If no, stop.
2. **Setup check.** `"$YT_PY" scripts/transcribe.py --help`. If it fails, say so and stop.
3. **Language and voice.** Content is American English for a US audience. If `~/.claude/youtube/voice.md` exists, read it. Titles and descriptions follow it.
4. **Upload credentials.** Uploading needs `~/.config/yt-master/youtube.json`, which the user creates
   on their own machine with `scripts/auth_youtube.py`. Do not ask for the secret in chat. If the file
   is missing, finish steps 1-6 and stop before upload.

## Steps (run them yourself, do not ask between steps)

1. **Ingest:** `"$YT_PY" scripts/pipeline.py ingest "<file-or-url>" --run $RUN`
   Produces `source.mp4`. A local file is the reliable path. YouTube URLs can be blocked by the sandbox.
2. **Transcribe:** `"$YT_PY" scripts/transcribe.py --run $RUN --model base` (English by default)
   Produces `transcript.json` with word timings. Use `small` for better accuracy if it is worth the wait.
3. **Highlights:** `"$YT_PY" scripts/highlights.py --run $RUN --n 8 --min 20 --max 60`
   Produces `candidates.json`. Read each candidate's preview. Drop weak hooks, merge duplicates, and
   adjust start and end to sentence boundaries. Save the kept ones as `$RUN/clips.json`:
   `[{"id": "clip_01", "start": 12.3, "end": 58.1}, ...]`. Keep 3-8 clips.
4. **Render:** `"$YT_PY" scripts/render.py --run $RUN`
   Produces `out/clip_NN.mp4` at 1080x1920 with burned-in subtitles and `out/clip_NN.ass`.
   Open one frame of each clip to check the subtitles are readable before going on.
5. **Write metadata.** For each clip, write `$RUN/metadata.json`:
   `{"clip_01": {"title": "...", "description": "...", "tags": ["..."]}}`.
   Use `/yt-package` for the title, `/yt-seo` for the description and tags, `/yt-script` to check the hook.
   Title max 100 characters. Tags max 500 characters combined. Never invent a number or testimonial.
6. **Plan.** `"$YT_PY" scripts/plan.py --run $RUN --metadata $RUN/metadata.json --days mon,wed,fri --time 18:00`
   Default zone is US Eastern (`America/New_York`). Pass `--tz` only if the user says otherwise. Writes `plan.json` with `"approved": false`.
   Use `/yt-plan` for slot advice: at most three Shorts a week.
7. **Show one table and ask "ship it, or change it?"** Columns: clip, timecodes, title, publish time
   (US Eastern). Do not upload anything yet.

## After the user says yes

8. Set `"approved": true` in `$RUN/plan.json`. Only do this for a "yes" the user gave in this conversation.
9. **Dry run:** `"$YT_PY" scripts/publish_youtube.py --run $RUN`. Show the output in one short block.
10. **Send:** `"$YT_PY" scripts/publish_youtube.py --run $RUN --send`. Report each video link and publish time.
    Stop at the first failure and show the error. Do not retry blindly.

## "In this town" story shorts (studio/)

Run from `studio/`. `PY` is `../.venv-media/bin/python` (`..\.venv-media\Scripts\python` on Windows).

1. **Write:** `npm run story -- prompt "<idea>" <id>` (paste into any chat AI and save the JSON as
   `src/town/stories/<id>.json`), or `npm run story -- gemini "<idea>" <id>` with `GEMINI_API_KEY`.
2. **Check and fix:** `npm run story -- fix <id>` then `npm run story -- check <id>`. Fix every problem it lists.
   Read each line yourself as a US viewer would: natural American English, correct grammar, a clear punchline.
3. **Voice:** `"$PY" scripts/town_voice.py <id>` (it fails on a sound fault or a beat too short to say cleanly; then reword the line), then `npm run story -- check <id>` again (walking speeds use the real timing).
4. **Render:** `npm run render -- <id>`. It fails if the flicker check finds a flash (look at `out/flicker/`,
   fix the scene, render again) or the sound check finds clipping, clicks, dropouts or breaths and gasps between phrases. Open a frame from the middle of every beat before going on.
5. **Package:** a title under 70 characters that states the strange rule, a short description, and 3 to 5
   hashtags including `#Shorts`. The video is labeled fiction on screen; keep it that way.
6. **Upload** only after the user says yes to the exact title, description, visibility and channel.
   The audience questions (made for kids, altered or synthetic content) are the user's to answer.

## Rules

- Uploads are always private until `publish_at`. YouTube makes them public then. Do not change this.
- Never run `--send` unless `plan.json` says `"approved": true` and the user said yes in this conversation.
- Never print or paste the contents of `~/.config/yt-master/youtube.json`.
- Each upload costs about 1,600 of the default 10,000 daily API units. Warn if a plan has more than five uploads.

## Posting to Instagram and TikTok too

`scripts/post.py` posts a job file to YouTube, Instagram and TikTok through their official APIs.
Same rule: dry run first, `--send` only when the job says `"approved": true` and the user said yes
in this conversation. Setup, limits and where secrets go: `POSTING.md`. Never ask for a token,
app secret or password in chat.

## Known limits

- Transcription runs on CPU. A 30-minute video can take several minutes with `base`.
- The center crop can cut off a second speaker. For interviews, say so; speaker tracking is not built yet.
- Google expires refresh tokens for apps left in "Testing" after about 7 days, so the user must re-run
  `auth_youtube.py` weekly. Moving the app to "In production" stops that, but `youtube.upload` is a
  sensitive scope, so Google may ask for verification. Check the current rules before relying on it.
