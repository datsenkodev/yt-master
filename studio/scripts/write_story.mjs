// Story writer for "In this town" shorts.
//
//   node scripts/write_story.mjs prompt "everyone has to whisper"          print a prompt to paste into any chat AI
//   node scripts/write_story.mjs gemini "everyone has to whisper" town2    write src/town/stories/town2.json with Gemini (free tier)
//   node scripts/write_story.mjs check town2                               check a story file against the library
//   node scripts/write_story.mjs fix town2                                 rewrite British spellings in American English
//
// Stories are written for a US audience, in American English ("walk forward", "color", "mom").
// The model only picks from the library (cast, places, moves, shots), so every story renders
// with the same characters and nothing has to be drawn or generated.
// For `gemini`, set GEMINI_API_KEY (free key from Google AI Studio). GEMINI_MODEL picks the model.
import fs from "node:fs";
import path from "node:path";
import { findBritish, toAmerican, storyTexts } from "./us_english.mjs";

const STUDIO = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const LIB = JSON.parse(fs.readFileSync(path.join(STUDIO, "src/town/library.json"), "utf8"));
const STORIES = path.join(STUDIO, "src/town/stories");
const MAX_WORDS = 120; // about 50 seconds of narration

function buildPrompt(idea, id) {
  const example = JSON.parse(fs.readFileSync(path.join(STORIES, "town1.json"), "utf8"));
  const cast = Object.entries(LIB.cast).map(([k, v]) => `- ${k}: ${v.about}`).join("\n");
  const places = Object.entries(LIB.places).map(([k, v]) => `- ${k}: ${v.about} Keep actors inside x ${v.bounds.x.join("..")}, z ${v.bounds.z.join("..")}.`).join("\n");
  const moves = Object.entries(LIB.moves).map(([k, v]) => `- ${k}: ${v}`).join("\n");
  const shots = Object.entries(LIB.shots).map(([k, v]) => `- ${k}: ${v}`).join("\n");
  return `You write short, funny, wholesome "In this town" stories for a vertical video (YouTube Short).
The audience is in the United States. Write in natural, everyday American English: American spelling and
words ("forward", "backward", "toward", "color", "neighbor", "mom", "sidewalk", "vacation", "trash"),
correct grammar, and references a US viewer gets right away (no pounds, no "mates", no "queue").

Format: a calm narrator in the first person. Beat 1 starts with "In this town," and states one strange rule.
Then a quick roll call of townspeople who follow the rule, then "But me?" and how the narrator is different,
then the moment the narrator breaks the rule, how the town reacts, a twist, and a short punchline at the end.
Original characters only. No real people, brands, games or copyrighted characters. Nothing violent or scary.

Story idea: ${idea}

Rules for the JSON:
- id is "${id}". 10 to 16 beats. Each beat's "text" is one or two short sentences, at most 14 words.
- At most ${MAX_WORDS} words of narration in total.
- Only use these cast ids (any actor may appear in any beat, at most once per beat):
${cast}
- Only use these places:
${places}
- Only use these moves:
${moves}
- Only use these camera shots ("on" is an actor id in that beat, or an [x, z] point; "side" is degrees, -40..40):
${shots}
- Positions are [x, z] in meters. The camera looks from +z toward -z. Moving to a smaller z means walking away from the camera.
- "face" is the yaw in degrees: 0 faces the camera, 180 faces away, 90 faces +x, -90 faces -x.
- Keep 1.2 m or more between actors in the same beat. Walks cover 2 to 8 meters per beat.
- Put "title": "IN THIS TOWN" on the first beat only.
- Direct the voice like a comedy narrator: on beats that need it, add "say" with the same words as "text"
  but punctuation that shapes the delivery ("..." for a pause before a punchline, "!" for surprise, "?" for a question).
  Optional per beat: "pause" (0 to 1.5 s of silence before the beat, for comic timing) and "speed" (0.75 to 1.25).
- Keep walking speeds natural: about 1 to 2 meters per second (a beat lasts about one second per 2.6 words).

Reply with only the JSON object, no other text. Here is a complete example of the format:
${JSON.stringify(example)}`;
}

// Fastest an actor may travel, in meters per second. Faster than this looks like sliding,
// and legs that swing that fast flicker at 30 fps.
const MAX_SPEED = { walk: 2.6, walkBack: 2.6, turnWalk: 2.6, bump: 2.6, run: 4.5 };
// Share of a beat spent travelling, per move (same numbers as travelSpan in src/town/motion.ts).
const travelSpan = (a) => {
  const d = a.delay ?? 0;
  if (a.move === "turnWalk") return Math.max(0.05, 0.61 - d);
  if (a.move === "bump") return 0.5;
  return Math.max(0.05, 1 - d - 0.04);
};

