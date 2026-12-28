# Growth plan and automation — @xmasmemessol

## Where new members can come from (organic)
1. Telegram directories (passive search traffic). TGIndex submitted; others need login or payment, see directories.md.
2. Own accounts on X, TikTok, Reddit using posts/growth-posts.md. Post from the owner's accounts, spaced out, different angles.
3. Existing 117 members sharing the link (posts/own-group-invite.txt, posted as https://t.me/xmasmemessol/1235).
4. Referral leaderboard once a separate admin bot exists (referral/).
5. The Mini App itself: link the group inside @xmas_memes_sol_bot if the owner wants.

Not used: raid/shill groups, mass DMs, posting into unrelated chats.

## Weekly rhythm (manual, no routines)
- Mon: 1 X post + snapshot member count.
- Tue: submit/check directories that became eligible (TgramLink at 300 members).
- Wed: 1 TikTok/Short.
- Thu: community question in own group.
- Fri: leaderboard in own group (only when referral tracking is live).
- Weekend: 1 Reddit post only where promotion is allowed.

## Scripts
- scripts/post_own_group.py — posts only to @xmasmemessol, dry-run by default, refuses duplicates and other chats.
- scripts/track_growth.py — read-only member count log (scripts/growth_log.csv).
- referral/referral_tracker.py — invite links, attribution, leaderboard.

Scheduling is intentionally not set up: routines were stopped on 2026-12-26.
