#!/usr/bin/env python3
"""Transcribe a run's source.mp4 with faster-whisper (CPU, no GPU, no pyannote).

    python3 transcribe.py --run runs/<name> [--model base] [--language en]

Writes transcript.json: segments with word-level timings. Silero VAD ships inside
faster-whisper, so no extra model download is needed for VAD.
"""
import argparse, json, os


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--model", default="base", help="tiny | base | small | medium (bigger = slower, more accurate)")
    p.add_argument("--language", default="en", help="default en; pass another code or omit with --language auto")
    a = p.parse_args()
    lang = None if a.language == "auto" else a.language

    from faster_whisper import WhisperModel

    src = os.path.join(a.run, "source.mp4")
    if not os.path.isfile(src):
        raise SystemExit(f"missing {src}: run ingest first")

    model = WhisperModel(a.model, device="cpu", compute_type="int8")
    segments, info = model.transcribe(src, word_timestamps=True, language=lang, vad_filter=True)

    out = {"language": info.language, "duration": round(info.duration, 2), "segments": []}
    for s in segments:
        out["segments"].append({
            "start": round(s.start, 2),
            "end": round(s.end, 2),
            "text": s.text.strip(),
            "words": [{"start": round(w.start, 2), "end": round(w.end, 2), "word": w.word.strip()}
                      for w in (s.words or [])],
        })

    dst = os.path.join(a.run, "transcript.json")
    with open(dst, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(f"{len(out['segments'])} segments, language={info.language}, -> {dst}")


if __name__ == "__main__":
    main()
