---
name: yt-master
description: >-
  One link in, scheduled clips out. Give a YouTube video URL (your own video) and get clip candidates
  cut to 9:16, with titles, descriptions and tags, a proposed posting slot for each, and then, after the
  user confirms, schedule them in Postiz. Use for "turn this video into shorts and schedule them",
  "clip this and post it", "yt-master <url>", or any request to take a long video all the way to
  scheduled uploads.
---

# yt-master

One link in. Clips out, scheduled after one confirmation. Nothing is scheduled without a "yes".

Scripts live in `scripts/` next to this file. Set `YT_PY` to the Python that has ClipsAI and yt-dlp installed (default `python3`). Use `RUN=runs/<short-name>` for each job.

## Before you start

1. **Rights.** Ask once: "Is this video yours, or do you have rights to clip it?" If no, stop.
2. **Setup check.** Run `"$YT_PY" scripts/pipeline.py --help`. If ClipsAI is missing, say so and
   stop. Setup is in the README. Scheduling needs `POSTIZ_API_URL` and `POSTIZ_API_KEY` set.
3. **Voice.** If `~/.claude/youtube/voice.md` exists, read it. Every title and description follows it.

## Steps (run them yourself, do not ask between steps)

1. **Ingest:** `"$YT_PY" scripts/pipeline.py ingest "<url>" --run $RUN`
   Produces `source.mp4` and `meta.json`.
2. **Find clips:** `"$YT_PY" scripts/pipeline.py clips --run $RUN --max 8`
   Produces `clips.json` (ClipsAI transcript-based clip finding). Drop any clip under 20 seconds.
   Keep the clip whose first sentence can stand alone as a hook.
3. **Cut:** `"$YT_PY" scripts/pipeline.py cut --run $RUN`
   Produces `out/clip_NN.mp4` at 1080x1920.
4. **Package each clip.** For each kept clip, read its transcript span and write:
   - a hook check using `/yt-script` (run the hook through `hookscore.py`),
   - a title and thumbnail-text pair using `/yt-package`,
   - a description and tags using `/yt-seo`, kept under YouTube's 500-character tag limit.
5. **Propose a schedule.** Use `/yt-plan` for slots: three Shorts a week at most, not daily.
6. **Show the user one table and ask: "ship it, or change it?"** Columns: clip, timecodes, hook score,
   title, slot. Also list the first 2 lines of each description. Do not schedule anything yet.

## After the user says yes

7. Write `$RUN/plan.json` with `"approved": true`, one entry per confirmed clip, and the
   `integration_id` for each channel. To find channel ids, run
   `"$YT_PY" scripts/schedule.py integrations` (needs the Postiz env vars). If several channels are
   connected, ask which one.
8. **Dry run:** `"$YT_PY" scripts/schedule.py plan --run $RUN`. Show the output to the user in one
   short block.
9. **Send:** `"$YT_PY" scripts/schedule.py plan --run $RUN --send`. Report each post id and time.
   Postiz publishes at the scheduled time. Nothing else is needed from the user.

## Rules

- Never run `--send` without `"approved": true` that the user gave in this conversation.
- Default visibility is `unlisted`. Change it only if the user asks.
- Never invent a number, statistic or testimonial in a title or description.
- If a step fails, show the error and stop. Do not retry a failed upload blindly.
- Clip quality: the centre crop is fast but can cut off a second speaker. If the video is an
  interview, say so and offer ClipsAI speaker-tracked resize, which needs a Hugging Face token.

## Known limits

- ClipsAI works best on talking-head, narrative video. Screen recordings and b-roll-heavy videos
  give weaker clips.
- Transcription is slow on CPU. A 30-minute video can take a long time without a GPU.
- Postiz must be deployed separately (Docker or a VPS). This skill only calls its public API.
