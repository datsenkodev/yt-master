#!/usr/bin/env python3
"""Cut approved clips to 9:16 (1080x1920) and burn in word-timed subtitles.

    python3 render.py --run runs/<name>            # reads clips.json

clips.json: [{"id": "clip_01", "start": 12.3, "end": 58.1}, ...]
Writes out/clip_NN.mp4 and out/clip_NN.ass (subtitle file, kept for editing).
Subtitles are built from transcript.json, so run transcribe.py first.
"""
import argparse, json, os, shutil, subprocess, sys

MAX_WORDS = 4      # words per on-screen caption
MAX_GAP = 0.6      # seconds of silence that forces a new caption
FONT = "DejaVu Sans"


def ass_time(t):
    t = max(t, 0)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def captions(words, start, end):
    """Group word timings inside [start, end] into short caption lines, times relative to clip start."""
    inside = [w for w in words if w["end"] > start and w["start"] < end and w["word"]]
    lines, cur = [], []
    for w in inside:
        if cur and (len(cur) >= MAX_WORDS or w["start"] - cur[-1]["end"] > MAX_GAP):
            lines.append(cur)
            cur = []
        cur.append(w)
    if cur:
        lines.append(cur)
    out = []
    for ln in lines:
        s = max(ln[0]["start"], start) - start
        e = min(ln[-1]["end"], end) - start
        text = " ".join(w["word"] for w in ln).replace("{", "").replace("}", "")
        out.append((s, max(e, s + 0.2), text))
    return out


def write_ass(path, caps):
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{FONT},68,&H00FFFFFF,&H00000000,&H64000000,-1,1,5,1,2,60,60,300,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(header)
        for s, e, text in caps:
            fh.write(f"Dialogue: 0,{ass_time(s)},{ass_time(e)},Default,,0,0,0,,{text}\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    a = p.parse_args()
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found")

    src = os.path.abspath(os.path.join(a.run, "source.mp4"))
    outdir = os.path.abspath(os.path.join(a.run, "out"))
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(a.run, "transcript.json"), encoding="utf-8") as fh:
        words = [w for s in json.load(fh)["segments"] for w in s["words"]]
    with open(os.path.join(a.run, "clips.json"), encoding="utf-8") as fh:
        clips = json.load(fh)

    for c in clips:
        start, end = float(c["start"]), float(c["end"])
        if end - start < 3:
            sys.exit(f"{c['id']}: too short ({end - start:.1f}s)")
        ass_name = c["id"] + ".ass"
        write_ass(os.path.join(outdir, ass_name), captions(words, start, end))
        # 9:16 centre crop, scale to 1080x1920, then burn subtitles (ASS is relative to out/).
        vf = (f"crop='min(iw,ih*9/16)':'min(ih,iw*16/9)',scale=1080:1920,setsar=1,"
              f"subtitles={ass_name}")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-ss", str(start), "-to", str(end), "-i", src,
               "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
               "-c:a", "aac", "-b:a", "128k", c["id"] + ".mp4"]
        print("rendering", c["id"], flush=True)
        subprocess.run(cmd, cwd=outdir, check=True)
        c["file"] = os.path.join(outdir, c["id"] + ".mp4")

    with open(os.path.join(a.run, "clips.json"), "w", encoding="utf-8") as fh:
        json.dump(clips, fh, indent=2, ensure_ascii=False)
    print(f"rendered {len(clips)} clips into {outdir}")


if __name__ == "__main__":
    main()
