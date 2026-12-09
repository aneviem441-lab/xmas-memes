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
const stateFile = path.join(__dirname, "..", "telegram", "invites.json");
const VERSION_URL = "https://raw.githubusercontent.com/aneviem441-lab/xmas-memes/main/bot/version.txt";
let state = {};
try { state = JSON.parse(fs.readFileSync(stateFile, "utf8")); } catch {}
let dirty = false;
const saveState = () => { if (dirty) { fs.writeFileSync(stateFile, JSON.stringify(state, null, 1)); dirty = false; } };
const { board } = require("./telegram.js");
const GROUP_CHAT = "@xmasmemessol";

// Once a day around 21:00 Bratislava time, post the invite leaderboard if anyone has invited someone.
async function eveningBoard() {
  const now = new Date();
  const local = new Date(now.toLocaleString("en-US", { timeZone: "Europe/Bratislava" }));
  const day = local.toISOString().slice(0, 10);
  if (local.getHours() !== 21 || state.last_board === day) return;
  const total = Object.values(state.counts || {}).reduce((a, b) => a + b, 0);
  state.last_board = day;
  dirty = true;
  const text = total > 0
    ? board(state, 5).replace("🏆 Invite leaderboard", "🏆 Tonight's top inviters. Thank you for growing the herd!")
    : "👥 Help the herd grow: type /invite to get your personal link. Every friend who joins counts for you, and the top inviters get a shoutout here every evening. ❄️🐂";
  await call("sendMessage", { chat_id: GROUP_CHAT, text, link_preview_options: { is_disabled: true } });
  stats.actions.board = (stats.actions.board || 0) + 1;
}

async function remoteVersion() {
  try { const r = await fetch(VERSION_URL + "?t=" + Date.now()); return r.ok ? (await r.text()).trim() : null; } catch { return null; }
}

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
      { command: "invite", description: "Your personal invite link" },
      { command: "top", description: "Invite leaderboard" },
      { command: "rules", description: "Group rules" },
      { command: "help", description: "What I can do" },
    ],
  }).catch((e) => console.log("setMyCommands", e.message));

  // Self-test: can the bot create invite links in the group?
  try {
    const l = await call("createChatInviteLink", { chat_id: GROUP_CHAT, name: "selftest" });
    await call("revokeChatInviteLink", { chat_id: GROUP_CHAT, invite_link: l.invite_link }).catch(() => {});
    stats.invite_links = "ok";
  } catch (e) {
    stats.invite_links = "error: " + e.message;
  }
  save({ bot: me.username });
  const myVersion = fs.existsSync(path.join(__dirname, "version.txt")) ? fs.readFileSync(path.join(__dirname, "version.txt"), "utf8").trim() : null;
  let lastVersionCheck = Date.now();
  const ctx = { call, state, changed: () => { dirty = true; } };
  let offset = 0;
  console.log(`@${me.username} polling for ${MAX_MINUTES} min`);
  while (Date.now() - started < MAX_MINUTES * 60e3) {
    await eveningBoard().catch((e) => { stats.errors++; stats.last_error = "board: " + e.message; });
    saveState();
    if (myVersion && Date.now() - lastVersionCheck > 10 * 60e3) {
      lastVersionCheck = Date.now();
      const v = await remoteVersion();
      if (v && v !== myVersion) { console.log("New bot version", v, "- exiting so the next run picks it up"); stats.restart_for = v; break; }
    }
    let updates = [];
    try {
      updates = await call("getUpdates", { offset, timeout: 50, allowed_updates: ["message", "edited_message", "chat_member"] });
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
        const out = await handle(u, ctx);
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
  dirty = true;
  saveState();
  save({ bot: me.username, finished_at: new Date().toISOString() });
})().catch((e) => {
  console.error(e.message);
  stats.last_error = e.message;
  try { save({ crashed: true }); } catch {}
  process.exit(1);
});
