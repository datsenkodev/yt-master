#!/usr/bin/env python3
"""Mix the voice-over with the background music, the way story shorts do it.

    ../.venv-media/bin/python scripts/mix_audio.py town2          (run from studio/, after make_music.py)

Reads public/town/<id>/voice.wav and the music (music.wav from make_music.py, or the story's own
"music": {"file": ...} from public/music/) and writes public/town/<id>/mix.wav (48 kHz stereo).

- While the narrator speaks, the music sits MUSIC_UNDER dB below the voice, so every word is clear.
- In pauses longer than about half a second the music comes back up (by GAP_LIFT dB), which keeps the
  video moving between lines, the way a short's music "breathes" around the narration.
- The music ducks quickly when a line starts (ATTACK) and rises slowly after it (RELEASE), so it
  never pumps on the short gaps between words.
- The whole mix is brought to about -14 LUFS, loud enough for a phone speaker, with a peak limiter
  keeping it under -1 dBFS.

Then it checks itself and fails if the music ever comes within MIN_CLEARANCE dB of the voice while
someone is speaking, or if the mix clips.
"""
import json, os, subprocess, sys
import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
SR = 48000
MUSIC_UNDER = 20.0  # dB the music sits below the voice while it speaks
GAP_LIFT = 8.0  # dB the music rises in pauses
MIN_CLEARANCE = 10.0  # check: even in the quietest 5% of speech (50 ms windows), the voice stays this much above the music
MIN_MEDIAN = 15.0  # check: and typically this much above it
ATTACK, RELEASE = 0.06, 0.45  # seconds
HOLD = 0.35  # a pause must be this long before the music starts to rise
TARGET_RMS_DB = -16.9  # loudness of the speech parts, roughly -14 LUFS for a voice-led mix


def resample(x, sr_in, sr_out):
    """Band-limited resample of a whole signal (FFT), good enough for a minute of audio."""
    if sr_in == sr_out:
        return x
    n_out = int(round(len(x) * sr_out / sr_in))
    spec = np.fft.rfft(x, axis=0)
    keep = n_out // 2 + 1
    out = np.zeros((keep,) + spec.shape[1:], dtype=complex)
    m = min(keep, spec.shape[0])
    out[:m] = spec[:m]
    return np.fft.irfft(out, n_out, axis=0) * (n_out / len(x))


def load_any(path):
    if path.lower().endswith(".wav"):
        x, sr = sf.read(path, always_2d=True)
        return x.astype(np.float64), sr
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64), SR


def frames_db(x, hop):
    n = len(x) // hop
    return 20 * np.log10(np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1)) + 1e-9)


def speaking_mask(voice, hop):
    db = frames_db(voice, hop)
    ref = np.percentile(db[db > -80], 95) if (db > -80).any() else -20
    return db > ref - 30, db, ref


def duck_curve(speaking, hop):
    """Gain in dB for the music, one value per frame: low while speaking, up in longer pauses."""
    fr = hop / SR
    hold = int(HOLD / fr)
    # a frame counts as "in a line" if speech is within HOLD seconds on either side
    near = np.convolve(speaking.astype(float), np.ones(2 * hold + 1), mode="same") > 0
    target = np.where(near, -MUSIC_UNDER, -MUSIC_UNDER + GAP_LIFT)
    g = np.empty_like(target)
    cur = target[0]
    ka, kr = np.exp(-fr / ATTACK), np.exp(-fr / RELEASE)
    for i, t in enumerate(target):
        k = ka if t < cur else kr
        cur = k * cur + (1 - k) * t
        g[i] = cur
    return g


