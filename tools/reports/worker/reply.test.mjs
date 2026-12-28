// node --test reply.test.mjs (Node 22.5+: node:sqlite stands in for the Durable Object's SQLite)
import test from "node:test";
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { createHmac } from "node:crypto";
import { thanks, thanksStats, ThanksBook } from "./thanks.js";
import { voterOf } from "./opinion.js";
import { reply, replyCheck, validate, TEXT_MAX, PER_PLAYER } from "./reply.js";

const h = { json: (o, s = 200) => new Response(JSON.stringify(o), { status: s }), keySecret: () => "k", hmacHex: async (k, m, n) => createHmac("sha256", k).update(m).digest("hex").slice(0, n) };
const KEY = "x".repeat(40), DAY = new Date("2026-12-28T10:00:00Z");
function setup(db = new DatabaseSync(":memory:")) {
  const sql = { exec: (q, ...p) => { const s = db.prepare(q); return /^\s*SELECT/i.test(q) ? s.all(...p) : (s.run(...p), []); } };
  const b = new ThanksBook({ storage: { sql } });
  return { db, env: { THANKS_KEY: KEY, THANKS: { idFromName: n => n, get: () => ({ fetch: (u, i) => b.fetch(new Request(u, i)) }) } } };
}
const id = n => n.toString(16).padStart(32, "0"), V = "ab".repeat(12);
const thank = (env, n, text, app = "1.9.2") => thanks(new Request("https://w/thanks", { method: "POST", body: JSON.stringify({ id: id(n), app, text }), headers: { "X-3decker-NX": "1", "CF-Connecting-IP": "1.2.3.4" } }), env, h, DAY);
const stats = async env => (await thanksStats(new Request("https://w/thanks/stats", { headers: { Authorization: "Bearer " + KEY } }), env, h)).json();
async function team(env, method, body, { key = KEY, q = "", now = DAY } = {}) {
  const url = "https://w/reply" + q;
  const r = await reply(new Request(url, { method, headers: { Authorization: "Bearer " + key }, ...(body ? { body: JSON.stringify(body) } : {}) }), env, h, new URL(url), now);
  return { status: r.status, ...(await r.json()) };
}
async function ask(env, body, { app = "1", now = DAY } = {}) {
  const r = await replyCheck(new Request("https://w/reply/check", { method: "POST", body: JSON.stringify(body), headers: { "X-3decker-NX": app } }), env, h, now);
  return { status: r.status, ...(await r.json()) };
}

test("a thank-you's comment: the team answers its reference, and only that installation gets it, with its own words", async () => {
  const { env } = setup();
  await thank(env, 1, "Hola equipo"); await thank(env, 2, "Hi"); await thank(env, 3, "");
  const s = await stats(env), c = s.comments.find(x => x.text === "Hola equipo");
  assert.match(c.ref, /^[0-9a-f]{16}$/);
  assert.ok(!JSON.stringify(s).includes(id(1)));   // the number stays in the book
  assert.equal((await stats(env)).comments.find(x => x.text === "Hola equipo").ref, c.ref);
  assert.deepEqual(await team(env, "POST", { kind: "thanks", to: c.ref, text: { es: "¡Gracias!", en: "Thanks!" } }), { status: 200, ok: true, n: 1, repeat: false });
  assert.deepEqual(await ask(env, { t: id(1), after: 0 }), { status: 200, replies: [{ n: 1, kind: "thanks", day: "2026-12-28", text: { es: "¡Gracias!", en: "Thanks!" }, about: "Hola equipo" }] });
  assert.deepEqual((await ask(env, { t: id(1), after: 1 })).replies, []);
  assert.deepEqual(await ask(env, { t: id(2) }), { status: 200, replies: [] });
  assert.deepEqual(await ask(env, { t: id(3) }), { status: 200, replies: [], quiet: true });   // no comment: it need not ask again
  assert.deepEqual(await ask(env, { t: id(9) }), { status: 200, replies: [] });   // not here yet: it may still be sent
  assert.equal((await stats(env)).comments.find(x => x.ref === c.ref).replies, 1);
  assert.equal((await team(env, "GET")).replies[0].to, c.ref);
  assert.ok(!JSON.stringify(await team(env, "GET")).includes(id(1)));
  assert.equal((await team(env, "POST", { kind: "thanks", to: "0".repeat(16), text: "x" })).status, 404);
});

test("an opinion: by the voter mark of its comment, which only the installation's number makes", async () => {
  const { env } = setup(), voter = await voterOf(env, id(7), h);
  assert.equal(voter, createHmac("sha256", "k|opinion").update("voter|" + id(7)).digest("hex").slice(0, 24));   // opinion.js's published marks
  await team(env, "POST", { kind: "opinion", to: voter, text: "Ya está en la 1.9.3", about: "falta zoom" });
  assert.deepEqual((await ask(env, { o: id(7), t: id(1) })).replies, [{ n: 1, kind: "opinion", day: "2026-12-28", text: { any: "Ya está en la 1.9.3" }, about: "falta zoom" }]);
  assert.deepEqual((await ask(env, { o: id(8) })).replies, []);
  assert.deepEqual((await ask(env, { t: id(7) })).replies, []);   // the thank-you's number is another one
});

