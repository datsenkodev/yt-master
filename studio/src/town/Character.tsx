import React from "react";
import type { CastMember } from "./types";
import type { Pose } from "./motion";

type V3 = [number, number, number];

// False inside an actor that casts no shadow (a shadow person, or someone who has lost theirs).
const CastsShadow = React.createContext(true);

// One solid block. Every model in the town is built from these, so the look stays consistent.
export const Block: React.FC<{ p: V3; s: V3; c: string; r?: V3; shadow?: boolean; receive?: boolean }> = ({
  p, s, c, r, shadow = true, receive = true,
}) => {
  const casts = React.useContext(CastsShadow);
  return (
    <mesh position={p} rotation={r} castShadow={shadow && casts} receiveShadow={receive}>
      <boxGeometry args={s} />
      <meshStandardMaterial color={c} roughness={0.85} metalness={0} />
    </mesh>
  );
};

const Face: React.FC<{ pose: Pose; z: number; y: number; w: number; eye?: string }> = ({ pose, z, y, w, eye = "#111" }) => {
  const eyeH = pose.blink ? 0.02 : 0.13;
  const mouth =
    pose.mouth === "o" ? <Block p={[0, y - 0.14, z]} s={[0.1, 0.11, 0.02]} c="#3a1414" shadow={false} />
    : pose.mouth === "flat" ? <Block p={[0, y - 0.13, z]} s={[0.18, 0.035, 0.02]} c="#3a1414" shadow={false} />
    : (
      <group>
        <Block p={[0, y - 0.15, z]} s={[0.16, 0.04, 0.02]} c="#3a1414" shadow={false} />
        <Block p={[-0.1, y - 0.12, z]} s={[0.05, 0.04, 0.02]} c="#3a1414" shadow={false} />
        <Block p={[0.1, y - 0.12, z]} s={[0.05, 0.04, 0.02]} c="#3a1414" shadow={false} />
      </group>
    );
  return (
    <group>
      <Block p={[-w, y, z]} s={[0.09, eyeH, 0.02]} c={eye} shadow={false} />
      <Block p={[w, y, z]} s={[0.09, eyeH, 0.02]} c={eye} shadow={false} />
      {!pose.blink && <Block p={[-w + 0.02, y + 0.03, z + 0.005]} s={[0.03, 0.03, 0.02]} c="#fff" shadow={false} />}
      {!pose.blink && <Block p={[w + 0.02, y + 0.03, z + 0.005]} s={[0.03, 0.03, 0.02]} c="#fff" shadow={false} />}
      {mouth}
    </group>
  );
};

