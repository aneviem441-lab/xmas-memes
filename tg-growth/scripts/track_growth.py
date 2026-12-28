#!/usr/bin/env python3
"""
Organic growth tracker. Read-only: records the member count of @xmasmemessol
with a timestamp and optional source label, so you can see which channel
(directory, X post, TikTok, referral) brought members.

  python3 track_growth.py snapshot --source baseline
  python3 track_growth.py snapshot --source tgindex
  python3 track_growth.py report

No posting, no scheduling. Run by hand when you want a data point.
"""
import argparse
import csv
import json
import os
import sys
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "growth_log.csv")
CHAT = "@xmasmemessol"


def count():
    tok = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not tok:
        sys.exit("TELEGRAM_BOT_TOKEN not set")
    req = urllib.request.Request("https://api.telegram.org/bot" + tok + "/getChatMemberCount",
                                 data=json.dumps({"chat_id": CHAT}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if not d.get("ok"):
        sys.exit("getChatMemberCount failed")
    return d["result"]


def rows():
    if not os.path.exists(CSV):
        return []
    with open(CSV, newline="") as f:
        return list(csv.DictReader(f))


def snapshot(source, note):
    n = count()
    new = not os.path.exists(CSV)
    with open(CSV, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time_local", "members", "source", "note"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), n, source, note or ""])
    print("members: %s (source=%s)" % (n, source))


def report():
    rs = rows()
    if not rs:
        print("no snapshots yet")
        return
    first, last = rs[0], rs[-1]
    print("first: %s  %s members (%s)" % (first["time_local"], first["members"], first["source"]))
    print("last:  %s  %s members (%s)" % (last["time_local"], last["members"], last["source"]))
    print("change: %+d" % (int(last["members"]) - int(first["members"])))
    for a, b in zip(rs, rs[1:]):
        print("  %s -> %s: %+d  after %s" % (a["time_local"], b["time_local"], int(b["members"]) - int(a["members"]), b["source"]))


def main():
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("snapshot")
    x.add_argument("--source", default="manual")
    x.add_argument("--note")
    s.add_parser("report")
    a = p.parse_args()
    if a.cmd == "snapshot":
        snapshot(a.source, a.note)
    else:
        report()


if __name__ == "__main__":
    main()
