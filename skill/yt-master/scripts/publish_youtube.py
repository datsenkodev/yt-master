#!/usr/bin/env python3
"""Upload plan.json items to YouTube as private videos with a scheduled publish time.

    python3 publish_youtube.py --run runs/<name>            # dry run: prints what would be sent
    python3 publish_youtube.py --run runs/<name> --send     # only if plan.json has "approved": true

Credentials come from ~/.config/yt-master/youtube.json (created by auth_youtube.py on your own
machine). Never commit that file. YouTube holds the video private until publish_at, then makes it
public. Each upload costs about 1,600 units of the default 10,000 daily API quota.
"""
import argparse, json, os, sys, urllib.parse, urllib.request

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
CREDS = os.path.expanduser("~/.config/yt-master/youtube.json")


def access_token(creds):
    body = urllib.parse.urlencode({
        "client_id": creds["client_id"],
        "client_secret": creds["client_secret"],
        "refresh_token": creds["refresh_token"],
        "grant_type": "refresh_token",
    }).encode()
    with urllib.request.urlopen(urllib.request.Request(TOKEN_URL, data=body)) as r:
        return json.load(r)["access_token"]


def upload(token, item):
    meta = {
        "snippet": {
            "title": item["title"],
            "description": item["description"],
            "tags": item["tags"],
            "categoryId": "22",  # People & Blogs; change per channel if needed
        },
        "status": {
            "privacyStatus": "private",           # required for publishAt
            "publishAt": item["publish_at"],      # YouTube makes it public at this UTC time
            "selfDeclaredMadeForKids": False,
        },
    }
    size = os.path.getsize(item["file"])
    req = urllib.request.Request(UPLOAD_URL, data=json.dumps(meta).encode(), method="POST", headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Length": str(size),
        "X-Upload-Content-Type": "video/mp4",
    })
    with urllib.request.urlopen(req) as r:
        session_url = r.headers["Location"]

    with open(item["file"], "rb") as fh:
        put = urllib.request.Request(session_url, data=fh.read(), method="PUT", headers={
            "Content-Type": "video/mp4", "Content-Length": str(size)})
        with urllib.request.urlopen(put) as r:
            return json.load(r)["id"]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--send", action="store_true")
    p.add_argument("--creds", default=CREDS)
    a = p.parse_args()

    plan_path = os.path.join(a.run, "plan.json")
    with open(plan_path, encoding="utf-8") as fh:
        plan = json.load(fh)

    pending = [it for it in plan["items"] if not it.get("video_id")]
    for it in pending:
        print(f"{it['id']}  {it['publish_at']}  {it['title']}  [{it['file']}]")

    if not a.send:
        print("dry run: nothing uploaded. Re-run with --send after the user approves.")
        return
    if plan.get("approved") is not True:
        sys.exit("refusing to send: plan.json is not approved")
    if not os.path.isfile(a.creds):
        sys.exit(f"no credentials at {a.creds}: run auth_youtube.py on your own machine first")

    with open(a.creds, encoding="utf-8") as fh:
        creds = json.load(fh)
    token = access_token(creds)

    for it in pending:
        if not os.path.isfile(it["file"]):
            sys.exit(f"{it['id']}: file missing: {it['file']}")
        try:
            it["video_id"] = upload(token, it)
            print(f"{it['id']} uploaded -> https://youtu.be/{it['video_id']} (publishes {it['publish_at']})")
        except Exception as e:  # stop at the first failure; do not retry blindly
            print(f"{it['id']} failed: {e}", file=sys.stderr)
            break
        finally:
            with open(plan_path, "w", encoding="utf-8") as fh:
                json.dump(plan, fh, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
