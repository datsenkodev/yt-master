#!/usr/bin/env python3
"""Background music for a story, made from scratch in code, so there is nothing to license.

    ../.venv-media/bin/python scripts/make_music.py town2          (run from studio/, after town_voice.py)

Writes public/town/<id>/music.wav, long enough for the voice-over in timing.json.
Every note is synthesized here with numpy (piano, soft pad, bass, light drums), from a fixed seed,
so the same story always gets the same track, and the track is ours: it is safe to use in a
monetized YouTube video. There is no sample, loop or melody taken from anywhere.

Story option (all optional):
  "music": {"mood": "hopeful" | "curious" | "sad", "bpm": 100, "seed": 3}
  "music": {"file": "my_track.mp3"}   use your own track instead (put it in public/music/). Only use
                                      a track whose license allows monetized YouTube videos, such as
                                      one from the YouTube Audio Library marked "no attribution required".
The mix (scripts/mix_audio.py) keeps the music low under the voice and lets it come up in the gaps.
"""
import json, os, sys
import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
SR = 48000

# Chord progressions, as semitones from the key's root (C4 = 60).
MOODS = {
    # I - V - vi - IV: bright and forward-moving, the usual bed for story shorts
    "hopeful": {"key": 60, "chords": [[0, 4, 7], [7, 11, 14], [9, 12, 16], [5, 9, 12]], "bpm": 100},
    # vi - IV - I - V with a suspended color: a little mysterious, for a setup with a twist
    "curious": {"key": 57, "chords": [[0, 3, 7], [-4, 0, 3], [3, 7, 10], [-2, 2, 5]], "bpm": 96},
    # slow and soft
    "sad": {"key": 57, "chords": [[0, 3, 7], [-4, 0, 3], [-7, -3, 0], [-5, -1, 2]], "bpm": 78},
}


def hz(note):
    return 440.0 * 2 ** ((note - 69) / 12)


def env_adsr(n, a, d, s, r, sustain_len):
    """Attack, decay, sustain level, release; times in seconds; sustain_len = note length."""
    t = np.arange(n) / SR
    e = np.zeros(n)
    e = np.where(t < a, t / max(a, 1e-4), e)
    e = np.where((t >= a) & (t < a + d), 1 - (1 - s) * (t - a) / max(d, 1e-4), e)
    e = np.where((t >= a + d) & (t < sustain_len), s, e)
    e = np.where(t >= sustain_len, s * np.exp(-(t - sustain_len) / max(r, 1e-4)), e)
    return e


def piano(note, length, vel=0.6):
    """A soft electric-piano-like tone: a few harmonics, the high ones dying away faster."""
    n = int((length + 1.2) * SR)
    t = np.arange(n) / SR
    f = hz(note)
    out = np.zeros(n)
    for k in range(1, 9):
        if f * k > SR / 2.2:
            break
        amp = 1 / k ** 1.4
        decay = 1.6 / (1 + 0.55 * (k - 1)) * (220 / max(f, 110)) ** 0.3
        stretch = 1 + 0.0004 * k * k  # slight inharmonicity, like a real string
        out += amp * np.sin(2 * np.pi * f * k * stretch * t + k * 0.7) * np.exp(-t / decay)
    attack = np.clip(t / 0.004, 0, 1)
    release = np.where(t > length, np.exp(-(t - length) / 0.25), 1.0)
    return vel * out * attack * release


def pad(notes, length):
    """Slow, warm chord bed: detuned soft saws, low-passed."""
    n = int((length + 0.8) * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for note in notes:
        for det in (-0.08, 0.0, 0.08):
            f = hz(note + det)
            ph = (f * t) % 1.0
            saw = 2 * ph - 1
            out += saw
    out = lowpass(out, 900)
    return out * env_adsr(n, 0.35, 0.3, 0.8, 0.5, length) / (len(notes) * 3)


def bass(note, length):
    n = int((length + 0.2) * SR)
    t = np.arange(n) / SR
    f = hz(note)
    x = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t)
    return x * env_adsr(n, 0.008, 0.15, 0.6, 0.08, length)


def kick():
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    f = 50 + 70 * np.exp(-t / 0.04)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t / 0.12)


def hat(rng, open_=False):
    n = int((0.18 if open_ else 0.05) * SR)
    t = np.arange(n) / SR
    x = highpass(rng.standard_normal(n), 7000)
    return x * np.exp(-t / (0.06 if open_ else 0.015))


def knock():
    """A soft, dry wooden knock on the backbeat: two short sines, no noise."""
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 420 * t) * 0.7 + np.sin(2 * np.pi * 690 * t) * 0.3) * np.exp(-t / 0.025)


def snap(rng):
    n = int(0.2 * SR)
    t = np.arange(n) / SR
    x = lowpass(highpass(rng.standard_normal(n), 1200), 6000)
    return x * np.exp(-t / 0.05) + 0.3 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.03)


