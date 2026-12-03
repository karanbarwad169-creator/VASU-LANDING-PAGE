// Wasu Bhai - Telegram join request bot (Vercel serverless function)
// File path in GitHub repo: api/telegram.js

// ===== Yahan apna welcome message badlein =====
const WELCOME = (name) =>
  `👋 Namaste ${name}!\n\n` +
  `Welcome to <b>Wasu Bhai</b> Trading Family 🚀\n\n` +
  `✅ Aapki request approve ho gayi hai.\n` +
  `📊 Channel mein daily market analysis aur updates milenge.\n\n` +
  `⚠️ Trading involves risk. Pehle seekhein, phir trade karein.`;
// ===============================================

const esc = (s) => String(s || "Friend").replace(/[<>&]/g, (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;" }[c]));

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
      if (process.env.AUTO_APPROVE !== "false") {
        await api("approveChatJoinRequest", { chat_id: r.chat.id, user_id: r.from.id });
      }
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
