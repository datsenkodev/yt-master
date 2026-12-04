#!/usr/bin/env python3
"""Propose highlight windows from transcript.json. Heuristic first pass; the agent makes the final pick.

    python3 highlights.py --run runs/<name> [--n 8] [--min 20] [--max 60]

Writes candidates.json: non-overlapping windows on segment boundaries, scored by
hook strength (question, number, strong opening words) and speech density.
Review the list, drop weak ones, and save the kept ones as clips.json:
    [{"id": "clip_01", "start": 12.3, "end": 58.1}, ...]
"""
import argparse, json, os, re

HOOK_WORDS = {"stop", "never", "always", "why", "how", "secret", "mistake", "wrong", "truth",
              "nobody", "everyone", "you", "your", "free", "fast", "easy", "best", "worst"}


def window_score(text, duration, words):
    score = 0.0
    first = text.split(".")[0] if text else ""
    if "?" in text[:120]:
        score += 2
    if re.search(r"\d", first):
        score += 1
    if {w.lower().strip(".,!?") for w in first.split()} & HOOK_WORDS:
        score += 1.5
    if words:
        span = max(words[-1]["end"] - words[0]["start"], 0.1)
        density = len(words) / span  # words per second
        score += min(density / 2.5, 1.5)  # ~2.5 wps is brisk speech
    if duration < 30:
        score -= 0.5
    return round(score, 2)


def build(segments, lo, hi):
    """Greedy windows that start at each segment and end on a segment boundary."""
    wins = []
    for i in range(len(segments)):
        start = segments[i]["start"]
        j = i
        while j < len(segments) and segments[j]["end"] - start <= hi:
            end = segments[j]["end"]
            if end - start >= lo:
                wins.append((i, j, start, end))
            j += 1
    return wins


def pick(wins, segments, n):
    scored = []
    for i, j, s, e in wins:
        segs = segments[i:j + 1]
        text = " ".join(x["text"] for x in segs)
        words = [w for x in segs for w in x["words"]]
        scored.append({"start": round(s, 2), "end": round(e, 2), "score": window_score(text, e - s, words),
                       "preview": text[:140]})
    scored.sort(key=lambda c: c["score"], reverse=True)
    kept = []
    for c in scored:
        if all(c["end"] <= k["start"] or c["start"] >= k["end"] for k in kept):
            kept.append(c)
        if len(kept) == n:
            break
    kept.sort(key=lambda c: c["start"])
    for idx, c in enumerate(kept, 1):
        c["id"] = f"clip_{idx:02d}"
    return kept


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--n", type=int, default=8)
    p.add_argument("--min", type=float, default=20)
    p.add_argument("--max", type=float, default=60)
    a = p.parse_args()

    with open(os.path.join(a.run, "transcript.json"), encoding="utf-8") as fh:
        segments = json.load(fh)["segments"]
    if not segments:
        raise SystemExit("transcript has no segments")

    kept = pick(build(segments, a.min, a.max), segments, a.n)
    dst = os.path.join(a.run, "candidates.json")
    with open(dst, "w", encoding="utf-8") as fh:
        json.dump(kept, fh, indent=2, ensure_ascii=False)
    print(f"{len(kept)} candidates -> {dst}")


if __name__ == "__main__":
    main()
