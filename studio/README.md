# studio: Remotion video renderer

Renders vertical (1080×1920) MP4 parts from a JSON script. No paid video API needed.

## Setup (once)

Needs Node 20 or newer.

```
cd studio
npm install
```

The first render downloads a headless browser. If that fails, install Chromium yourself and set `BROWSER_PATH` to its executable.

## Voiceover and captions (free, offline)

Voices come from Piper (open source). Install once from the repo root:

```
python3 -m venv .venv && .venv/bin/pip install piper-tts faster-whisper
mkdir -p models && cd models
curl -LO https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx
curl -LO https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json
cd ..
```

Piper voices are free to use, but check each voice's licence on its model card before publishing.

## Make a part

1. Copy `src/script/part1.json` to `src/script/part2.json`.
2. Each scene has a `template` (`hallway`, `figure` or `window`), `params` for that template, and `text` for the voiceover. Length follows the voice.
3. Register the new part in `src/Root.tsx` (add it to the `parts` object).
4. Make the voice and captions, then render:
   ```
   ../.venv/bin/python scripts/prepare_voice.py part2
   npm run render -- part2
   ```
   Output goes to `studio/out/part2.mp4`.

To preview and tweak in the browser: `npm run studio`.

Templates live in `src/templates/index.tsx`. Add a new one there and register it in `TEMPLATES`.

## Rules for content

- Label fiction as fiction. Use the `label` field.
- Don't present invented events as true, and don't adapt other people's posts or stories without their written permission.
- Keep graphic violence and anything involving children's harm off screen.
