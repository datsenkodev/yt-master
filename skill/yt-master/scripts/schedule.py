#!/usr/bin/env python3
"""Schedule approved clips to a self-hosted Postiz instance via its public API.

Env: POSTIZ_API_URL (e.g. https://postiz.example.com/api/public/v1), POSTIZ_API_KEY

    python3 schedule.py integrations                       # list connected channels and their ids
    python3 schedule.py plan --run runs/<name>             # DRY RUN: print what would be sent
    python3 schedule.py plan --run runs/<name> --send      # send, only if plan.json has "approved": true

plan.json (written by yt-master after the user confirms):
{
  "approved": true,
  "posts": [{
    "clip": "clip_01", "integration_id": "<from integrations>", "date": "2026-12-10T10:00:00Z",
    "title": "...", "description": "...", "tags": ["..."], "visibility": "unlisted"
  }]
}
"""
import argparse, json, os, sys, urllib.request, uuid, mimetypes
from datetime import datetime, timezone

BASE = os.environ.get("POSTIZ_API_URL", "").rstrip("/")
KEY = os.environ.get("POSTIZ_API_KEY", "")


def api(method, path, body=None, raw=None, ctype=None):
    if not BASE or not KEY:
        sys.exit("Set POSTIZ_API_URL and POSTIZ_API_KEY")
    req = urllib.request.Request(BASE + path, method=method, data=raw if raw is not None else
                                 (json.dumps(body).encode() if body is not None else None))
    req.add_header("Authorization", KEY)
    if ctype:
        req.add_header("Content-Type", ctype)
    elif body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read() or b"null")


def upload(path):
    """POST /upload as multipart/form-data (stdlib only)."""
    boundary = uuid.uuid4().hex
    name = os.path.basename(path)
    mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
    with open(path, "rb") as fh:
        data = fh.read()
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
            f"Content-Type: {mime}\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
    return api("POST", "/upload", raw=body, ctype=f"multipart/form-data; boundary={boundary}")


def build(run, p):
    # Upload the clip once, then reference it in the post.
    clip_file = os.path.join(run, "out", p["clip"] + ".mp4")
    if not os.path.exists(clip_file):
        sys.exit(f"missing {clip_file}; run pipeline.py cut first")
    when = datetime.fromisoformat(p["date"].replace("Z", "+00:00"))
    if when <= datetime.now(timezone.utc):
        sys.exit(f"date in the past: {p['date']}")
    tags = [{"value": t, "label": t} for t in p.get("tags", [])]
    return {
        "clip_file": clip_file,
        "body": {
            "type": "schedule", "shortLink": False, "date": when.isoformat().replace("+00:00", "Z"),
            "tags": [], "group": uuid.uuid4().hex,
            "posts": [{
                "integration": {"id": p["integration_id"]},
                "group": uuid.uuid4().hex,
                "value": [{"content": p["description"], "image": ["__UPLOAD__"]}],
                "settings": {"__type": "youtube", "title": p["title"],
                             "type": p.get("visibility", "unlisted"),
                             "selfDeclaredMadeForKids": "no", "tags": tags},
            }],
        },
    }


def plan(a):
    with open(os.path.join(a.run, "plan.json")) as fh:
        plan = json.load(fh)
    if not a.send:
        print(json.dumps({"approved": plan.get("approved"), "posts": len(plan["posts"]),
                          "dry_run": True}, indent=2))
        for p in plan["posts"]:
            b = build(a.run, p)
            print(p["clip"], "->", b["body"]["date"], "|", p["title"], "| file:", b["clip_file"])
        print("Dry run only. Re-run with --send after the user confirms.")
        return
    if plan.get("approved") is not True:
        sys.exit('Refusing to send: plan.json needs "approved": true from the user.')
    for p in plan["posts"]:
        b = build(a.run, p)
        media = upload(b["clip_file"])
        media_ref = {"id": media["id"], "path": media["path"]}
        b["body"]["posts"][0]["value"][0]["image"] = [media_ref]
        res = api("POST", "/posts", body=b["body"])
        print(p["clip"], "scheduled for", b["body"]["date"], "->", json.dumps(res)[:200])


def integrations(_):
    for i in api("GET", "/integrations"):
        print(i.get("id"), i.get("identifier"), i.get("name"))


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("integrations").set_defaults(f=integrations)
    pl = sub.add_parser("plan"); pl.add_argument("--run", required=True)
    pl.add_argument("--send", action="store_true"); pl.set_defaults(f=plan)
    a = p.parse_args(); a.f(a)


if __name__ == "__main__":
    main()
