#!/usr/bin/env python3
"""Daily growth job for the owner's own Telegram group.

1. Records today's member count in tg-growth/automation/members.csv (always).
2. On eligible days (default Tue/Thu/Sat/Sun) posts ONE English engagement post
   from queue.json to the own group only.

Safety:
- Posts only to OWN_CHAT. Any other chat is refused.
- Mon/Wed/Fri are skipped because the ton-superapp worker already posts its
  weekly community post on those days at 11:00 Europe/Bratislava.
- Duplicate guard: state.json remembers every posted date and queue id; a date
  is posted at most once, and a queue item is not reused until the queue wraps.
- Retries: Telegram calls are retried with backoff (honours retry_after).
- The bot token is read from TELEGRAM_BOT_TOKEN and never printed.
- Dry run by default. Pass --send to post.

Usage:
  python3 daily.py            # dry run: snapshot preview + which post would go out
  python3 daily.py --send     # real run (used by GitHub Actions)
  python3 daily.py --send --force-day   # ignore weekday eligibility (manual test)
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.path.join(HERE, "queue.json")
STATE = os.path.join(HERE, "state.json")
MEMBERS = os.path.join(HERE, "members.csv")
OWN_CHAT = "@xmasmemessol"
OWN_CHAT_ID = -1005884973830
TZ = ZoneInfo("Europe/Bratislava")
# Monday=0 ... Sunday=6. Mon/Wed/Fri belong to the ton-superapp weekly cron.
ELIGIBLE_WEEKDAYS = {1, 3, 5, 6}
KEEP_DATES = 120


def log(msg):
    print("[growth] " + msg, flush=True)


def api(method, payload, attempts=5):
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not tok:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set")
    url = "https://api.telegram.org/bot" + tok + "/" + method
    last = "unknown error"
    for i in range(1, attempts + 1):
        wait = min(60, 5 * i)
        try:
            req = urllib.request.Request(url, json.dumps(payload).encode(), {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.load(r)
            if d.get("ok"):
                return d["result"]
            last = str(d.get("description"))
        except urllib.error.HTTPError as e:
            try:
                body = json.loads(e.read().decode(errors="replace"))
            except Exception:  # noqa: BLE001
                body = {}
            last = "HTTP %s %s" % (e.code, body.get("description", ""))
            if e.code == 429:
                wait = int((body.get("parameters") or {}).get("retry_after", wait)) + 1
            elif e.code in (400, 401, 403):
                break  # not retryable
        except Exception as e:  # noqa: BLE001  (network errors)
            last = type(e).__name__
        log("%s attempt %d/%d failed: %s" % (method, i, attempts, last))
        if i < attempts:
            time.sleep(wait)
    raise RuntimeError("%s failed: %s" % (method, last))


def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)


def record_members(today, count, dry):
    rows = []
    if os.path.exists(MEMBERS):
        with open(MEMBERS, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    prev = int(rows[-1]["members"]) if rows else None
    delta = "" if prev is None else "%+d" % (count - prev)
    if dry:
        log("dry run: would record %s members=%d change=%s" % (today, count, delta or "n/a"))
        return
    rows = [r for r in rows if r["date"] != today]
    rows.append({"date": today, "members": str(count), "change": delta})
    with open(MEMBERS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["date", "members", "change"])
        w.writeheader()
        w.writerows(rows)
    log("recorded %s members=%d change=%s" % (today, count, delta or "n/a"))


def pick_post(state):
    posts = load_json(QUEUE, {}).get("posts", [])
    if not posts:
        raise RuntimeError("queue.json has no posts")
    used = set(state.get("used_ids", []))
    for p in posts:
        if p["id"] not in used:
            return p, False
    return posts[0], True  # queue finished: start over


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--send", action="store_true", help="really post and write files")
    ap.add_argument("--force-day", action="store_true", help="post even on Mon/Wed/Fri")
    ap.add_argument("--no-post", action="store_true", help="only record member count")
    a = ap.parse_args()
    dry = not a.send

    now = dt.datetime.now(TZ)
    today = now.strftime("%Y-%m-%d")
    count = int(api("getChatMemberCount", {"chat_id": OWN_CHAT}))
    record_members(today, count, dry)

    if a.no_post:
        return 0
    if now.weekday() not in ELIGIBLE_WEEKDAYS and not a.force_day:
        log("%s is %s: posting skipped (Mon/Wed/Fri reserved for the weekly community cron)" % (today, now.strftime("%A")))
        return 0

    state = load_json(STATE, {"posted": {}, "used_ids": []})
    if today in state.get("posted", {}):
        log("already posted today (%s): %s" % (today, state["posted"][today].get("url")))
        return 0

    post, wrapped = pick_post(state)
    chat = api("getChat", {"chat_id": OWN_CHAT})
    if chat.get("id") != OWN_CHAT_ID or chat.get("username", "").lower() != OWN_CHAT[1:]:
        log("chat check failed, refusing to post")
        return 1

    if dry:
        log("dry run: would post %s to %s:\n%s" % (post["id"], OWN_CHAT, post["text"]))
        return 0

    res = api("sendMessage", {"chat_id": OWN_CHAT, "text": post["text"], "disable_web_page_preview": True})
    mid = res["message_id"]
    url = "https://t.me/%s/%s" % (OWN_CHAT[1:], mid)
    if wrapped:
        state["used_ids"] = []
    state.setdefault("used_ids", []).append(post["id"])
    state.setdefault("posted", {})[today] = {"id": post["id"], "message_id": mid, "url": url,
                                             "at": now.isoformat(timespec="minutes")}
    for d in sorted(state["posted"])[:-KEEP_DATES]:
        del state["posted"][d]
    save_json(STATE, state)
    log("posted %s: %s" % (post["id"], url))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001
        log("ERROR: %s" % e)
        sys.exit(1)