def fft_filter(x, keep):
    nfft = 1 << max(1, (len(x) - 1).bit_length())
    spec = np.fft.rfft(x, nfft)
    spec *= keep(np.fft.rfftfreq(nfft, 1 / SR))
    return np.fft.irfft(spec, nfft)[: len(x)]


def lowpass(x, fc):
    return fft_filter(x, lambda f: 1 / np.sqrt(1 + (f / fc) ** 4))


def highpass(x, fc):
    return fft_filter(x, lambda f: 1 / np.sqrt(1 + (fc / np.maximum(f, 1e-3)) ** 4))


def add(track, sig, at, pan=0.0):
    i = int(at * SR)
    if i >= len(track):
        return
    j = min(len(track), i + len(sig))
    l, r = np.sqrt(0.5 * (1 - pan)), np.sqrt(0.5 * (1 + pan))
    track[i:j, 0] += sig[: j - i] * l
    track[i:j, 1] += sig[: j - i] * r


def compose(duration, mood="hopeful", bpm=None, seed=3):
    m = MOODS.get(mood, MOODS["hopeful"])
    bpm = float(bpm or m["bpm"])
    beat = 60.0 / bpm
    bar = 4 * beat
    rng = np.random.default_rng(seed)
    total = duration + 2.0
    track = np.zeros((int(total * SR) + SR, 2))
    key = m["key"]
    # One arpeggio pattern for the whole piece (eighth notes over the chord), varied every 4 bars.
    patterns = [[0, 1, 2, 1, 0, 2, 1, 2], [0, 2, 1, 2, 0, 1, 2, 1]]
    nbars = int(np.ceil(total / bar))
    for b in range(nbars):
        t0 = b * bar
        chord = m["chords"][b % len(m["chords"])]
        notes = [key + c for c in chord]
        section = b // 4
        # pad all the way through
        add(track, pad([n - 12 for n in notes], bar) * 0.5, t0)
        # piano arpeggio
        pat = patterns[section % 2]
        for k in range(8):
            note = notes[pat[k]] + (12 if (k == 6 and section % 2) else 0)
            vel = 0.32 + 0.06 * (k % 2 == 0) + rng.uniform(-0.03, 0.03)
            add(track, piano(note, beat * 0.5, vel), t0 + k * beat / 2 + rng.uniform(0, 0.006), pan=0.25 * (1 if k % 2 else -1))
        # a simple top melody note on beats 1 and 3 after the intro
        if b >= 2:
            for k, deg in ((0, 2), (2, 1)):
                add(track, piano(notes[deg] + 12, beat * 1.5, 0.2), t0 + k * beat, pan=0.1)
        # bass and drums come in after a two-bar intro
        if b >= 2:
            root = notes[0] - 24
            add(track, bass(root, beat * 1.8) * 0.5, t0)
            add(track, bass(root, beat * 0.9) * 0.4, t0 + 2.5 * beat)
            for k in range(4):
                if k in (0, 2):
                    add(track, kick() * 0.55, t0 + k * beat)
                if k in (1, 3):
                    add(track, knock() * 0.14, t0 + k * beat, pan=0.05)
            # No hi-hats or noise snares: noise swelling up in the pauses between lines sounds like the
            # narrator taking a breath. Every sound in the bed is tonal.
    track = track[: int(total * SR)]
    # gentle fade in, fade out over the last 2 seconds
    n = len(track)
    fade = np.ones(n)
    fi = int(0.5 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fo = int(2.0 * SR)
    fade[-fo:] = np.linspace(1, 0, fo) ** 1.5
    track *= fade[:, None]
    # soft saturation keeps peaks round, then normalize
    track = np.tanh(track * 1.2) / np.tanh(1.2)
    track /= max(1e-9, np.abs(track).max())
    return (track * 0.8).astype(np.float32), bpm


def main():
    sid = sys.argv[1]
    with open(os.path.join(STUDIO, "src", "town", "stories", f"{sid}.json"), encoding="utf-8") as fh:
        story = json.load(fh)
    opts = story.get("music") or {}
    if opts.get("file"):
        print(f"{sid}: uses its own music file {opts['file']}; nothing to make")
        return
    out_dir = os.path.join(STUDIO, "public", "town", sid)
    with open(os.path.join(out_dir, "timing.json"), encoding="utf-8") as fh:
        timing = json.load(fh)
    music, bpm = compose(timing["duration"], opts.get("mood", "hopeful"), opts.get("bpm"), int(opts.get("seed", 3)))
    sf.write(os.path.join(out_dir, "music.wav"), music, SR)
    print(f"{sid}: music {len(music) / SR:.1f}s at {bpm:.0f} bpm ({opts.get('mood', 'hopeful')}), made in code")


if __name__ == "__main__":
    main()
