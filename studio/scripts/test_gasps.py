#!/usr/bin/env python3
"""Test that the gasp check catches gasps and the cutter removes them, and that every voice is clean.

    ../.venv-media/bin/python scripts/test_gasps.py            (run from studio/; exit 1 on any failure)

1. Made-up audio: a vowel that ends cleanly passes; a vowel followed by a breathy exhale (a gasp) is
   caught; after cut_tails the same audio passes and the vowel is still there; a vowel ending in a
   real "s" is not mistaken for a gasp.
2. Every voice.wav under public/town passes both cut_tails --check (breathy tails) and check_audio
   (clicks, dropouts, breaths between phrases). render.mjs runs the same two checks before it
   renders anything, so a voice with a gasp never becomes a video.
"""
import os, sys, glob, subprocess
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cut_tails  # noqa: E402

SR = 24000
rng = np.random.default_rng(0)


def vowel(sec, f0=140):
    t = np.arange(int(sec * SR)) / SR
    x = sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, 12))
    env = np.minimum(1, t / 0.02) * np.minimum(1, (sec - t) / 0.03)
    return 0.3 * x * env / np.abs(x).max()


def breath(sec, level=0.05):
    n = int(sec * SR)
    noise = rng.standard_normal(n)
    spec = np.fft.rfft(noise)
    f = np.fft.rfftfreq(n, 1 / SR)
    spec *= (f > 800) & (f < 8000)
    x = np.fft.irfft(spec, n)
    return level * x / np.abs(x).max() * np.linspace(1, 0.2, n)


def hiss(sec, level=0.12):
    n = int(sec * SR)
    spec = np.fft.rfft(rng.standard_normal(n))
    spec *= np.fft.rfftfreq(n, 1 / SR) > 4500
    x = np.fft.irfft(spec, n)
    return level * x / np.abs(x).max() * np.minimum(1, (sec - np.arange(n) / SR) / 0.02)


def gap(sec):
    return np.zeros(int(sec * SR))


def has_gasp(x):
    return any(t > keep + cut_tails.FADE + 0.02 for _, _, _, t, keep, _ in cut_tails.tails(x, SR))


def main():
    fails = []

    def check(name, ok):
        print(("PASS " if ok else "FAIL ") + name)
        if not ok:
            fails.append(name)

    clean = np.concatenate([gap(0.2), vowel(0.4), gap(0.5), vowel(0.4), gap(0.5)])
    gasp = np.concatenate([gap(0.2), vowel(0.4), breath(0.35), gap(0.5), vowel(0.4), gap(0.5)])
    ess = np.concatenate([gap(0.2), vowel(0.4), hiss(0.1), gap(0.5), vowel(0.4), gap(0.5)])
    check("a clean phrase end passes", not has_gasp(clean))
    check("a breathy exhale after a phrase is caught", has_gasp(gasp))
    check("a final s is not taken for a gasp", not has_gasp(ess))

    import soundfile as sf, tempfile
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "voice.wav")
        sf.write(p, gasp, SR)
        subprocess.run([sys.executable, os.path.join(HERE, "cut_tails.py"), "test", p], check=True, capture_output=True)
        y, _ = sf.read(p)
    check("after cutting, the gasp is gone", not has_gasp(y))
    vowel_kept = np.sqrt(np.mean(y[int(0.25 * SR):int(0.55 * SR)] ** 2)) > 0.5 * np.sqrt(np.mean(gasp[int(0.25 * SR):int(0.55 * SR)] ** 2))
    check("after cutting, the vowel is still there", vowel_kept)
    tail = y[int(0.75 * SR):int(1.1 * SR)]
    check("after cutting, the breath is silent", np.abs(tail).max() < 1e-3)

    voices = sorted(glob.glob(os.path.join(STUDIO, "public", "town", "*", "voice.wav")))
    for v in voices:
        sid = os.path.basename(os.path.dirname(v))
        r1 = subprocess.run([sys.executable, os.path.join(HERE, "cut_tails.py"), sid, v, "--check"], capture_output=True, text=True)
        r2 = subprocess.run([sys.executable, os.path.join(HERE, "check_audio.py"), v], capture_output=True, text=True)
        check(f"{sid}: no gasps, clicks or breaths", r1.returncode == 0 and r2.returncode == 0)
        if r1.returncode or r2.returncode:
            print("   ", (r1.stdout + r2.stdout).strip())
    print(f"{len(fails)} failed" if fails else "all passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
