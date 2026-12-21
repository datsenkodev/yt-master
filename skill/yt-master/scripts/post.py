#!/usr/bin/env python3
"""Post videos to YouTube, Instagram and TikTok through their official APIs.

    python3 post.py --job jobs/<name>.json            # dry run: checks setup, prints what would happen
    python3 post.py --job jobs/<name>.json --send     # only if the job has "approved": true
    python3 post.py --check                           # which platforms are set up

Job file:
    {"approved": false,
     "posts": [
       {"id": "nf-yt", "platform": "youtube", "file": "noon-flip-full.mp4",
        "title": "...", "caption": "...", "tags": ["..."], "privacy": "public"},
       {"id": "nf-ig-1", "platform": "instagram", "file": "noon-flip-part1.mp4", "caption": "..."},
       {"id": "nf-tt-1", "platform": "tiktok", "file": "noon-flip-part1.mp4",
        "options": {"mode": "inbox"}}]}

Relative file paths are read from the job file's folder. Each post that goes out gets
"remote_id", "url" and "posted_at" written back, so a second --send never posts it twice.
Stops at the first failure. Setup: see POSTING.md.
"""
import argparse, datetime as dt, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from posting import PLATFORMS, Post, PostingError, get_adapter  # noqa: E402


def load(path):
    with open(path, encoding="utf-8") as fh:
        job = json.load(fh)
    base = os.path.dirname(os.path.abspath(path))
    for p in job.get("posts", []):
        if not os.path.isabs(p["file"]):
            p["file"] = os.path.join(base, p["file"])
    return job


def save(path, job):
    base = os.path.dirname(os.path.abspath(path))
    out = json.loads(json.dumps(job))
    for p in out.get("posts", []):
        if p["file"].startswith(base + os.sep):
            p["file"] = os.path.relpath(p["file"], base)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def check(platforms):
    missing = []
    for name in platforms:
        missing += get_adapter(name).ready()
    return missing


def run(path, send, only=None):
    job = load(path)
    posts = [p for p in job.get("posts", []) if not p.get("remote_id")
             and (not only or p["platform"] in only)]
    if not posts:
        print("nothing to post: every post in this job already has a remote_id")
        return 0
    adapters = {}
    for d in posts:
        post = Post.from_dict(d)
        a = adapters.setdefault(post.platform, get_adapter(post.platform))
        print(f"{post.id:<12} {a.describe(post)}")
    missing = check(adapters)
    for m in missing:
        print("  setup missing:", m)
    if not send:
        print("dry run: nothing posted. Re-run with --send after the user approves the job.")
        return 0
    if job.get("approved") is not True:
        print('refusing to send: the job does not say "approved": true', file=sys.stderr)
        return 2
    if missing:
        print("refusing to send: finish the setup above first", file=sys.stderr)
        return 2
    for d in posts:
        post = Post.from_dict(d)
        try:
            res = adapters[post.platform].publish(post)
        except PostingError as e:
            print(f"{post.id} failed: {e}", file=sys.stderr)
            return 1
        d.update(remote_id=res.remote_id, url=res.url,
                 posted_at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
        if res.note:
            d["note"] = res.note
        save(path, job)
        print(f"{post.id} posted -> {res.url or res.remote_id} {res.note}".rstrip())
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--job")
    p.add_argument("--send", action="store_true")
    p.add_argument("--only", help="comma list of platforms to include, e.g. instagram")
    p.add_argument("--check", action="store_true", help="report which platforms are set up")
    a = p.parse_args()
    if a.check:
        missing = check(PLATFORMS)
        print("\n".join(missing) if missing else "all three platforms are set up")
        return 0
    if not a.job:
        p.error("--job is required unless you pass --check")
    only = set(a.only.split(",")) if a.only else None
    return run(a.job, a.send, only)


if __name__ == "__main__":
    sys.exit(main())
