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

## Rules for content

- Label fiction as fiction. Use the `label` field.
- Don't present invented events as true, and don't adapt other people's posts or stories without their written permission.
- Keep graphic violence and anything involving children's harm off screen.
