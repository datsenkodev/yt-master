import React from "react";
import { Composition, staticFile } from "remotion";
import { Story, Script, Timing } from "./Story";
import part1Script from "./script/part1.json";

const parts: Record<string, Script> = { part1: part1Script as Script };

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
  </>
);
