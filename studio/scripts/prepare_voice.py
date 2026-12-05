#!/usr/bin/env python3
"""Turn a part's script into voiceover, scene timings and word-level captions.

    ../.venv/bin/python scripts/prepare_voice.py part1     (run from studio/)

Needs: the Piper voice in ../models/ (see README), ffmpeg, faster-whisper in the venv.
Writes public/parts/<part>/voice.wav and timing.json.
"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
REPO = os.path.dirname(STUDIO)
MODEL = os.path.join(REPO, "models", "en_US-lessac-medium.onnx")
PAD = 0.4  # seconds of silence after each scene
SR = 22050
FPS = 30


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def silence(path, seconds):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"anullsrc=r={SR}:cl=mono", "-t", str(seconds), path], check=True)


def main():
    part = sys.argv[1]
    with open(os.path.join(STUDIO, "src", "script", f"{part}.json"), encoding="utf-8") as fh:
        script = json.load(fh)
    out_dir = os.path.join(STUDIO, "public", "parts", part)
    os.makedirs(out_dir, exist_ok=True)
    tmp = tempfile.mkdtemp()

    scene_wavs, durs = [], []
    for i, sc in enumerate(script["scenes"]):
        wav = os.path.join(tmp, f"scene_{i:02d}.wav")
        subprocess.run([sys.executable, "-m", "piper", "-m", MODEL, "-f", wav],
                       input=sc["text"].encode("utf-8"), check=True, capture_output=True)
        scene_wavs.append(wav)
        durs.append(duration(wav))

    pad = os.path.join(tmp, "pad.wav")
    silence(pad, PAD)
    listing = os.path.join(tmp, "list.txt")
    with open(listing, "w") as fh:
        for w in scene_wavs:
            fh.write(f"file '{w}'\nfile '{pad}'\n")
    voice = os.path.join(out_dir, "voice.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listing,
                    "-c", "copy", voice], check=True)

    # Scene windows follow the track: each scene's audio plus the trailing pad.
    scenes, t = [], 0.0
    for d in durs:
        scenes.append({"start": round(t, 3), "end": round(t + d + PAD, 3)})
        t += d + PAD

    # Word timings from the real audio, so captions match what is spoken.
    from faster_whisper import WhisperModel
    model = WhisperModel("base", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(voice, language="en", word_timestamps=True, vad_filter=False)
    words = []
    for s in segments:
        for w in s.words or []:
            text = w.word.strip()
            if text:
                words.append({"start": round(w.start, 3), "end": round(w.end, 3), "word": text})

    timing = {"fps": FPS, "duration": round(t, 3), "scenes": scenes, "words": words}
    with open(os.path.join(out_dir, "timing.json"), "w", encoding="utf-8") as fh:
        json.dump(timing, fh, indent=1, ensure_ascii=False)
    print(f"{len(scenes)} scenes, {t:.1f}s, {len(words)} words -> {out_dir}")


if __name__ == "__main__":
    main()
