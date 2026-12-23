// Visitor data store (Vercel Blob) + Meta CAPI helper for join tracking
const crypto = require("crypto");

const sha256 = (v) => crypto.createHash("sha256").update(String(v).trim().toLowerCase()).digest("hex");

function blobBase() {
  const t = process.env.BLOB_READ_WRITE_TOKEN || "";
  const id = t.split("_")[3];
  return id ? `https://${id.toLowerCase()}.public.blob.vercel-storage.com` : null;
}

async function saveJSON(path, data) {
  const { put } = require("@vercel/blob");
  await put(path, JSON.stringify(data), {
    access: "public",
    addRandomSuffix: false,
    contentType: "application/json",
    cacheControlMaxAge: 60,
  });
}

async function loadJSON(path) {
  const base = blobBase();
  if (!base) return null;
  try {
    const r = await fetch(`${base}/${path}?t=${Date.now()}`, { cache: "no-store" });
    if (!r.ok) return null;
    return await r.json();
  } catch (e) {
    return null;
  }
}

async function sendCapi(eventName, eventId, v, opt) {
  opt = opt || {};
  const token = opt.token || process.env.META_CAPI_TOKEN;
  if (!token) return { ok: false, error: "no token" };
  const pixel = opt.pixel || process.env.META_PIXEL_ID || "4672990249640517";
  const ver = process.env.META_API_VERSION || "v23.0";
  const user_data = {};
  if (v.ip) user_data.client_ip_address = v.ip;
  if (v.ua) user_data.client_user_agent = v.ua;
  if (v.fbp) user_data.fbp = v.fbp;
  if (v.fbc) user_data.fbc = v.fbc;
  if (v.vid) user_data.external_id = [sha256(v.vid)];
  const payload = {
    data: [{
      event_name: eventName,
      event_time: Math.floor(Date.now() / 1000),
      event_id: eventId,
      action_source: "website",
      event_source_url: v.url || "https://wasu-bhai-landing.vercel.app/",
      user_data,
    }],
  };
  if (process.env.META_TEST_EVENT_CODE) payload.test_event_code = process.env.META_TEST_EVENT_CODE;
  const r = await fetch(`https://graph.facebook.com/${ver}/${pixel}/events?access_token=${encodeURIComponent(token)}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const j = await r.json().catch(() => ({}));
  return { ok: r.ok, result: j };
}

module.exports = { sha256, saveJSON, loadJSON, sendCapi };
