---
name: telegram-crypto-community-growth
description: Grow an owner's own Telegram crypto community (TON / pump.fun / Mini Apps) with directory listings, organic posts, invite-link referrals and member tracking, without spam.
---

# Telegram crypto community growth

Saved inside this project because global skills cannot be written from here. Copy it into a skills folder if you want it reusable.

## Inputs
- Group username and chat id, current member count (Bot API getChatMemberCount).
- Bot role in the group (member vs admin). Invite links and chat_member updates need an admin bot with "Invite users via link".
- Whether the bot has a webhook. Never call getUpdates or change the webhook of a live bot; use a separate bot for referral polling.

## Steps
1. Baseline: record member count (scripts/track_growth.py snapshot --source baseline).
2. Directories: list real catalogs, open each submit page, note free / login / payment / captcha / minimum members. Submit only free public forms for the owner's own group. Record the rest with prepared text (directories.md).
3. Content: write platform-specific posts with one CTA link (posts/growth-posts.md). English for global crypto audiences, local language for local groups. No price promises, no fake giveaways.
4. Referral: personal named invite links per member, attribute joins from chat_member updates, qualify only after the new member stays 24h, leaderboard with status tiers only (referral/referral_tracker.py). Never promise tokens, whitelist or payouts that are not funded.
5. Own group: at most one useful invite post, verified by URL (scripts/post_own_group.py).
6. Measure: snapshot member count after each channel goes live and compare.

## Hard limits
- No spam into unrelated Telegram groups, raid or shill chats. No mass DMs.
- No paid listings without the owner's decision.
- No scheduled routines unless the owner asks.
- Do not disturb a live bot's webhook or behavior.
