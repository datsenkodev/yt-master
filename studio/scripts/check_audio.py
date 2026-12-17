#!/usr/bin/env python3
"""Listen for sound faults in a voice track or a finished video.

    ../.venv-media/bin/python scripts/check_audio.py public/town/town1/voice.wav
    ../.venv-media/bin/python scripts/check_audio.py out/town1.mp4

Exits 1 and says where (in seconds) when it finds any of these:
  - clipping: samples at full scale, which crackle;
  - hard starts or stops: sound jumping in or out of silence with no fade, which clicks;
  - dropouts: a few milliseconds of dead silence in the middle of speech.
town_voice.py runs it on every voice track it writes, and render.mjs on every video it renders.

There is no general spike detector: the synthetic voice has sharp edges of its own that would trip it.
Our own edits (cuts, joins, pauses) are where clicks come from, and those are the hard starts and stops.
Speech that is said wrong (a stretched word, an extra "uh") can't be heard by this check; the voice
step prevents that kind instead (see MIN_PHONEMES and MAX_MS_PER_PHONEME in town_voice.py).
"""
import subprocess, sys
import numpy as np

SR = 24000
SILENT = 0.0005  # RMS of a 10 ms window that counts as silence
LOUD = 0.03  # a sample this big right next to silence means a hard edge
EDGE = int(0.002 * SR)  # how quickly sound may appear or vanish around silence
DEAD = 1e-5  # digital silence


def load(path):
    if path.lower().endswith(".wav"):
        import soundfile as sf
        x, sr = sf.read(path, always_2d=True)
        x = x.mean(axis=1)
        if sr != SR:
            x = np.interp(np.arange(0, len(x), sr / SR), np.arange(len(x)), x)
        return x.astype(np.float64)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def runs(mask):
    """(start, end) index pairs of the True runs in a boolean array."""
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def problems(x):
    found = []
    t = lambda i: round(i / SR, 2)

    clipped = np.where(np.abs(x) >= 0.995)[0]
    if len(clipped):
        found.append(("clipping", sorted({t(i) for i in clipped})[:8]))

    hop = int(0.01 * SR)
    n = len(x) // hop
    rms = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1))
    quiet = rms < SILENT
    edges = []
    for k in range(1, n - 1):
        if quiet[k - 1] and not quiet[k]:  # sound starts
            i = k * hop
            # walk to the first sample above the noise, then the next 2 ms must rise gently
            nz = np.where(np.abs(x[i - hop:i + hop]) > SILENT * 4)[0]
            j = i - hop + (nz[0] if len(nz) else hop)
            if np.abs(x[j:j + EDGE]).max(initial=0) > LOUD:
                edges.append(t(j))
        if not quiet[k - 1] and quiet[k]:  # sound stops
            i = k * hop
            nz = np.where(np.abs(x[i - hop:i + hop]) > SILENT * 4)[0]
            j = i - hop + (nz[-1] if len(nz) else hop)
            if np.abs(x[max(0, j - EDGE):j + 1]).max(initial=0) > LOUD:
                edges.append(t(j))
    if edges:
        found.append(("hard start or stop (click)", edges[:8]))

    dead = np.abs(x) < DEAD
    gaps = []
    for a, b in runs(dead):
        if int(0.003 * SR) <= b - a <= int(0.04 * SR):
            before = x[max(0, a - 2 * hop):a]
            after = x[b:b + 2 * hop]
            if len(before) and len(after) and np.sqrt((before ** 2).mean()) > 0.02 and np.sqrt((after ** 2).mean()) > 0.02:
                gaps.append(t(a))
    if gaps:
        found.append(("dropout inside speech", gaps[:8]))

    return found


def main():
    path = sys.argv[1]
    x = load(path)
    found = problems(x)
    if not found:
        print(f"{path}: sound OK")
        return
    for kind, where in found:
        print(f"{path}: {kind} at seconds {where}")
    sys.exit(1)


if __name__ == "__main__":
    main()
