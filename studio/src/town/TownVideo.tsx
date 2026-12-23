import React from "react";
import { AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig, interpolate, spring } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import library from "./library.json";
import type { Beat, CastMember, TownStory, TownTiming, Vec2 } from "./types";
import { heightAt, poseAt, positionAt } from "./motion";
import { Actor, eyeHeight } from "./Character";
import { PLACES as TOWN_PLACES } from "./Places";
import { CloudVillage, CLOUD_SKY, Island, ISLAND_SKY, Rain } from "./Sky";

const PLACES: Record<string, React.FC> = { ...TOWN_PLACES, island: Island, clouds: CloudVillage };
const PLACE_SKY: Record<string, string> = { island: ISLAND_SKY, clouds: CLOUD_SKY };
// Light for a beat's "sky": background/fog color, sky light, sun (or moon) strength and color.
const LIGHT = {
  day: { bg: "", hemi: 1.1, amb: 0.35, sun: 2.2, sunColor: "#ffffff" },
  dusk: { bg: "#f5a37a", hemi: 0.8, amb: 0.3, sun: 1.6, sunColor: "#ffc89a" },
  night: { bg: "#1c2452", hemi: 0.45, amb: 0.25, sun: 0.9, sunColor: "#a9bfff" },
  rain: { bg: "#8a97a8", hemi: 0.85, amb: 0.4, sun: 1.0, sunColor: "#dfe6ef" },
} as const;
import { Hook, ReelCaptions, REEL_FONT } from "./ReelText";

const CAST = library.cast as Record<string, CastMember>;
const SKY = "#8fd0ff";
const FONT = '"Arial Black", "Arial Bold", Arial, "DejaVu Sans", sans-serif';

type ShotDef = { dist: number; h: number; look: number };
const SHOTS: Record<string, ShotDef> = {
  wide: { dist: 16, h: 6.5, look: 0.6 },
  medium: { dist: 6.2, h: 2.6, look: 0.75 },
  close: { dist: 3.4, h: 2.15, look: 0.95 },
  track: { dist: 5.4, h: 2.4, look: 0.8 },
  low: { dist: 4.2, h: 0.35, look: 0.85 },
  overhead: { dist: 6, h: 15, look: 0 },
};

/** Camera position and aim for a beat at progress p. */
function cameraFor(beat: Beat, p: number) {
  const cam = beat.camera;
  let target: Vec2 = [0, 0];
  let height = 2.1;
  let lift = 0; // how high the followed actor floats
  if (Array.isArray(cam.on)) target = cam.on;
  else {
    const cue = beat.actors.find((a) => a.who === cam.on) ?? beat.actors[0];
    if (cue) {
      // Wide shots frame the group; other shots follow one actor.
      if (!cam.on && cam.shot === "wide") {
        const ps = beat.actors.map((a) => positionAt(a, 0.5));
        target = [ps.reduce((s, q) => s + q[0], 0) / ps.length, ps.reduce((s, q) => s + q[1], 0) / ps.length];
      } else target = positionAt(cue, p);
      height = eyeHeight(CAST[cue.who]);
      lift = cam.on || cam.shot !== "wide" ? heightAt(cue, p) : 0;
    }
  }
  let def = SHOTS[cam.shot] ?? SHOTS.medium;
  if (cam.shot === "push") {
    const k = p * p * (3 - 2 * p);
    def = {
      dist: SHOTS.medium.dist + (SHOTS.close.dist - SHOTS.medium.dist) * k,
      h: SHOTS.medium.h + (SHOTS.close.h - SHOTS.medium.h) * k,
      look: SHOTS.medium.look + (SHOTS.close.look - SHOTS.medium.look) * k,
    };
  }
  const scale = cam.shot === "wide" || cam.shot === "overhead" ? 1 : Math.max(0.75, height / 2.1);
  const dist = def.dist * scale * (1 - 0.06 * p); // slow drift in keeps every shot alive
  const side = ((cam.side ?? 0) * Math.PI) / 180;
  // A floating actor: the camera rises with them, except a low shot, which stays down and looks up.
  const camLift = cam.shot === "low" ? 0 : lift;
  const pos = new THREE.Vector3(target[0] + Math.sin(side) * dist, Math.max(0.25, def.h * scale) + camLift, target[1] + Math.cos(side) * dist);
  const look = new THREE.Vector3(target[0], height * def.look + lift, target[1]);
  return { pos, look };
}