test("without the key nobody writes, reads or deletes", async () => {
  const { env } = setup();
  for (const m of ["POST", "GET", "DELETE"]) for (const key of ["wrong", ""]) assert.equal((await team(env, m, m === "POST" ? { kind: "opinion", to: V, text: "x" } : null, { key, q: "?n=1" })).status, 404);
  assert.equal((await team({ ...env, THANKS_KEY: undefined }, "GET", null, { key: "" })).status, 404);
  assert.deepEqual((await team(env, "GET")).replies, []);
});

test("delete, the same one twice, limits, and gone after 90 days", async () => {
  const { env, db } = setup(), at = { kind: "opinion", to: V };
  assert.equal((await team(env, "POST", { ...at, text: "a" })).n, 1);
  assert.deepEqual(await team(env, "POST", { ...at, text: "a" }), { status: 200, ok: true, n: 1, repeat: true });
  assert.equal((await team(env, "DELETE", null, { q: "?n=1" })).status, 200);
  assert.equal((await team(env, "DELETE", null, { q: "?n=1" })).status, 404);
  assert.equal((await team(env, "DELETE", null, { q: "?n=x" })).status, 400);
  assert.equal((await team(env, "POST", { ...at, text: "a" })).n, 2);   // a number is never used again: the app asks for those after its last
  for (let i = 1; i < PER_PLAYER; i++) assert.equal((await team(env, "POST", { ...at, text: "b" + i })).status, 200);
  assert.equal((await team(env, "POST", { ...at, text: "one more" })).status, 429);
  const last = new Date("2027-03-28T10:00:00Z"), late = new Date("2027-03-29T10:00:00Z"), o = id(5);
  db.prepare("UPDATE replies SET who = ?").run(await voterOf(env, o, h));
  assert.equal((await ask(env, { o }, { now: last })).replies.length, PER_PLAYER);
  assert.equal((await ask(env, { o }, { now: late })).replies.length, 0);
  assert.equal((await team(env, "GET", null, { now: late })).replies.length, 0);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM replies").get().n, 0);
});

test("what is not right is refused", async () => {
  const { env } = setup(), ok = { kind: "opinion", to: V, text: "x" };
  for (const d of [null, {}, { ...ok, kind: "report" }, { ...ok, to: "<b>" }, { ...ok, kind: "thanks" }, { ...ok, to: id(1) }, { ...ok, text: "" }, { ...ok, text: ["x"] }, { ...ok, text: { fr: "x" } }, { ...ok, text: { es: " " } },
    { ...ok, text: "a".repeat(TEXT_MAX + 1) }, { ...ok, text: { es: "a", en: "a".repeat(TEXT_MAX + 1) } }]) assert.ok(validate(d).error, JSON.stringify(d));
  assert.deepEqual(validate({ ...ok, text: " a\r\nb\u0000\u202ec " }).text, { any: "a\nb  c" });
  const full = "é".repeat(TEXT_MAX);
  assert.equal((await team(env, "POST", { ...ok, text: { es: full, en: full, pt: full }, about: full })).status, 200);
  assert.equal((await ask(env, { o: id(1) }, { app: "0" })).status, 403);
  for (const d of [{}, { o: "x" }, { o: id(1), t: 5 }, { t: id(1), after: -1 }, { t: id(1), after: "1" }]) assert.equal((await ask(env, d)).status, 400);
  assert.equal((await ask({}, { o: id(1) })).status, 503);
});

test("a book from before the answers keeps every installation, and an older Worker still reads one with them", async () => {
  const db = new DatabaseSync(":memory:");
  db.exec("CREATE TABLE thanks (id TEXT PRIMARY KEY, day TEXT NOT NULL, app TEXT NOT NULL, text TEXT NOT NULL) WITHOUT ROWID");
  const put = db.prepare("INSERT INTO thanks VALUES (?, '2026-12-25', '1.8.3', ?)");
  for (let i = 0; i < 6000; i++) put.run(id(i), i % 3 ? "" : "c" + i);
  const { env } = setup(db);
  const tables = () => db.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all().map(r => r.name);
  assert.ok(!tables().includes("replies"));   // starting changes nothing
  await thank(env, 9999, "new");
  assert.ok(!tables().includes("replies"));   // nor does a thank-you
  assert.equal((await ask(env, { t: id(3) })).status, 200);
  const s = await stats(env);
  assert.equal(s.total, 6001);
  assert.equal(s.comments.length, 2000);
  assert.equal(new Set(s.comments.map(c => c.ref)).size, 2000);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM thanks").get().n, 6001);
  assert.deepEqual(db.prepare("PRAGMA table_info(thanks)").all().map(c => c.name), ["id", "day", "app", "text"]);
});

test("the routes in worker.js", async t => {
  const w = await import("./worker.js").catch(() => null);
  if (!w) return t.skip("no worker.js here");
  const { env } = setup(), go = (path, init) => w.default.fetch(new Request("https://w" + path, init), { ...env, GITHUB_TOKEN: "t" }, {});
  const auth = { Authorization: "Bearer " + KEY };
  assert.equal((await go("/reply", { method: "POST", headers: auth, body: JSON.stringify({ kind: "opinion", to: V, text: "x" }) })).status, 200);
  assert.equal((await (await go("/reply", { headers: auth })).json()).replies.length, 1);
  assert.equal((await go("/reply")).status, 404);
  assert.equal((await go("/reply/check", { method: "POST", headers: { "X-3decker-NX": "1" }, body: JSON.stringify({ o: id(1) }) })).status, 200);
  assert.equal((await go("/reply?n=1", { method: "DELETE", headers: auth })).status, 200);
  assert.equal((await go("/thanks/stats", { headers: auth })).status, 200);
});
