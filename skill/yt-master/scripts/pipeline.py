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



def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("ingest"); i.add_argument("url"); i.add_argument("--run", required=True); i.set_defaults(f=ingest)
    a = p.parse_args(); a.f(a)


if __name__ == "__main__":
    main()
