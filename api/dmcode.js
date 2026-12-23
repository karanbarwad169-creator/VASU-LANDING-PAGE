// DM landing page: har visitor ka chhota code save karta hai (Telegram Business message tracking)
const { saveJSON } = require("../lib/store");

module.exports = async (req, res) => {
  if (req.method !== "POST") { res.status(200).send("DM code tracker is running"); return; }
  let b = req.body || {};
  if (typeof b === "string") { try { b = JSON.parse(b); } catch (e) { b = {}; } }
  const code = String(b.code || "").toUpperCase();
  const vid = String(b.vid || "").replace(/[^a-z0-9]/gi, "").slice(0, 30);
  if (!/^[A-Z2-9]{5}$/.test(code) || !vid) { res.status(400).json({ ok: false }); return; }
  try {
    const ip = String(req.headers["x-vercel-forwarded-for"] || req.headers["x-real-ip"] || req.headers["x-forwarded-for"] || "").split(",")[0].trim();
    await saveJSON(`d/${code}.json`, {
      vid, ip, ua: req.headers["user-agent"] || "", fbp: b.fbp || "", fbc: b.fbc || "",
      url: String(b.url || "").slice(0, 500), ts: Date.now(),
    });
    console.log("DMCODE saved", code);
    res.status(200).json({ ok: true });
  } catch (e) {
    console.error("dmcode error", e && e.message);
    res.status(200).json({ ok: false });
  }
};
