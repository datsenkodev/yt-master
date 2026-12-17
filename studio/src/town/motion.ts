import type { ActorCue, Vec2 } from "./types";

// Everything an actor model needs to draw one frame.
export type Pose = {
  x: number;
  z: number;
  y: number; // hop height
  yaw: number; // radians, 0 = facing +z (the camera)
  fall: number; // radians, tipping over backwards
  lean: number; // radians, forward (+) or backward (-) lean
  leg: number; // leg swing, radians
  armL: number; // arm swing forward/back, radians
  armR: number;
  raiseL: number; // arm lifted out to the side, radians (0 = down, ~2.8 = straight up)
  raiseR: number;
  headYaw: number;
  headTilt: number;
  mouth: "smile" | "o" | "flat";
  blink: boolean;
  tail: number;
};

const deg = (d: number) => (d * Math.PI) / 180;
const clamp01 = (v: number) => Math.min(1, Math.max(0, v));
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const smooth = (k: number) => k * k * (3 - 2 * k);
const angleLerp = (a: number, b: number, k: number) => {
  let d = b - a;
  while (d > Math.PI) d -= 2 * Math.PI;
  while (d < -Math.PI) d += 2 * Math.PI;
  return a + d * k;
};

const STRIDE = 1.1; // metres per full walk cycle

/** Where an actor stands at progress p (0..1) of the beat. Used for camera targets and `look`. */
export function positionAt(cue: ActorCue, p: number): Vec2 {
  const to = cue.to ?? cue.at;
  const k = travelProgress(cue, p);
  return [lerp(cue.at[0], to[0], k), lerp(cue.at[1], to[1], k)];
}

function travelProgress(cue: ActorCue, p: number): number {
  const start = cue.delay ?? 0;
  switch (cue.move) {
    case "walk":
    case "walkBack":
    case "run":
      return clamp01((p - start) / Math.max(0.05, 1 - start - 0.04));
    case "turnWalk":
      return clamp01((p - start - 0.35) / Math.max(0.05, 0.61 - start));
    case "bump":
      return clamp01((p - start) / 0.5);
    default:
      return 0;
  }
}

/** The pose of one actor at progress p of a beat that lasts `dur` seconds. */
export function poseAt(cue: ActorCue, p: number, dur: number, seed: number, others: ActorCue[]): Pose {
  const t = p * dur; // seconds into the beat
  const to = cue.to ?? cue.at;
  const dx = to[0] - cue.at[0];
  const dz = to[1] - cue.at[1];
  const dist = Math.hypot(dx, dz);
  const travelYaw = dist > 0.01 ? Math.atan2(dx, dz) : deg(cue.face ?? 0);
  const [x, z] = positionAt(cue, p);
  const k = travelProgress(cue, p);
  const moving = dist > 0.01 && k > 0 && k < 1;
  const walked = k * dist;

  const pose: Pose = {
    x, z, y: 0,
    yaw: deg(cue.face ?? 0),
    fall: 0, lean: 0, leg: 0, armL: 0, armR: 0, raiseL: 0.08, raiseR: 0.08,
    headYaw: 0, headTilt: 0, mouth: "smile",
    blink: (t + seed * 0.77) % 3.1 < 0.12,
    tail: Math.sin(t * 9 + seed) * 0.5,
  };

  // Gentle breathing for anyone who is not moving.
  const breathe = Math.sin(t * 2.2 + seed) * 0.015;

  const swing = (phase: number, amp: number) => {
    pose.leg = Math.sin(phase) * amp;
    pose.armL = Math.sin(phase) * amp * 0.85;
    pose.armR = -Math.sin(phase) * amp * 0.85;
    pose.y = Math.abs(Math.cos(phase)) * 0.06;
  };

  switch (cue.move) {
    case "walk":
    case "run": {
      pose.yaw = travelYaw;
      const run = cue.move === "run";
      if (moving) swing((walked / (run ? STRIDE * 1.4 : STRIDE)) * Math.PI * 2, run ? 0.9 : 0.55);
      pose.lean = run && moving ? 0.18 : 0;
      break;
    }
    case "walkBack": {
      pose.yaw = travelYaw + Math.PI; // faces away from where it is going
      if (moving) {
        swing(-(walked / (STRIDE * 0.8)) * Math.PI * 2, 0.5);
        pose.lean = -0.08;
        // Glances back over the shoulder now and then.
        pose.headYaw = Math.max(0, Math.sin(t * 1.3 + seed)) * 0.9 * (seed % 2 ? 1 : -1);
      } else pose.y = breathe;
      break;
    }
    case "turn": {
      const kk = smooth(clamp01((p - (cue.delay ?? 0)) / 0.4));
      pose.yaw = angleLerp(deg(cue.face ?? 0), deg(cue.faceTo ?? (cue.face ?? 0) + 180), kk);
      pose.y = breathe;
      break;
    }
    case "turnWalk": {
      const kk = smooth(clamp01((p - (cue.delay ?? 0)) / 0.32));
      pose.yaw = angleLerp(deg(cue.face ?? 0), travelYaw, kk);
      if (moving) swing((walked / STRIDE) * Math.PI * 2, 0.5);
      else pose.y = breathe;
      break;
    }
    case "cheer": {
      const hop = Math.max(0, Math.sin(t * Math.PI * 2 * 1.4 + seed));
      pose.y = hop * 0.45;
      pose.raiseL = 2.7 + Math.sin(t * 9 + seed) * 0.15;
      pose.raiseR = 2.7 - Math.sin(t * 9 + seed) * 0.15;
      pose.mouth = "o";
      pose.tail = Math.sin(t * 18) * 0.8;
      break;
    }
    case "wave": {
      pose.raiseR = 2.5 + Math.sin(t * 10) * 0.35;
      pose.y = breathe;
      break;
    }
    case "shrug": {
      const s = Math.sin(clamp01(t / 0.6) * Math.PI * 0.5);
      pose.raiseL = 0.9 * s;
      pose.raiseR = 0.9 * s;
      pose.headTilt = 0.18 * s;
      pose.mouth = "flat";
      break;
    }
    case "stare": {
      pose.mouth = "o";
      pose.blink = false;
      pose.tail = 0;
      break;
    }
    case "bump": {
      pose.yaw = travelYaw + Math.PI;
      if (k < 1) {
        swing(-(walked / (STRIDE * 0.8)) * Math.PI * 2, 0.5);
        pose.lean = -0.08;
      } else {
        const f = smooth(clamp01((p - (cue.delay ?? 0) - 0.5) / 0.14));
        pose.fall = -1.45 * f;
        pose.raiseL = 1.6 * f;
        pose.raiseR = 1.6 * f;
        pose.leg = 0.5 * f;
        pose.mouth = "o";
      }
      break;
    }
    default:
      pose.y = breathe;
  }

  // Turn the head towards another actor, as far as a neck allows.
  if (cue.look) {
    const other = others.find((o) => o.who === cue.look);
    if (other) {
      const [ox, oz] = positionAt(other, p);
      let rel = Math.atan2(ox - x, oz - z) - pose.yaw;
      while (rel > Math.PI) rel -= 2 * Math.PI;
      while (rel < -Math.PI) rel += 2 * Math.PI;
      const limit = 1.1;
      const want = Math.max(-limit, Math.min(limit, rel));
      // Neck turns first, then the whole body follows for big angles.
      if (cue.move === "stare" || cue.move === "idle") {
        const body = rel - want;
        pose.yaw += body;
      }
      pose.headYaw = want;
    }
  }
  return pose;
}
