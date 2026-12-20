import React from "react";
import * as THREE from "three";
import { Block } from "./Character";

type V3 = [number, number, number];

// Heights of flat surfaces that lie on top of each other. Two faces at (nearly) the same height
// fight over which one the graphics card draws, and the loser shows through in flashing patches.
// Keep every layer at least LAYER_GAP above the one under it, or the GPU cannot tell which one is on top and they flicker.
export const LAYER_GAP = 0.02;
export const LAYERS = {
  grass: 0,
  pavement: 0.03, // road and plaza paving
  marking: 0.06, // top of road dashes and paving lines
} as const;

const Ground: React.FC<{ c: string; p?: V3; s: [number, number] }> = ({ c, p = [0, 0, 0], s }) => (
  <mesh position={p} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
    <planeGeometry args={s} />
    <meshStandardMaterial color={c} roughness={1} />
  </mesh>
);

const Roof: React.FC<{ p: V3; w: number; d: number; h: number; c: string; r?: number }> = ({ p, w, d, h, c, r = 0 }) => (
  <mesh position={p} rotation={[0, Math.PI / 4 + r, 0]} scale={[w / Math.SQRT2, 1, d / Math.SQRT2]} castShadow receiveShadow>
    <coneGeometry args={[1, h, 4]} />
    <meshStandardMaterial color={c} roughness={0.9} flatShading />
  </mesh>
);

// A house whose front faces the road. side = -1 for houses on the left (front faces +x), +1 on the right.
export const House: React.FC<{ x: number; z: number; side: number; wall: string; roof: string; h?: number }> = ({ x, z, side, wall, roof, h = 4 }) => {
  const front = x - side * 3.01;
  const win = (dz: number, y: number) => (
    <group key={`${dz}-${y}`}>
      <Block p={[front, y, z + dz]} s={[0.06, 1.1, 1.1]} c="#ffffff" shadow={false} />
      <Block p={[front - side * 0.02, y, z + dz]} s={[0.06, 0.9, 0.9]} c="#8fc6e8" shadow={false} />
    </group>
  );
  return (
    <group>
      <Block p={[x, h / 2, z]} s={[6, h, 6]} c={wall} />
      <Roof p={[x, h + 1.1, z]} w={6.8} d={6.8} h={2.2} c={roof} />
      <Block p={[front, 1.05, z]} s={[0.08, 2.1, 1.2]} c="#7a4a2a" shadow={false} />
      <Block p={[front - side * 0.04, 1.05, z + 0.4]} s={[0.06, 0.12, 0.12]} c="#e7c35a" shadow={false} />
      {win(-1.9, 1.6)}
      {win(1.9, 1.6)}
      {h > 4.5 && win(0, 3.6)}
      <Block p={[x + side * 0.8, h + 1.8, z - 1.2]} s={[0.6, 1.4, 0.6]} c="#8a4b3a" />
    </group>
  );
};

export const Tree: React.FC<{ x: number; z: number; s?: number }> = ({ x, z, s = 1 }) => (
  <group position={[x, 0, z]} scale={s}>
    <Block p={[0, 1.1, 0]} s={[0.4, 2.2, 0.4]} c="#7b5232" />
    <Block p={[0, 2.8, 0]} s={[2.2, 1.6, 2.2]} c="#4f9a44" />
    <Block p={[0, 3.9, 0]} s={[1.4, 1.0, 1.4]} c="#5cae4f" />
  </group>
);

export const Lamp: React.FC<{ x: number; z: number }> = ({ x, z }) => (
  <group position={[x, 0, z]}>
    <Block p={[0, 1.8, 0]} s={[0.16, 3.6, 0.16]} c="#30343b" />
    <Block p={[0, 3.75, 0]} s={[0.5, 0.4, 0.5]} c="#fff3c4" />
    <Block p={[0, 4.0, 0]} s={[0.6, 0.1, 0.6]} c="#30343b" />
  </group>
);

const Bench: React.FC<{ x: number; z: number; r?: number }> = ({ x, z, r = 0 }) => (
  <group position={[x, 0, z]} rotation={[0, r, 0]}>
    <Block p={[0, 0.5, 0]} s={[2, 0.12, 0.6]} c="#a0673a" />
    <Block p={[0, 0.9, -0.28]} s={[2, 0.5, 0.1]} c="#a0673a" />
    <Block p={[-0.85, 0.25, 0]} s={[0.12, 0.5, 0.5]} c="#30343b" />
    <Block p={[0.85, 0.25, 0]} s={[0.12, 0.5, 0.5]} c="#30343b" />
  </group>
);

