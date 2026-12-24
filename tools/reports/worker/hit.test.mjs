// Tests for hit.js (POST /hit): node --test hit.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { hit, hitOptions, PAGE_ORIGIN } from "./hit.js";

const NOW = new Date("2026-12-24T23:59:00Z"), APP = { "X-3decker-NX": "1" }, WEB = { Origin: PAGE_ORIGIN };
const req = (d, headers = APP) => new Request("https://x.test/hit", { method: "POST", headers, body: typeof d === "string" ? d : JSON.stringify(d) });
function world() { const points = []; return { points, STATS: { writeDataPoint: p => points.push(p) } }; }

test("a tap and a visit: one point each with what, channel and day, nothing else", async () => {
  const w = world();
  const a = await hit(req({ what: "tap", ch: "copiar", name: "x" }, { ...APP, "CF-Connecting-IP": "x", "User-Agent": "3decker-NX" }), w, NOW);
  const b = await hit(req({ what: "visit", ch: "qr" }, { ...WEB, "User-Agent": "Mozilla/5.0 (Linux; Android 16) Chrome/140 Mobile" }), w, NOW);
  assert.deepEqual([a.status, b.status], [204, 204]);
  assert.deepEqual(w.points, [{ blobs: ["tap", "copiar", "2026-12-24"], doubles: [1], indexes: ["tap:copiar"] }, { blobs: ["visit", "qr", "2026-12-24"], doubles: [1], indexes: ["visit:qr"] }]);
});

test("204 without the binding, when it fails, and for a robot, which is not counted", async () => {
  assert.equal((await hit(req({ what: "tap", ch: "app" }), {}, NOW)).status, 204);
  assert.equal((await hit(req({ what: "tap", ch: "app" }), { STATS: { writeDataPoint() { throw new Error("x"); } } }, NOW)).status, 204);
  const w = world();
  for (const ua of ["facebookexternalhit/1.1", "WhatsApp/2.23", "TelegramBot (like TwitterBot)", "Mozilla/5.0 (compatible; Googlebot/2.1)", "curl/8.0"])
    assert.equal((await hit(req({ what: "visit", ch: "app" }, { ...WEB, "User-Agent": ua }), w, NOW)).status, 204);
  assert.equal(w.points.length, 0);
  await hit(req({ what: "visit", ch: "app" }, { ...WEB, "User-Agent": "Mozilla/5.0 (Linux; Android 16; wv) Chrome/140 Mobile [FB_IAB/FB4A;FBAV/500.0]" }), w, NOW);
  assert.equal(w.points.length, 1);   // a person in Facebook's own browser
});

test("bad ones are refused and not counted", async () => {
  const w = world();
  for (const [r, want] of [[req({ what: "buy", ch: "app" }), 400], [req({ what: "tap", ch: "x" }), 400], [req("no"), 400], [req("null"), 400], [req({ what: "tap", ch: "app", x: "y".repeat(300) }), 413],
    [req({ what: "tap", ch: "app" }, {}), 403], [req({ what: "visit", ch: "app" }, { Origin: "https://other.test" }), 403]]) assert.equal((await hit(r, w, NOW)).status, want);
  assert.equal(w.points.length, 0);
});

test("the page's no-cors post: a text/plain body, its Origin and no app header", async () => {
  const w = world(), plain = (ch, origin) => hit(req({ what: "visit", ch }, { "Content-Type": "text/plain;charset=UTF-8", ...(origin ? { Origin: origin } : {}) }), w, NOW);
  for (const ch of ["app", "copiar", "qr", "otro"]) assert.equal((await plain(ch, PAGE_ORIGIN)).status, 204);
  assert.deepEqual(w.points.map(p => p.blobs[1]), ["app", "copiar", "qr", "otro"]);
  for (const o of ["https://other.test", "null", ""]) assert.equal((await plain("app", o)).status, 403);
  assert.equal(w.points.length, 4);
});

test("CORS: the page's origin only", async () => {
  const pre = o => hitOptions(new Request("https://x.test/hit", { method: "OPTIONS", headers: { Origin: o } }));
  assert.deepEqual([pre(PAGE_ORIGIN).status, pre(PAGE_ORIGIN).headers.get("Access-Control-Allow-Origin"), pre(PAGE_ORIGIN).headers.get("Access-Control-Allow-Headers")], [204, PAGE_ORIGIN, "Content-Type"]);
  assert.deepEqual([pre("https://other.test").status, pre("https://other.test").headers.get("Access-Control-Allow-Origin")], [403, null]);
  assert.equal((await hit(req({ what: "visit", ch: "otro" }, WEB), {}, NOW)).headers.get("Access-Control-Allow-Origin"), PAGE_ORIGIN);
  assert.equal((await hit(req({ what: "tap", ch: "app" }), {}, NOW)).headers.get("Access-Control-Allow-Origin"), null);
});

test("through worker.js, with no KV write and no GitHub", async t => {
  const m = await import("./worker.js").catch(() => null);
  if (!m) return t.skip("worker.js is in the reports repository");
  globalThis.fetch = async () => { throw new Error("no request goes out"); };
  const w = world(), env = { ...w, LIMITS: { get() { throw new Error("KV"); }, put() { throw new Error("KV"); } } };
  assert.equal((await m.default.fetch(req({ what: "tap", ch: "qr" }), env, {})).status, 204);
  assert.equal((await m.default.fetch(new Request("https://x.test/hit", { method: "OPTIONS", headers: WEB }), env, {})).status, 204);
  assert.equal((await m.default.fetch(new Request("https://x.test/hit"), env, {})).status, 404);
  assert.equal(w.points.length, 1);
});
