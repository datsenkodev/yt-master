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

const STRIDE = 1.1; // meters per full walk cycle
// Fastest leg cycle we draw, in cycles per second. At 30 fps a faster cycle moves a foot so far between
// frames that shoes seem to jump or flash, so a fast walker takes longer strides instead.
export const MAX_CYCLE_HZ = 1.7;
const SETTLE_DIST = 0.45; // meters over which a walker's stride grows from and shrinks to standing
const BLINK = 0.18; // seconds the eyes stay closed
const MAX_RUN_HZ = 2.4;

/** Where an actor stands at progress p (0..1) of the beat. Used for camera targets and `look`. */
export function positionAt(cue: ActorCue, p: number): Vec2 {
  const to = cue.to ?? cue.at;
  const k = travelProgress(cue, p);
  return [lerp(cue.at[0], to[0], k), lerp(cue.at[1], to[1], k)];
}

/** Height above the ground at progress p: floating up or falling down between `up` and `upTo`. */
export function heightAt(cue: ActorCue, p: number): number {
  const a = cue.up ?? 0;
  const b = cue.upTo ?? a;
  const k = clamp01((p - (cue.delay ?? 0)) / Math.max(0.05, 1 - (cue.delay ?? 0)));
  // rising starts slowly and speeds up (gravity gone); falling speeds up too
  return lerp(a, b, k * k);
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

/** Share of the beat an actor spends travelling (matches travelProgress). */
export function travelSpan(cue: ActorCue): number {
  const start = cue.delay ?? 0;
  switch (cue.move) {
    case "walk":
    case "walkBack":
    case "run":
      return Math.max(0.05, 1 - start - 0.04);
    case "turnWalk":
      return Math.max(0.05, 0.61 - start);
    case "bump":
      return 0.5;
    default:
      return 1;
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
    blink: (t + seed * 0.77) % 3.1 < BLINK, // at least 5 frames, so it reads as a blink, not a flash
    tail: Math.sin(t * 9 + seed) * 0.5,
  };

  // Gentle breathing for anyone who is not moving.
  const breathe = (1 + Math.sin(t * 2.2 + seed)) * 0.006; // never below 0, or feet sink into the road

  // Gait phase for a distance walked, with the leg cycle capped at MAX_CYCLE_HZ (see above).
  const travelTime = Math.max(0.05, dur * travelSpan(cue));
  const speed = dist / travelTime;
  const gait = (stride: number, maxHz: number) => (walked / Math.max(stride, speed / maxHz)) * Math.PI * 2;
  // Legs and arms ease in over the first steps and settle over the last ones. Without this a walker
  // who arrives stops mid-stride, and the limbs snap to standing in one frame (a visible flash).
  const settle = dist > 0.01 ? smooth(clamp01(Math.min(walked, dist - walked) / SETTLE_DIST)) : 1;
  const swing = (phase: number, amp0: number) => {
    const amp = amp0 * settle;
    pose.leg = Math.sin(phase) * amp;
    pose.armL = Math.sin(phase) * amp * 0.85;
    pose.armR = -Math.sin(phase) * amp * 0.85;
    // No bob here: Actor stands the body on its lowest shoe, which dips it as the legs part.
    pose.y = 0;
  };

  const above = heightAt(cue, p);
  switch (cue.move) {
    case "walk":
    case "run": {
      pose.yaw = travelYaw;
      const run = cue.move === "run";
      if (moving) swing(gait(run ? STRIDE * 1.4 : STRIDE, run ? MAX_RUN_HZ : MAX_CYCLE_HZ), run ? 0.9 : 0.55);
      pose.lean = run && moving ? 0.18 * settle : 0;
      break;
    }
    case "walkBack": {
      pose.yaw = travelYaw + Math.PI; // faces away from where it is going
      if (moving) {
        swing(-gait(STRIDE * 0.8, MAX_CYCLE_HZ), 0.5);
        pose.lean = -0.08 * settle;
        // Glances back over the shoulder now and then.
        pose.headYaw = Math.max(0, Math.sin(t * 1.3 + seed)) * 0.9 * settle * (seed % 2 ? 1 : -1);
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
      if (moving) swing(gait(STRIDE, MAX_CYCLE_HZ), 0.5);
      else pose.y = breathe;
      break;
    }
    case "hold": {
      // gripping a post with both hands, braced, a little shake from the pull
      pose.armL = -1.35;
      pose.armR = -1.35;
      pose.lean = 0.22;
      pose.leg = 0.12;
      pose.mouth = "flat";
      pose.y = Math.abs(Math.sin(t * 7 + seed)) * 0.03;
      break;
    }
    case "float": {
      // weightless: arms out, legs kicking slowly, the body turning over
      const k = clamp01((p - (cue.delay ?? 0)) / Math.max(0.05, 1 - (cue.delay ?? 0)));
      pose.raiseL = 1.5 + Math.sin(t * 2.2 + seed) * 0.35;
      pose.raiseR = 1.5 - Math.sin(t * 2.2 + seed) * 0.35;
      pose.leg = Math.sin(t * 2.6 + seed) * 0.35;
      pose.lean = deg(cue.spin ?? 0) * k;
      pose.mouth = "o";
      break;
    }
    case "cheer": {
      // A smooth bounce (no sharp turn at the bottom): an |sin| hop reversed in one frame, and in a
      // medium or close shot the face jumped so far between frames that the eyes and mouth flashed.
      const hop = Math.sin(t * Math.PI * 1.2 + seed) ** 2;
      pose.y = hop * 0.3;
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
        swing(-gait(STRIDE * 0.8, MAX_CYCLE_HZ), 0.5);
        pose.lean = -0.08 * settle;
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
  pose.y += above;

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
