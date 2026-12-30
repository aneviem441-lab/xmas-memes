---
name: telegram-community-growth
description: Grow the owner's own Telegram group or channel organically with free directory listings, platform-specific posts, member-count tracking and a safe daily engagement post in GitHub Actions, without spam.
---

# Telegram community growth

Reusable playbook for growing a Telegram community the owner controls. Replace the placeholders `@your_group` and `YOUR_CHAT_ID` with the target chat.

## Inputs
- Group username and chat id; current member count (`getChatMemberCount`).
- Which bot can post there, and whether that bot has a webhook. Never change a live bot's webhook; sending messages does not need polling.
- Existing scheduled posts to the same chat (other workflows, worker crons), so new posts do not double up.

## Steps
1. **Baseline.** Record the member count with date.
2. **Directories.** Open each directory's submit page and note: free or paid, login, captcha, minimum members. Submit only free public forms without captcha for the owner's own group, and only with the owner's authorization. Record login/captcha ones with the exact URL and text for a manual step. Never create accounts or bypass captchas. Never pay without the owner's decision.
3. **Content.** Write platform-specific posts with one CTA link: X posts, short video scripts, Reddit posts only for subreddits whose rules allow self-promotion, and a few reply templates for manual use when genuinely relevant.
4. **Automation.** Use GitHub Actions, not agent routines:
   - daily member-count snapshot committed to a CSV,
   - at most one useful post per day in the owner's own chat, from a rotating queue,
   - skip days when another scheduler already posts there,
   - duplicate guard (state file with posted dates and used queue ids), retries with backoff, concurrency group,
   - secrets only as repository secrets.
5. **Own channels.** One cross-promo post in the owner's own channel if the bot is an admin there.
6. **Measure.** Compare member counts before and after each channel goes live.

## Hard limits
- No posting in other people's groups, raid or shill chats. No mass DMs.
- No automated replies or comments on other people's posts.
- No bought or fake members. No paid listings without the owner's decision.
- No promises of money, tokens, airdrops, whitelist spots or profit.
- Do not disturb a live bot's webhook.

## Files in a typical kit
- `directories.md`: directory status and listing texts.
- `posts/growth-posts.md`: post series.
- `automation/daily.py`, `automation/queue.json`: daily snapshot and engagement post.
- `.github/workflows/tg-growth-daily.yml`: schedule.
