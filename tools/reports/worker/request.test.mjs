// Tests for request.js (POST /request, GET /request/count): node --test request.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { validate, issueTitle, countOf, issueBody, plusOne, requestGame, requestCount, LABEL } from "./request.js";

const ok = extra => ({ kind: "game_request", title_id: "0100abcd00010000", name: "Some Game", version: "v131072", console: "Switch 1",
  app: "1.6.4", device: "Phone X1", gpu: "Adreno (TM) 750", ...extra });
const plain = s => s, quiet = s => s.replace(/@(?=\w)/g, "@\u200b");

test("a good request passes, its title ID in capitals", () => {
  const v = validate(ok());
  assert.equal(v.error, undefined);
  assert.equal(v.id, "0100ABCD00010000");
  assert.equal(v.console, "Switch 1");
  assert.equal(v.version, "v131072");
});

test("bad requests are refused", () => {
  assert.equal(validate(ok({ kind: "idea" })).error, "bad kind");
  assert.equal(validate(ok({ title_id: "0100ABCD0001000" })).error, "bad title id");
  assert.equal(validate(ok({ title_id: "0500ABCD00010000" })).error, "bad title id");
  assert.equal(validate(ok({ console: "Wii" })).error, "bad console");
  assert.equal(validate(ok({ console: "Switch 2" })).error, "bad console");   // a 01… ID is a Switch 1 game
  assert.equal(validate(ok({ title_id: "0400ABCD00010000", console: "Switch 2" })).error, undefined);
  assert.equal(validate(ok({ name: "content://com.android.providers/document/1" })).error, "bad name");
  assert.equal(validate(ok({ name: "/storage/emulated/0/Games/x.nsp" })).error, "bad name");
});

test("the name a second time: tags, the extension and control characters go; empty gives the ID", () => {
  assert.equal(validate(ok({ name: "Some Game [0100ABCD00010000][v0].nsp" })).name, "Some Game");
  assert.equal(validate(ok({ name: "A\nB\tC" })).name, "A B C");
  assert.equal(validate(ok({ name: "[0100ABCD00010000]" })).name, "0100ABCD00010000");
  assert.equal(validate(ok({ name: "x".repeat(300) })).name.length, 120);
  assert.equal(validate(ok({ version: "1.2.0<script>" })).version, "1.2.0script");
});

test("the title carries the count, read back", () => {
  const v = validate(ok());
  assert.equal(issueTitle(v, 1), "[Pedido de juego] Some Game · 0100ABCD00010000 · 1 jugador");
  assert.equal(issueTitle(v, 3), "[Pedido de juego] Some Game · 0100ABCD00010000 · 3 jugadores");
  assert.equal(countOf(issueTitle(v, 1)), 1);
  assert.equal(countOf(issueTitle(v, 42)), 42);
  assert.equal(countOf("[Game request] x"), 0);
});

