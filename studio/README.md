# studio: Remotion video renderer

Renders vertical (1080×1920) MP4 parts from a JSON script. No paid video API needed.

## Setup (once)

Needs Node 20 or newer.

```
cd studio
npm install
```

The first render downloads a headless browser. If that fails, install Chromium yourself and set `BROWSER_PATH` to its executable.

## Make a part

1. Copy `src/script/part1.json` to `src/script/part2.json`.
2. Edit the scenes: `text` is the on-screen line, `seconds` is its length, `background` is a colour.
3. Register the new part in `src/Root.tsx` (add it to the `parts` object).
4. Render:
   ```
   npm run render -- part2
   ```
   Output goes to `studio/out/part2.mp4`.

To preview and tweak in the browser: `npm run studio`.

## Rules for content

- Label fiction as fiction. Use the `label` field.
- Don't present invented events as true, and don't adapt other people's posts or stories without their written permission.
- Keep graphic violence and anything involving children's harm off screen.
