// American English for a US audience: finds British spellings and words in story text and
// replaces them. The word list is src/town/us-english.json, shared with town_voice.py.
import fs from "node:fs";
import path from "node:path";

const STUDIO = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
export const US_WORDS = JSON.parse(fs.readFileSync(path.join(STUDIO, "src/town/us-english.json"), "utf8")).words;

const WORD = /[A-Za-z]+(?:'[A-Za-z]+)?/g;

function matchCase(from, to) {
  if (from === from.toUpperCase() && from.length > 1) return to.toUpperCase();
  if (from[0] === from[0].toUpperCase()) return to[0].toUpperCase() + to.slice(1);
  return to;
}

/** British words in a text, as [{ word, us }]. */
export function findBritish(text) {
  const found = [];
  for (const m of String(text ?? "").matchAll(WORD)) {
    const us = US_WORDS[m[0].toLowerCase()];
    if (us) found.push({ word: m[0], us: matchCase(m[0], us) });
  }
  return found;
}

/** The same text in American English. */
export function toAmerican(text) {
  return String(text).replace(WORD, (w) => {
    const us = US_WORDS[w.toLowerCase()];
    return us ? matchCase(w, us) : w;
  });
}

/** Every story field a viewer sees or hears: title, and each beat's text, say and title. */
export function storyTexts(s) {
  const out = [];
  if (s.title) out.push(["title", s.title]);
  (s.beats ?? []).forEach((b, i) => {
    for (const k of ["text", "say", "title"]) if (b[k]) out.push([`beat ${i + 1} ${k}`, b[k]]);
  });
  return out;
}
