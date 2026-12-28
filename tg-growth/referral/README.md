# Referral tracker for @xmasmemessol

File: referral_tracker.py (Python 3 standard library only).

## Why it is not live
- Jojo1809bot is only a **member** of the group, not an admin. Creating invite links and receiving chat_member updates requires admin rights with "Invite users via link".
- Jojo1809bot has a live webhook (TON Swap) that accepts only message updates. Polling or changing its webhook would break or interfere with the swap bot.
- So the tracker is built for a **separate bot**.

## Go live (owner steps)
1. Create a new bot with @BotFather and put its token in REFERRAL_BOT_TOKEN (not TELEGRAM_BOT_TOKEN).
2. Add that bot to @xmasmemessol and make it admin with "Invite users via link".
3. Check: python3 referral_tracker.py check
4. Run: python3 referral_tracker.py poll --reply-commands
   Members DM the new bot /start or /mylink to get a personal link; /top leaderboard; /mystats.
   The bot answers only in private chats.
5. Optional: post leaderboard to own group: python3 referral_tracker.py leaderboard --announce-chat @xmasmemessol --send

Manual alternative without a new bot: an admin creates named invite links (ref-<user_id>) in the Telegram app and records them with
python3 referral_tracker.py register-link --invite-link <link> --user-id <id> --name <name>
Joins still need an admin bot to observe chat_member updates.

## Rules
- A referral counts after the invited member stays 24h (REFERRAL_MIN_STAY_HOURS). Leaving removes it.
- Self-invites ignored. Re-joins keep the first referrer and are not counted twice.
- Joins through the public @xmasmemessol link carry no invite link, so they are not attributed.
- Rewards: status tiers only (Inviter 1, Connector 3, Ambassador 10, Legend 25). No tokens, whitelist or payouts.

## Test
python3 referral_tracker.py simulate
