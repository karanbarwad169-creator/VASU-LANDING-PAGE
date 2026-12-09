// Wasu Bhai - Telegram join request bot (Vercel serverless function)
// File path in GitHub repo: api/telegram.js

// ===== Yahan apna welcome message badlein =====
const WELCOME = (name) =>
  `👋 Namaste ${name}!\n\n` +
  `Welcome to <b>Wasu Bhai</b> Trading Family 🚀\n\n` +
  `✅ Aapki join request mil gayi hai, jaldi approve ho jayegi.\n` +
  `📊 Channel mein daily market analysis aur updates milenge.\n\n` +
  `⚠️ Trading involves risk. Pehle seekhein, phir trade karein.`;
// ===============================================

const esc = (s) => String(s || "Friend").replace(/[<>&]/g, (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;" }[c]));

// Media channel se video/audio/file copy karke bhejta hai
// Vercel env: MEDIA_CHANNEL_ID (jaise -1001234567890), MEDIA_MESSAGE_IDS (jaise 5,6,7)
async function sendMedia(api, chatId) {
    const from = process.env.MEDIA_CHANNEL_ID || "-1005699434024";
    const ids = (process.env.MEDIA_MESSAGE_IDS || "6,7,8,9").split(",").map((x) => parseInt(x.trim(), 10)).filter((x) => x > 0);
  if (!from || !ids.length) return;
  for (const id of ids) {
    try {
      const r = await api("copyMessage", { chat_id: chatId, from_chat_id: from, message_id: id });
      if (!r.ok) console.error("copyMessage failed", id, r.description);
    } catch (e) {
      console.error(e);
    }
  }
}

const store = require("../lib/store");

async function trackJoin(r) {
  try {
    const cfg = await store.loadJSON("cfg/channel.json");
    if (!cfg || String(cfg.id) !== String(r.chat.id)) await store.saveJSON("cfg/channel.json", { id: r.chat.id, title: r.chat.title || "" });
    const il = r.invite_link || {};
    console.log("JOINREQ link info", JSON.stringify({ name: il.name || "", link: il.invite_link || "", by_bot: !!(il.creator && il.creator.is_bot) }));
    let vid = (il.name || "").startsWith("w") ? il.name.slice(1) : "";
    if (!vid && il.invite_link) {
      const code = String(il.invite_link).split("+")[1] || "";
      if (code && !code.includes("…")) { const m = await store.loadJSON(`l/${code}.json`); vid = (m && m.vid) || ""; }
    }
    if (!vid) { console.log("JOINREQ untracked"); return; }
    const v = await store.loadJSON(`v/${vid}.json`);
    if (!v) { console.log("JOINREQ no visitor data", vid); return; }
    const out = await store.sendCapi("CompleteRegistration", "join_" + vid, v);
    console.log("JOINREQ tracked", vid, "capi:", out.ok ? "ok" : JSON.stringify(out.result));
  } catch (e) {
    console.error("trackJoin error", e && e.message);
  }
}

module.exports = async (req, res) => {
  if (req.method !== "POST") {
    res.status(200).send("Bot is running");
    return;
  }

  const secret = process.env.WEBHOOK_SECRET;
  if (secret && req.headers["x-telegram-bot-api-secret-token"] !== secret) {
    res.status(401).send("Unauthorized");
    return;
  }

  const token = process.env.BOT_TOKEN;
  const api = (method, body) =>
    fetch(`https://api.telegram.org/bot${token}/${method}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then((r) => r.json());

  let update = req.body || {};
  if (typeof update === "string") {
    try { update = JSON.parse(update); } catch (e) { update = {}; }
  }

  try {
    if (update.chat_join_request) {
      const r = update.chat_join_request;
      const msg = { chat_id: r.user_chat_id || r.from.id, text: WELCOME(esc(r.from.first_name)), parse_mode: "HTML" };
      if (process.env.CHANNEL_LINK) {
        msg.reply_markup = { inline_keyboard: [[{ text: "📢 Open Channel", url: process.env.CHANNEL_LINK }]] };
      }
      await api("sendMessage", msg);
      await sendMedia(api, msg.chat_id);
      await trackJoin(r);
      // Request ko admin khud manually approve karega (bot approve nahi karta)
    } else if (update.message && typeof update.message.text === "string" && update.message.text.startsWith("/start")) {
      await api("sendMessage", {
        chat_id: update.message.chat.id,
        text: WELCOME(esc(update.message.from && update.message.from.first_name)),
        parse_mode: "HTML",
      });
    }
  } catch (err) {
    console.error(err);
  }

  res.status(200).json({ ok: true });
};
