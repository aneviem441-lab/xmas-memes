// Snow Bull ($SNOWBULL) Telegram group bot.
// Telegram calls this URL (webhook) for every update. The reply is returned in the
// HTTP response as a Bot API method, so this function never needs the bot token.
const CA = "6kW1WqAYu35HHC2yEasW9MsTJiZM9UetqkGaWDpspump";
const SITE = "https://aneviem441-lab.github.io/xmas-memes/";
const PUMP = "https://pump.fun/coin/" + CA;
const X = "https://x.com/SnowBullCoin";
const GROUP = "xmasmemessol";
const BOT = "jozef_dh_claude_bot";

const pick = (a) => a[Math.floor(Math.random() * a.length)];
const SHARE_TEXT = "Snow Bull ($SNOWBULL) on Solana. Memes, gm and a bull made of snow. Join the herd:";
const shareUrl = (link) => "https://t.me/share/url?url=" + encodeURIComponent(link) + "&text=" + encodeURIComponent(SHARE_TEXT);
const KB = (link) => ({ inline_keyboard: [[{ text: "📢 Share with friends", url: shareUrl(link || "https://t.me/" + GROUP) }, { text: "💊 pump.fun", url: PUMP }]] });

async function marketCap() {
  try {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), 4000);
    const r = await fetch(`https://api.geckoterminal.com/api/v2/networks/solana/tokens/${CA}`, { signal: ctl.signal, headers: { accept: "application/json" } });
    clearTimeout(t);
    const a = (await r.json()).data.attributes;
    const v = Number(a.market_cap_usd || a.fdv_usd);
    const vol = Number((a.volume_usd || {}).h24 || 0);
    const f = (n) => (n >= 1e6 ? `$${(n / 1e6).toFixed(2)}M` : n >= 1e3 ? `$${(n / 1e3).toFixed(1)}k` : `$${n.toFixed(0)}`);
    return { mc: f(v), vol: f(vol) };
  } catch {
    return null;
  }
}

const TXT = {
  ca: () => `📜 $SNOWBULL CA:\n${CA}\n\nOnly trust this one. Fakes with the same name exist. ❄️🐂`,
  buy: () =>
    `🆕 How to get $SNOWBULL:\n\n1️⃣ Phantom or Solflare wallet\n2️⃣ Add some SOL\n3️⃣ Open pump.fun and paste the CA:\n${CA}\n4️⃣ Check the CA matches, then swap. Start small.\n\n👉 ${PUMP}`,
  links: () => `🔗 Snow Bull links\n\n🌐 Chart + how to buy: ${SITE}\n💊 pump.fun: ${PUMP}\n🐦 X: ${X}\n📜 CA: ${CA}`,
  rules: () =>
    `📏 Group rules\n\n• Be cool, post memes ❄️🐂\n• No other coins' CAs or group links\n• No "DM me" offers, no fake airdrops\n• Admins never DM first. Never share your seed phrase.\n\nBreak them and the snow bull eats your message.`,
  moon: () =>
    pick([
      "No promises here, no '100x' lies. Just a bull made of snow. The rest is up to the herd. ❄️🐂",
      "Wen moon? Wen memes. The more memes, the more eyes. Post one 👇",
      "Nobody knows where it goes. Bears hibernate, snow bulls don't. That's the only promise. 🐂",
    ]),
  safe: () =>
    `🔍 Fair question. It's a memecoin: no utility, no roadmap, it can go to zero.\n\nYou can check everything yourself on-chain, including the dev wallet:\nhttps://solscan.io/token/${CA}#holders\n\nOnly spend what you can lose.`,
  dev: () => "👨‍💻 The dev runs this group and reads it. Ask anything here. Nobody from the team will DM you first.",
  gm: () => pick(["gm ❄️🐂", "gm snow bull 🐂", "gm, bears are still asleep 😴🐻", "gm herd ☀️❄️"]),
  gn: () => pick(["gn ❄️", "gn, the snow bull keeps watch 🐂", "gn herd 🌙"]),
  hi: (n) => pick([`Hey ${n} ❄️🐂`, `Welcome to the herd, ${n} 🐂`, `Yo ${n}! CA and chart: /links`]),
  help: () =>
    `🐂 I'm the Snow Bull bot. Try:\n\n/ca, contract address\n/buy, how to buy\n/price, live market cap\n/links, website, chart, X\n/invite, your personal invite link\n/top, who brought the most people\n/rules, group rules`,
  welcome: (n) =>
    pick([
      `❄️🐂 Welcome ${n}! Bears hibernate. Snow bulls don't.`,
      `🐂 ${n} joined the herd! Glad you're here.`,
      `❄️ Look who walked in from the blizzard: ${n}!`,
    ]) + `\n\n📜 CA: ${CA}\n🌐 ${SITE}\n\nPost a meme, say gm, ask anything. Type /help\n👥 Bring friends with /invite, the top inviters get a shoutout every evening.`,
  priv: () =>
    `❄️🐂 Snow Bull ($SNOWBULL) on Solana\n\nJoin the herd: https://t.me/${GROUP}\nChart + how to buy: ${SITE}\nCA: ${CA}`,
};

