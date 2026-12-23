export type Vec2 = [number, number]; // ground position: x (left/right), z (towards the camera is +z)

export type MoveName =
  | "idle" | "walk" | "walkBack" | "run" | "cheer" | "wave" | "shrug"
  | "stare" | "turn" | "turnWalk" | "bump" | "hold" | "float";

export type ShotName = "wide" | "medium" | "close" | "push" | "track" | "low" | "overhead";

export type ActorCue = {
  who: string; // id from library.json cast
  at: Vec2; // where the actor starts
  to?: Vec2; // where the actor ends (walk, walkBack, run, turnWalk, bump)
  move: MoveName;
  face?: number; // yaw in degrees, 0 = facing the camera (+z), 180 = facing away
  faceTo?: number; // turn: yaw at the end
  look?: string; // another actor id to turn the head towards
  delay?: number; // 0..1 of the beat before the move starts
  up?: number; // height above the ground in meters at the start (floating)
  upTo?: number; // height at the end of the beat (rising or falling)
  spin?: number; // "float": degrees the body slowly tumbles over the beat
  noShadow?: boolean; // this actor casts no shadow in this beat
};

export type Beat = {
  text: string; // narration for this beat
  place: string; // id from library.json places
  camera: { shot: ShotName; on?: string | Vec2; side?: number };
  actors: ActorCue[];
  title?: string; // optional big text at the top of the screen
  say?: string; // same words as text, punctuation changed to direct the voice ("Except... the dog.")
  speed?: number; // voice pace for this beat, times the story's speed
  pause?: number; // extra silence in seconds before this beat
  gold?: string[]; // "reel" style: words (or a few words in a row) shown in gold in the captions
  sky?: "day" | "dusk" | "night" | "rain"; // light for this beat (default day)
  rain?: "down" | "up"; // rain in this beat; "up" falls towards the sky (time running backward)
  shadows?: false; // nobody in this beat casts a shadow (Shadow Night: every shadow has left for the night)
};

export type TownStory = {
  id: string;
  title: string;
  label?: string;
  // "reel": the story-short look. Captions a whole phrase at a time with gold key words, a title card
  // (hook) at the top of the first shot, faster pacing, and music under the voice.
  style?: "reel";
  captions?: "phrase" | "word"; // "reel" captions: a phrase at a time (default) or one word at a time in bright yellow
  hook?: { line: string; title: string; gold?: string[]; part?: string };
  end?: string; // "reel" style: a card at the top of the last shot, like "Part 2 soon"
  music?: { mood?: "hopeful" | "curious" | "sad"; bpm?: number; seed?: number; file?: string };
  voice?: string;
  speed?: number;
  beats: Beat[];
};

export type TownTiming = {
  fps: number;
  duration: number;
  beats: { start: number; end: number }[];
  words: { start: number; end: number; word: string; chunk: number; gold?: boolean }[];
};

export type CastMember = {
  kind: "person" | "dog";
  about: string;
  skin?: string; shirt?: string; pants?: string; hair?: string;
  hairStyle?: "short" | "long" | "bald";
  hat?: "cap" | "chef" | "tophat"; hatColor?: string;
  extra?: "bag" | "apron" | "sash" | "tag";
  mustache?: boolean;
  scale?: number;
  fur?: string; ears?: string;
  eyes?: string; // eye color (default near-black)
  noShadow?: boolean; // never casts a shadow (a shadow person)
};
