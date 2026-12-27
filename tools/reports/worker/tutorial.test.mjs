// node --test tutorial.test.mjs (Node 22.5+: node:sqlite stands in for the Durable Object's SQLite)
import test from "node:test";
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { createHmac } from "node:crypto";
import { tutorial, tutorialStats, tutorialOptions, PER_SENDER, TEXT_MAX } from "./tutorial.js";
import { ThanksBook } from "./thanks.js";

const h = { json: (o, s = 200) => new Response(JSON.stringify(o), { status: s }), keySecret: () => "k", hmacHex: async (k, m, n) => createHmac("sha256", k).update(m).digest("hex").slice(0, n) };
const KEY = "x".repeat(40), PAGE = "https://3decker.github.io";
function setup() {
  const db = new DatabaseSync(":memory:"), sql = { exec: (q, ...p) => { const s = db.prepare(q); return /^\s*SELECT/i.test(q) ? s.all(...p) : (s.run(...p), []); } };
  const b = new ThanksBook({ storage: { sql } }), names = [];
  return { names, env: { THANKS_KEY: KEY, THANKS: { idFromName: n => (names.push(n), n), get: () => ({ fetch: (u, i) => b.fetch(new Request(u, i)) }) } } };
}
const id = n => n.toString(16).padStart(32, "0"), ok = { id: id(1), help: "yes", part: "", lang: "es", text: "" };
const post = (env, body, { origin = PAGE, ip = "1.2.3.4", now } = {}) => tutorial(new Request("https://w/tutorial", { method: "POST", body: JSON.stringify(body), headers: { Origin: origin, "CF-Connecting-IP": ip } }), env, h, now);
const stats = (env, key = KEY) => tutorialStats(new Request("https://w/tutorial/stats", { headers: { Authorization: "Bearer " + key } }), env, h);

test("an answer is kept, and sent again it replaces the first", async () => {
  const { env, names } = setup();
  const r = await post(env, ok);
  assert.equal(r.status, 200); assert.equal(r.headers.get("Access-Control-Allow-Origin"), PAGE);
  await post(env, { ...ok, help: "no", part: "drivers", text: "más fotos, soy a@b.com" });
  await post(env, { ...ok, id: id(2), help: "some", lang: "pt" });
  const s = await (await stats(env)).json();
  assert.equal(s.total, 2); assert.deepEqual(s.parts, [{ part: "drivers", n: 1 }]);
  assert.equal(s.comments.length, 1); assert.ok(s.comments[0].text.startsWith("más fotos")); assert.ok(!s.comments[0].text.includes("a@b.com"));
  assert.ok(names.every(n => n === "tutorial"));   // never the thank-yous' own book
});

test("only the page sends, only the team reads", async () => {
  const { env } = setup();
  assert.equal((await post(env, ok, { origin: "https://x.example" })).status, 403);
  assert.equal(tutorialOptions(new Request("https://w/", { headers: { Origin: PAGE } })).status, 204);
  assert.equal(tutorialOptions(new Request("https://w/", { headers: { Origin: "https://x.example" } })).status, 403);
  assert.equal((await stats(env, "no")).status, 404); assert.equal((await stats({ ...env, THANKS_KEY: "" }, "")).status, 404);
});

test("wrong answers are refused", async () => {
  const { env } = setup();
  for (const d of [{}, { ...ok, id: "x" }, { ...ok, help: "meh" }, { ...ok, part: "zzz" }, { ...ok, lang: "fr" }, { ...ok, text: "a".repeat(TEXT_MAX + 1) }]) assert.equal((await post(env, d)).status, 400);
  assert.equal((await post({}, ok)).status, 503);
  assert.equal((await (await stats(env)).json()).total, 0);
});

test("one sender's limit, for the day", async () => {
  const { env } = setup(), d1 = new Date("2026-12-27T10:00:00Z"), d2 = new Date("2026-12-28T10:00:00Z");
  for (let i = 0; i < PER_SENDER; i++) assert.equal((await post(env, { ...ok, id: id(i) }, { now: d1 })).status, 200);
  assert.equal((await post(env, { ...ok, id: id(99) }, { now: d1 })).status, 429);
  assert.equal((await post(env, { ...ok, id: id(99) }, { now: d1, ip: "9.9.9.9" })).status, 200);
  assert.equal((await post(env, { ...ok, id: id(100) }, { now: d2 })).status, 200);
});
