// POST /hit (app 1.8.0+ and the page https://3decker.github.io/3decker-NX/): one more in a day's total of how often the app's link is shared and opened. Goes beside
// worker.js in 3decker-NX-reports/worker (written in 3decker-NX's tools/reports/worker).
//
// Body: JSON {what: "visit" | "tap", ch: "app" | "copiar" | "qr" | "otro"}: a visit of the page or a tap in the app, and which link it was. Header X-3decker-NX: 1 from the
// app; the page is known by its Origin. A valid body always gets 204, counted or not, so nothing waits for it.
// What is kept: one point {what, ch, day} in the Analytics Engine dataset nx_share (binding STATS), which Cloudflare deletes after 3 months. No address, no user agent,
// no KV write. Without the binding nothing is counted. Robots that say they are one (link previews, crawlers) are not counted. Anybody can send a hit: a trend, no exact figure.

import { readJson } from "./otheremu.js";

export const PAGE_ORIGIN = "https://3decker.github.io";
export const WHATS = ["visit", "tap"], CHANNELS = ["app", "copiar", "qr", "otro"];
const BOT = /bot\b|crawl|spider|slurp|facebookexternalhit|meta-external|whatsapp\/|preview|headless|lighthouse|curl\/|wget\/|python-|okhttp/i;

function headers(req) {
  return req.headers.get("Origin") === PAGE_ORIGIN ? { "Access-Control-Allow-Origin": PAGE_ORIGIN, "Vary": "Origin" } : {};
}
function answer(req, status, error) {
  return new Response(error ? JSON.stringify({ error }) : null, { status, headers: { ...headers(req), ...(error ? { "Content-Type": "application/json; charset=utf-8" } : {}) } });
}

// OPTIONS /hit: the page's browser asks first, as the body is JSON
export function hitOptions(req) {
  if (req.headers.get("Origin") !== PAGE_ORIGIN) return answer(req, 403, "forbidden");
  return new Response(null, { status: 204, headers: { ...headers(req), "Access-Control-Allow-Methods": "POST", "Access-Control-Allow-Headers": "Content-Type", "Access-Control-Max-Age": "86400" } });
}

export async function hit(req, env, now = new Date()) {
  if (req.headers.get("X-3decker-NX") !== "1" && req.headers.get("Origin") !== PAGE_ORIGIN) return answer(req, 403, "forbidden");
  const got = await readJson(req, 200), d = got.d;
  if (got.error || !d) return answer(req, got.status || 400, got.error || "bad json");
  if (!WHATS.includes(d.what) || !CHANNELS.includes(d.ch)) return answer(req, 400, "bad hit");
  if (env.STATS && !BOT.test(req.headers.get("User-Agent") || "")) {
    try { env.STATS.writeDataPoint({ blobs: [d.what, d.ch, now.toISOString().slice(0, 10)], doubles: [1], indexes: [d.what + ":" + d.ch] }); } catch { /* not counted */ }
  }
  return answer(req, 204);
}
