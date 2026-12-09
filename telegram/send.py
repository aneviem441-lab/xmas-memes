#!/usr/bin/env python3
"""Send today's $SNOWBULL post to the Telegram group.

Reads telegram/posts.json, picks the post for today's date (Europe/Bratislava),
sends it with the Telegram Bot API and records it in telegram/sent.json so the
same day is never posted twice.

Env:
  TELEGRAM_BOT_TOKEN  bot token from @BotFather (required unless --dry-run)
  TELEGRAM_CHAT       optional override of the chat (default from posts.json)

Usage:
  python3 telegram/send.py                 # send today's post
  python3 telegram/send.py --date 2026-12-10 --dry-run
  python3 telegram/send.py --test          # send a test message only
"""
import argparse
import datetime
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
POSTS = os.path.join(HERE, "posts.json")
SENT = os.path.join(HERE, "sent.json")


def market_cap(mint):
    url = f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{mint}"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "snowbull-tg/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            a = json.load(r)["data"]["attributes"]
        v = a.get("market_cap_usd") or a.get("fdv_usd")
        if v is None:
            return None
        v = float(v)
        if v >= 1e6:
            return f"${v / 1e6:.2f}M"
        if v >= 1e3:
            return f"${v / 1e3:.1f}k"
        return f"${v:.0f}"
    except Exception as e:  # noqa: BLE001
        print(f"market cap lookup failed: {e}", file=sys.stderr)
        return None


def fill(text, mc):
    if "{MC}" not in text:
        return text
    if mc:
        return text.replace("{MC}", mc)
    # No reliable number: drop the line rather than invent one.
    return "\n".join(l for l in text.split("\n") if "{MC}" not in l)


SHARE_TEXT = "Snow Bull ($SNOWBULL) on Solana. Memes, gm and a bull made of snow. Join the herd:"
BUTTONS = {"inline_keyboard": [[
    {"text": "📢 Share the group", "url": "https://t.me/share/url?url=" + urllib.parse.quote("https://t.me/xmasmemessol") + "&text=" + urllib.parse.quote(SHARE_TEXT)},
    {"text": "💊 pump.fun", "url": "https://pump.fun/coin/6kW1WqAYu35HHC2yEasW9MsTJiZM9UetqkGaWDpspump"},
]]}
INVITE_LINE = "\n\n👥 Bring a friend: type /invite for your personal link."


def api(token, method, payload):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        raise SystemExit(f"Telegram {method} failed: HTTP {e.code} {body}")
    if not res.get("ok"):
        raise SystemExit(f"Telegram {method} failed: {res}")
    return res["result"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="YYYY-MM-DD, default today in Europe/Bratislava")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--test", action="store_true", help="send a short test message")
    ap.add_argument("--force", action="store_true", help="send even if already sent")
    ap.add_argument("--check", action="store_true", help="check token and admin rights, write telegram/status.json, send nothing")
    args = ap.parse_args()

    cfg = json.load(open(POSTS, encoding="utf-8"))
    chat = os.environ.get("TELEGRAM_CHAT") or cfg["chat"]
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not args.dry_run and not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set")

    if args.check:
        st = {"checked_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "chat": chat}
        if not token:
            st["error"] = "TELEGRAM_BOT_TOKEN secret is missing"
        else:
            try:
                me = api(token, "getMe", {})
                st["bot"] = "@" + me.get("username", "")
                try:
                    mem = api(token, "getChatMember", {"chat_id": chat, "user_id": me["id"]})
                    st["status_in_chat"] = mem.get("status")
                    st["can_pin"] = mem.get("can_pin_messages", mem.get("status") == "creator")
                    st["can_invite_users"] = mem.get("can_invite_users", mem.get("status") == "creator")
                    st["members"] = api(token, "getChatMemberCount", {"chat_id": chat})
                    try:
                        link = api(token, "createChatInviteLink", {"chat_id": chat, "name": "selftest"})
                        api(token, "revokeChatInviteLink", {"chat_id": chat, "invite_link": link["invite_link"]})
                        st["invite_links"] = "ok"
                    except SystemExit as e:
                        st["invite_links"] = str(e).replace(token, "***")
                except SystemExit as e:
                    st["chat_error"] = str(e).replace(token, "***")
            except SystemExit as e:
                st["error"] = str(e).replace(token, "***")
        json.dump(st, open(os.path.join(HERE, "status.json"), "w"), indent=1)
        print(json.dumps(st, indent=1))
        return

    if args.test:
        me = api(token, "getMe", {})
        print(f"bot: @{me.get('username')}")
        if args.dry_run:
            return
        api(token, "sendMessage", {"chat_id": chat, "text": "✅ Snow Bull bot is connected. Daily posts start soon. ❄️🐂"})
        print("test message sent")
        return

    now_local = datetime.datetime.now(ZoneInfo("Europe/Bratislava"))
    day = args.date or now_local.date().isoformat()
    # GitHub can start scheduled runs hours late. Only post in the evening window,
    # so a delayed run never fires the next day's post in the morning.
    if not args.date and not args.force and not args.dry_run and not (18 <= now_local.hour <= 23):
        print(f"outside the 18:00-23:59 posting window ({now_local:%H:%M}), skipping")
        return
    post = cfg["posts"].get(day)
    if not post:
        print(f"no post scheduled for {day}")
        return

    sent = json.load(open(SENT)) if os.path.exists(SENT) else {}
    if day in sent and not args.force:
        print(f"{day} already sent at {sent[day]}")
        return

    mc = market_cap(cfg["mint"]) if "{MC}" in json.dumps(post) else None

    if args.dry_run:
        print(f"--- {day} -> {chat}")
        if post.get("pin"):
            print("[PINNED]\n" + cfg["pinned"] + "\n")
        if "poll" in post:
            print("[POLL] " + post["poll"]["question"] + " | " + " / ".join(post["poll"]["options"]))
        else:
            if post.get("photo"):
                print(f"[PHOTO] {post['photo']}")
            print(fill(post["text"], mc))
        return

    if post.get("pin"):
        m = api(token, "sendMessage", {"chat_id": chat, "text": cfg["pinned"], "disable_web_page_preview": True})
        try:
            api(token, "pinChatMessage", {"chat_id": chat, "message_id": m["message_id"], "disable_notification": True})
        except SystemExit as e:
            print(f"pin failed (bot needs the 'Pin messages' admin right): {e}", file=sys.stderr)

    if "poll" in post:
        api(token, "sendPoll", {
            "chat_id": chat,
            "question": post["poll"]["question"],
            "options": post["poll"]["options"],
            "is_anonymous": False,
        })
    elif post.get("photo"):
        api(token, "sendPhoto", {"chat_id": chat, "photo": post["photo"], "caption": fill(post["text"], mc) + INVITE_LINE, "reply_markup": BUTTONS})
    else:
        api(token, "sendMessage", {"chat_id": chat, "text": fill(post["text"], mc) + INVITE_LINE, "reply_markup": BUTTONS, "disable_web_page_preview": True})

    sent[day] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    json.dump(sent, open(SENT, "w"), indent=1, sort_keys=True)
    print(f"sent post for {day}")


if __name__ == "__main__":
    main()
