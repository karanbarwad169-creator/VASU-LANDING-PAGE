// Meta Conversions API - Vercel serverless function
// File path in GitHub repo: api/capi.js
// Vercel env: META_CAPI_TOKEN (zaroori), META_TEST_EVENT_CODE (sirf testing ke liye, optional)

const PIXEL_ID = process.env.META_PIXEL_ID || "4672990249640517";
// DM landing page (/dm) ka alag Pixel - token Vercel env META_CAPI_TOKEN_DM me
const DM_PIXEL_ID = "1850972232619578";
// /onlysureshot page ka Pixel - token Vercel env META_CAPI_TOKEN_SHOT me (na ho to DM wala token try hota hai)
const SHOT_PIXEL_ID = "1933276771165148";
// /teamkaran101 page ka Pixel - token Vercel env META_CAPI_TOKEN_KARAN me
const KARAN_PIXEL_ID = "30059942133599804";
const API_VERSION = process.env.META_API_VERSION || "v23.0";
const ALLOWED = ["PageView", "Lead"];
const crypto = require("crypto");
const sha256 = (v) => crypto.createHash("sha256").update(String(v).trim().toLowerCase()).digest("hex");

module.exports = async (req, res) => {
  if (req.method !== "POST") {
    res.status(200).send("CAPI is running");
    return;
  }

  let b = req.body || {};
  if (typeof b === "string") {
    try { b = JSON.parse(b); } catch (e) { b = {}; }
  }
  const isDM = String(b.pixel || "") === DM_PIXEL_ID;
  const isShot = String(b.pixel || "") === SHOT_PIXEL_ID;
  const isKaran = String(b.pixel || "") === KARAN_PIXEL_ID;
  const tag = isKaran ? "[KARAN]" : isShot ? "[SHOT]" : isDM ? "[DM]" : "";
  const pixelId = isKaran ? KARAN_PIXEL_ID : isShot ? SHOT_PIXEL_ID : isDM ? DM_PIXEL_ID : PIXEL_ID;
  // "EAA" check: placeholder value ko token na maane
  const karanToken = String(process.env.META_CAPI_TOKEN_KARAN || "").trim();
  const token = isKaran ? (karanToken.startsWith("EAA") ? karanToken : "") : isShot ? (process.env.META_CAPI_TOKEN_SHOT || process.env.META_CAPI_TOKEN_DM)
    : isDM ? process.env.META_CAPI_TOKEN_DM : process.env.META_CAPI_TOKEN;
  if (!token) {
    if (tag) console.log("CAPI skip (token missing)", tag, b.event_name);
    res.status(200).json({ ok: false, error: "token missing" });
    return;
  }
  if (!(ALLOWED.includes(b.event_name) || (isKaran && b.event_name === "Contact")) || !b.event_id) {
    res.status(400).json({ ok: false, error: "bad event" });
    return;
  }

  const ip = String(req.headers["x-vercel-forwarded-for"] || req.headers["x-real-ip"] || req.headers["x-forwarded-for"] || "").split(",")[0].trim() || undefined;
  const ua = req.headers["user-agent"] || undefined;
  const user_data = {};
  if (ip) user_data.client_ip_address = ip;
  if (ua) user_data.client_user_agent = ua;
  if (b.vid) user_data.external_id = [sha256(b.vid)];
  if (b.fbp) user_data.fbp = String(b.fbp);
  if (b.fbc) user_data.fbc = String(b.fbc);

  const payload = {
    data: [{
      event_name: b.event_name,
      event_time: Math.floor(Date.now() / 1000),
      event_id: String(b.event_id),
      action_source: "website",
      event_source_url: b.url ? String(b.url).slice(0, 1000) : undefined,
      user_data,
    }],
  };
  if (process.env.META_TEST_EVENT_CODE) payload.test_event_code = process.env.META_TEST_EVENT_CODE;

  try {
    const r = await fetch(`https://graph.facebook.com/${API_VERSION}/${pixelId}/events?access_token=${encodeURIComponent(token)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const j = await r.json();
    if (!r.ok) console.error("CAPI error", tag, b.event_name, JSON.stringify(j));
    else console.log("CAPI ok", tag, b.event_name, "keys:", Object.keys(user_data).join(","), "received:", j.events_received, "mode:", payload.test_event_code ? "TEST " + payload.test_event_code : "LIVE", "trace:", j.fbtrace_id);
    res.status(200).json({ ok: r.ok, result: j });
  } catch (err) {
    console.error(err);
    res.status(200).json({ ok: false });
  }
};
