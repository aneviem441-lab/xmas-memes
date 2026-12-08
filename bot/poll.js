// Long-polls Telegram for the Snow Bull group and runs bot/telegram.js on every update.
// Runs inside GitHub Actions for up to MAX_MINUTES, then exits; the workflow restarts it.
const { handle } = require("./telegram.js");
const fs = require("fs");
const path = require("path");

const TOKEN = process.env.TELEGRAM_BOT_TOKEN;
const MAX_MINUTES = Number(process.env.MAX_MINUTES || 340);
const API = `https://api.telegram.org/bot${TOKEN}/`;
const started = Date.now();
const statusFile = path.join(__dirname, "..", "telegram", "bot-status.json");
const stats = { started_at: new Date().toISOString(), updates: 0, actions: {}, errors: 0, last_error: null };

async function call(method, body) {
  const r = await fetch(API + method, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body || {}) });
  const j = await r.json().catch(() => ({ ok: false, description: "bad json" }));
  if (!j.ok) {
    const e = new Error(`${method}: ${j.error_code || r.status} ${j.description || ""}`);
    e.code = j.error_code || r.status;
    throw e;
  }
  return j.result;
}

function save(extra) {
  fs.writeFileSync(statusFile, JSON.stringify({ ...stats, ...extra, saved_at: new Date().toISOString() }, null, 1));
}

(async () => {
  if (!TOKEN) throw new Error("TELEGRAM_BOT_TOKEN missing");
  const me = await call("getMe");
  const wh = await call("getWebhookInfo");
  if (wh.url) {
    save({ bot: me.username, stopped: "a webhook is set on this bot, not touching it", webhook_host: new URL(wh.url).host });
    console.log("Webhook is set, polling would fail. Exiting.");
    return;
  }
  await call("setMyCommands", {
    commands: [
      { command: "ca", description: "Contract address" },
      { command: "buy", description: "How to buy $SNOWBULL" },
      { command: "price", description: "Live market cap" },
      { command: "links", description: "Website, chart, X" },
      { command: "rules", description: "Group rules" },
      { command: "help", description: "What I can do" },
    ],
  }).catch((e) => console.log("setMyCommands", e.message));

  let offset = 0;
  console.log(`@${me.username} polling for ${MAX_MINUTES} min`);
  while (Date.now() - started < MAX_MINUTES * 60e3) {
    let updates = [];
    try {
      updates = await call("getUpdates", { offset, timeout: 50, allowed_updates: ["message", "edited_message"] });
    } catch (e) {
      stats.errors++;
      stats.last_error = e.message;
      console.log("getUpdates error:", e.message);
      await new Promise((r) => setTimeout(r, e.code === 409 ? 30e3 : 5e3)); // 409: another client is polling
      continue;
    }
    for (const u of updates) {
      offset = u.update_id + 1;
      stats.updates++;
      const m = u.message || u.edited_message;
      if (m && m.date && Date.now() / 1000 - m.date > 15 * 60) continue; // skip stale backlog
      try {
        const out = await handle(u);
        if (out) {
          const { method, ...body } = out;
          await call(method, body);
          stats.actions[method] = (stats.actions[method] || 0) + 1;
          console.log(new Date().toISOString(), method);
        }
      } catch (e) {
        stats.errors++;
        stats.last_error = e.message;
        console.log("action error:", e.message);
      }
    }
  }
  // confirm the last offset so the next run does not replay updates
  await call("getUpdates", { offset, timeout: 0 }).catch(() => {});
  save({ bot: me.username, finished_at: new Date().toISOString() });
})().catch((e) => {
  console.error(e.message);
  stats.last_error = e.message;
  try { save({ crashed: true }); } catch {}
  process.exit(1);
});
