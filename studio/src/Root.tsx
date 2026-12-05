import React from "react";
import { Composition } from "remotion";
import { Story, StoryScript, FPS } from "./Story";
import part1 from "./script/part1.json";

const parts: Record<string, StoryScript> = { part1: part1 as StoryScript };

const totalFrames = (s: StoryScript) =>
  Math.round(s.scenes.reduce((sum, sc) => sum + sc.seconds, 0) * FPS);

export const Root: React.FC = () => (
  <>
    {Object.entries(parts).map(([id, script]) => (
      <Composition
        key={id}
        id={id}
        component={Story}
        durationInFrames={totalFrames(script)}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{ script }}
      />
    ))}
  </>
);
