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
- sendMessage is retried only on HTTP 429 (Telegram did not accept the message).
  Timeouts and 5xx are treated as uncertain and never retried, so a retry cannot
  double-post.
- GitHub Actions claims the date, pushes that claim, then marks the send as
  in-flight and pushes again before calling sendMessage. A later run that sees
  sending/uncertain/posted for today will not send.
- The bot token is read from TELEGRAM_BOT_TOKEN and never printed.
- Dry run by default. Pass --send to post.

Usage:
  python3 daily.py            # dry run: snapshot preview + which post would go out
  python3 daily.py --send     # real run (local: claim, arm, deliver)
  python3 daily.py --send --force-day   # ignore weekday eligibility (manual test)
  python3 daily.py --send --claim       # record snapshot and claim today's post
  python3 daily.py --send --arm         # mark the claimed post in-flight
  python3 daily.py --send --deliver     # send only if this run armed the post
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
ARM_MARK = os.path.join(HERE, ".armed-this-run")
OWN_CHAT = "@xmasmemessol"
OWN_CHAT_ID = -1005884973830
TZ = ZoneInfo("Europe/Bratislava")
# Monday=0 ... Sunday=6. Mon/Wed/Fri belong to the ton-superapp weekly cron.
ELIGIBLE_WEEKDAYS = {1, 3, 5, 6}
KEEP_DATES = 120
BLOCKING_STATUSES = {"claimed", "sending", "uncertain", "posted", "failed"}


class UncertainSend(RuntimeError):
    """Telegram may have accepted the message; do not retry."""


class DefiniteSendError(RuntimeError):
    """Telegram did not accept the message."""


def log(msg):
    print("[growth] " + msg, flush=True)


def token():
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not tok:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set")
    return tok


def api(method, payload, attempts=5):
    url = "https://api.telegram.org/bot" + token() + "/" + method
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


