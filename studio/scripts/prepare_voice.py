#!/usr/bin/env python3
"""Make the voiceover (Kokoro, open weights, runs on CPU) and word-level captions for a part.

    ../.venv-media/bin/python scripts/prepare_voice.py part1     (run from studio/)

Needs models/kokoro-v1.0.onnx and models/voices-v1.0.bin (see README).
Writes public/parts/<part>/voice.wav and timing.json.
"""
import json, os, sys
import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro
from faster_whisper import WhisperModel

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
REPO = os.path.dirname(STUDIO)
MODELS = os.path.join(REPO, "models")
PAD = 0.4  # seconds of silence after each scene
FPS = 30
DEFAULT_VOICE = "am_michael"


def main():
    part = sys.argv[1]
    with open(os.path.join(STUDIO, "src", "script", f"{part}.json"), encoding="utf-8") as fh:
        script = json.load(fh)
    voice_name = script.get("voice", DEFAULT_VOICE)
    speed = float(script.get("speed", 0.95))
    out_dir = os.path.join(STUDIO, "public", "parts", part)
    os.makedirs(out_dir, exist_ok=True)

    tts = Kokoro(os.path.join(MODELS, "kokoro-v1.0.onnx"), os.path.join(MODELS, "voices-v1.0.bin"))
    sr = 24000
    pad = np.zeros(int(PAD * sr), dtype=np.float32)
    chunks, scenes, t = [], [], 0.0
    for sc in script["scenes"]:
        samples, rate = tts.create(sc["text"], voice=voice_name, speed=speed, lang="en-us")
        assert rate == sr, rate
        samples = samples.astype(np.float32)
        d = len(samples) / sr
        scenes.append({"start": round(t, 3), "end": round(t + d + PAD, 3)})
        chunks += [samples, pad]
        t += d + PAD
    track = np.concatenate(chunks)
    voice_path = os.path.join(out_dir, "voice.wav")
    sf.write(voice_path, track, sr)

    model = WhisperModel("base", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(voice_path, language="en", word_timestamps=True, vad_filter=False)
    words = []
    for s in segments:
        for w in s.words or []:
            text = w.word.strip()
            if text:
                words.append({"start": round(w.start, 3), "end": round(w.end, 3), "word": text})

    timing = {"fps": FPS, "duration": round(t, 3), "scenes": scenes, "words": words}
    with open(os.path.join(out_dir, "timing.json"), "w", encoding="utf-8") as fh:
        json.dump(timing, fh, indent=1, ensure_ascii=False)
    print(f"{len(scenes)} scenes, {t:.1f}s, {len(words)} words, voice {voice_name} -> {out_dir}")


if __name__ == "__main__":
    main()
