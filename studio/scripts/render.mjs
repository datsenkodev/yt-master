// Render one composition to MP4 (9:16). Usage: node scripts/render.mjs part1
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import path from "node:path";
import fs from "node:fs";

const id = process.argv[2] ?? "part1";
const entry = path.resolve("src/index.ts");
const out = path.resolve("out", `${id}.mp4`);
fs.mkdirSync(path.dirname(out), { recursive: true });

// Use the Chromium already in the environment if present; otherwise Remotion downloads its own.
const browserExecutable = process.env.BROWSER_PATH || null;

const serveUrl = await bundle({ entryPoint: entry });
const composition = await selectComposition({ serveUrl, id, browserExecutable });
await renderMedia({
  composition,
  serveUrl,
  codec: "h264",
  outputLocation: out,
  browserExecutable,
});
console.log("rendered", out);
