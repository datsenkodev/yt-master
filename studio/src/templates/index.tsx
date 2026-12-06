import React from "react";
import { AbsoluteFill, Img, interpolate, Easing } from "remotion";

export type SceneProps = {
  frame: number; // frame inside this scene
  frames: number; // total frames in this scene
  params: Record<string, string | number>;
};

const W = 1080;
const H = 1920;

// Corridor with doors. The camera moves down the hall; one door at `lit` glows.
export const Hallway: React.FC<SceneProps> = ({ frame, frames, params }) => {
  const p = interpolate(frame, [0, frames], [0, 1], { easing: Easing.inOut(Easing.quad), extrapolateRight: "clamp" });
  const lit = Number(params.lit ?? -1);
  const doors = [0, 1, 2, 3, 4, 5, 6, 7];
  const vx = W / 2, vy = H * 0.46;
  const near = 1 + (1 - p) * 4; // depth shrinks as we walk
  return (
    <AbsoluteFill style={{ background: "#0b0f12" }}>
      <svg width={W} height={H}>
        <polygon points={`0,0 ${W},0 ${vx + 40},${vy - 40} ${vx - 40},${vy - 40}`} fill="#15191d" />
        <polygon points={`0,${H} ${W},${H} ${vx + 40},${vy + 40} ${vx - 40},${vy + 40}`} fill="#1c1f22" />
        <polygon points={`0,0 ${vx - 40},${vy - 40} ${vx - 40},${vy + 40} 0,${H}`} fill="#101417" />
        <polygon points={`${W},0 ${vx + 40},${vy - 40} ${vx + 40},${vy + 40} ${W},${H}`} fill="#101417" />
        {doors.map((d) => {
          const z = (d + 1) * 1.1 - p * 1.1 + 0.5;
          if (z <= 0.6) return null;
          const s = 1 / (z / near);
          const dw = 260 * s, dh = 560 * s;
          const xL = vx - 40 - (vx - 40) * 0 - 300 * s;
          const yTop = vy - dh / 2 + (H * 0.02) * s;
          const isLit = d === lit;
          const fill = isLit ? "#f2c265" : "#2a2f33";
          return (
            <g key={d} opacity={interpolate(z, [0.6, 1.2, 9], [0, 1, 0.6], { extrapolateRight: "clamp" })}>
              <rect x={vx - 40 - 300 * s} y={yTop} width={dw} height={dh} fill={fill} />
              <rect x={vx + 40 + 40 * s} y={yTop} width={dw} height={dh} fill={isLit ? "#f2c265" : "#24292d"} />
              {isLit && <rect x={vx - 40 - 300 * s - 20 * s} y={yTop - 20 * s} width={dw + 40 * s} height={dh + 40 * s} fill="#f2c26522" />}
            </g>
          );
        })}
        <rect x={vx - 6} y={vy - 6} width={12} height={12} fill="#f2c265" opacity={0.6 + 0.4 * Math.sin(frame / 6)} />
      </svg>
    </AbsoluteFill>
  );
};

// Silhouette walking across a dim street, legs swinging.
export const Figure: React.FC<SceneProps> = ({ frame, frames, params }) => {
  const x = interpolate(frame, [0, frames], [-200, W + 200], { extrapolateRight: "clamp" });
  const swing = Math.sin(frame / 5) * 22;
  const dir = params.dir === "left" ? -1 : 1;
  return (
    <AbsoluteFill style={{ background: "linear-gradient(#0a0c12, #1a1d26 60%, #222)" }}>
      <svg width={W} height={H}>
        <rect x={0} y={H * 0.74} width={W} height={H * 0.26} fill="#15171c" />
        {[0.2, 0.5, 0.8].map((k) => (
          <rect key={k} x={W * k} y={H * 0.45} width={70} height={H * 0.29} fill="#2b2f38" />
        ))}
        <g transform={`translate(${dir > 0 ? x : W - x}, ${H * 0.74}) scale(${dir},1)`}>
          <circle cx={0} cy={-300} r={46} fill="#06070a" />
          <rect x={-55} y={-250} width={110} height={190} rx={40} fill="#06070a" />
          <rect x={-45} y={-70} width={34} height={150} fill="#06070a" transform={`rotate(${swing} -28 -70)`} />
          <rect x={11} y={-70} width={34} height={150} fill="#06070a" transform={`rotate(${-swing} 28 -70)`} />
        </g>
      </svg>
    </AbsoluteFill>
  );
};

// Night window with flickering lights and a slow zoom.
export const Window: React.FC<SceneProps> = ({ frame, frames }) => {
  const zoom = interpolate(frame, [0, frames], [1, 1.12]);
  const cells = Array.from({ length: 12 }, (_, i) => i);
  return (
    <AbsoluteFill style={{ background: "#07090d" }}>
      <div style={{ position: "absolute", inset: 0, transform: `scale(${zoom})`, transformOrigin: "center" }}>
        <svg width={W} height={H}>
          <rect x={160} y={300} width={760} height={1100} fill="#0e1218" stroke="#2a313b" strokeWidth={24} />
          {cells.map((i) => {
            const col = i % 3, row = Math.floor(i / 3);
            const on = Math.sin(frame / 7 + i * 1.7) > -0.2;
            return (
              <rect key={i} x={230 + col * 230} y={380 + row * 200} width={170} height={130}
                fill={on ? "#e8b85a" : "#1a2028"} opacity={on ? 0.85 : 1} />
            );
          })}
        </svg>
      </div>
    </AbsoluteFill>
  );
};


// Two generated shots cut together, each with its own slow move, plus film grain and vignette.
export const Still: React.FC<SceneProps> = ({ frame, frames, params }) => {
  const half = Math.max(frames / 2, 1);
  const first = frame < half;
  const k = first ? frame / half : (frame - half) / half;
  const dir = params.dir === "left" ? -1 : 1;
  const move = first ? k : 1 - k; // push-in then pull-back, so the shots feel different
  const scale = 1.03 + move * 0.1;
  const shiftX = dir * (k - 0.5) * (first ? 50 : -50);
  const src = first ? params.src : params.src2 ?? params.src;
  const flicker = 0.95 + 0.05 * Math.sin(frame / 3) * Math.sin(frame / 13);
  const seed = Math.floor(frame / 2) % 50;
  return (
    <AbsoluteFill style={{ background: "#000", overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `translateX(${shiftX}px) scale(${scale})`, transformOrigin: "center" }}>
        {src ? <Img src={String(src)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: `brightness(${flicker})` }} /> : null}
      </AbsoluteFill>
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at center, rgba(0,0,0,0) 50%, rgba(0,0,0,0.6) 100%)" }} />
      <AbsoluteFill style={{ opacity: 0.13, mixBlendMode: "overlay" }}>
        <svg width="1080" height="1920">
          <filter id="grain">
            <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={seed} stitchTiles="stitch" />
            <feColorMatrix type="saturate" values="0" />
          </filter>
          <rect width="1080" height="1920" filter="url(#grain)" />
        </svg>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const TEMPLATES: Record<string, React.FC<SceneProps>> = { hallway: Hallway, figure: Figure, window: Window, still: Still };
