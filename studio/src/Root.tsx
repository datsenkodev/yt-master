import React from "react";
import { Composition, staticFile } from "remotion";
import { Story, Script, Timing } from "./Story";
import part1Script from "./script/part1.json";
import { TownVideo } from "./town/TownVideo";
import type { TownStory, TownTiming } from "./town/types";

const parts: Record<string, Script> = { part1: part1Script as Script };

// Every JSON file in src/town/stories becomes a composition with the same id.
declare const require: { context: (dir: string, sub: boolean, re: RegExp) => { keys(): string[]; (k: string): unknown } };
const storyFiles = require.context("./town/stories", false, /\.json$/);
const stories = storyFiles.keys().map((k) => storyFiles(k) as TownStory);

const emptyTiming: TownTiming = { fps: 30, duration: 10, beats: [], words: [] };

export const Root: React.FC = () => (
  <>
    {Object.entries(parts).map(([id, script]) => (
      <Composition
        key={id}
        id={id}
        component={Story}
        width={1080}
        height={1920}
        fps={30}
        durationInFrames={30 * 10}
        defaultProps={{ part: id, script, timing: { fps: 30, duration: 10, scenes: [], words: [] } as Timing }}
        calculateMetadata={async ({ props }) => {
          const res = await fetch(staticFile(`parts/${id}/timing.json`));
          const timing = (await res.json()) as Timing;
          return {
            durationInFrames: Math.ceil(timing.duration * timing.fps),
            props: { ...props, timing },
          };
        }}
      />
    ))}
    {stories.map((story) => (
      <Composition
        key={story.id}
        id={story.id}
        component={TownVideo}
        width={1080}
        height={1920}
        fps={30}
        durationInFrames={30 * 10}
        defaultProps={{ story, timing: emptyTiming }}
        calculateMetadata={async ({ props }) => {
          // timing.json comes from scripts/town_voice.py
          const res = await fetch(staticFile(`town/${story.id}/timing.json`));
          const timing = (await res.json()) as TownTiming;
          return { durationInFrames: Math.ceil(timing.duration * timing.fps), props: { ...props, timing } };
        }}
      />
    ))}
  </>
);
