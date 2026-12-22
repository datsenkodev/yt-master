// Places for stories set in the sky: a floating island (the Noon Flip series) and a village on
// the clouds above it. Same blocky look as the town, built from the same pieces.
import React from "react";
import * as THREE from "three";
import { Block } from "./Character";
import { House, Tree, Lamp } from "./Places";

type V3 = [number, number, number];

/** Posts people hold on to when gravity flips. Also listed in library.json (island "about"). */
export const ISLAND_POSTS: [number, number][] = [[-4.5, 1], [-1.5, 2.5], [1.5, 2.5], [4.5, 1], [-6, -4], [6, -4]];

const Post: React.FC<{ x: number; z: number }> = ({ x, z }) => (
  <group position={[x, 0, z]}>
    <Block p={[0, 0.7, 0]} s={[0.22, 1.4, 0.22]} c="#8a5a35" />
    <Block p={[0, 1.42, 0]} s={[0.32, 0.08, 0.32]} c="#c9a066" />
  </group>
);

/** The bell that rings at noon and midnight. */
const BellTower: React.FC<{ x: number; z: number }> = ({ x, z }) => (
  <group position={[x, 0, z]}>
    <Block p={[0, 3, 0]} s={[2.4, 6, 2.4]} c="#e9e1cf" />
    <Block p={[0, 6.4, 0]} s={[2.8, 0.4, 2.8]} c="#b9ad94" />
    {[-1, 1].map((sx) => [-1, 1].map((sz) => <Block key={`${sx}${sz}`} p={[sx * 1.15, 7.4, sz * 1.15]} s={[0.3, 1.6, 0.3]} c="#b9ad94" />))}
    <Block p={[0, 8.4, 0]} s={[3, 0.4, 3]} c="#9c4a3a" />
    <Block p={[0, 9.2, 0]} s={[1.6, 1.2, 1.6]} c="#9c4a3a" />
    {/* the bell, and a clock face with both hands up at twelve */}
    <Block p={[0, 7.2, 0]} s={[0.9, 0.9, 0.9]} c="#d9b44a" />
    <Block p={[0, 4.8, 1.22]} s={[1.5, 1.5, 0.05]} c="#ffffff" shadow={false} />
    <Block p={[0, 5.05, 1.26]} s={[0.12, 0.6, 0.04]} c="#22252c" shadow={false} />
  </group>
);

/** Rough underside of a floating landmass: stacked blocks that narrow downwards. */
const Underside: React.FC<{ p: V3; w: number; d: number; depth: number }> = ({ p, w, d, depth }) => (
  <group position={p}>
    {Array.from({ length: 4 }, (_, i) => {
      const k = 1 - i * 0.22;
      return <Block key={i} p={[i % 2 ? 0.6 : -0.4, -0.6 - i * (depth / 4), i % 2 ? -0.5 : 0.3]} s={[w * k, depth / 4 + 0.6, d * k]} c={i ? "#6b4a33" : "#7d5a3c"} />;
    })}
  </group>
);

const WALLS = ["#f2d8a7", "#a9d4e8", "#f0b7a4", "#c9e0b0", "#e8d0e8"];
const ROOFS = ["#c4453b", "#5d6b8a", "#3f7d5c", "#b05a8a"];

export const ISLAND_SKY = "#8fd0ff";

