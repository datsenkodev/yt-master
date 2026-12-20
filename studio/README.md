# studio: Remotion video renderer

Renders vertical (1080×1920) MP4 parts from a JSON script. No paid video API needed.

## Setup (once)

Needs Node 20 or newer.

```
cd studio
npm install
```

The first render downloads a headless browser. If that fails, install Chromium yourself and set `BROWSER_PATH` to its executable.

## Media tools (free, offline, CPU)

Use a separate Python 3.11 environment for voice and images, so it doesn't clash with other tools. From the repo root:

```
python3.11 -m venv .venv-media
.venv-media/bin/pip install faster-whisper kokoro-onnx soundfile "diffusers==0.30.3" "transformers==4.44.2" "huggingface-hub==0.25.2" accelerate torch
mkdir -p models && cd models
curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
cd ..
```

- **Voice:** Kokoro 82M (Apache 2.0). Set `voice` and `speed` in the script file. Available voices are listed in the kokoro-onnx docs.
- **Images:** SD-Turbo (downloaded on first run, about 2 GB). Each image takes about 15 seconds on CPU. Images are 512×912, so they look softer at full size. Upscaling would help if quality matters.

Generated files under `studio/public/parts/` are not committed.

## Make a part

1. Copy `src/script/part1.json` to `src/script/part2.json`.
2. Each scene has `text` (voiceover), `image_prompt` (what the image shows), `image` (file name, e.g. `img_00.png`), and `template` (`still` for generated images; `hallway`, `figure`, `window` are shape-based fallbacks). Scene length follows the voice.
3. Register the new part in `src/Root.tsx` (add it to the `parts` object).
4. Make the voice and captions, then render:
   ```
   ../.venv-media/bin/python scripts/make_images.py part2
   ../.venv-media/bin/python scripts/prepare_voice.py part2
   npm run render -- part2
   ```
   Output goes to `studio/out/part2.mp4`.

To preview and tweak in the browser: `npm run studio`.

Templates live in `src/templates/index.tsx`. Add a new one there and register it in `TEMPLATES`.

## "In this town" shorts (3D, built in code)

Blocky 3D characters walk around a small town, a calm narrator tells the story, and the captions
light up word by word. Everything is drawn in code with Three.js inside Remotion, so the same
characters look the same in every shot and there is no AI video and no garbled text.
Runs offline on your own PC. A graphics card helps but is not required.

### Make the first video

From `studio/`, after the Setup and Media tools steps above (you only need `kokoro-onnx` and
`soundfile` in `.venv-media` for this, plus the two Kokoro model files in `models/`):

```
../.venv-media/bin/python scripts/town_voice.py town1
npm run render -- town1
```

On Windows the Python path is `..\.venv-media\Scripts\python`. The video goes to `out/town1.mp4`.

- `npm run render -- town1 --still=300` saves frame 300 as a PNG, to check a shot quickly.
- `npm run render -- town1 --frames=0-150` renders only the first 5 seconds.
- `npm run studio` opens the preview in the browser, where you can scrub through the story.
- No graphics card (or a black video)? Set `REMOTION_GL=swangle` to draw on the CPU. It is slower.
- `CONCURRENCY=4` sets how many frames render at once.
- After every full render, `scripts/check_flicker.py` scans the video for anything that flashes for
  a frame or two (z-fighting, shadow shimmer, a limb snapping). If it finds some, the render fails
  and pictures of the worst frames, with the flashing spots in magenta, go to `out/flicker/`.
  It uses the Python in `.venv-media` (or `PYTHON=...`); `--no-check` skips it.
- Both the voice step and every render also run `scripts/check_audio.py`, which fails on clipping,
  clicks at cuts, dropouts and breaths or gasps between phrases. Kokoro often ends a line with a short
  inhale or a breathy "huh"; the voice step keeps only the words of each line (found by their vowels,
  with the consonants that belong to them) and cuts the rest, using the same rule as the check. The voice never says a very short piece (like "Except...") on its own,
  because Kokoro garbles it ("Except-uh"); it says it together with the next piece and puts the pause
  in afterwards. Kokoro also holds the last sound of every sentence for half a second (four times
  longer than any other sound) and fills it with a gasp, a creak or an exhale. The voice step runs on a
  copy of the model with a cap on how long one sound may last (`models/kokoro-v1.0-capped.onnx`, made
  automatically the first time; needs `pip install onnx` in `.venv-media`) and cuts each sentence right
  after its last sound. A beat with only a word or two fails the voice step: give it a few more words.

### Write a new story

Stories are JSON files in `src/town/stories/`. Every file there becomes a video with the same id.
Each beat has the narration `text`, a `place`, a `camera` shot and the `actors` with their moves.
The town, the characters, the moves and the camera shots are listed in `src/town/library.json`.