def limit(x, ceiling=0.89, attack=0.004, release=0.12):
    """Peak limiter: turns down only the short peaks above the ceiling, so the mix can be loud enough
    for a phone speaker (about -14 LUFS) without the loudest syllables clipping."""
    hop = int(0.001 * SR)
    n = len(x) // hop + 1
    pad = np.zeros((n * hop, x.shape[1]))
    pad[: len(x)] = x
    peaks = np.abs(pad).reshape(n, hop, -1).max(axis=(1, 2))
    need = np.minimum(1.0, ceiling / np.maximum(peaks, 1e-9))
    # look ahead: start turning down `attack` before each peak
    la = int(attack / 0.001)
    ahead = np.array([need[i:i + la + 1].min() for i in range(n)])
    g = np.empty(n)
    cur = 1.0
    kr = np.exp(-0.001 / release)
    for i, t in enumerate(ahead):
        cur = t if t < cur else kr * cur + (1 - kr) * t
        g[i] = cur
    gains = np.repeat(g, hop)[: len(x)]
    y = x * gains[:, None]
    return np.clip(y, -ceiling, ceiling)


def main():
    sid = sys.argv[1]
    out_dir = os.path.join(STUDIO, "public", "town", sid)
    with open(os.path.join(STUDIO, "src", "town", "stories", f"{sid}.json"), encoding="utf-8") as fh:
        story = json.load(fh)
    opts = story.get("music") or {}
    voice, vsr = sf.read(os.path.join(out_dir, "voice.wav"), always_2d=True)
    voice = resample(voice.mean(axis=1), vsr, SR)
    music_path = os.path.join(STUDIO, "public", "music", opts["file"]) if opts.get("file") else os.path.join(out_dir, "music.wav")
    music, msr = load_any(music_path)
    music = resample(music, msr, SR)
    if music.shape[1] == 1:
        music = np.repeat(music, 2, axis=1)
    n = len(voice)
    if len(music) < n:  # loop a short track
        music = np.concatenate([music] * int(np.ceil(n / len(music))))
    music = music[:n]

    hop = int(0.01 * SR)
    speaking, vdb, vref = speaking_mask(voice, hop)
    # Level the music: its own loudness (95th percentile of frames) set to the voice's, then ducked.
    mdb = frames_db(music.mean(axis=1), hop)
    mref = np.percentile(mdb[mdb > -80], 95)
    base = 10 ** ((vref - mref) / 20)
    gain_db = duck_curve(speaking, hop)
    gains = np.repeat(10 ** (gain_db / 20), hop)
    gains = np.concatenate([gains, np.full(n - len(gains), gains[-1])])
    bed = music * base * gains[:, None]
    # end the music with the video: fade over the last 1.5 s
    fo = int(1.5 * SR)
    bed[-fo:] *= np.linspace(1, 0, fo)[:, None]
    mix = bed + voice[:, None]

    # loudness: speech frames to TARGET_RMS_DB, then peak limit to -1 dBFS
    mdb_all = frames_db(mix.mean(axis=1), hop)
    speech_level = np.median(mdb_all[: len(speaking)][speaking]) if speaking.any() else np.median(mdb_all)
    mix *= 10 ** ((TARGET_RMS_DB - speech_level) / 20)
    mix = limit(mix, 0.8)  # -2 dBFS: room for the AAC encoder, which overshoots peaks a little

    # self-check: how far below the voice is the music while speaking?
    win = int(0.05 * SR)
    v = np.repeat(frames_db(voice, win), win // hop)
    m = np.repeat(frames_db(bed.mean(axis=1), win), win // hop)
    k = min(len(v), len(m), len(speaking))
    loud_speech = speaking[:k] & (v[:k] > vref - 12)  # the body of the words, not their faint tails
    clearance = v[:k][loud_speech] - m[:k][loud_speech]
    worst = float(np.percentile(clearance, 5)) if len(clearance) else 99.0
    sf.write(os.path.join(out_dir, "mix.wav"), mix.astype(np.float32), SR)
    print(f"{sid}: mix.wav written; music sits {np.median(clearance):.1f} dB under the voice while speaking "
          f"(5th percentile {worst:.1f} dB), rises {GAP_LIFT:.0f} dB in pauses")
    if worst < MIN_CLEARANCE or np.median(clearance) < MIN_MEDIAN:
        sys.exit(f"MIX: the music comes within {worst:.1f} dB of the voice in places; it must stay {MIN_CLEARANCE} dB under (typically {MIN_MEDIAN}).")
    if np.abs(mix).max() >= 0.995:
        sys.exit("MIX: clipping")


if __name__ == "__main__":
    main()