/** A small floating island: grass, a few houses, posts to hold, the bell tower, and sky all around. */
export const Island: React.FC = () => (
  <group>
    {/* the island top: grass, ending in a cliff edge; sky below and beyond */}
    <Block p={[0, -0.6, -4]} s={[34, 1.2, 34]} c="#6fb556" receive />
    <Block p={[0, -1.4, -4]} s={[33.6, 0.5, 33.6]} c="#7d5a3c" />
    <Underside p={[0, -1.6, -4]} w={30} d={30} depth={14} />
    {/* dirt path to the bell tower */}
    <Block p={[0, 0.015, -3]} s={[2.4, 0.03, 18]} c="#c9a978" shadow={false} />
    <BellTower x={0} z={-13} />
    <House x={-11} z={-6} side={-1} wall={WALLS[0]} roof={ROOFS[0]} />
    <House x={11} z={-9} side={1} wall={WALLS[1]} roof={ROOFS[1]} h={5.5} />
    <House x={-11} z={4} side={-1} wall={WALLS[2]} roof={ROOFS[2]} />
    <House x={11} z={2} side={1} wall={WALLS[3]} roof={ROOFS[3]} />
    {ISLAND_POSTS.map(([x, z], i) => <Post key={i} x={x} z={z} />)}
    <Tree x={-7} z={-11} />
    <Tree x={7.5} z={-14} s={1.2} />
    <Tree x={-8} z={7} s={0.9} />
    <Tree x={8} z={8} s={0.8} />
    <Lamp x={-3} z={-8} />
    <Lamp x={3} z={-8} />
    {/* distant islands floating in the sky */}
    {[[-40, 6, -70, 8], [35, 12, -90, 10], [70, -6, -60, 6], [-75, 18, -110, 12]].map(([x, y, z, s], i) => (
      <group key={i} position={[x, y, z]}>
        <Block p={[0, 0, 0]} s={[s, 1.2, s]} c="#6fb556" shadow={false} />
        <Block p={[0, -1.6, 0]} s={[s * 0.7, 2, s * 0.7]} c="#7d5a3c" shadow={false} />
        <Block p={[0, -3.4, 0]} s={[s * 0.35, 1.6, s * 0.35]} c="#6b4a33" shadow={false} />
      </group>
    ))}
    <SkyClouds y={-18} />
    <SkyClouds y={40} />
  </group>
);

/** Flat banks of cloud far away, above or below. */
const SkyClouds: React.FC<{ y: number }> = ({ y }) => (
  <group>
    {[[-50, -60], [30, -80], [70, -40], [-80, -100], [0, -120], [60, -130]].map(([x, z], i) => (
      <group key={i} position={[x, y + (i % 3) * 3, z]}>
        <Block p={[0, 0, 0]} s={[16, 3, 8]} c="#ffffff" shadow={false} />
        <Block p={[4, 1.6, 0]} s={[8, 3, 6]} c="#ffffff" shadow={false} />
      </group>
    ))}
  </group>
);

/** One puff of cloud: a few soft round lumps, their tops above the walking surface. */
const Puff: React.FC<{ x: number; z: number; s?: number }> = ({ x, z, s = 1 }) => (
  <group position={[x, 0, z]} scale={s}>
    {[[0, 0, 0, 1.6], [1.4, -0.2, 0.5, 1.2], [-1.3, -0.25, -0.4, 1.25], [0.3, -0.3, -1.3, 1.1]].map(([px, py, pz, r], i) => (
      <mesh key={i} position={[px, py - 0.8, pz]} castShadow receiveShadow>
        <icosahedronGeometry args={[r, 1]} />
        <meshStandardMaterial color="#fbfbff" roughness={1} flatShading />
      </mesh>
    ))}
  </group>
);

const CLOUD_WALLS = ["#f6e3f0", "#e3ecfb", "#fbf1dc", "#e7f6ea"];
const CLOUD_ROOFS = ["#a98bd8", "#7fa7d9", "#e39bb4", "#8cc7a5"];

export const CLOUD_SKY = "#ffd6e7";