function isSpam(text) {
  const t = text.toLowerCase();
  const cas = text.match(/[1-9A-HJ-NP-Za-km-z]{32,44}/g) || [];
  if (cas.some((c) => c !== CA && /pump$/.test(c))) return true; // another coin's CA
  const links = t.match(/(t\.me|telegram\.me)\/(\+|joinchat\/)?[a-z0-9_]+/g) || [];
  if (links.some((l) => !l.endsWith("/" + GROUP))) return true; // other groups
  if (/(dm me|inbox me|message me|send (me )?sol|wallet ?connect|validate your wallet|claim (your )?airdrop)/.test(t)) return true;
  if (/https?:\/\//.test(t) && /(airdrop|giveaway|claim|free sol|free token)/.test(t)) return true;
  return false;
}

function route(text) {
  const t = text.toLowerCase().trim();
  const cmd = t.match(/^\/([a-z_]+)(@[a-z0-9_]+)?/);
  if (cmd) {
    if (cmd[2] && cmd[2] !== "@" + BOT) return null;
    return { start: "help", help: "help", ca: "ca", contract: "ca", buy: "buy", price: "price", chart: "price", mc: "price", links: "links", website: "links", rules: "rules", invite: "invite", ref: "invite", referral: "invite", top: "top", leaderboard: "top" }[cmd[1]] || "help";
  }
  if (/^(gm|good ?morning)\b/.test(t)) return "gm";
  if (/^(gn|good ?night)\b/.test(t)) return "gn";
  if (/\b(ca|contract|mint address|token address)\b/.test(t)) return "ca";
  if (/(how (do i|to|can i) (buy|get)|where (to|can i) buy|how to purchase)/.test(t)) return "buy";
  if (/\b(price|chart|market ?cap|mcap|mc|volume)\b/.test(t)) return "price";
  if (/\b(website|site|links?|twitter|x account)\b/.test(t)) return "links";
  if (/\b(rug|scam|legit|safe|honeypot|trust)\b/.test(t)) return "safe";
  if (/\b(moon|100x|1000x|lambo|wen|pump it|send it)\b/.test(t)) return "moon";
  if (/\b(dev|team|owner|admin)\b/.test(t)) return "dev";
  if (/^(hi|hey|hello|yo|sup|ahoj|cau|čau)\b/.test(t)) return "hi";
  return null;
}

function displayName(u) {
  return u.username ? "@" + u.username : (u.first_name || "fren");
}

// Leaderboard text from the shared state (joins credited to each inviter).
function board(state, limit = 10) {
  const rows = Object.entries(state.counts || {})
    .filter(([, n]) => n > 0)
    .sort((a, b) => b[1] - a[1])
    .slice(0, limit);
  if (!rows.length) return "🏆 Invite leaderboard\n\nNobody on the board yet. Type /invite, share your link, and you're first. 🐂";
  const medal = ["🥇", "🥈", "🥉"];
  const lines = rows.map(([id, n], i) => `${medal[i] || i + 1 + "."} ${(state.names || {})[id] || "fren"}: ${n} ${n === 1 ? "friend" : "friends"}`);
  return "🏆 Invite leaderboard\n\n" + lines.join("\n") + "\n\nGet your own link with /invite ❄️🐂";
}

// Credits a join that came through a personal invite link ("inv:<userId>").
function creditJoin(cm, state) {
  const was = cm.old_chat_member && cm.old_chat_member.status;
  const now = cm.new_chat_member && cm.new_chat_member.status;
  const user = cm.new_chat_member && cm.new_chat_member.user;
  if (!user || user.is_bot || !["left", "kicked"].includes(was) || !["member", "restricted"].includes(now)) return false;
  const name = (cm.invite_link && cm.invite_link.name) || "";
  const mm = name.match(/^inv:(\d+)$/);
  if (!mm || mm[1] === String(user.id)) return false;
  state.joined = state.joined || {};
  if (state.joined[user.id]) return false; // count each person once
  state.joined[user.id] = mm[1];
  state.counts = state.counts || {};
  state.counts[mm[1]] = (state.counts[mm[1]] || 0) + 1;
  return true;
}

function reply(chatId, msgId, text) {
  return {
    method: "sendMessage",
    chat_id: chatId,
    text,
    reply_parameters: { message_id: msgId, allow_sending_without_reply: true },
    link_preview_options: { is_disabled: true },
  };
}

async function handle(update, ctx = {}) {
  const state = ctx.state || {};
  if (update.chat_member) {
    const cm = update.chat_member;
    if ((cm.chat.username || "").toLowerCase() !== GROUP) return null;
    if (creditJoin(cm, state) && ctx.changed) ctx.changed();
    return null;
  }
  const m = update.message || update.edited_message;
  if (!m || !m.chat) return null;
  const chat = m.chat;
  const isGroup = chat.type === "group" || chat.type === "supergroup";
  if (isGroup && (chat.username || "").toLowerCase() !== GROUP) return null; // only our group

  if (!isGroup) {
    return { method: "sendMessage", chat_id: chat.id, text: TXT.priv(), link_preview_options: { is_disabled: true } };
  }

  if (m.new_chat_members) {
    const humans = m.new_chat_members.filter((u) => !u.is_bot);
    if (!humans.length) return null;
    const names = humans.map((u) => u.first_name || "fren").slice(0, 5).join(", ");
    return { method: "sendMessage", chat_id: chat.id, text: TXT.welcome(names), link_preview_options: { is_disabled: true }, reply_markup: KB() };
  }

  if (update.edited_message) return null;
  const text = m.text || m.caption || "";
  const fromAdmin = !!m.sender_chat || /^(jherak|aneviem)/i.test((m.from && m.from.username) || "");

  if (text && !fromAdmin && isSpam(text)) {
    return { method: "deleteMessage", chat_id: chat.id, message_id: m.message_id };
  }

  if ((m.photo || m.animation || m.video) && !text.startsWith("/")) {
    return { method: "setMessageReaction", chat_id: chat.id, message_id: m.message_id, reaction: [{ type: "emoji", emoji: "🔥" }] };
  }

  if (!text) return null;
  const toBot =
    (m.reply_to_message && m.reply_to_message.from && m.reply_to_message.from.username === BOT) ||
    text.toLowerCase().includes("@" + BOT);
  const key = route(text);
  if (!key) return toBot ? reply(chat.id, m.message_id, TXT.help()) : null;
  // Plain chatter keywords only get an answer when it looks like a question or is aimed at the bot.
  const explicit = text.startsWith("/") || ["gm", "gn", "hi"].includes(key);
  if (!explicit && !toBot && !text.includes("?") && !["ca", "buy"].includes(key)) return null;

  if (key === "top") return reply(chat.id, m.message_id, board(state));

  if (key === "invite") {
    const u = m.from;
    if (!u || !ctx.call) return reply(chat.id, m.message_id, `👥 Share the group: https://t.me/${GROUP}`);
    state.links = state.links || {};
    state.names = state.names || {};
    state.names[u.id] = displayName(u);
    let link = state.links[u.id];
    if (!link) {
      try {
        const r = await ctx.call("createChatInviteLink", { chat_id: chat.id, name: "inv:" + u.id });
        link = r.invite_link;
        state.links[u.id] = link;
      } catch (e) {
        link = "https://t.me/" + GROUP;
      }
    }
    if (ctx.changed) ctx.changed();
    const n = (state.counts || {})[u.id] || 0;
    return {
      ...reply(chat.id, m.message_id, `👥 ${displayName(u)}, your personal invite link:\n${link}\n\nEveryone who joins through it counts for you. So far: ${n}.\nThe top inviters get a shoutout here every evening. See the board: /top`),
      reply_markup: KB(link),
    };
  }

  if (key === "price") {
    const s = await marketCap();
    const body = s
      ? `📊 $SNOWBULL right now\n\nMarket cap: ${s.mc}\n24h volume: ${s.vol}\n\nLive chart: ${SITE}`
      : `📊 Live chart: ${SITE}`;
    return reply(chat.id, m.message_id, body);
  }
  const name = (m.from && m.from.first_name) || "fren";
  return reply(chat.id, m.message_id, TXT[key](name));
}

module.exports = async (req, res) => {
  if (req.method !== "POST") {
    res.status(200).send("Snow Bull bot is running ❄️🐂");
    return;
  }
  let out = null;
  try {
    const body = typeof req.body === "string" ? JSON.parse(req.body) : req.body || {};
    out = await handle(body);
  } catch (e) {
    console.error(e);
  }
  if (out) {
    console.log("action", out.method);
    res.status(200).json(out);
  } else {
    res.status(200).end();
  }
};
module.exports.handle = handle;
module.exports.isSpam = isSpam;
module.exports.board = board;
module.exports.creditJoin = creditJoin;