const Person: React.FC<{ m: CastMember; pose: Pose }> = ({ m, pose }) => {
  const skin = m.skin ?? "#f1c79b";
  const shirt = m.shirt ?? "#888";
  const pants = m.pants ?? "#333";
  const hair = m.hair ?? "#333";
  const hatColor = m.hatColor ?? "#333";
  return (
    <group>
      {/* legs, swinging from the hip */}
      {[-1, 1].map((side) => (
        <group key={side} position={[side * 0.18, 0.9, 0]} rotation={[side * pose.leg, 0, 0]}>
          <Block p={[0, -0.42, 0]} s={[0.3, 0.84, 0.32]} c={pants} />
          {/* Shoe is a little bigger than the leg on every side, so no shoe face lies on a leg face. */}
          <Block p={[0, -0.835, 0.05]} s={[0.34, 0.13, 0.44]} c="#2a2320" />
        </group>
      ))}
      {/* torso */}
      <Block p={[0, 1.33, 0]} s={[0.8, 0.86, 0.42]} c={shirt} />
      {m.extra === "apron" && <Block p={[0, 1.18, 0.215]} s={[0.66, 0.78, 0.02]} c="#ffffff" />}
      {m.extra === "tag" && (
        <group>
          <Block p={[-0.16, 1.42, 0.215]} s={[0.24, 0.15, 0.02]} c="#ffffff" shadow={false} />
          <Block p={[-0.16, 1.475, 0.222]} s={[0.24, 0.04, 0.01]} c="#d23b3b" shadow={false} />
          <Block p={[-0.16, 1.405, 0.222]} s={[0.15, 0.02, 0.01]} c="#555555" shadow={false} />
        </group>
      )}
      {m.extra === "sash" && <Block p={[0, 1.38, 0.22]} s={[0.16, 1.05, 0.03]} c="#d23333" r={[0, 0, 0.62]} />}
      {m.extra === "bag" && (
        <group>
          <Block p={[-0.47, 1.02, 0.05]} s={[0.16, 0.42, 0.42]} c="#8a5a2b" />
          <Block p={[0, 1.38, 0.22]} s={[0.08, 1.0, 0.03]} c="#6e4520" r={[0, 0, -0.62]} />
        </group>
      )}
      {/* arms: swing forward/back (x) and lift out to the side (z) */}
      {[-1, 1].map((side) => (
        <group
          key={side}
          position={[side * 0.53, 1.68, 0]}
          rotation={[side < 0 ? pose.armL : pose.armR, 0, side * (side < 0 ? pose.raiseL : pose.raiseR)]}
        >
          <Block p={[0, -0.36, 0]} s={[0.25, 0.74, 0.28]} c={shirt} />
          <Block p={[0, -0.8, 0]} s={[0.23, 0.18, 0.26]} c={skin} />
        </group>
      ))}
      {/* head */}
      <group position={[0, 1.78, 0]} rotation={[0, pose.headYaw, pose.headTilt]}>
        <Block p={[0, 0.3, 0]} s={[0.6, 0.6, 0.58]} c={skin} />
        <Face pose={pose} z={0.296} y={0.36} w={0.13} eye={m.eyes} />
        {m.mustache && <Block p={[0, 0.24, 0.3]} s={[0.3, 0.06, 0.03]} c={hair} shadow={false} />}
        {m.hairStyle !== "bald" && !m.hat && (
          <group>
            {/* Hair faces stay at least 2 cm from the head's faces and from each other: closer than that,
                the front edge of the hair flashed against the forehead in the flicker check. */}
            <Block p={[0, 0.63, -0.02]} s={[0.66, 0.12, 0.7]} c={hair} />
            <Block p={[0, 0.42, -0.3]} s={[0.62, m.hairStyle === "long" ? 0.72 : 0.38, 0.08]} c={hair} />
            {m.hairStyle === "long" && <Block p={[-0.31, 0.3, -0.05]} s={[0.06, 0.6, 0.5]} c={hair} />}
            {m.hairStyle === "long" && <Block p={[0.31, 0.3, -0.05]} s={[0.06, 0.6, 0.5]} c={hair} />}
          </group>
        )}
        {m.hairStyle === "bald" && <Block p={[0, 0.38, -0.3]} s={[0.62, 0.18, 0.06]} c={hair} />}
        {m.hat === "cap" && (
          <group>
            <Block p={[0, 0.64, 0]} s={[0.64, 0.14, 0.64]} c={hatColor} />
            <Block p={[0, 0.6, 0.42]} s={[0.5, 0.05, 0.3]} c={hatColor} shadow={false} />
          </group>
        )}
        {m.hat === "chef" && (
          <group>
            <Block p={[0, 0.66, 0]} s={[0.56, 0.16, 0.56]} c={m.hatColor ?? "#ffffff"} />
            <Block p={[0, 0.92, 0]} s={[0.66, 0.38, 0.66]} c={m.hatColor ?? "#ffffff"} />
          </group>
        )}
        {m.hat === "tophat" && (
          <group>
            <Block p={[0, 0.62, 0]} s={[0.84, 0.05, 0.84]} c={hatColor} shadow={false} />
            <Block p={[0, 0.9, 0]} s={[0.5, 0.52, 0.5]} c={hatColor} />
            <Block p={[0, 0.7, 0]} s={[0.52, 0.08, 0.52]} c="#b8282f" />
          </group>
        )}
      </group>
    </group>
  );
};