def send_message(payload, attempts=5):
    """Send once unless Telegram says the message was not accepted (HTTP 429)."""
    url = "https://api.telegram.org/bot" + token() + "/sendMessage"
    last = "unknown error"
    for i in range(1, attempts + 1):
        wait = min(60, 5 * i)
        try:
            req = urllib.request.Request(url, json.dumps(payload).encode(), {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.load(r)
            if d.get("ok"):
                return d["result"]
            code = d.get("error_code")
            last = str(d.get("description"))
            if code == 429:
                wait = int((d.get("parameters") or {}).get("retry_after", wait)) + 1
            else:
                raise DefiniteSendError("sendMessage failed: %s" % last)
        except urllib.error.HTTPError as e:
            try:
                body = json.loads(e.read().decode(errors="replace"))
            except Exception:  # noqa: BLE001
                body = {}
            last = "HTTP %s %s" % (e.code, body.get("description", ""))
            if e.code == 429:
                wait = int((body.get("parameters") or {}).get("retry_after", wait)) + 1
            elif e.code in (400, 401, 403):
                raise DefiniteSendError("sendMessage failed: %s" % last)
            else:
                raise UncertainSend("sendMessage uncertain: %s" % last)
        except (DefiniteSendError, UncertainSend):
            raise
        except Exception as e:  # noqa: BLE001  (timeout / network: may have been delivered)
            raise UncertainSend("sendMessage uncertain: %s" % type(e).__name__)
        log("sendMessage attempt %d/%d rate-limited: %s" % (i, attempts, last))
        if i < attempts:
            time.sleep(wait)
    raise DefiniteSendError("sendMessage failed: %s" % last)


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


def load_state():
    return load_json(STATE, {"posted": {}, "used_ids": []})


def prune_posted(state):
    posted = state.setdefault("posted", {})
    for d in sorted(posted)[:-KEEP_DATES]:
        del posted[d]


def entry_status(entry):
    if not entry:
        return None
    status = entry.get("status")
    if status:
        return status
    if entry.get("message_id"):
        return "posted"
    return "posted"


def verify_own_chat():
    chat = api("getChat", {"chat_id": OWN_CHAT})
    username = (chat.get("username") or "").lower()
    if chat.get("id") != OWN_CHAT_ID or username != OWN_CHAT[1:]:
        raise RuntimeError("chat check failed, refusing to post")
    return chat


def post_by_id(post_id):
    posts = load_json(QUEUE, {}).get("posts", [])
    for p in posts:
        if p["id"] == post_id:
            return p
    raise RuntimeError("claimed post %s is missing from queue.json" % post_id)


def write_arm_mark():
    with open(ARM_MARK, "w", encoding="utf-8") as f:
        f.write("armed\n")


def clear_arm_mark():
    if os.path.exists(ARM_MARK):
        os.remove(ARM_MARK)


def eligible_today(now, force_day):
    return force_day or now.weekday() in ELIGIBLE_WEEKDAYS


def claim_today(now, today, force_day, dry):
    if not eligible_today(now, force_day):
        log("%s is %s: posting skipped (Mon/Wed/Fri reserved for the weekly community cron)" % (today, now.strftime("%A")))
        return 0

    state = load_state()
    existing = state.get("posted", {}).get(today)
    if existing:
        log("already claimed or posted today (%s, status=%s): %s" % (
            today, entry_status(existing), existing.get("url") or existing.get("id")))
        return 0

    post, wrapped = pick_post(state)
    verify_own_chat()

    if dry:
        log("dry run: would post %s to %s:\n%s" % (post["id"], OWN_CHAT, post["text"]))
        return 0

    if wrapped:
        state["used_ids"] = []
    state.setdefault("used_ids", []).append(post["id"])
    state.setdefault("posted", {})[today] = {
        "id": post["id"],
        "status": "claimed",
        "at": now.isoformat(timespec="minutes"),
    }
    prune_posted(state)
    save_json(STATE, state)
    log("claimed %s for %s" % (post["id"], today))
    return 0


def arm_today(today):
    state = load_state()
    entry = state.get("posted", {}).get(today)
    status = entry_status(entry)
    if status == "claimed":
        entry["status"] = "sending"
        save_json(STATE, state)
        write_arm_mark()
        log("armed send for %s (%s)" % (today, entry.get("id")))
        return 0
    if status in BLOCKING_STATUSES:
        log("not arming %s: status=%s" % (today, status))
        return 0
    log("nothing to arm for %s" % today)
    return 0


def deliver_today(now, today):
    state = load_state()
    entry = state.get("posted", {}).get(today)
    status = entry_status(entry)
    if status == "posted":
        log("already posted today (%s): %s" % (today, entry.get("url")))
        return 0
    if status in ("sending", "uncertain", "failed") and not os.path.exists(ARM_MARK):
        log("refusing to send for %s: status=%s from an earlier run" % (today, status))
        return 0
    if status != "sending" or not os.path.exists(ARM_MARK):
        log("nothing to deliver for %s (status=%s)" % (today, status))
        return 0
    if entry.get("attempted"):
        log("send already attempted for %s; not retrying" % today)
        return 1

    post = post_by_id(entry["id"])
    verify_own_chat()
    entry["attempted"] = True
    save_json(STATE, state)

    try:
        res = send_message({
            "chat_id": OWN_CHAT_ID,
            "text": post["text"],
            "disable_web_page_preview": True,
        })
    except UncertainSend as e:
        entry["status"] = "uncertain"
        save_json(STATE, state)
        clear_arm_mark()
        raise RuntimeError("%s; leaving today locked to avoid a double post" % e)
    except DefiniteSendError as e:
        entry["status"] = "failed"
        save_json(STATE, state)
        clear_arm_mark()
        raise RuntimeError(str(e))

    mid = res["message_id"]
    url = "https://t.me/%s/%s" % (OWN_CHAT[1:], mid)
    entry.update({
        "status": "posted",
        "message_id": mid,
        "url": url,
        "at": now.isoformat(timespec="minutes"),
    })
    save_json(STATE, state)
    clear_arm_mark()
    log("posted %s: %s" % (post["id"], url))
    return 0


def snapshot(today, dry):
    count = int(api("getChatMemberCount", {"chat_id": OWN_CHAT}))
    record_members(today, count, dry)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--send", action="store_true", help="really post and write files")
    ap.add_argument("--force-day", action="store_true", help="post even on Mon/Wed/Fri")
    ap.add_argument("--no-post", action="store_true", help="only record member count")
    ap.add_argument("--claim", action="store_true", help="record snapshot and claim today's post")
    ap.add_argument("--arm", action="store_true", help="mark today's claimed post in-flight")
    ap.add_argument("--deliver", action="store_true", help="send today's armed post")
    a = ap.parse_args()
    dry = not a.send
    split = a.claim or a.arm or a.deliver

    now = dt.datetime.now(TZ)
    today = now.strftime("%Y-%m-%d")

    if a.no_post:
        snapshot(today, dry)
        return 0

    if split:
        if not a.send:
            raise RuntimeError("--claim/--arm/--deliver require --send")
        if a.claim:
            snapshot(today, dry=False)
            return claim_today(now, today, a.force_day, dry=False)
        if a.arm:
            return arm_today(today)
        return deliver_today(now, today)

    snapshot(today, dry)
    rc = claim_today(now, today, a.force_day, dry)
    if rc or dry:
        return rc
    arm_today(today)
    return deliver_today(now, today)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001
        log("ERROR: %s" % e)
        sys.exit(1)
