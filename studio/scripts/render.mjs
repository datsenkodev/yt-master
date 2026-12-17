// Render one composition to MP4 (9:16).
//   node scripts/render.mjs part1
//   node scripts/render.mjs town1
// Optional: --frames=0-90 renders a slice, --still=120 saves one frame as PNG (quick checks).
// REMOTION_GL picks the WebGL backend for 3D stories: "angle" (default, uses your graphics card),
// "swangle" (CPU only, slower; use it on a machine without a GPU). CONCURRENCY sets parallel tabs.
import { bundle } from "@remotion/bundler";
import { renderMedia, renderStill, selectComposition } from "@remotion/renderer";
import path from "node:path";
import fs from "node:fs";

const args = process.argv.slice(2);
const id = args.find((a) => !a.startsWith("--")) ?? "part1";
const opt = (name) => args.find((a) => a.startsWith(`--${name}=`))?.split("=")[1];

// Use the Chromium already in the environment if present; otherwise Remotion downloads its own.
const browserExecutable = process.env.BROWSER_PATH || null;
const chromiumOptions = { gl: process.env.REMOTION_GL || "angle" };
const concurrency = process.env.CONCURRENCY ? Number(process.env.CONCURRENCY) : null;

const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts") });
const composition = await selectComposition({ serveUrl, id, browserExecutable, chromiumOptions });
fs.mkdirSync(path.resolve("out"), { recursive: true });

const still = opt("still");
if (still !== undefined) {
  const out = path.resolve("out", `${id}-${still}.png`);
  await renderStill({ composition, serveUrl, output: out, frame: Number(still), browserExecutable, chromiumOptions });
  console.log("saved", out);
} else {
  const range = opt("frames")?.split("-").map(Number);
  const out = path.resolve("out", `${id}.mp4`);
  let last = -1;
  await renderMedia({
    composition,
    serveUrl,
    codec: "h264",
    crf: 18,
    outputLocation: out,
    browserExecutable,
    chromiumOptions,
    concurrency,
    frameRange: range ? [range[0], range[1]] : null,
    onProgress: ({ progress }) => {
      const pct = Math.floor(progress * 100);
      if (pct >= last + 5) {
        last = pct;
        console.log(`${pct}%`);
      }
    },
  });
  console.log("rendered", out);
}