const Clouds: React.FC = () => (
  <group>
    {[[-30, 34, -90], [20, 40, -110], [55, 30, -80], [-60, 44, -120], [0, 50, -140]].map(([x, y, z], i) => (
      <group key={i} position={[x, y, z]}>
        <Block p={[0, 0, 0]} s={[14, 3, 6]} c="#ffffff" shadow={false} />
        <Block p={[3, 2, 0]} s={[7, 3, 5]} c="#ffffff" shadow={false} />
        <Block p={[-4, 1.4, 0]} s={[5, 2, 4]} c="#ffffff" shadow={false} />
      </group>
    ))}
  </group>
);

const WALLS = ["#f2d8a7", "#a9d4e8", "#f0b7a4", "#c9e0b0", "#e8d0e8", "#f6efe0", "#b8c8f0"];
const ROOFS = ["#c4453b", "#5d6b8a", "#8a5a3b", "#3f7d5c", "#b05a8a"];

/** Main Street: a road running away from the camera, houses both sides. */
export const Street: React.FC = () => {
  const rows = [12, 4, -4, -12, -20, -28, -36, -44, -52, -60];
  return (
    <group>
      <Ground c="#7cbf5a" s={[400, 400]} />
      <Ground c="#5b5e66" p={[0, LAYERS.pavement, -30]} s={[6, 140]} />
      {Array.from({ length: 30 }, (_, i) => (
        <Block key={i} p={[0, LAYERS.marking - 0.01, 20 - i * 4.5]} s={[0.18, 0.02, 2]} c="#f2d04b" shadow={false} />
      ))}
      <Block p={[4.25, 0.06, -30]} s={[2.5, 0.12, 140]} c="#c9c4ba" shadow={false} />
      <Block p={[-4.25, 0.06, -30]} s={[2.5, 0.12, 140]} c="#c9c4ba" shadow={false} />
      {rows.map((z, i) => (
        <group key={z}>
          <House x={-10} z={z} side={-1} wall={WALLS[i % WALLS.length]} roof={ROOFS[i % ROOFS.length]} h={i % 3 === 0 ? 5.5 : 4} />
          <House x={10} z={z - 2} side={1} wall={WALLS[(i + 3) % WALLS.length]} roof={ROOFS[(i + 2) % ROOFS.length]} h={i % 3 === 1 ? 5.5 : 4} />
          <Tree x={-6.6} z={z - 4} s={0.9} />
          <Tree x={6.6} z={z - 6} s={0.9} />
          {i % 2 === 0 && <Lamp x={5.3} z={z} />}
          {i % 2 === 1 && <Lamp x={-5.3} z={z - 3} />}
        </group>
      ))}
      <Clouds />
    </group>
  );
};

