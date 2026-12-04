#!/usr/bin/env python3
"""Build plan.json: one private upload per rendered clip, each with a publish time.

    python3 plan.py --run runs/<name> --metadata metadata.json \
        [--days mon,wed,fri] [--time 18:00] [--tz America/New_York] [--start 2026-12-07]

metadata.json: {"clip_01": {"title": "...", "description": "...", "tags": ["..."]}, ...}
Writes plan.json with "approved": false. publish_youtube.py refuses to send until a human says yes
and that flag is set to true.
"""
import argparse, datetime as dt, json, os, sys
from zoneinfo import ZoneInfo

DAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
TITLE_MAX = 100
TAGS_MAX = 500  # YouTube's combined tag character limit


def slots(days, time_str, tz, start, count):
    hh, mm = map(int, time_str.split(":"))
    zone = ZoneInfo(tz)
    day = start
    out = []
    while len(out) < count:
        if day.weekday() in days:
            local = dt.datetime(day.year, day.month, day.day, hh, mm, tzinfo=zone)
            out.append(local.astimezone(dt.timezone.utc))
        day += dt.timedelta(days=1)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--metadata", required=True)
    p.add_argument("--days", default="mon,wed,fri")
    p.add_argument("--time", default="18:00")
    p.add_argument("--tz", default="America/New_York", help="IANA zone for posting times (US Eastern by default)")
    p.add_argument("--start", default=None, help="first date to consider, YYYY-MM-DD (default: tomorrow)")
    a = p.parse_args()

    with open(os.path.join(a.run, "clips.json"), encoding="utf-8") as fh:
        clips = json.load(fh)
    with open(a.metadata, encoding="utf-8") as fh:
        meta = json.load(fh)

    days = {DAYS[d.strip().lower()] for d in a.days.split(",")}
    start = dt.date.fromisoformat(a.start) if a.start else dt.date.today() + dt.timedelta(days=1)
    times = slots(days, a.time, a.tz, start, len(clips))

    items = []
    for c, when in zip(clips, times):
        m = meta.get(c["id"])
        if not m or not m.get("title"):
            sys.exit(f"{c['id']}: missing title in metadata")
        if len(m["title"]) > TITLE_MAX:
            sys.exit(f"{c['id']}: title over {TITLE_MAX} characters")
        tags = m.get("tags", [])
        if sum(len(t) for t in tags) > TAGS_MAX:
            sys.exit(f"{c['id']}: tags over {TAGS_MAX} characters")
        items.append({
            "id": c["id"],
            "file": c["file"],
            "title": m["title"],
            "description": m.get("description", ""),
            "tags": tags,
            "publish_at": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "video_id": None,
        })

    plan = {"approved": False, "visibility_before_publish": "private", "items": items}
    dst = os.path.join(a.run, "plan.json")
    with open(dst, "w", encoding="utf-8") as fh:
        json.dump(plan, fh, indent=2, ensure_ascii=False)
    for it in items:
        print(f"{it['id']}  {it['publish_at']}  {it['title']}")
    print(f"plan -> {dst} (approved: false)")


if __name__ == "__main__":
    main()
