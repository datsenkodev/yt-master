// "reel" style text: the look of story shorts. Captions show a whole phrase at once, low on the
// screen, white with a dark edge and key words in gold; the first shot carries a title card (hook).
import React from "react";
import { AbsoluteFill, continueRender, delayRender, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import type { TownTiming } from "./types";

// Noto Sans (SIL Open Font License, public/fonts/NotoSans-OFL.txt), bundled so renders never need the internet.
const FAMILY = "NotoSansReel";
const handle = typeof document !== "undefined" ? delayRender("font") : null;
if (typeof document !== "undefined") {
  new FontFace(FAMILY, `url(${staticFile("fonts/NotoSans.ttf")})`, { weight: "100 900", stretch: "62.5% 100%" })
    .load()
    .then((f) => {
      document.fonts.add(f);
      if (handle !== null) continueRender(handle);
    })
    .catch(() => handle !== null && continueRender(handle));
}
export const REEL_FONT = `"${FAMILY}", "Noto Sans", "Arial Black", sans-serif`;
export const GOLD = "#ffcd45";
const EDGE = "#15151c";
const WIDTH = 960; // usable width in px
const CHAR_W = 0.6; // average letter width of Noto Sans Black, in em

/** Font size that fits a line of `text` into WIDTH. */
function fit(text: string, size: number) {
  return Math.min(size, WIDTH / (CHAR_W * Math.max(1, text.length)));
}

const Word: React.FC<{ w: string; gold?: boolean; size: number }> = ({ w, gold, size }) => (
  <span
    style={{
      fontFamily: REEL_FONT,
      fontWeight: 900,
      fontSize: size,
      color: gold ? GOLD : "#ffffff",
      WebkitTextStroke: `${Math.round(size * 0.11)}px ${EDGE}`,
      paintOrder: "stroke fill",
      textShadow: `0 ${Math.round(size * 0.06)}px ${Math.round(size * 0.16)}px rgba(0,0,0,0.45)`,
      whiteSpace: "pre",
    }}
  >
    {w}
  </span>
);

/** One phrase at a time, from its first word until its last word ends (held a moment over short gaps). */
export const ReelCaptions: React.FC<{ timing: TownTiming; t: number; word?: boolean }> = ({ timing, t, word }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (word) return <WordCaption timing={timing} t={t} />;
  const lines: { start: number; end: number; words: TownTiming["words"] }[] = [];
  for (const w of timing.words) {
    const last = lines[lines.length - 1];
    if (last && last.words[0].chunk === w.chunk) {
      last.words.push(w);
      last.end = w.end;
    } else lines.push({ start: w.start, end: w.end, words: [w] });
  }
  const i = lines.findIndex((l, k) => t >= l.start && t < Math.min(l.end + 0.4, lines[k + 1]?.start ?? Infinity));
  if (i < 0) return null;
  const line = lines[i];
  const text = line.words.map((w) => w.word).join(" ");
  const size = fit(text, 74);
  // quick pop as the phrase appears: 3 frames from 92% to full size
  const local = frame - Math.round(line.start * fps);
  const s = interpolate(local, [0, 3], [0.92, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ alignItems: "center", top: 1300 }}>
      <div style={{ transform: `scale(${s})`, textAlign: "center", lineHeight: 1.1 }}>
        {line.words.map((w, k) => (
          <React.Fragment key={`${w.start}-${k}`}>
            {k > 0 && <Word w=" " size={size} />}
            <Word w={w.word} gold={w.gold} size={size} />
          </React.Fragment>
        ))}
      </div>
    </AbsoluteFill>
  );
};

/** Title card at the top of the first shot: the premise in small type, the title big, key words in gold. */
export const Hook: React.FC<{ line: string; title: string; gold?: string[]; part?: string; local: number; end: number }> = ({ line, title, gold = [], part, local, end }) => {
  const o = Math.min(
    interpolate(local, [0, 0.2], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
    interpolate(local, [end - 0.2, end], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
  );
  const marks = new Set(gold.flatMap((g) => g.toLowerCase().split(/\s+/)));
  const bare = (w: string) => w.toLowerCase().replace(/[^a-z0-9$']/g, "");
  const big = fit(title, 112);
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 170, opacity: o }}>
      {part && (
        <div style={{ textAlign: "center", lineHeight: 1.1, marginBottom: 6 }}>
          <Word w={part.toUpperCase()} gold size={44} />
        </div>
      )}
      {line && (
        <div style={{ textAlign: "center", lineHeight: 1.1 }}>
          <Word w={line} size={fit(line, 46)} />
        </div>
      )}
      <div style={{ textAlign: "center", lineHeight: 1.1, marginTop: 8 }}>
        {title.split(" ").map((w, k) => (
          <React.Fragment key={k}>
            {k > 0 && <Word w=" " size={big} />}
            <Word w={w} gold={marks.has(bare(w))} size={big} />
          </React.Fragment>
        ))}
      </div>
    </AbsoluteFill>
  );
};

export const NEON = "#e9ff3c";

/** One word at a time, big and bright yellow-green, in the middle low on the screen (the other common story-short look). */
const WordCaption: React.FC<{ timing: TownTiming; t: number }> = ({ timing, t }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const words = timing.words;
  const k = words.findIndex((w, i) => t >= w.start && t < Math.min(w.end + 0.35, words[i + 1]?.start ?? Infinity));
  if (k < 0) return null;
  const w = words[k];
  const text = w.word.replace(/^["']+|[,.;:!?"']+$/g, "");
  const size = fit(text, 118);
  const local = frame - Math.round(w.start * fps);
  const s = interpolate(local, [0, 2], [0.85, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ alignItems: "center", top: 1270 }}>
      <div style={{ transform: `scale(${s})` }}>
        <span
          style={{
            fontFamily: REEL_FONT,
            fontWeight: 900,
            fontSize: size,
            color: NEON,
            WebkitTextStroke: `${Math.round(size * 0.13)}px #000`,
            paintOrder: "stroke fill",
            textShadow: `0 ${Math.round(size * 0.07)}px ${Math.round(size * 0.12)}px rgba(0,0,0,0.6)`,
          }}
        >
          {text}
        </span>
      </div>
    </AbsoluteFill>
  );
};