/** Town square: fountain in the middle, bakery at the back, town hall on the left. */
export const Plaza: React.FC = () => (
  <group>
    <Ground c="#7cbf5a" s={[400, 400]} />
    <Ground c="#d8c8a8" p={[0, LAYERS.pavement, -4]} s={[30, 30]} />
    {Array.from({ length: 15 }, (_, i) => (
      <group key={i}>
        <Block p={[-14 + i * 2, LAYERS.marking - 0.01, -4]} s={[0.06, 0.02, 30]} c="#c4b38f" shadow={false} />
        <Block p={[0, LAYERS.marking - 0.01, -18 + i * 2]} s={[30, 0.02, 0.06]} c="#c4b38f" shadow={false} />
      </group>
    ))}
    {/* fountain */}
    <group position={[0, 0, -6]}>
      {/* Basin: outer wall, a stone ring on top, a short inner wall, and the water 10 cm below the ring. */}
      <mesh position={[0, 0.3, 0]} castShadow receiveShadow>
        <cylinderGeometry args={[2.2, 2.3, 0.6, 12, 1, true]} />
        <meshStandardMaterial color="#b9b6ae" roughness={0.9} flatShading />
      </mesh>
      <mesh position={[0, 0.6, 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <ringGeometry args={[1.95, 2.2, 12]} />
        <meshStandardMaterial color="#c6c3bb" roughness={0.9} flatShading />
      </mesh>
      <mesh position={[0, 0.55, 0]} receiveShadow>
        <cylinderGeometry args={[1.95, 1.95, 0.1, 12, 1, true]} />
        <meshStandardMaterial color="#a9a69e" roughness={0.9} flatShading side={THREE.BackSide} />
      </mesh>
      <mesh position={[0, 0.25, 0]} receiveShadow>
        <cylinderGeometry args={[1.94, 1.94, 0.5, 12]} />
        <meshStandardMaterial color="#5fb3e6" roughness={0.3} />
      </mesh>
      <Block p={[0, 1.2, 0]} s={[0.4, 1.4, 0.4]} c="#b9b6ae" />
      <mesh position={[0, 1.95, 0]} castShadow>
        <cylinderGeometry args={[0.8, 0.5, 0.3, 10]} />
        <meshStandardMaterial color="#b9b6ae" roughness={0.9} flatShading />
      </mesh>
      <Block p={[0, 2.2, 0]} s={[0.3, 0.5, 0.3]} c="#8ed0f5" shadow={false} />
    </group>
    {/* bakery */}
    <group position={[0, 0, -16]}>
      <Block p={[0, 3, 0]} s={[11, 6, 5]} c="#f7d9c4" />
      <Roof p={[0, 7, 0]} w={12} d={6} h={2} c="#a3423a" />
      {Array.from({ length: 11 }, (_, i) => (
        <Block key={i} p={[-5 + i, 3.9, 2.9]} s={[1, 0.25, 1.3]} c={i % 2 ? "#ffffff" : "#d8424a"} r={[0.35, 0, 0]} />
      ))}
      <Block p={[0, 5, 2.52]} s={[5, 0.9, 0.06]} c="#5b3a26" shadow={false} />
      {[-1.2, 0, 1.2].map((dx) => (
        <Block key={dx} p={[dx, 5, 2.57]} s={[0.8, 0.45, 0.04]} c="#e6b06a" shadow={false} />
      ))}
      <Block p={[-3, 1.7, 2.52]} s={[3, 1.8, 0.06]} c="#8fc6e8" shadow={false} />
      <Block p={[3, 1.7, 2.52]} s={[3, 1.8, 0.06]} c="#8fc6e8" shadow={false} />
      {[-3.8, -3, -2.2, 2.2, 3, 3.8].map((dx) => (
        <Block key={dx} p={[dx, 1.05, 2.7]} s={[0.6, 0.3, 0.35]} c="#d99a4e" />
      ))}
      <Block p={[0, 1.15, 2.52]} s={[1.4, 2.3, 0.08]} c="#7a4a2a" shadow={false} />
    </group>
    {/* town hall */}
    <group position={[-14, 0, -6]} rotation={[0, Math.PI / 2, 0]}>
      <Block p={[0, 3.5, -1]} s={[10, 7, 5]} c="#e9e4da" />
      <Roof p={[0, 8.2, -1]} w={11} d={6} h={2.4} c="#5d6b8a" />
      <Block p={[0, 0.2, 2]} s={[8, 0.4, 2]} c="#cfc9bd" />
      {[-3, -1, 1, 3].map((dx) => (
        <Block key={dx} p={[dx, 3, 2.4]} s={[0.6, 5.6, 0.6]} c="#ffffff" />
      ))}
      <Block p={[0, 6.1, 2.4]} s={[8.4, 0.6, 0.9]} c="#ffffff" />
    </group>
    <House x={15} z={-4} side={1} wall="#a9d4e8" roof="#c4453b" />
    <House x={15} z={4} side={1} wall="#f2d8a7" roof="#3f7d5c" />
    <Tree x={-8} z={4} />
    <Tree x={9} z={-12} />
    <Tree x={-8} z={-13} />
    <Bench x={7} z={2} r={-Math.PI / 2} />
    <Bench x={-6.5} z={-1} r={Math.PI / 2} />
    <Lamp x={5} z={-10} />
    <Lamp x={-5} z={5} />
    <Lamp x={6} z={6} />
    <Clouds />
  </group>
);

// The sky places live in Sky.tsx, which imports pieces from here; they're registered in TownVideo.
export const PLACES: Record<string, React.FC> = { street: Street, plaza: Plaza };
