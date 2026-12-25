// node --test thanks.test.mjs (Node 22.5+: node:sqlite stands in for the Durable Object's SQLite)
import test from "node:test";
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { createHmac } from "node:crypto";
import { thanks, thanksStats, ThanksBook, validate, PER_SENDER, TEXT_MAX, countPost, ALL_PER_DAY } from "./thanks.js";

const h = { json: (o, s = 200) => new Response(JSON.stringify(o), { status: s }), keySecret: () => "k", hmacHex: async (k, m, n) => createHmac("sha256", k).update(m).digest("hex").slice(0, n) };
const KEY = "x".repeat(40);
function setup() {
  const db = new DatabaseSync(":memory:");
  const sql = { exec: (q, ...p) => { const s = db.prepare(q); return /^\s*SELECT/i.test(q) ? s.all(...p) : (s.run(...p), []); } };
  const b = new ThanksBook({ storage: { sql } });
  return { db, env: { THANKS_KEY: KEY, THANKS: { idFromName: n => n, get: () => ({ fetch: (u, i) => b.fetch(new Request(u, i)) }) } } };
}
const id = n => n.toString(16).padStart(32, "0");
const post = (env, body, { ip = "1.2.3.4", app = "1", now } = {}) => thanks(new Request("https://w/thanks", { method: "POST", body: JSON.stringify(body), headers: { "X-3decker-NX": app, "CF-Connecting-IP": ip } }), env, h, now);
const stats = async (env, key = KEY) => thanksStats(new Request("https://w/thanks/stats", { headers: { Authorization: "Bearer " + key } }), env, h);

test("an installation counts once, however often it is sent", async () => {
  const { env } = setup();
  assert.deepEqual(await (await post(env, { id: id(1), app: "1.8.3", text: "Hola" })).json(), { ok: true, repeat: false });
  assert.deepEqual(await (await post(env, { id: id(1), app: "1.8.4", text: "otra" })).json(), { ok: true, repeat: true });
  await post(env, { id: id(2), app: "1.8.3" });
  const s = await (await stats(env)).json();
  assert.equal(s.total, 2);
  assert.deepEqual(s.versions, [{ app: "1.8.3", n: 2 }]);
  assert.equal(s.comments.length, 1);
  assert.equal(s.comments[0].text, "Hola");
});

test("the test app is not in the total", async () => {
  const { env } = setup();
  await post(env, { id: id(1), app: "1.8.3-test" });
  const s = await (await stats(env)).json();
  assert.equal(s.total, 0); assert.equal(s.test, 1); assert.deepEqual(s.days, []);
});

test("only the team reads it", async () => {
  const { env } = setup();
  assert.equal((await stats(env, "wrong")).status, 404);
  assert.equal((await stats(env, "")).status, 404);
  assert.equal((await stats({ ...env, THANKS_KEY: undefined }, "")).status, 404);
});

test("what is not the app's is refused", async () => {
  const { env } = setup();
  assert.equal((await post(env, { id: id(1), app: "1.8.3" }, { app: "0" })).status, 403);
  for (const d of [{}, { id: "x", app: "1.8.3" }, { id: id(1), app: "<b>" }, { id: id(1) }, { id: id(1), app: "1.8.3", text: "a".repeat(TEXT_MAX + 1) }]) assert.equal((await post(env, d)).status, 400);
  assert.ok(!validate({ id: id(1), app: "1.8.3", text: "me: someone@example.com" }).text.includes("someone@"));
  assert.equal((await post({}, { id: id(1), app: "1.8.3" })).status, 503);
});

test("a sender's limit holds for the day, repeats do not use it, and its marks go the next day", async () => {
  const { env, db } = setup(), d1 = new Date("2026-12-25T10:00:00Z"), d2 = new Date("2026-12-26T10:00:00Z");
  for (let i = 0; i < PER_SENDER; i++) assert.equal((await post(env, { id: id(i), app: "1.8.3" }, { now: d1 })).status, 200);
  assert.equal((await post(env, { id: id(9999), app: "1.8.3" }, { now: d1 })).status, 429);
  assert.equal((await post(env, { id: id(3), app: "1.8.3" }, { now: d1 })).status, 200);
  assert.equal((await post(env, { id: id(9999), app: "1.8.3" }, { ip: "5.6.7.8", now: d1 })).status, 200);
  assert.equal((await post(env, { id: id(10000), app: "1.8.3" }, { now: d2 })).status, 200);
  assert.deepEqual(db.prepare("SELECT DISTINCT day FROM senders").all().map(r => r.day), ["2026-12-26"]);
  assert.ok(!JSON.stringify(db.prepare("SELECT * FROM senders").all()).includes("1.2.3.4"));
});

test("the other routes' posts: ten a sender, a cap for each route, and a new day starts from nothing", async () => {
  const { env, db } = setup(), at = { day: "2026-12-25", who: "aa", pool: "report", perSender: 10 };
  for (let i = 0; i < 10; i++) assert.equal(await countPost(env, at), null);
  assert.equal(await countPost(env, at), "sender");
  assert.equal(await countPost(env, { ...at, pool: "ask" }), null);
  db.exec(`UPDATE senders SET n = ${ALL_PER_DAY.report} WHERE who = '*report'`);
  assert.equal(await countPost(env, { ...at, who: "bb" }), "all");
  assert.equal(await countPost(env, { ...at, who: "bb", pool: "followup" }), null);
  assert.equal(await countPost(env, { ...at, day: "2026-12-26" }), null);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM senders WHERE day < '2026-12-26'").get().n, 0);
});
