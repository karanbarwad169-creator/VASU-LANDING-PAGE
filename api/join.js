// Har visitor ke liye alag Telegram invite link banata hai (join tracking)
// Vercel env: BOT_TOKEN, BLOB_READ_WRITE_TOKEN, CHANNEL_ID (optional - warna pehle join request se khud mil jata hai)
const { saveJSON, loadJSON } = require("../lib/store");

const FALLBACK = "https://t.me/+iOOmvFa5OEM0YTQ1";

module.exports = async (req, res) => {
  if (req.method !== "POST") {
    res.status(200).send("Join tracker is running");
    return;
  }
  let b = req.body || {};
  if (typeof b === "string") { try { b = JSON.parse(b); } catch (e) { b = {}; } }
  const vid = String(b.vid || "").replace(/[^a-z0-9]/gi, "").slice(0, 30);
  if (!vid) { res.status(200).json({ link: FALLBACK, tracked: false }); return; }

  try {
    let chatId = process.env.CHANNEL_ID;
    if (!chatId) { const cfg = await loadJSON("cfg/channel.json"); chatId = cfg && cfg.id; }
    if (!chatId || !process.env.BOT_TOKEN) { res.status(200).json({ link: FALLBACK, tracked: false }); return; }

    const r = await fetch(`https://api.telegram.org/bot${process.env.BOT_TOKEN}/createChatInviteLink`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        chat_id: chatId,
        name: "w" + vid.slice(0, 30),
        creates_join_request: true,
        expire_date: Math.floor(Date.now() / 1000) + 3 * 24 * 3600,
      }),
    }).then((x) => x.json());
    if (!r.ok) { console.error("invite link failed", r.description); res.status(200).json({ link: FALLBACK, tracked: false }); return; }

    const ip = String(req.headers["x-vercel-forwarded-for"] || req.headers["x-real-ip"] || req.headers["x-forwarded-for"] || "").split(",")[0].trim();
    const lcode = String(r.result.invite_link || "").split("+")[1] || "";
    await Promise.all([
      saveJSON(`v/${vid}.json`, {
        vid, ip, ua: req.headers["user-agent"] || "", fbp: b.fbp || "", fbc: b.fbc || "",
        url: String(b.url || "").slice(0, 500), ts: Date.now(), link: r.result.invite_link,
      }),
      lcode ? saveJSON(`l/${lcode}.json`, { vid }) : Promise.resolve(),
    ]);
    console.log("JOINLINK created", vid);
    res.status(200).json({ link: r.result.invite_link, tracked: true });
  } catch (err) {
    console.error("join error", err && err.message);
    res.status(200).json({ link: FALLBACK, tracked: false });
  }
};
