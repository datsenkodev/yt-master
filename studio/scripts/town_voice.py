#!/usr/bin/env python3
"""Voice-over and word timing for an "In this town" story.

    ../.venv-media/bin/python scripts/town_voice.py town1      (run from studio/)

Reads src/town/stories/<id>.json and writes public/town/<id>/voice.wav and timing.json.
Needs models/kokoro-v1.0.onnx and models/voices-v1.0.bin (see README). Runs on CPU.

Captions come from the story text itself, so they are always spelled right. Each phrase
(split at punctuation) is spoken separately, which gives its exact start and end; words
inside a phrase get time in proportion to their length.
"""
import json, os, re, sys
import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
REPO = os.path.dirname(STUDIO)
MODELS = os.path.join(REPO, "models")
SR = 24000
FPS = 30
LEAD_IN = 0.25  # silence before the first word
BEAT_GAP = 0.35  # silence between beats (the cut happens here)
TAIL = 1.0  # hold the last shot after the last word
PAUSE = {",": 0.12, ";": 0.2, ":": 0.2, ".": 0.3, "!": 0.3, "?": 0.3}
MAX_WORDS = 3  # words per caption line


def phrases(text):
    """Split a beat into phrases at punctuation, keeping the punctuation."""
    parts = re.findall(r"[^,.;:!?]+[,.;:!?]*", text)
    return [p.strip() for p in parts if p.strip()]


def trim(samples, thr=0.012):
    loud = np.where(np.abs(samples) > thr)[0]
    if len(loud) == 0:
        return samples
    a = max(0, loud[0] - int(0.02 * SR))
    b = min(len(samples), loud[-1] + int(0.04 * SR))
    return samples[a:b]


def chunks(words):
    """Balanced caption lines of at most MAX_WORDS words."""
    n = len(words)
    k = -(-n // MAX_WORDS)
    size = -(-n // k) if k else n
    return [words[i:i + size] for i in range(0, n, size)]


def main():
    sid = sys.argv[1]
    with open(os.path.join(STUDIO, "src", "town", "stories", f"{sid}.json"), encoding="utf-8") as fh:
        story = json.load(fh)
    voice = story.get("voice", "am_michael")
    speed = float(story.get("speed", 0.92))
    out_dir = os.path.join(STUDIO, "public", "town", sid)
    os.makedirs(out_dir, exist_ok=True)

    tts = Kokoro(os.path.join(MODELS, "kokoro-v1.0.onnx"), os.path.join(MODELS, "voices-v1.0.bin"))
    track = [np.zeros(int(LEAD_IN * SR), dtype=np.float32)]
    t = LEAD_IN
    beats, words, chunk_id = [], [], 0
    for bi, beat in enumerate(story["beats"]):
        start = 0.0 if bi == 0 else t
        for ph in phrases(beat["text"]):
            samples, rate = tts.create(ph, voice=voice, speed=speed, lang="en-us")
            assert rate == SR, rate
            samples = trim(samples.astype(np.float32))
            d = len(samples) / SR
            ws = ph.split()
            weights = [len(re.sub(r"[^A-Za-z0-9']", "", w)) + 1.5 for w in ws]
            total = sum(weights)
            cursor = t
            spans = []
            for w, wt in zip(ws, weights):
                wd = d * wt / total
                spans.append((cursor, cursor + wd, w))
                cursor += wd
            # Caption lines never cross a phrase boundary.
            i = 0
            for line in chunks(ws):
                for _ in line:
                    a, b, w = spans[i]
                    words.append({"start": round(a, 3), "end": round(b, 3), "word": w, "chunk": chunk_id})
                    i += 1
                chunk_id += 1
            track.append(samples)
            t += d
            pause = PAUSE.get(ph[-1], 0.06)
            track.append(np.zeros(int(pause * SR), dtype=np.float32))
            t += pause
        track.append(np.zeros(int(BEAT_GAP * SR), dtype=np.float32))
        t += BEAT_GAP
        beats.append({"start": round(start, 3), "end": round(t, 3)})
    track.append(np.zeros(int(TAIL * SR), dtype=np.float32))
    t += TAIL
    beats[-1]["end"] = round(t, 3)

    audio = np.concatenate(track)
    peak = float(np.max(np.abs(audio))) or 1.0
    audio = audio * (0.89 / peak)  # about -1 dBFS
    sf.write(os.path.join(out_dir, "voice.wav"), audio, SR)
    timing = {"fps": FPS, "duration": round(t, 3), "beats": beats, "words": words}
    with open(os.path.join(out_dir, "timing.json"), "w", encoding="utf-8") as fh:
        json.dump(timing, fh, indent=1, ensure_ascii=False)
    print(f"{sid}: {len(beats)} beats, {t:.1f}s, {len(words)} words, voice {voice}")
    if t > 59:
        print("WARNING: longer than 59 seconds, too long for a Short. Cut some beats.")


if __name__ == "__main__":
    main()