/** The village on top of the clouds: soft white ground, pastel houses, puffs everywhere. */
export const CloudVillage: React.FC = () => (
  <group>
    <mesh position={[0, 0, -4]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
      <circleGeometry args={[26, 48]} />
      <meshStandardMaterial color="#f4f4fb" roughness={1} />
    </mesh>
    {/* the cloud edge: puffs all the way round, so the ground ends in soft lumps, not a line */}
    {Array.from({ length: 28 }, (_, i) => {
      const a = (i / 28) * Math.PI * 2;
      return <Puff key={i} x={Math.sin(a) * 25} z={-4 + Math.cos(a) * 25} s={1.6 + (i % 3) * 0.3} />;
    })}
    <House x={-11} z={-7} side={-1} wall={CLOUD_WALLS[0]} roof={CLOUD_ROOFS[0]} />
    <House x={11} z={-10} side={1} wall={CLOUD_WALLS[1]} roof={CLOUD_ROOFS[1]} h={5.5} />
    <House x={-11} z={3} side={-1} wall={CLOUD_WALLS[2]} roof={CLOUD_ROOFS[2]} />
    <House x={11} z={1} side={1} wall={CLOUD_WALLS[3]} roof={CLOUD_ROOFS[3]} />
    {/* the cloud bridge out to the edge where people jump home */}
    <Block p={[0, 0.03, -17]} s={[2.2, 0.06, 12]} c="#ffffff" />
    {[[-6, -2], [6, -3], [-4, 6], [5, 7], [0, -9]].map(([x, z], i) => <Puff key={i} x={x} z={z} s={0.7} />)}
    <SkyClouds y={30} />
    {/* far below: the island everyone came from */}
    <group position={[20, -40, -80]}>
      <Block p={[0, 0, 0]} s={[14, 1.2, 14]} c="#6fb556" shadow={false} />
      <Block p={[0, -2, 0]} s={[10, 3, 10]} c="#7d5a3c" shadow={false} />
    </group>
  </group>
);

// Rain: thin pale streaks in a box around what the camera looks at. Every drop's height is worked
// out from the beat's time alone (no state carried between frames), so the several browser tabs a
// render uses all agree. "up" runs the same drops towards the sky: time running backward.
// Drops are kept a few meters from the camera, so none comes close enough to turn into a thick
// stripe that flashes past in a frame or two.
const DROPS = 900;
const RAIN_BOX = { w: 26, h: 14, d: 26 };
const RAIN_SPEED = 6.5; // meters per second
const STREAK = 0.55;
export const Rain: React.FC<{ dir: "down" | "up"; t: number; around: THREE.Vector3; look: THREE.Vector3 }> = ({ dir, t, around, look }) => {
  const mesh = React.useRef<THREE.InstancedMesh>(null);
  const seeds = React.useMemo(() => {
    let a = 12345;
    const rnd = () => ((a = (a * 1103515245 + 12345) % 2147483648) / 2147483648);
    return Array.from({ length: DROPS }, () => [rnd(), rnd(), rnd(), 0.8 + 0.4 * rnd()]);
  }, []);
  React.useLayoutEffect(() => {
    const m = mesh.current;
    if (!m) return;
    const o = new THREE.Object3D();
    const sign = dir === "up" ? 1 : -1;
    seeds.forEach(([sx, sy, sz, sp], i) => {
      const x = look.x + (sx - 0.5) * RAIN_BOX.w;
      const z = look.z + (sz - 0.5) * RAIN_BOX.d;
      const fall = (sy * RAIN_BOX.h + sign * RAIN_SPEED * sp * t) % RAIN_BOX.h;
      const y = (fall + RAIN_BOX.h) % RAIN_BOX.h;
      o.position.set(x, y, z);
      const near = Math.hypot(x - around.x, y - around.y, z - around.z) < 3.2;
      o.scale.setScalar(near ? 0 : 1);
      o.rotation.set(0, 0, 0.06);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
    });
    m.instanceMatrix.needsUpdate = true;
  });
  return (
    <instancedMesh ref={mesh} args={[undefined, undefined, DROPS]} frustumCulled={false}>
      <boxGeometry args={[0.014, STREAK, 0.014]} />
      <meshBasicMaterial color="#dfeaf7" transparent opacity={0.5} depthWrite={false} />
    </instancedMesh>
  );
};
