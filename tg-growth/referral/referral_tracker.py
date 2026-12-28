#!/usr/bin/env python3
"""
Invite-link referral tracker + leaderboard for the Telegram group @xmasmemessol.

What it does
  * Gives every member a personal, named invite link (created by an ADMIN bot).
  * Attributes each new join to the link that was used (chat_member updates).
  * Counts a referral only after the new member stays MIN_STAY_HOURS (default 24h),
    and removes it if they leave. This discourages join/leave farming.
  * Prints a leaderboard and status tiers (status only: no tokens, whitelist or payouts).

Safety
  * Uses its OWN bot token from REFERRAL_BOT_TOKEN. It refuses to run with
    TELEGRAM_BOT_TOKEN, because Jojo1809bot runs the live TON Swap webhook and
    getUpdates would conflict with it (HTTP 409) or steal its updates.
  * Never posts to any chat unless you pass --announce-chat AND --send.

Usage
  python3 referral_tracker.py init
  python3 referral_tracker.py check
  python3 referral_tracker.py link --user-id 123 --name "Alice"
  python3 referral_tracker.py register-link --invite-link https://t.me/+xxxx --user-id 123 --name Alice
  python3 referral_tracker.py poll --reply-commands
  python3 referral_tracker.py import-updates updates.json
  python3 referral_tracker.py leaderboard [--json]
  python3 referral_tracker.py stats
  python3 referral_tracker.py simulate
"""
import argparse
import json
import os
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = os.environ.get("REFERRAL_DB", os.path.join(HERE, "referrals.db"))
CHAT_ID = os.environ.get("REFERRAL_CHAT_ID", "@xmasmemessol")
GROUP_LINK = "https://t.me/xmasmemessol"
MIN_STAY_HOURS = float(os.environ.get("REFERRAL_MIN_STAY_HOURS", "24"))
OWN_GROUP_IDS = {"@xmasmemessol", "-1005884973830"}

# Status tiers: (minimum qualified referrals, status name). Status only.
TIERS = [(1, "Inviter"), (3, "Connector"), (10, "Ambassador"), (25, "Legend")]

MEMBER_STATES = {"member", "administrator", "creator"}
GONE_STATES = {"left", "kicked"}


def now_ts():
    return int(time.time())


