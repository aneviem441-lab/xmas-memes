# Daily growth automation

`daily.py` runs from `.github/workflows/tg-growth-daily.yml`.

- Every day: appends the member count of @xmasmemessol to `members.csv`.
- Tue/Thu/Sat/Sun: posts one English post from `queue.json` to @xmasmemessol. Mon/Wed/Fri are skipped because the ton-superapp worker posts there at 11:00.
- Duplicate guard: `state.json` (posted dates, used queue ids). Retries with backoff.

Local use (token from env `TELEGRAM_BOT_TOKEN`):

    python3 daily.py              # dry run
    python3 daily.py --send       # real run
    python3 daily.py --send --no-post   # member count only
