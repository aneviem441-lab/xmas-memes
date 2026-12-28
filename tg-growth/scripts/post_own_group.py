#!/usr/bin/env python3
"""
Posting helper for the owner's OWN Telegram group @xmasmemessol only.

- Default is dry-run: prints the message, sends nothing.
- --send posts to @xmasmemessol and prints the message URL.
- Any other chat is refused. There is no option to post to third-party groups.
- Refuses to repeat a message that was already sent (log in sent_log.json).
- No scheduler. Routines were stopped on purpose; run by hand.

Usage:
  python3 post_own_group.py --file ../posts/own-group-invite.txt          # dry run
  python3 post_own_group.py --file ../posts/own-group-invite.txt --send
"""
import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "sent_log.json")
OWN_CHAT = "@xmasmemessol"
OWN_IDS = {"@xmasmemessol", "-1005884973830", "xmasmemessol"}


def call(method, **params):
    tok = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not tok:
        sys.exit("TELEGRAM_BOT_TOKEN not set")
    req = urllib.request.Request("https://api.telegram.org/bot" + tok + "/" + method,
                                 data=json.dumps(params).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return json.load(e)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--file", required=True)
    p.add_argument("--chat", default=OWN_CHAT)
    p.add_argument("--send", action="store_true")
    p.add_argument("--force", action="store_true", help="allow re-sending an identical message")
    a = p.parse_args()

    if a.chat not in OWN_IDS:
        sys.exit("Refusing: this script only posts to the owner's own group @xmasmemessol.")
    text = open(a.file, encoding="utf-8").read().strip()
    if not text:
        sys.exit("empty message")
    if len(text) > 4096:
        sys.exit("message too long")
    h = hashlib.sha256(text.encode()).hexdigest()
    log = json.load(open(LOG)) if os.path.exists(LOG) else []

    print("---- message ----")
    print(text)
    print("-----------------")
    if not a.send:
        print("[dry-run] nothing sent. Add --send to post to @xmasmemessol.")
        return
    if any(e["sha256"] == h for e in log) and not a.force:
        sys.exit("Refusing: identical message already sent (see sent_log.json).")
    r = call("sendMessage", chat_id=OWN_CHAT, text=text, disable_web_page_preview=False)
    if not r.get("ok"):
        sys.exit("send failed: %s" % r.get("description"))
    mid = r["result"]["message_id"]
    url = "https://t.me/xmasmemessol/%s" % mid
    log.append({"sha256": h, "message_id": mid, "url": url, "date": r["result"].get("date")})
    json.dump(log, open(LOG, "w"), indent=2)
    print("posted:", url)


if __name__ == "__main__":
    main()
