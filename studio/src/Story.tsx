import React from "react";
import { AbsoluteFill, Audio, staticFile, useCurrentFrame } from "remotion";
import { TEMPLATES } from "./templates";

export type Scene = { template: string; params?: Record<string, string | number>; images?: string[] };
export type Script = { title: string; label: string; scenes: Scene[] };
export type Timing = {
  fps: number;
  duration: number;
  scenes: { start: number; end: number }[];
  words: { start: number; end: number; word: string }[];
};
export type StoryProps = { part: string; script: Script; timing: Timing };

const LINE = 4; // words per caption line

export const Story: React.FC<StoryProps> = ({ part, script, timing }) => {
  const frame = useCurrentFrame();
  const t = frame / timing.fps;

  let idx = timing.scenes.findIndex((s) => t >= s.start && t < s.end);
  if (idx < 0) idx = timing.scenes.length - 1;
  const scene = timing.scenes[idx];
  const def = script.scenes[idx];
  const Template = TEMPLATES[def.template] ?? TEMPLATES.hallway;
  const sceneFrames = Math.round((scene.end - scene.start) * timing.fps);
  const localFrame = Math.round((t - scene.start) * timing.fps);

  // Caption line: the group of LINE words that contains the word being spoken.
  const k = timing.words.findIndex((w) => t >= w.start - 0.05 && t <= w.end + 0.15);
  const lineStart = k < 0 ? -1 : Math.floor(k / LINE) * LINE;
  const line = lineStart < 0 ? [] : timing.words.slice(lineStart, lineStart + LINE);

  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <Template frame={localFrame} frames={sceneFrames} params={{ ...(def.params ?? {}), src: def.images?.[0] ? staticFile(`parts/${part}/${def.images[0]}`) : "", src2: def.images?.[1] ? staticFile(`parts/${part}/${def.images[1]}`) : "" }} />
      <Audio src={staticFile(`parts/${part}/voice.wav`)} />
      <div style={{ position: "absolute", top: 60, left: 60, fontSize: 34, color: "#fff", opacity: 0.7, fontFamily: "DejaVu Sans, Arial, sans-serif" }}>
        {script.label}
      </div>
      <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 260 }}>
        <div style={{ background: "rgba(0,0,0,0.55)", padding: "18px 30px", borderRadius: 16, maxWidth: 900, textAlign: "center", fontFamily: "DejaVu Sans, Arial, sans-serif", fontSize: 66, fontWeight: 700, color: "#fff", lineHeight: 1.25 }}>
          {line.map((w, i) => (
            <span key={lineStart + i} style={{ color: lineStart + i === k ? "#f2c265" : "#fff", marginRight: 14 }}>{w.word}</span>
          ))}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