const Dog: React.FC<{ m: CastMember; pose: Pose }> = ({ m, pose }) => {
  const fur = m.fur ?? "#b8743d";
  const ears = m.ears ?? "#6b3d1d";
  return (
    <group>
      {[[-1, 1], [1, 1], [-1, -1], [1, -1]].map(([sx, sz], i) => (
        <group key={i} position={[sx * 0.15, 0.4, sz * 0.27]} rotation={[(i === 0 || i === 3 ? 1 : -1) * pose.leg, 0, 0]}>
          {/* Legs cast a shadow on the ground but take none: the dog is often close to the camera, and
              thin shadow strips sliding across swinging legs read as flashing. */}
          <Block p={[0, -0.2, 0]} s={[0.13, 0.4, 0.13]} c={fur} receive={false} />
        </group>
      ))}
      <Block p={[0, 0.56, 0]} s={[0.44, 0.38, 0.82]} c={fur} />
      <Block p={[0, 0.55, 0.12]} s={[0.46, 0.3, 0.3]} c="#d93b3b" />
      <group position={[0, 0.7, -0.4]} rotation={[0.7 + pose.tail * 0.3, pose.tail, 0]}>
        <Block p={[0, 0.17, 0]} s={[0.09, 0.34, 0.09]} c={fur} />
      </group>
      <group position={[0, 0.84, 0.47]} rotation={[0, pose.headYaw, pose.headTilt]}>
        <Block p={[0, 0.02, 0]} s={[0.4, 0.38, 0.38]} c={fur} />
        <Block p={[0, -0.06, 0.25]} s={[0.24, 0.17, 0.16]} c={fur} />
        <Block p={[0, -0.01, 0.34]} s={[0.1, 0.07, 0.04]} c="#1a1110" shadow={false} />
        <Block p={[-0.2, 0.08, -0.02]} s={[0.07, 0.28, 0.2]} c={ears} />
        <Block p={[0.2, 0.08, -0.02]} s={[0.07, 0.28, 0.2]} c={ears} />
        <Block p={[-0.1, 0.1, 0.195]} s={[0.07, pose.blink ? 0.02 : 0.09, 0.02]} c="#111" shadow={false} />
        <Block p={[0.1, 0.1, 0.195]} s={[0.07, pose.blink ? 0.02 : 0.09, 0.02]} c="#111" shadow={false} />
        {pose.mouth === "o" && <Block p={[0, -0.15, 0.33]} s={[0.1, 0.06, 0.02]} c="#c4545f" shadow={false} />}
      </group>
    </group>
  );
};

/** A cast member at a pose. The group origin sits on the ground between the feet. */
// Height of the paving (LAYERS.pavement in Places.tsx) plus a hair, so soles never lie on a ground face.
const FLOOR = 0.034;
const SOLE = { y: -0.9, z: [-0.17, 0.27] }; // shoe sole relative to the hip (hip is 0.9 above the origin)

/**
 * How high to lift a walker so the lowest shoe corner just touches the floor. Done from the real leg
 * angles, so a planted foot stays on the road (no gap opening and closing under the sole, no toe
 * sinking into the road) and the body dips naturally when the legs are apart.
 */
function standHeight(pose: Pose): number {
  const lean = pose.lean;
  let low = Infinity;
  for (const side of [-1, 1]) {
    const th = side * pose.leg;
    for (const z0 of SOLE.z) {
      const y1 = 0.9 + SOLE.y * Math.cos(th) - z0 * Math.sin(th);
      const z1 = SOLE.y * Math.sin(th) + z0 * Math.cos(th);
      low = Math.min(low, y1 * Math.cos(lean) - z1 * Math.sin(lean));
    }
  }
  return -low;
}

export const Actor: React.FC<{ m: CastMember; pose: Pose; noShadow?: boolean }> = ({ m, pose, noShadow }) => {
  const scale = m.scale ?? 1;
  const lift = m.kind === "dog" || pose.fall ? FLOOR : FLOOR + standHeight(pose) * scale;
  return (
    <CastsShadow.Provider value={!(noShadow || m.noShadow)}>
    <group position={[pose.x, pose.y + lift, pose.z]} rotation={[0, pose.yaw, 0]} scale={scale}>
      <group rotation={[pose.fall + pose.lean, 0, 0]} position={[0, pose.fall ? 0.08 * Math.abs(pose.fall) : 0, 0]}>
        {m.kind === "dog" ? <Dog m={m} pose={pose} /> : <Person m={m} pose={pose} />}
      </group>
    </group>
    </CastsShadow.Provider>
  );
};

/** Eye height in meters, used to aim the camera. */
export const eyeHeight = (m: CastMember) => (m.kind === "dog" ? 0.9 : 2.1) * (m.scale ?? 1);
