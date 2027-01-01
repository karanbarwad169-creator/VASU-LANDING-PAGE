// @Teamkaran101 ko aaye asli message par Meta ko "Lead" bhejta hai (Pixel 30059942133599804).
// Bot kuch reply nahi karta aur message ka text log/save nahi hota.
// Vercel env: BOT_TOKEN_KARAN (@Karanbhai_support_bot), META_CAPI_TOKEN_KARAN
const crypto = require("crypto");
const store = require("../lib/store");

const PIXEL_ID = "30059942133599804";
const PAGE_URL = "https://wasu-bhai-landing.vercel.app/teamkaran101";
const HOOK_URL = "https://wasu-bhai-landing.vercel.app/api/karan-bot";

const botToken = () => {
  const t = String(process.env.BOT_TOKEN_KARAN || "").trim();
  return /^\d+:[\w-]{30,}$/.test(t) ? t : "";
};
// Sirf Telegram ko pata hota hai, isliye koi aur nakli message nahi bhej sakta
const hookSecret = (t) => crypto.createHash("sha256").update("karan-hook:" + t).digest("hex");

async function tg(t, method, body) {
  try {
    const r = await fetch(`https://api.telegram.org/bot${t}/${method}`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}),
    });
    return await r.json();
  } catch (e) {
    return { ok: false, description: "network error" };
  }
}

async function setup(t) {
  if (!t) return { ok: false, error: "BOT_TOKEN_KARAN missing" };
  const me = await tg(t, "getMe");
  if (!me.ok) return { ok: false, error: "bot token galat hai" };
  const out = { bot: me.result.username, business_mode: !!me.result.can_connect_to_business };
  const info = await tg(t, "getWebhookInfo");
  if (!info.ok) return { ok: false, ...out, error: "webhook check failed" };
  const old = (info.result && info.result.url) || "";
  // Bot kisi aur kaam me laga ho to use mat todo
  if (old && old !== HOOK_URL) return { ok: false, ...out, error: "bot already in use by another webhook" };
  const set = await tg(t, "setWebhook", {
    url: HOOK_URL, secret_token: hookSecret(t), allowed_updates: ["business_connection", "business_message"],
  });
  return { ok: !!set.ok, ...out, webhook: set.description, last_error: (info.result && info.result.last_error_message) || null };
}

module.exports = async (req, res) => {
  const t = botToken();
  if (req.method !== "POST") {
    if (req.query && req.query.setup === "1") { res.status(200).json(await setup(t)); return; }
    res.status(200).send("Karan bot is running");
    return;
  }
  if (!t || req.headers["x-telegram-bot-api-secret-token"] !== hookSecret(t)) {
    res.status(401).send("Unauthorized");
    return;
  }
  try {
    let u = req.body || {};
    if (typeof u === "string") u = JSON.parse(u);
    if (u.business_connection) {
      console.log("KARANBOT connection", u.business_connection.is_enabled ? "enabled" : "disabled");
    } else if (u.business_message) {
      const m = u.business_message;
      // Private chat me chat.id = customer; apna bheja reply Lead nahi hai
      const incoming = m.from && m.chat && m.from.id === m.chat.id;
      const code = (String(m.text || m.caption || "").match(/\bRef\s*[:\-]?\s*([A-Z2-9]{7})(?![A-Za-z0-9])/) || [])[1];
      if (!incoming) { /* skip */ }
      else if (!code) console.log("KARANBOT message without code");
      else {
        const capi = String(process.env.META_CAPI_TOKEN_KARAN || "").trim();
        if (!capi.startsWith("EAA")) console.log("KARANBOT Lead skip (META token missing)");
        else {
          const out = await store.sendCapi("Lead", "lead_" + code, { vid: "k" + code, url: PAGE_URL }, { pixel: PIXEL_ID, token: capi });
          console.log("KARANBOT Lead", code, out.ok ? "ok" : JSON.stringify(out.result));
        }
      }
    }
  } catch (e) {
    console.error("KARANBOT error", e && e.message);
  }
  res.status(200).json({ ok: true });
};
