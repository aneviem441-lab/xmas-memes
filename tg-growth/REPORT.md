# Report — Telegram group growth kit for @xmasmemessol

Date: 2026-12-28, 21:05 (Bratislava time)
Group: Crypto Dev Hub | TON Swap, @xmasmemessol, id -1005884973830
Members: 117 (Bot API getChatMemberCount). Jojo1809bot role: member, not admin.

## Live now
- Invite post in the own group: https://t.me/xmasmemessol/1235 (posted 21:04, verified on the public embed page).
- TGIndex directory submission: https://tgindex.org/en/submit — "Submitted successfully; it is awaiting review." Not published yet.

## Saved, not live
- referral/referral_tracker.py + referral/README.md — invite-link tracker and status leaderboard. Tested offline (simulation passed). Not live: bot is not admin, and the live bot's webhook must not be touched. Needs a separate bot made admin.
- directories.md — 14 catalogs checked, with EN / SK / RU listing texts.
- posts/growth-posts.md — X, TikTok/Shorts, Reddit posts in English, plus Slovak variants.
- scripts/post_own_group.py — own group only, dry-run by default, duplicate guard.
- scripts/track_growth.py + scripts/growth_log.csv — member count baseline 117.
- SKILL.md — reusable growth skill (stored in the project, not installed globally).
- STRATEGY.md — weekly manual plan.

## Not done on purpose
- No posts to other groups, raid/shill chats, or DMs.
- No paid listings (TelegramGroups.co charges for the crypto category).
- No routines or schedulers.
- No GitHub push: GH_TOKEN returned 401 Bad credentials.
- Live Jojo1809bot webhook unchanged (still set, allowed updates: message).