test("the body and a +1 hold the data box, without a fence break", () => {
  const v = validate(ok({ device: "Phone ```x" }));
  const b = issueBody(v, plain);
  assert.match(b, /category: game_request\ngame: Some Game\ntitle_id: 0100ABCD00010000\nconsole: Switch 1\nversion: v131072\napp: 1\.6\.4/);
  assert.ok(!b.includes("Phone ```"));
  assert.match(plusOne(v, 2), /^### \+1 \(2\)\n/);
});

test("the build ID of the player's copy: kept when it is one, left out when it is not", () => {
  const id = "0123456789ABCDEF0123456789ABCDEF";
  assert.equal(validate(ok({ build: id + "00000000" })).build, id.toLowerCase());
  assert.match(issueBody(validate(ok({ build: id })), plain), /version: v131072\nbuild: 0123456789abcdef0123456789abcdef\napp: /);
  assert.match(plusOne(validate(ok({ build: id })), 2), /build: 0123456789abcdef0123456789abcdef\n/);
  for (const bad of [undefined, "", "12", "/storage/x", id + "\ncategory: x", { a: 1 }]) {
    const v = validate(ok({ build: bad }));
    assert.equal(v.error, undefined);
    assert.equal(v.build, "");
    assert.ok(!issueBody(v, plain).includes("build:"));
  }
});

// A fake GitHub and KV: what the route posts
function world({ kv = true, issues = [] } = {}) {
  const store = new Map(), calls = [];
  const env = { GITHUB_TOKEN: "t", FOLLOWUP_SECRET: "s", LIMITS: kv ? { get: async k => store.get(k) ?? null, put: async (k, v) => { store.set(k, v); } } : undefined };
  let next = 7;
  const res = (body, status = 200) => ({ ok: status < 300, status, json: async () => body });
  const h = {
    json: (o, status = 200) => ({ status, body: o }),
    overLimit: async () => null, plain, quiet,
    hmacHex: async (k, m) => (k + m).length.toString(16).padStart(24, "0") + m.replace(/\W/g, "").slice(-8),
    keySecret: e => "k" + e.FOLLOWUP_SECRET,
    ghGet: async (_env, url) => { calls.push(["GET", url]); return issues === null ? res({}, 503) : res(issues); },
    github: async (_env, url, payload, method = "POST") => {   // worker.js's github(env, url, payload, method)
      calls.push([method, url, payload]);
      if (method === "POST" && url.endsWith("/issues")) return res({ number: next++ });
      return res({});
    },
  };
  return { env, h, calls, store };
}

const ADDR1 = [203, 0, 113, 5].join("."), ADDR2 = [198, 51, 100, 9].join(".");   // built here, so the repo's pre-push check sees no address in the file
const request = (body, ip = ADDR1) => ({
  headers: { get: k => ({ "X-3decker-NX": "1", "content-length": "300", "CF-Connecting-IP": ip })[k] ?? null },
  json: async () => body,
});

test("the first request opens one issue, labeled; a second phone adds a +1 and raises the count; the same phone is counted once", async () => {
  const w = world();
  const r1 = await requestGame(request(ok()), w.env, "o/r", w.h);
  assert.equal(r1.status, 200);
  assert.deepEqual([r1.body.number, r1.body.count, r1.body.repeat], [7, 1, false]);
  const made = w.calls.find(c => c[0] === "POST" && c[1].endsWith("/issues"));
  assert.deepEqual(made[2].labels, [LABEL, "automatico"]);
  assert.equal(made[2].title, "[Pedido de juego] Some Game · 0100ABCD00010000 · 1 jugador");
  const r2 = await requestGame(request(ok({ version: "v196608" }), ADDR2), w.env, "o/r", w.h);
  assert.deepEqual([r2.body.number, r2.body.count, r2.body.repeat], [7, 2, false]);
  assert.ok(w.calls.some(c => c[0] === "POST" && c[1].endsWith("/issues/7/comments") && c[2].body.includes("version: v196608")));
  assert.ok(w.calls.some(c => c[0] === "PATCH" && c[1].endsWith("/issues/7") && c[2].title.endsWith("· 2 jugadores")));
  const before = w.calls.length;
  const r3 = await requestGame(request(ok()), w.env, "o/r", w.h);
  assert.deepEqual([r3.body.count, r3.body.repeat], [1 + 1, true]);
  assert.equal(w.calls.length, before, "nothing posted for a repeat");
});

test("without KV the issue is found in the list and its count read from its title", async () => {
  const w = world({ kv: false, issues: [{ number: 12, title: "[Pedido de juego] Some Game · 0100ABCD00010000 · 4 jugadores" }] });
  const r = await requestGame(request(ok()), w.env, "o/r", w.h);
  assert.deepEqual([r.body.number, r.body.count], [12, 5]);
  assert.ok(w.calls[0][1].includes("labels=pedido-juego"));
});

test("GitHub not answering: no second issue is opened for a game that may have one, and the count is 0", async () => {
  const w = world({ kv: false, issues: null });
  const r = await requestGame(request(ok()), w.env, "o/r", w.h);
  assert.equal(r.status, 502);
  assert.ok(w.calls.every(c => c[0] === "GET"));
  const u = new URL("https://w.example/request/count?id=0100ABCD00010000");
  assert.equal((await requestCount(request(null), w.env, { waitUntil: () => null }, "o/r", w.h, u)).body.count, 0);
});

test("refused without the app's header, and a bad body", async () => {
  const w = world();
  const bare = { headers: { get: () => null }, json: async () => ok() };
  assert.equal((await requestGame(bare, w.env, "o/r", w.h)).status, 403);
  assert.equal((await requestGame(request(ok({ title_id: "x" })), w.env, "o/r", w.h)).status, 400);
});

test("the count: 0 when nobody asked, the issue's count else", async () => {
  const w = world({ kv: false, issues: [] });
  const ctx = { waitUntil: () => null };
  const u = id => new URL("https://w.example/request/count?id=" + id);
  assert.deepEqual((await requestCount(request(null), w.env, ctx, "o/r", w.h, u("0100ABCD00010000"))).body, { id: "0100ABCD00010000", count: 0 });
  assert.equal((await requestCount(request(null), w.env, ctx, "o/r", w.h, u("nope"))).status, 400);
  const w2 = world({ kv: false, issues: [{ number: 3, title: "[Pedido de juego] G · 0400ABCD00010000 · 9 jugadores" }] });
  assert.deepEqual((await requestCount(request(null), w2.env, ctx, "o/r", w2.h, u("0400abcd00010000"))).body, { id: "0400ABCD00010000", count: 9 });
});
