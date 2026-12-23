// Render one composition to MP4 (9:16).
//   node scripts/render.mjs part1
//   node scripts/render.mjs town1
// Optional: --frames=0-90 renders a slice, --still=120 saves one frame as PNG (quick checks).
// REMOTION_GL picks the WebGL backend for 3D stories: "angle" (default, uses your graphics card),
// "swangle" (CPU only, slower; use it on a machine without a GPU). CONCURRENCY sets parallel tabs.
// After a video renders, scripts/check_audio.py listens for clipping, clicks and dropouts, and
// scripts/check_flicker.py looks for anything that flashes for a frame or
// two (z-fighting, shadow shimmer). The render fails if it finds some; --no-check skips it.
import { bundle } from "@remotion/bundler";
import { renderMedia, renderStill, selectComposition } from "@remotion/renderer";
import path from "node:path";
import fs from "node:fs";
import { spawnSync } from "node:child_process";

const args = process.argv.slice(2);
const id = args.find((a) => !a.startsWith("--")) ?? "part1";
const opt = (name) => args.find((a) => a.startsWith(`--${name}=`))?.split("=")[1];

// Use the Chromium already in the environment if present; otherwise Remotion downloads its own.
const browserExecutable = process.env.BROWSER_PATH || null;
const chromiumOptions = { gl: process.env.REMOTION_GL || "angle" };
const concurrency = process.env.CONCURRENCY ? Number(process.env.CONCURRENCY) : null;

// Before anything renders: the voice must have no gasps (breathy tails after a phrase), clicks,
// dropouts or breaths. A voice that fails is fixed and made again; it never becomes a video.
{
  const voice = path.resolve("public", "town", id, "voice.wav");
  if (fs.existsSync(voice) && !args.includes("--no-check")) {
    const venv = path.resolve("..", ".venv-media", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
    const py = process.env.PYTHON || (fs.existsSync(venv) ? venv : process.platform === "win32" ? "python" : "python3");
    for (const [script, extra] of [["cut_tails.py", [id, voice, "--check"]], ["check_audio.py", [voice]]]) {
      const r = spawnSync(py, [path.resolve("scripts", script), ...extra], { stdio: "inherit" });
      if (r.error || r.status !== 0) {
        console.error(`VOICE: ${id}'s voice-over failed ${script} (see above). Run scripts/cut_tails.py ${id} or remake the voice.`);
        process.exit(1);
      }
    }
  }
}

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
  if (!args.includes("--no-check")) {
    const venv = path.resolve("..", ".venv-media", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
    const python = process.env.PYTHON || (fs.existsSync(venv) ? venv : process.platform === "win32" ? "python" : "python3");
    const check = spawnSync(python, [path.resolve("scripts/check_flicker.py"), out], { stdio: "inherit" });
    if (check.error) {
      console.error("flicker check could not run:", check.error.message, "(needs Python with numpy; set PYTHON, or pass --no-check)");
      process.exit(1);
    }
    if (check.status !== 0) {
      console.error("FLICKER: look at the pictures in out/flicker/, fix the scene, and render again.");
      process.exit(1);
    }
    // A story with a music bed: the voice was checked on its own when it was made; check the mix for clipping and clicks.
    const withMusic = fs.existsSync(path.resolve("public", "town", id, "mix.wav"));
    const sound = spawnSync(python, [path.resolve("scripts/check_audio.py"), out, ...(withMusic ? ["--music"] : [])], { stdio: "inherit" });
    if (sound.error || sound.status !== 0) {
      console.error("SOUND: the video's audio has a fault (see above). Remake the voice and render again.");
      process.exit(1);
    }
  }
}