const Shot: React.FC<{ beat: Beat; p: number; dur: number }> = ({ beat, p, dur }) => {
  const camera = useThree((s) => s.camera);
  const { pos, look } = cameraFor(beat, p);
  // The sun and its shadow area stay put for the whole beat. If they moved with the camera, every
  // shadow edge would slide across the shadow map's pixels from frame to frame and shimmer.
  // The area covers everything the camera sees during the beat, so no shadow is cut off at its
  // edge partway through a moving shot; a close shot gets a smaller area and sharper shadows.
  const ends = [cameraFor(beat, 0), cameraFor(beat, 1)];
  const seen = ends.flatMap((e) => [e.pos, e.look]);
  const sun = seen.reduce((a, v) => a.add(v), new THREE.Vector3()).multiplyScalar(1 / seen.length);
  const far = Math.max(...seen.map((v) => Math.hypot(v.x - sun.x, v.z - sun.z)));
  const wide = beat.camera.shot === "wide" || beat.camera.shot === "overhead";
  const reach = Math.ceil(far + (wide ? 18 : 10));
  camera.position.copy(pos);
  camera.lookAt(look);
  camera.updateMatrixWorld();
  // Three.js doesn't apply a changed shadow area or light target on its own: the shadow camera keeps
  // its old projection and the target (not in the scene) keeps its old position. The video renders
  // in several browser tabs at once, each with its own history, so frames next to each other could
  // get different sun angles: a whole character lit in one frame and shaded in the next. Set both
  // explicitly before every frame.
  const light = React.useRef<THREE.DirectionalLight>(null);
  React.useLayoutEffect(() => {
    const l = light.current;
    if (!l) return;
    l.position.set(sun.x + 14, 24, sun.z + 10);
    l.target.position.set(sun.x, 0, sun.z);
    l.updateMatrixWorld();
    l.target.updateMatrixWorld();
    const c = l.shadow.camera;
    c.left = -reach;
    c.right = reach;
    c.top = reach;
    c.bottom = -reach;
    c.near = 1;
    c.far = 80;
    c.updateProjectionMatrix();
    l.shadow.needsUpdate = true;
  });
  const Place = PLACES[beat.place] ?? PLACES.street;
  const lit = LIGHT[beat.sky ?? "day"];
  const sky = lit.bg || PLACE_SKY[beat.place] || SKY;
  return (
    <>
      <color attach="background" args={[sky]} />
      <fog attach="fog" args={[sky, 45, 140]} />
      <hemisphereLight args={["#dff1ff", "#7aa05a", lit.hemi]} />
      <ambientLight intensity={lit.amb} />
      <directionalLight
        ref={light}
        position={[sun.x + 14, 24, sun.z + 10]}
        intensity={lit.sun}
        color={lit.sunColor}
        castShadow
        shadow-mapSize={[4096, 4096]}
        shadow-camera-left={-reach}
        shadow-camera-right={reach}
        shadow-camera-top={reach}
        shadow-camera-bottom={-reach}
        shadow-camera-near={1}
        shadow-camera-far={80}
        shadow-bias={-0.0003}
        shadow-normalBias={0.03}
        target-position={[sun.x, 0, sun.z]}
      />
      <Place />
      {beat.rain && <Rain dir={beat.rain} t={p * dur} around={camera.position} look={look} />}
      {beat.actors.map((cue, i) => {
        const m = CAST[cue.who];
        if (!m) return null;
        return <Actor key={`${cue.who}-${i}`} m={m} pose={poseAt(cue, p, dur, i + 1, beat.actors)} noShadow={cue.noShadow || beat.shadows === false} />;
      })}
    </>
  );
};

