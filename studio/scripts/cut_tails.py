#!/usr/bin/env python3
"""Cut the breathy tails ("gasps") off the end of every spoken phrase.

    ../.venv-media/bin/python scripts/cut_tails.py town2 [--check]     (run from studio/)

The synthetic voice often lets a phrase die away in a breathy exhale: a few hundred milliseconds of
noisy, unvoiced sound that fades slowly after the last real sound of the last word. In a quiet room,
with music under it, that reads as a gasp after "Except..." or after the last line of a video.
check_audio.py looks for sound between phrases that is loud enough to stand out; these tails start
at the end of the word and fade, so they slipped through.

This works on public/town/<id>/voice.wav in place, and never moves anything in time (captions and
the video stay in sync): it only turns sound down to silence.

For each phrase end (where the voice goes quiet for at least MIN_PAUSE), it finds the last voiced
frame (a frame with a clear pitch), then keeps at most:
  - TAIL_KEEP of unvoiced sound after it, enough for a final t, k, p or f;
  - SIBILANT_KEEP if that sound is a hissy s or sh (energy mostly above 4 kHz), which is a real
    consonant and is cut short if it drags on;
and fades out over FADE. Everything after that, up to the next phrase, is silence.
--check only reports phrase ends whose unvoiced tail is longer than those limits (exit 1 if any).
"""
import os, sys, json
import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)

HOP = 0.005          # seconds per analysis frame
WIN = 0.030          # pitch window
MIN_PAUSE = 0.12     # a gap at least this long after a phrase counts as a phrase end
TAIL_KEEP = 0.060    # unvoiced sound kept after the last voiced frame
SIBILANT_KEEP = 0.120
FADE = 0.04
VOICED_CORR = 0.45   # normalized autocorrelation peak (80-400 Hz) for a frame to count as voiced
SILENT_DB = -55      # below this (relative to the loudest frame) a frame is silence
LOW_SHARE = 0.35     # share of a frame's sound below 1 kHz above which a loud frame still counts as a vowel
SPEECH_DB = -38      # how loud (relative to the loudest frame) such a frame must be


def frames(x, sr):
    hop, win = int(HOP * sr), int(WIN * sr)
    n = max(0, (len(x) - win) // hop)
    rms = np.zeros(n); voiced = np.zeros(n, bool); hiss = np.zeros(n); low = np.zeros(n)
    lo, hi = int(sr / 400), int(sr / 80)
    for i in range(n):
        w = x[i * hop:i * hop + win]
        e = np.sqrt(np.mean(w ** 2)) + 1e-12
        rms[i] = e
        w0 = w - w.mean()
        den = np.dot(w0, w0)
        if den > 1e-10:
            ac = np.correlate(w0, w0, "full")[len(w0) - 1:]
            voiced[i] = ac[lo:hi].max() / den > VOICED_CORR
        spec = np.abs(np.fft.rfft(w0 * np.hanning(len(w0)))) ** 2
        f = np.fft.rfftfreq(len(w0), 1 / sr)
        hiss[i] = spec[f > 4000].sum() / (spec[f > 300].sum() + 1e-12)
        low[i] = spec[(f > 80) & (f < 1000)].sum() / (spec[f > 80].sum() + 1e-12)
    db = 20 * np.log10(rms / rms.max())
    # A frame is still part of the word if it has a pitch, or if it is loud and its sound sits low
    # (a creaky or fading vowel). A breath is quieter and its sound sits high.
    voiced = voiced | ((low > LOW_SHARE) & (db > SPEECH_DB))
    return db, voiced, hiss, hop


def phrase_ends(db, voiced, hop, sr):
    """(last_voiced_frame, silence_start_frame, next_sound_frame) for every phrase end."""
    sound = db > SILENT_DB
    ends = []
    n = len(db)
    pause = int(MIN_PAUSE / HOP)
    i = 0
    while i < n:
        if sound[i]:
            j = i
            while j < n and sound[j]:
                j += 1
            # j: first silent frame after a run of sound; is the silence long enough?
            k = j
            while k < n and not sound[k]:
                k += 1
            if k - j >= pause or k >= n:
                v = j - 1
                while v > i and not voiced[v]:
                    v -= 1
                ends.append((v, j, k))
            i = k
        else:
            i += 1
    return ends


def tails(x, sr):
    db, voiced, hiss, hop = frames(x, sr)
    out = []
    for v, j, k in phrase_ends(db, voiced, hop, sr):
        tail = (j - 1 - v) * HOP
        sib = hiss[v + 1:j].mean() > 0.6 if j - 1 > v else False
        keep = SIBILANT_KEEP if sib else TAIL_KEEP
        out.append(((v + 1) * hop, j * hop, k * hop, tail, keep, sib))
    return out


def main():
    id_ = sys.argv[1]
    check = "--check" in sys.argv
    path = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else os.path.join(STUDIO, "public", "town", id_, "voice.wav")
    x, sr = sf.read(path)
    mono = x.mean(1) if x.ndim > 1 else x
    found = tails(mono, sr)
    bad = [(a, t, keep) for a, j, k, t, keep, sib in found if t > keep + FADE + 0.02]
    if check:
        if bad:
            print(f"{path}: breathy tail (gasp) after a phrase at seconds {[round(a / sr, 2) for a, t, k in bad][:10]}")
            sys.exit(1)
        print(f"{path}: no breathy tails")
        return
    y = x.copy()
    fade = int(FADE * sr)
    cut = 0
    for a, j, k, t, keep, sib in found:
        start = a + int(keep * sr)
        stop = k if k < len(mono) else len(mono)
        if start >= stop:
            continue
        ramp = np.linspace(1, 0, min(fade, stop - start))
        seg = slice(start, start + len(ramp))
        y[seg] = (y[seg].T * ramp).T
        y[start + len(ramp):stop] = 0
        if t > keep:
            cut += 1
    sf.write(path, y, sr)
    print(f"{id_}: cut {cut} breathy tails of {len(found)} phrase ends")


if __name__ == "__main__":
    main()
