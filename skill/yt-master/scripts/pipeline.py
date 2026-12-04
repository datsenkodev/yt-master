#!/usr/bin/env python3
"""yt-master pipeline: ingest a video, find clips with ClipsAI, cut vertical clips with ffmpeg.

    python3 pipeline.py ingest <url> --run runs/<name>
    python3 pipeline.py clips  --run runs/<name> [--max 8] [--min 20] [--max-len 60]
    python3 pipeline.py cut    --run runs/<name>

Each run folder holds: source.mp4, meta.json, transcript.json, clips.json, out/clip_NN.mp4.
Only use this on videos you own or have rights to (yt-dlp downloads the file).
"""
import argparse, json, os, shutil, subprocess, sys


def run(cmd):
    print("$ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def ingest(a):
    os.makedirs(a.run, exist_ok=True)
    src = os.path.join(a.run, "source.mp4")
    if os.path.isfile(a.url):  # local file, e.g. your own export
        shutil.copy(a.url, src)
        print("ingested local file:", src)
        return
    # yt-dlp: best mp4 up to 1080p, plus the video's own metadata as JSON
    run([sys.executable, "-m", "yt_dlp", "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b",
         "--merge-output-format", "mp4", "--no-playlist", "--write-info-json",
         "-o", os.path.join(a.run, "source.%(ext)s"), a.url])
    info = [f for f in os.listdir(a.run) if f.endswith(".info.json")]
    if info:
        with open(os.path.join(a.run, info[0])) as fh:
            d = json.load(fh)
        meta = {k: d.get(k) for k in ("title", "channel", "duration", "description", "tags", "webpage_url")}
        with open(os.path.join(a.run, "meta.json"), "w") as fh:
            json.dump(meta, fh, indent=2, ensure_ascii=False)
    print("ingested:", src)


def clips(a):
    # Import here so `ingest` and `cut` work without the heavy ClipsAI stack.
    from clipsai import ClipFinder, Transcriber
    src = os.path.join(a.run, "source.mp4")
    transcription = Transcriber().transcribe(audio_file_path=os.path.abspath(src))
    transcription.store_as_json_file(os.path.join(a.run, "transcript.json"))
    found = ClipFinder(min_clip_duration=a.min, max_clip_duration=a.max_len).find_clips(transcription=transcription)
    found = list(found)[: a.max]
    out = []
    for i, c in enumerate(found, 1):
        out.append({"id": f"clip_{i:02d}", "start": round(float(c.start_time), 2), "end": round(float(c.end_time), 2)})
    with open(os.path.join(a.run, "clips.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    print(f"{len(out)} clip candidates -> {os.path.join(a.run, 'clips.json')}")


def cut(a):
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found")
    src = os.path.join(a.run, "source.mp4")
    outdir = os.path.join(a.run, "out")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(a.run, "clips.json")) as fh:
        clips = json.load(fh)
    for c in clips:
        dst = os.path.join(outdir, c["id"] + ".mp4")
        # 9:16 centre crop, 1080x1920. Simple and fast; for speaker-tracked reframing use ClipsAI resize.
        vf = "crop='min(iw,ih*9/16)':'min(ih,iw*16/9)',scale=1080:1920,setsar=1"
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(c["start"]), "-to", str(c["end"]),
             "-i", src, "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
             "-c:a", "aac", "-b:a", "128k", dst])
        c["file"] = dst
    with open(os.path.join(a.run, "clips.json"), "w") as fh:
        json.dump(clips, fh, indent=2)
    print("cut", len(clips), "clips into", outdir)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("ingest"); i.add_argument("url"); i.add_argument("--run", required=True); i.set_defaults(f=ingest)
    c = sub.add_parser("clips"); c.add_argument("--run", required=True)
    c.add_argument("--max", type=int, default=8); c.add_argument("--min", type=int, default=20)
    c.add_argument("--max-len", type=int, default=60); c.set_defaults(f=clips)
    k = sub.add_parser("cut"); k.add_argument("--run", required=True); k.set_defaults(f=cut)
    a = p.parse_args(); a.f(a)


if __name__ == "__main__":
    main()
