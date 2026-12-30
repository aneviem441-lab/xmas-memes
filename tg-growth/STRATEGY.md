# Growth plan and automation: @xmasmemessol

Updated 2026-12-30. Members: 128 (117 on 2026-12-28, +11).

## What runs automatically (GitHub Actions, repo aneviem441-lab/xmas-memes)

Workflow: `.github/workflows/tg-growth-daily.yml`, script `tg-growth/automation/daily.py`.

| When (Europe/Bratislava) | What |
|---|---|
| Every day 16:17, backup 17:47 | Record member count in `tg-growth/automation/members.csv` |
| Tue / Thu / Sat / Sun, same runs | Post ONE English engagement post from `tg-growth/automation/queue.json` to @xmasmemessol |

Why not Mon/Wed/Fri: the ton-superapp worker posts its weekly community post (Monday tip, Wednesday dev prompt, Friday poll) on those days at 11:00.

Guards:
- Posts only to @xmasmemessol; the chat id and username are checked before sending.
- `state.json` stores each posted date and queue id, so a day is never posted twice and the backup run does nothing if the first succeeded.
- Read-only Telegram calls retry with backoff and honour `retry_after`. `sendMessage` retries only on HTTP 429. The date is claimed and locked on `main` before posting; the state push retries up to 5 times.
- Token only from the repo secret `TELEGRAM_BOT_TOKEN`.
- Manual run: Actions, "Telegram growth daily", mode dry / send / count.

Other schedules checked: xmas-memes "Telegram daily post" only ran 7-25 Dec (inactive), preauth-terminal daily health check posts nothing to the group.

## Channels for new members (organic, manual)

1. Directories: TGIndex listed, Telegram Channels Link submitted 2026-12-30. Next: TeleSeeker, TGbox, CryptoGroups, Telegram Store (see directories.md). TgramLink at 300 members.
2. Own X account @SnowBullCoin: one post every 2-3 days from posts/growth-posts.md, different angle each time.
3. TikTok / Shorts: 1-2 per week using the scripts.
4. Reddit: only r/SideProject, r/shamelessplug, r/TelegramGroups, manually, re-check rules.
5. Own channel @tonportfolioswap: one cross-promo post, only if an admin bot of that channel is available.
6. Existing members sharing the link.

## Weekly rhythm
- Daily: automated snapshot; engagement post on eligible days.
- 2-3x per week: one X post from the owner's account.
- Weekly: check directory status; submit TgramLink once the group passes 300.
- Weekly: compare members.csv before/after each channel.

## Not used
Raid / shill groups, posting in other people's groups, mass DMs, automated replies or comments on others' posts, bought or fake members, paid listings, reward / airdrop / profit promises.
