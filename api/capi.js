// Meta Conversions API - Vercel serverless function
// File path in GitHub repo: api/capi.js
// Vercel env: META_CAPI_TOKEN (zaroori), META_TEST_EVENT_CODE (sirf testing ke liye, optional)

const PIXEL_ID = process.env.META_PIXEL_ID || "1825882061796106";
const API_VERSION = process.env.META_API_VERSION || "v23.0";
const ALLOWED = ["PageView", "Lead"];

module.exports = async (req, res) => {
  if (req.method !== "POST") {
    res.status(200).send("CAPI is running");
    return;
  }

  const token = process.env.META_CAPI_TOKEN;
  if (!token) {
    res.status(200).json({ ok: false, error: "META_CAPI_TOKEN missing" });
    return;
  }

  let b = req.body || {};
  if (typeof b === "string") {
    try { b = JSON.parse(b); } catch (e) { b = {}; }
  }
  if (!ALLOWED.includes(b.event_name) || !b.event_id) {
    res.status(400).json({ ok: false, error: "bad event" });
    return;
  }

  const ip = String(req.headers["x-forwarded-for"] || "").split(",")[0].trim() || undefined;
  const user_data = {
    client_ip_address: ip,
    client_user_agent: req.headers["user-agent"],
  };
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
    const r = await fetch(`https://graph.facebook.com/${API_VERSION}/${PIXEL_ID}/events?access_token=${encodeURIComponent(token)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const j = await r.json();
    if (!r.ok) console.error("CAPI error", b.event_name, JSON.stringify(j));
    else console.log("CAPI ok", b.event_name, "received:", j.events_received, "mode:", payload.test_event_code ? "TEST " + payload.test_event_code : "LIVE", "trace:", j.fbtrace_id);
    res.status(200).json({ ok: r.ok, result: j });
  } catch (err) {
    console.error(err);
    res.status(200).json({ ok: false });
  }
};
