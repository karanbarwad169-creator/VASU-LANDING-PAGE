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

const DM_PIXEL_ID = "1476194537956774";

// Telegram Business: @Onlysureshot01 ko aaye DM me landing page ka code (#ABCDE) mile to Meta ko "Contact" bhejta hai.
// Bot kuch reply nahi karta, message ka text log nahi hota.
async function trackDM(m) {
  try {
    const txt = String(m.text || m.caption || "");
    const mm = txt.match(/#([A-Z2-9]{5})(?![A-Za-z0-9])/);
    if (!mm) return;
    const code = mm[1];
    const v = await store.loadJSON(`d/${code}.json`);
    if (!v) { console.log("DMMSG code not found", code); return; }
    const token = process.env.META_CAPI_TOKEN_DM;
    if (!token) { console.log("DMMSG matched", code, "but META_CAPI_TOKEN_DM missing"); return; }
    const out = await store.sendCapi("Contact", "dm_" + v.vid, v, { pixel: DM_PIXEL_ID, token });
    console.log("DMMSG tracked", code, "capi:", out.ok ? "ok" : JSON.stringify(out.result));
  } catch (e) {
    console.error("trackDM error", e && e.message);
  }
}

module.exports = async (req, res) => {
  if (req.method !== "POST") {
    if (req.query && req.query.setup === "1" && process.env.BOT_TOKEN) {
      const body = {
        url: "https://wasu-bhai-landing.vercel.app/api/telegram",
        allowed_updates: ["message", "chat_join_request", "business_connection", "business_message"],
      };
      if (process.env.WEBHOOK_SECRET) body.secret_token = process.env.WEBHOOK_SECRET;
      const r = await fetch(`https://api.telegram.org/bot${process.env.BOT_TOKEN}/setWebhook`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      }).then((x) => x.json()).catch((e) => ({ ok: false, description: e.message }));
      const info = await fetch(`https://api.telegram.org/bot${process.env.BOT_TOKEN}/getWebhookInfo`).then((x) => x.json()).catch(() => ({}));
      const me = await fetch(`https://api.telegram.org/bot${process.env.BOT_TOKEN}/getMe`).then((x) => x.json()).catch(() => ({}));
      const ir = info.result || {};
      res.status(200).json({ setWebhook: r.ok, desc: r.description, allowed_updates: ir.allowed_updates, pending: ir.pending_update_count, last_error: ir.last_error_message || null, bot: me.result && me.result.username, business_mode: me.result && me.result.can_connect_to_business });
      return;
    }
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
    if (update.business_connection) {
      const bc = update.business_connection;
      console.log("BUSINESS connection", bc.is_enabled ? "enabled" : "disabled", "can_reply:", !!(bc.rights ? bc.rights.can_reply : bc.can_reply));
    } else if (update.business_message) {
      await trackDM(update.business_message);
    } else if (update.chat_join_request) {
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
