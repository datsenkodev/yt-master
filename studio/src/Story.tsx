import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

export const FPS = 30;

export type Scene = { text: string; seconds: number; background: string };
export type StoryScript = { title: string; label: string; scenes: Scene[] };

export const Story: React.FC<{ script: StoryScript }> = ({ script }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  let start = 0;
  let current = script.scenes[0];
  for (const scene of script.scenes) {
    const end = start + scene.seconds * FPS;
    if (frame < end) {
      current = scene;
      break;
    }
    start = end;
  }
  const local = frame - start;
  const sceneFrames = current.seconds * FPS;
  const opacity = interpolate(local, [0, 12, sceneFrames - 12, sceneFrames], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill style={{ background: current.background, color: "#f5f5f5", fontFamily: "DejaVu Sans, Arial, sans-serif" }}>
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: 90, opacity }}>
        <div style={{ fontSize: 72, fontWeight: 700, lineHeight: 1.25, textAlign: "center" }}>{current.text}</div>
      </AbsoluteFill>
      <div style={{ position: "absolute", top: 60, left: 60, fontSize: 36, opacity: 0.7 }}>{script.label}</div>
      <div style={{ position: "absolute", bottom: 60, left: 60, right: 60, fontSize: 30, opacity: 0.6 }}>
        {script.title} · {Math.round((frame / durationInFrames) * 100)}%
      </div>
    </AbsoluteFill>
  );
};