```
npm run story -- prompt "everyone has to whisper" town2     # prompt to paste into any chat AI
npm run story -- gemini "everyone has to whisper" town2     # or let Gemini write it (needs GEMINI_API_KEY)
npm run story -- fix town2                                  # British spellings -> American English
npm run story -- check town2                                # check a story before rendering
../.venv-media/bin/python scripts/town_voice.py town2
npm run render -- town2
```

If you paste the prompt into a chat AI, save its JSON reply as `src/town/stories/town2.json` and run `check`.
Stories are for a US audience, in American English. The checker and the voice step refuse British
spellings and words ("forwards", "colour", "mum"); the list is `src/town/us-english.json`.
The checker also catches unknown characters, places outside the map, people moving faster than a
natural walk or run (which makes legs flicker), and stories that run over a minute.

### Direct the voice

The voice is Kokoro (free, Apache 2.0, runs on CPU). Each sentence is read with the style Kokoro
uses for long passages, which has more rise and fall than its default for short lines. In a story:

- `"voice": "am_puck"` picks the voice. Blend two with `"am_puck:0.7,am_fenrir:0.3"`.
  Lively male voices: `am_puck`, `am_fenrir`. Calmer: `am_michael`, `bm_lewis`. Female: `af_heart`.
- `"speed": 1.18` sets the overall pace.
- Per beat, `"say"` is the same words as `text` with different punctuation, to direct the read.
  `"Except... the dog."` adds a comic pause; captions still show `text`.
- Per beat, `"speed"` (0.75 to 1.25) and `"pause"` (seconds of silence before the beat).

### Story-short look ("reel" style): phrase captions, gold key words, music under the voice

Set `"style": "reel"` in a story (see `src/town/stories/reel1.json`) for the look of popular story shorts:

- Captions show a whole phrase at once (up to 30 letters on one line, broken at natural places),
  low on the screen, white with a dark edge, in Noto Sans Black (bundled in `public/fonts/`, free
  under the SIL Open Font License). Per beat, `"gold": ["bakery", "nothing at all"]` turns key words,
  numbers or a punchline gold.
- `"captions": "word"` shows one word at a time instead, big and bright yellow-green with a black edge
  (the other common story-short look). Word timing is estimated from the voice, not recognized, so
  a word can land a little early or late.
- `"hook": {"line": "In this town, ...", "title": "The Empty Loaf", "gold": ["Empty"]}` puts a title
  card at the top of the first shot.
- Shorter gaps between beats, so the cuts come every two or three seconds.
- `"music": {"mood": "hopeful"}` (or `curious`, `sad`; optional `bpm`, `seed`) adds background
  music made in code by `scripts/make_music.py`: piano, pad, bass and light drums, all synthesized,
  so there is nothing to license and it is safe for monetized videos. `"music": {"file": "track.mp3"}`
  uses your own track from `public/music/` instead (only with a license that allows monetized
  YouTube videos, for example the YouTube Audio Library's "no attribution required" tracks).
- `scripts/mix_audio.py` keeps the music about 20 dB under the voice while the narrator speaks, lets
  it rise 8 dB in pauses, and brings the mix to about -14 LUFS (YouTube's level, loud enough for a phone
  speaker) with a peak limiter. It fails if the music ever gets too close to the voice. The render then
  checks the video's sound: it fails if there is no audio track, the audio isn't AAC, it is too quiet
  to hear, or it clips or clicks.

```
../.venv-media/bin/python scripts/town_voice.py reel1
../.venv-media/bin/python scripts/make_music.py reel1
../.venv-media/bin/python scripts/mix_audio.py reel1
npm run render -- reel1
```

### Where things live

| File | What it holds |
|---|---|
| `src/town/library.json` | Cast (colors, hats, extras), places, moves, camera shots. Add a character here. |
| `src/town/Character.tsx` | The blocky person and dog models. |
| `src/town/Places.tsx` | Main Street and the town square. Add a new place here and to `PLACES`. |
| `src/town/motion.ts` | Walk, walk backwards, run, cheer, wave, shrug, stare, turn, bump. |
| `src/town/TownVideo.tsx` | Camera shots, lights, captions and the title. |
| `scripts/town_voice.py` | Voice-over (Kokoro) and word timing. Captions use the story text, so they are always spelled right. |
| `scripts/write_story.mjs` | Story prompt, Gemini writer and checker. |
| `scripts/check_flicker.py` | Flicker check that runs after every render. |
| `src/town/ReelText.tsx` | "reel" style captions and title card. |
| `scripts/make_music.py` | Background music made in code (no license needed). |
| `scripts/mix_audio.py` | Voice and music mix with ducking, and its check. |
| `scripts/check_audio.py` | Sound check (clipping, clicks, dropouts, breaths or gasps between phrases) after every voice-over and render. |

Characters and the town are original. Don't add other games' or shows' names, logos or characters.

## Rules for content

- Label fiction as fiction. Use the `label` field.
- Don't present invented events as true, and don't adapt other people's posts or stories without their written permission.
- Keep graphic violence and anything involving children's harm off screen.