/** Word-by-word captions: one short phrase at a time, the spoken word highlighted. */
const Captions: React.FC<{ timing: TownTiming; t: number }> = ({ timing, t }) => {
  const { fps } = useVideoConfig();
  const frame = useCurrentFrame();
  const words = timing.words;
  let k = words.findIndex((w) => t >= w.start && t < w.end);
  if (k < 0) {
    // Between words: keep the last spoken phrase up until the next phrase starts, if close.
    const prev = [...words].reverse().find((w) => w.end <= t);
    if (!prev || t - prev.end > 0.6) return null;
    k = words.indexOf(prev);
  }
  const chunk = words[k].chunk;
  const line = words.filter((w) => w.chunk === chunk);
  const pop = spring({ frame: frame - Math.round(words[k].start * fps), fps, config: { damping: 12, stiffness: 220 }, durationInFrames: 8 });
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", top: 560 }}>
      <div style={{ maxWidth: 960, display: "flex", flexWrap: "wrap", justifyContent: "center", columnGap: 46, rowGap: 0, lineHeight: 1.15 }}>
        {line.map((w) => {
          const active = w === words[k];
          return (
            <span
              key={`${w.start}-${w.word}`}
              style={{
                display: "inline-block",
                fontFamily: FONT,
                fontWeight: 900,
                fontSize: 96,
                letterSpacing: 1,
                color: active ? "#ffe14d" : "#ffffff",
                transform: `scale(${active ? 1 + 0.08 * pop : 1})`,
                WebkitTextStroke: "4px #000",
                textShadow: "0 0 3px #000, 5px 5px 0 #000, -3px 3px 0 #000, 3px -3px 0 #000, -3px -3px 0 #000, 0 6px 14px rgba(0,0,0,0.55)",
              }}
            >
              {w.word.replace(/[,.;:]+$/, "")}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

const Title: React.FC<{ text: string; local: number }> = ({ text, local }) => {
  const o = interpolate(local, [0, 0.25], [0, 1], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 210 }}>
      <div
        style={{
          opacity: o,
          transform: `translateY(${(1 - o) * -30}px)`,
          fontFamily: FONT,
          fontWeight: 900,
          fontSize: 120,
          color: "#fff",
          letterSpacing: 4,
          WebkitTextStroke: "5px #000",
          textShadow: "6px 6px 0 #000, 0 8px 18px rgba(0,0,0,0.5)",
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  );
};

export type TownVideoProps = { story: TownStory; timing: TownTiming };

export const TownVideo: React.FC<TownVideoProps> = ({ story, timing }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = frame / fps;
  let i = timing.beats.findIndex((b) => t >= b.start && t < b.end);
  if (i < 0) i = Math.max(0, timing.beats.length - 1);
  const span = timing.beats[i] ?? { start: 0, end: 1 };
  const beat = story.beats[Math.min(i, story.beats.length - 1)];
  const dur = Math.max(0.1, span.end - span.start);
  const p = Math.min(1, Math.max(0, (t - span.start) / dur));
  const reel = story.style === "reel";
  return (
    <AbsoluteFill style={{ background: PLACE_SKY[beat.place] ?? SKY }}>
      <ThreeCanvas width={width} height={height} shadows camera={{ fov: 50, near: 0.3, far: 300 }} gl={{ antialias: true }}>
        <Shot beat={beat} p={p} dur={dur} />
      </ThreeCanvas>
      {reel ? (
        <>
          {story.hook && i === 0 && <Hook {...story.hook} local={t - span.start} end={dur} />}
          {story.end && i === timing.beats.length - 1 && <Hook line="" title={story.end} local={t - span.start} end={dur + 1} />}
          <ReelCaptions timing={timing} t={t} word={story.captions === "word"} />
        </>
      ) : (
        <>
          {beat.title && <Title text={beat.title} local={t - span.start} />}
          <Captions timing={timing} t={t} />
        </>
      )}
      {story.label && (
        <div style={{ position: "absolute", top: 70, left: 70, fontFamily: reel ? REEL_FONT : FONT, fontWeight: reel ? 800 : undefined, fontSize: 30, color: "#fff", opacity: 0.6, letterSpacing: 3 }}>
          {story.label}
        </div>
      )}
      {/* With music (scripts/make_music.py + mix_audio.py) the video plays the finished mix; otherwise the voice alone. */}
      <Audio src={staticFile(`town/${story.id}/${story.music ? "mix" : "voice"}.wav`)} />
    </AbsoluteFill>
  );
};