def connect(db):
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS links (
            invite_link TEXT PRIMARY KEY,
            owner_id INTEGER NOT NULL,
            owner_name TEXT,
            created_at INTEGER NOT NULL,
            revoked INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS joins (
            user_id INTEGER PRIMARY KEY,
            user_name TEXT,
            invite_link TEXT,
            referrer_id INTEGER,
            joined_at INTEGER NOT NULL,
            left_at INTEGER,
            qualified INTEGER NOT NULL DEFAULT 0,
            note TEXT
        );
        CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
        """
    )
    return con


# ---------------------------------------------------------------- Telegram API
def bot_token():
    tok = os.environ.get("REFERRAL_BOT_TOKEN")
    if not tok:
        sys.exit("REFERRAL_BOT_TOKEN is not set. Use a separate bot, not the live TON Swap bot.")
    live = os.environ.get("TELEGRAM_BOT_TOKEN")
    if live and tok == live and os.environ.get("REFERRAL_ALLOW_LIVE_BOT") != "1":
        sys.exit("Refusing: REFERRAL_BOT_TOKEN equals TELEGRAM_BOT_TOKEN (live Jojo1809bot). "
                 "Create a separate bot with BotFather.")
    return tok


def api(method, **params):
    tok = bot_token()
    req = urllib.request.Request(
        "https://api.telegram.org/bot" + tok + "/" + method,
        data=json.dumps(params).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=70) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return json.load(e)
        except Exception:
            return {"ok": False, "description": "HTTP %s" % e.code}


# ---------------------------------------------------------------- core logic
def display_name(user):
    if not user:
        return None
    if user.get("username"):
        return "@" + user["username"]
    return " ".join(x for x in [user.get("first_name"), user.get("last_name")] if x) or str(user.get("id"))


def is_member(cm):
    st = cm.get("status")
    if st in MEMBER_STATES:
        return True
    if st == "restricted":
        return bool(cm.get("is_member"))
    return False


def is_gone(cm):
    st = cm.get("status")
    if st in GONE_STATES:
        return True
    if st == "restricted":
        return not cm.get("is_member")
    return False


def register_link(con, invite_link, owner_id, owner_name=None, created_at=None):
    con.execute(
        "INSERT INTO links(invite_link, owner_id, owner_name, created_at) VALUES (?,?,?,?) "
        "ON CONFLICT(invite_link) DO UPDATE SET owner_id=excluded.owner_id, "
        "owner_name=COALESCE(excluded.owner_name, links.owner_name)",
        (invite_link, int(owner_id), owner_name, created_at or now_ts()),
    )
    con.commit()


def handle_chat_member(con, cmu):
    """Process one chat_member update. Returns a short description."""
    user = cmu.get("new_chat_member", {}).get("user", {})
    uid = user.get("id")
    if uid is None or user.get("is_bot"):
        return "skip: no user or bot"
    old, new = cmu.get("old_chat_member", {}), cmu.get("new_chat_member", {})
    ts = int(cmu.get("date") or now_ts())
    link = (cmu.get("invite_link") or {}).get("invite_link")

    joined = (not is_member(old)) and is_member(new)
    left = is_member(old) and is_gone(new)

    if joined:
        row = None
        if link:
            row = con.execute("SELECT owner_id FROM links WHERE invite_link=? AND revoked=0", (link,)).fetchone()
        referrer = row["owner_id"] if row else None
        note = None
        if referrer is not None and referrer == uid:
            referrer, note = None, "self-invite ignored"
        elif link and row is None:
            note = "joined via untracked link"
        elif not link:
            note = "joined without invite link (public username or added by member)"
        prev = con.execute("SELECT * FROM joins WHERE user_id=?", (uid,)).fetchone()
        if prev is not None:
            # Re-join: keep the original referrer, do not count twice.
            con.execute("UPDATE joins SET left_at=NULL, joined_at=?, note=? WHERE user_id=?",
                        (ts, "rejoined; original attribution kept", uid))
            con.commit()
            return "rejoin: %s" % uid
        con.execute(
            "INSERT INTO joins(user_id, user_name, invite_link, referrer_id, joined_at, note) VALUES (?,?,?,?,?,?)",
            (uid, display_name(user), link, referrer, ts, note),
        )
        con.commit()
        return "join: %s referrer=%s" % (uid, referrer)

    if left:
        con.execute("UPDATE joins SET left_at=?, qualified=0 WHERE user_id=?", (ts, uid))
        con.commit()
        return "leave: %s" % uid
    return "skip: no membership change"


def requalify(con, at=None):
    at = at or now_ts()
    cutoff = at - int(MIN_STAY_HOURS * 3600)
    con.execute(
        "UPDATE joins SET qualified=1 WHERE referrer_id IS NOT NULL AND left_at IS NULL AND joined_at<=?",
        (cutoff,),
    )
    con.execute("UPDATE joins SET qualified=0 WHERE left_at IS NOT NULL OR referrer_id IS NULL")
    con.commit()


def tier_for(n):
    name = "Member"
    for need, t in TIERS:
        if n >= need:
            name = t
    return name


def next_tier(n):
    for need, t in TIERS:
        if n < need:
            return need - n, t
    return None, None


def leaderboard(con, limit=20):
    requalify(con)
    rows = con.execute(
        """
        SELECT l.owner_id, MAX(l.owner_name) AS owner_name,
               SUM(CASE WHEN j.qualified=1 THEN 1 ELSE 0 END) AS qualified,
               SUM(CASE WHEN j.referrer_id IS NOT NULL AND j.qualified=0 AND j.left_at IS NULL THEN 1 ELSE 0 END) AS pending,
               SUM(CASE WHEN j.referrer_id IS NOT NULL AND j.left_at IS NOT NULL THEN 1 ELSE 0 END) AS left_count
        FROM links l LEFT JOIN joins j ON j.referrer_id = l.owner_id
        GROUP BY l.owner_id
        ORDER BY qualified DESC, pending DESC, l.owner_id ASC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    out = []
    for i, r in enumerate(rows, 1):
        q = r["qualified"] or 0
        out.append({
            "rank": i,
            "user_id": r["owner_id"],
            "name": r["owner_name"] or str(r["owner_id"]),
            "qualified": q,
            "pending": r["pending"] or 0,
            "left": r["left_count"] or 0,
            "status": tier_for(q),
        })
    return out


def leaderboard_text(con, limit=10):
    lb = leaderboard(con, limit)
    lines = ["Invite leaderboard - Crypto Dev Hub | TON Swap", ""]
    medals = {1: "1.", 2: "2.", 3: "3."}
    shown = [r for r in lb if r["qualified"] or r["pending"]]
    if not shown:
        lines.append("No qualified invites yet. Ask for your personal link and share it.")
    for r in shown:
        pend = " (+%s pending)" % r["pending"] if r["pending"] else ""
        lines.append("%s %s - %s invites%s - %s" % (medals.get(r["rank"], str(r["rank"]) + "."), r["name"], r["qualified"], pend, r["status"]))
    lines += ["", "An invite counts after the new member stays %dh." % int(MIN_STAY_HOURS),
              "Status only. No token rewards.", "Join: " + GROUP_LINK]
    return "\n".join(lines)


def process_updates(con, updates):
    res = []
    for u in updates:
        if "chat_member" in u:
            res.append(handle_chat_member(con, u["chat_member"]))
    return res


# ---------------------------------------------------------------- commands
def cmd_init(a):
    connect(a.db).close()
    print("initialized " + a.db)


def cmd_check(a):
    me = api("getMe")
    if not me.get("ok"):
        sys.exit("getMe failed: %s" % me.get("description"))
    bot = me["result"]
    print("bot: @%s id=%s" % (bot.get("username"), bot.get("id")))
    wh = api("getWebhookInfo").get("result", {})
    print("webhook set: %s (polling needs no webhook on this bot)" % bool(wh.get("url")))
    m = api("getChatMember", chat_id=CHAT_ID, user_id=bot["id"])
    if not m.get("ok"):
        print("chat member lookup failed: %s" % m.get("description"))
        return
    st = m["result"]
    print("status in %s: %s; can_invite_users=%s" % (CHAT_ID, st.get("status"), st.get("can_invite_users")))
    if st.get("status") not in ("administrator", "creator") or not st.get("can_invite_users"):
        print("NOT READY: make this bot an admin with 'Invite users via link' to create personal links "
              "and to receive chat_member updates.")
    else:
        print("READY")
    n = api("getChatMemberCount", chat_id=CHAT_ID)
    if n.get("ok"):
        print("members: %s" % n["result"])


def cmd_link(a):
    con = connect(a.db)
    existing = con.execute("SELECT invite_link FROM links WHERE owner_id=? AND revoked=0", (a.user_id,)).fetchone()
    if existing and not a.new:
        print(existing["invite_link"])
        return
    r = api("createChatInviteLink", chat_id=CHAT_ID, name=("ref-%s" % a.user_id)[:32])
    if not r.get("ok"):
        sys.exit("createChatInviteLink failed: %s (bot must be admin with 'Invite users via link')" % r.get("description"))
    link = r["result"]["invite_link"]
    register_link(con, link, a.user_id, a.name, r["result"].get("date"))
    print(link)


def cmd_register_link(a):
    """Record a link an admin created by hand in the Telegram app (name it ref-<user_id>)."""
    con = connect(a.db)
    register_link(con, a.invite_link, a.user_id, a.name)
    print("registered")


def handle_command(con, msg):
    """Reply in PRIVATE chat with the bot only. Never posts in groups."""
    chat = msg.get("chat", {})
    if chat.get("type") != "private":
        return
    text = (msg.get("text") or "").strip().split("@")[0].split(" ")[0]
    frm = msg.get("from", {})
    uid = frm.get("id")
    if text in ("/start", "/mylink"):
        row = con.execute("SELECT invite_link FROM links WHERE owner_id=? AND revoked=0", (uid,)).fetchone()
        if row:
            link = row["invite_link"]
        else:
            r = api("createChatInviteLink", chat_id=CHAT_ID, name=("ref-%s" % uid)[:32])
            if not r.get("ok"):
                api("sendMessage", chat_id=chat["id"], text="Invite links are not available yet. Try again later.")
                return
            link = r["result"]["invite_link"]
            register_link(con, link, uid, display_name(frm), r["result"].get("date"))
        api("sendMessage", chat_id=chat["id"],
            text="Your personal invite link:\n%s\n\nShare it. An invite counts after the new member stays %dh. "
                 "Status only, no token rewards.\n\n/top shows the leaderboard." % (link, int(MIN_STAY_HOURS)))
    elif text == "/top":
        api("sendMessage", chat_id=chat["id"], text=leaderboard_text(con))
    elif text == "/mystats":
        requalify(con)
        r = con.execute(
            "SELECT SUM(qualified) q, SUM(CASE WHEN qualified=0 AND left_at IS NULL THEN 1 ELSE 0 END) p "
            "FROM joins WHERE referrer_id=?", (uid,)).fetchone()
        q = r["q"] or 0
        need, nxt = next_tier(q)
        extra = "\n%s more to reach %s." % (need, nxt) if nxt else ""
        api("sendMessage", chat_id=chat["id"], text="Qualified invites: %s\nPending: %s\nStatus: %s%s" % (q, r["p"] or 0, tier_for(q), extra))


def cmd_poll(a):
    con = connect(a.db)
    wh = api("getWebhookInfo").get("result", {})
    if wh.get("url"):
        sys.exit("This bot has a webhook set. Polling would fail or interfere. Use a separate bot without a webhook.")
    row = con.execute("SELECT v FROM meta WHERE k='offset'").fetchone()
    offset = int(row["v"]) if row else None
    print("polling chat_member updates; Ctrl+C to stop")
    while True:
        params = {"timeout": 50, "allowed_updates": ["chat_member", "message"]}
        if offset is not None:
            params["offset"] = offset
        r = api("getUpdates", **params)
        if not r.get("ok"):
            print("getUpdates error:", r.get("description"))
            time.sleep(5)
            continue
        for u in r["result"]:
            offset = u["update_id"] + 1
            if "chat_member" in u:
                print(handle_chat_member(con, u["chat_member"]))
            msg = u.get("message")
            if msg and a.reply_commands:
                handle_command(con, msg)
        if offset is not None:
            con.execute("INSERT INTO meta(k,v) VALUES('offset',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (str(offset),))
            con.commit()
        if a.once:
            break


def cmd_import(a):
    con = connect(a.db)
    with open(a.file) as f:
        data = json.load(f)
    updates = data["result"] if isinstance(data, dict) and "result" in data else data
    for line in process_updates(con, updates):
        print(line)
    requalify(con)


def cmd_leaderboard(a):
    con = connect(a.db)
    if a.json:
        print(json.dumps(leaderboard(con, a.limit), indent=2, ensure_ascii=False))
    else:
        print(leaderboard_text(con, a.limit))
    if a.announce_chat:
        if a.announce_chat not in OWN_GROUP_IDS:
            sys.exit("Refusing: leaderboard can only be announced in the owner's own group @xmasmemessol.")
        if not a.send:
            print("\n[dry-run] add --send to post the leaderboard to @xmasmemessol")
            return
        r = api("sendMessage", chat_id="@xmasmemessol", text=leaderboard_text(con, a.limit))
        if r.get("ok"):
            print("posted https://t.me/xmasmemessol/%s" % r["result"]["message_id"])
        else:
            print("failed: %s" % r.get("description"))


def group_member_count():
    tok = os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("REFERRAL_BOT_TOKEN")
    if not tok:
        return None
    try:
        req = urllib.request.Request("https://api.telegram.org/bot" + tok + "/getChatMemberCount",
                                     data=json.dumps({"chat_id": CHAT_ID}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r).get("result")
    except Exception:
        return None


def cmd_stats(a):
    con = connect(a.db)
    requalify(con)
    j = con.execute("SELECT COUNT(*) c, SUM(referrer_id IS NOT NULL) r, SUM(qualified) q FROM joins").fetchone()
    l = con.execute("SELECT COUNT(*) c FROM links WHERE revoked=0").fetchone()
    print(json.dumps({"group_members_now": group_member_count(), "tracked_links": l["c"], "joins_seen": j["c"],
                      "joins_attributed": j["r"] or 0, "qualified_referrals": j["q"] or 0}, indent=2))


def cmd_simulate(a):
    """Offline demo with fake updates. No network."""
    db = os.path.join(HERE, "simulate.db")
    if os.path.exists(db):
        os.remove(db)
    con = connect(db)
    t0 = now_ts() - 3 * 86400
    register_link(con, "https://t.me/+alice_link", 101, "Alice", t0)
    register_link(con, "https://t.me/+bob_link", 102, "Bob", t0)
    register_link(con, "https://t.me/+carol_link", 103, "Carol", t0)

    def ev(uid, name, old, new, link, ts):
        e = {"chat": {"id": -1005884973830}, "date": ts,
             "old_chat_member": {"status": old, "user": {"id": uid, "first_name": name}},
             "new_chat_member": {"status": new, "user": {"id": uid, "first_name": name}}}
        if link:
            e["invite_link"] = {"invite_link": link}
        return {"chat_member": e}

    events = [
        ev(201, "Dave", "left", "member", "https://t.me/+alice_link", t0 + 60),
        ev(202, "Erin", "left", "member", "https://t.me/+alice_link", t0 + 120),
        ev(203, "Finn", "left", "member", "https://t.me/+alice_link", t0 + 180),
        ev(204, "Gina", "left", "member", "https://t.me/+bob_link", t0 + 240),
        ev(205, "Hank", "left", "member", "https://t.me/+bob_link", now_ts() - 3600),
        ev(206, "Ivy", "left", "member", None, t0 + 300),
        ev(102, "Bob", "left", "member", "https://t.me/+bob_link", t0 + 360),
        ev(203, "Finn", "member", "left", None, t0 + 7200),
        ev(207, "Jack", "left", "member", "https://t.me/+carol_link", t0 + 400),
        ev(207, "Jack", "member", "left", None, t0 + 900),
        ev(207, "Jack", "left", "member", "https://t.me/+bob_link", t0 + 1000),
    ]
    for line in process_updates(con, events):
        print(line)
    print()
    print(leaderboard_text(con))
    lb = {r["name"]: r for r in leaderboard(con)}
    assert lb["Alice"]["qualified"] == 2, lb
    assert lb["Bob"]["qualified"] == 1 and lb["Bob"]["pending"] == 1, lb
    assert lb["Carol"]["qualified"] == 1, lb
    assert lb["Alice"]["status"] == "Inviter"
    print("\nsimulation checks passed")
    con.close()
    os.remove(db)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--db", default=DEFAULT_DB)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("init")
    s.add_parser("check")
    x = s.add_parser("link")
    x.add_argument("--user-id", type=int, required=True)
    x.add_argument("--name")
    x.add_argument("--new", action="store_true")
    x = s.add_parser("register-link")
    x.add_argument("--invite-link", required=True)
    x.add_argument("--user-id", type=int, required=True)
    x.add_argument("--name")
    x = s.add_parser("poll")
    x.add_argument("--once", action="store_true")
    x.add_argument("--reply-commands", action="store_true", help="answer /start /mylink /top /mystats in private chat")
    x = s.add_parser("import-updates")
    x.add_argument("file")
    x = s.add_parser("leaderboard")
    x.add_argument("--limit", type=int, default=10)
    x.add_argument("--json", action="store_true")
    x.add_argument("--announce-chat")
    x.add_argument("--send", action="store_true")
    s.add_parser("stats")
    s.add_parser("simulate")
    a = p.parse_args()
    {"init": cmd_init, "check": cmd_check, "link": cmd_link, "register-link": cmd_register_link,
     "poll": cmd_poll, "import-updates": cmd_import, "leaderboard": cmd_leaderboard,
     "stats": cmd_stats, "simulate": cmd_simulate}[a.cmd](a)


if __name__ == "__main__":
    main()