/** Check a story. `timing` (from public/town/<id>/timing.json) gives real beat lengths when the voice exists. */
export function checkStory(s, timing) {
  const errors = [];
  if (!s || typeof s !== "object") return ["not a JSON object"];
  for (const [where, text] of storyTexts(s)) {
    const uk = findBritish(text);
    if (uk.length) errors.push(`${where}: use American English (${uk.map((u) => `"${u.word}" -> "${u.us}"`).join(", ")}); run: npm run story -- fix ${s.id ?? "<id>"}`);
  }
  if (!/^[a-z0-9-]+$/.test(s.id ?? "")) errors.push("id must be lowercase letters, digits or dashes");
  if (!Array.isArray(s.beats) || s.beats.length < 3) return [...errors, "beats must be a list of at least 3"];
  // "In this town" stories open on their rule; a series part with a hook card can open any way.
  if (!s.hook && !/^in this town/i.test(s.beats[0].text ?? "")) errors.push('beat 1 must start with "In this town"');
  let words = 0;
  const inBounds = (place, [x, z]) => {
    const b = LIB.places[place]?.bounds;
    return b && x >= b.x[0] - 0.01 && x <= b.x[1] + 0.01 && z >= b.z[0] - 0.01 && z <= b.z[1] + 0.01;
  };
  const isVec = (v) => Array.isArray(v) && v.length === 2 && v.every((n) => typeof n === "number" && Number.isFinite(n));
  s.beats.forEach((b, i) => {
    const at = `beat ${i + 1}`;
    if (typeof b.text !== "string" || !b.text.trim()) errors.push(`${at}: text is missing`);
    else {
      const n = b.text.trim().split(/\s+/).length;
      words += n;
      if (n > 22) errors.push(`${at}: ${n} words, keep it under 15`);
    }
    if (b.say !== undefined) {
      const bare = (t) => String(t).toLowerCase().split(/\s+/).map((w) => w.replace(/[^a-z0-9']/g, "")).filter(Boolean).join(" ");
      if (bare(b.say) !== bare(b.text)) errors.push(`${at}: "say" must have the same words as "text"; only punctuation may differ`);
    }
    if (b.speed !== undefined && !(b.speed >= 0.75 && b.speed <= 1.25)) errors.push(`${at}: speed must be between 0.75 and 1.25`);
    if (b.pause !== undefined && !(b.pause >= 0 && b.pause <= 1.5)) errors.push(`${at}: pause must be between 0 and 1.5 seconds`);
    if (!LIB.places[b.place]) errors.push(`${at}: unknown place "${b.place}"`);
    if (!b.camera || !LIB.shots[b.camera.shot]) errors.push(`${at}: unknown camera shot "${b.camera?.shot}"`);
    if (!Array.isArray(b.actors) || b.actors.length === 0) {
      errors.push(`${at}: needs at least one actor`);
      return;
    }
    const ids = b.actors.map((a) => a.who);
    if (new Set(ids).size !== ids.length) errors.push(`${at}: an actor appears twice`);
    if (b.camera && typeof b.camera.on === "string" && !ids.includes(b.camera.on)) errors.push(`${at}: camera is on "${b.camera.on}", who is not in this beat`);
    if (b.camera && b.camera.on !== undefined && typeof b.camera.on !== "string" && !isVec(b.camera.on)) errors.push(`${at}: camera.on must be an actor id or [x, z]`);
    b.actors.forEach((a) => {
      if (!LIB.cast[a.who]) errors.push(`${at}: unknown actor "${a.who}"`);
      if (!LIB.moves[a.move]) errors.push(`${at}: unknown move "${a.move}" for ${a.who}`);
      if (!isVec(a.at)) errors.push(`${at}: ${a.who} needs "at": [x, z]`);
      else if (!inBounds(b.place, a.at)) errors.push(`${at}: ${a.who} starts outside the ${b.place}`);
      if (a.to !== undefined) {
        if (!isVec(a.to)) errors.push(`${at}: ${a.who} "to" must be [x, z]`);
        else if (!inBounds(b.place, a.to)) errors.push(`${at}: ${a.who} ends outside the ${b.place}`);
      }
      if (["walk", "walkBack", "run", "turnWalk", "bump"].includes(a.move) && a.to === undefined) errors.push(`${at}: ${a.who} uses ${a.move} but has no "to"`);
      if (isVec(a.at) && isVec(a.to) && MAX_SPEED[a.move]) {
        const span = timing?.beats?.[i];
        // Without a voice yet, guess the beat length from its words (about 2.6 words a second).
        const secs = span ? span.end - span.start : Math.max(1.5, (b.text ?? "").split(/\s+/).length / 2.6 + 0.6);
        const speed = Math.hypot(a.to[0] - a.at[0], a.to[1] - a.at[1]) / (secs * travelSpan(a));
        if (speed > MAX_SPEED[a.move])
          errors.push(`${at}: ${a.who} moves at ${speed.toFixed(1)} m/s, faster than ${MAX_SPEED[a.move]}; shorten the path or the delay`);
      }
      if (a.look !== undefined && !ids.includes(a.look)) errors.push(`${at}: ${a.who} looks at "${a.look}", who is not in this beat`);
    });
  });
  if (words > MAX_WORDS + 10) errors.push(`${words} words in total; keep it under ${MAX_WORDS} so the Short stays under a minute`);
  return errors;
}

function parseJson(text) {
  const m = text.match(/\{[\s\S]*\}/);
  if (!m) throw new Error("no JSON object in the reply");
  return JSON.parse(m[0]);
}

async function askGemini(prompt) {
  const key = process.env.GEMINI_API_KEY;
  if (!key) throw new Error("Set GEMINI_API_KEY first (free key from Google AI Studio), or use the `prompt` command.");
  const model = process.env.GEMINI_MODEL || "gemini-2.5-flash";
  const res = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-goog-api-key": key },
    body: JSON.stringify({
      contents: [{ role: "user", parts: [{ text: prompt }] }],
      generationConfig: { responseMimeType: "application/json", temperature: 0.9 },
    }),
  });
  if (!res.ok) throw new Error(`Gemini error ${res.status}: ${await res.text()}`);
  const data = await res.json();
  return data.candidates?.[0]?.content?.parts?.map((p) => p.text).join("") ?? "";
}

async function main() {
  const [cmd, a, b] = process.argv.slice(2);
  if (cmd === "prompt") {
    if (!a) throw new Error('Usage: write_story.mjs prompt "story idea" [id]');
    console.log(buildPrompt(a, b ?? "town2"));
  } else if (cmd === "check") {
    if (!a) throw new Error("Usage: write_story.mjs check <id>");
    const timingFile = path.join(STUDIO, "public/town", a, "timing.json");
    const timing = fs.existsSync(timingFile) ? JSON.parse(fs.readFileSync(timingFile, "utf8")) : undefined;
    const errors = checkStory(JSON.parse(fs.readFileSync(path.join(STORIES, `${a}.json`), "utf8")), timing);
    if (errors.length) {
      console.log(errors.map((e) => `- ${e}`).join("\n"));
      process.exit(1);
    }
    console.log(`${a}: OK`);
  } else if (cmd === "fix") {
    if (!a) throw new Error("Usage: write_story.mjs fix <id>");
    const file = path.join(STORIES, `${a}.json`);
    const raw = fs.readFileSync(file, "utf8");
    const story = JSON.parse(raw);
    let out = raw;
    let n = 0;
    // Replace inside the file text, so the file keeps its layout.
    for (const [, text] of storyTexts(story)) {
      const us = toAmerican(text);
      if (us !== text) {
        out = out.split(JSON.stringify(text)).join(JSON.stringify(us));
        n++;
      }
    }
    JSON.parse(out); // still valid
    fs.writeFileSync(file, out);
    console.log(`${a}: ${n ? `${n} lines changed to American English` : "already American English"}`);
  } else if (cmd === "gemini") {
    if (!a || !b) throw new Error('Usage: write_story.mjs gemini "story idea" <id>');
    let prompt = buildPrompt(a, b);
    for (let attempt = 1; attempt <= 3; attempt++) {
      let story;
      let errors;
      try {
        story = parseJson(await askGemini(prompt));
        story.id = b;
        for (const k of ["title"]) if (story[k]) story[k] = toAmerican(story[k]);
        for (const beat of story.beats ?? []) for (const k of ["text", "say", "title"]) if (beat[k]) beat[k] = toAmerican(beat[k]);
        errors = checkStory(story);
      } catch (e) {
        errors = [String(e.message ?? e)];
        if (String(e.message).startsWith("Set GEMINI_API_KEY")) throw e;
      }
      if (!errors.length) {
        const out = path.join(STORIES, `${b}.json`);
        fs.writeFileSync(out, JSON.stringify(story, null, 2) + "\n");
        console.log(`wrote ${out}`);
        return;
      }
      console.log(`attempt ${attempt}: ${errors.length} problems, asking again`);
      prompt = `${buildPrompt(a, b)}\n\nYour last answer had these problems, fix them:\n${errors.map((e) => `- ${e}`).join("\n")}`;
    }
    throw new Error("Gemini did not produce a valid story in 3 tries. Try another idea or use the `prompt` command.");
  } else {
    console.log('Commands: prompt "idea" [id] | gemini "idea" <id> | check <id> | fix <id>');
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === path.resolve(new URL(import.meta.url).pathname)) {
  main().catch((e) => {
    console.error(e.message ?? e);
    process.exit(1);
  });
}
