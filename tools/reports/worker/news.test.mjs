// Tests for news.js: what a phone's check for its own reports gives, and what it costs: node --test news.test.mjs (beside worker.js)
import { test } from "node:test";
import assert from "node:assert/strict";
import { asksOf, newsFor, freshCopy, forgetList, BUDGET, FRESH_MS, KEEP_MS, RETRY_MS } from "./news.js";
let worker = null, soundLabel = null;
try { const w = await import("./worker.js"); worker = w.default; soundLabel = w.soundLabel; } catch { /* not beside: 3decker-NX's tools/reports/worker */ }
const whole = { skip: worker ? false : "worker.js is not beside news.js" };

const issue = (number, labels, extra = {}) => ({ number, title: `[Crash] Game ${number}`, state: "open", updated_at: "2026-12-24T10:00:00Z", labels: labels.map(name => ({ name })), ...extra });
const own = (id, body) => ({ id, body, author_association: "OWNER", created_at: "2026-12-24T10:00:00Z" });
// GitHub and Cloudflare's cache faked: every call counted; noCache: a cache that keeps nothing (a workers.dev address); down: GitHub answers 502
function fake(issues, comments = {}, { noCache = false } = {}) {
  freshCopy();
  const f = { calls: [], cache: 0, down: false, downComments: false, store: new Map() };
  f.total = () => f.calls.length + f.cache;
  f.reset = () => { f.calls.length = 0; f.cache = 0; };
  globalThis.caches = { default: {
    match: async k => { f.cache++; return f.store.get(k.url)?.clone(); },
    put: async (k, r) => { f.cache++; if (!noCache) f.store.set(k.url, r); },
    delete: async k => { f.cache++; return f.store.delete(k.url); } } };
  globalThis.fetch = async (url, init = {}) => {
    const method = init.method || "GET";
    f.calls.push([method, url, init.body ? JSON.parse(init.body) : null]);
    if (f.down) return new Response("{}", { status: 502 });
    const q = new URL(url), n = Number((/\/issues\/(\d+)/.exec(q.pathname) || [])[1]);
    if (method === "GET" && q.pathname.endsWith("/issues")) {
      const l = q.searchParams.get("labels"), st = q.searchParams.get("state"), p = Number(q.searchParams.get("page") || 1);
      return new Response(JSON.stringify(issues.filter(i => i.labels.some(x => x.name === l) && (st === "all" || i.state === st)).slice((p - 1) * 100, p * 100)), { status: 200 });
    }
    if (method === "GET" && q.pathname.endsWith("/comments")) return f.downComments ? new Response("{}", { status: 502 }) : new Response(JSON.stringify(comments[n] || [own(n * 10, "text " + n)]), { status: 200 });
    if (method === "GET" && n) return new Response(JSON.stringify(issues.find(i => i.number === n) || {}), { status: 200 });
    return new Response("{}", { status: 200 });
  };
  return f;
}
const waits = [], ctx = { waitUntil: p => { waits.push(p); } };
const h = { ghGet: (env, url) => fetch(url) };
const T = Date.parse("2026-12-24T12:00:00Z");
const ask = async (numbers, news, now = T) => { const r = await asksOf({}, ctx, "o/r", numbers, news, h, now); await Promise.all(waits.splice(0)); return r; };

test("news: the label aviso, open or closed, never on a report that works; a question comes before it", async () => {
  assert.equal(newsFor(issue(1, ["crash", "aviso"], { state: "closed" })), true);
  assert.equal(newsFor(issue(1, ["works", "aviso"])), false);
  assert.equal(newsFor(issue(1, ["crash"])), false);
  fake([issue(1, ["crash", "aviso"], { state: "closed" }), issue(2, ["works", "aviso"]), issue(3, ["crash", "aviso", "necesita-info"]), issue(4, ["crash", "aviso", "necesita-info"], { state: "closed" }),
    issue(5, ["pregunta", "aviso"], { state: "closed" }), issue(6, ["crash"])]);
  assert.deepEqual((await ask([1, 2, 3, 4, 5, 6, 7], true)).map(a => [a.n, a.kind]), [[5, "question"], [4, "news"], [3, "report"], [1, "news"]]);
});

test("an older app gets no news, and its questions and answers as before", async () => {
  fake([issue(1, ["crash", "aviso"]), issue(2, ["crash", "necesita-info"]), issue(3, ["crash", "necesita-info"], { state: "closed" }), issue(4, ["pregunta"], { state: "closed" })]);
  assert.deepEqual((await ask([1, 2, 3, 4], false)).map(a => [a.n, a.kind]), [[4, "question"], [2, "report"]]);
});

test("the newest own words, not the posts of the app", async () => {
  fake([issue(1, ["crash", "aviso"])], { 1: [own(1, "old"), own(2, "Fixed in 1.8.0"), { ...own(3, "me too"), author_association: "NONE" }, own(4, "<details>log"), own(5, "### Respuesta de quien reportó (desde la app)")] });
  assert.deepEqual(await ask([1], true), [{ n: 1, id: 2, title: "[Crash] Game 1", text: "Fixed in 1.8.0", at: "2026-12-24T10:00:00Z", kind: "news" }]);
  fake([issue(1, ["crash", "aviso"])], { 1: [own(4, "<details>log")] });
  assert.deepEqual(await ask([1], true), []);
});

test("a phone with 30 reports stays under the plan's 50 calls, with a cache that keeps nothing too, and gets them all in a few checks", async () => {
  const many = Array.from({ length: 30 }, (_, i) => issue(i + 1, ["crash", "aviso"])), more = Array.from({ length: 350 }, (_, i) => issue(1000 + i, ["crash", "necesita-info"]));
  for (const noCache of [false, true]) {
    const f = fake([...many, ...more], {}, { noCache });
    let got = [];
    for (let i = 0; i < 5; i++) {
      f.reset();
      got = await ask(many.map(x => x.number), true, T + i * 1000);
      assert.ok(f.total() <= BUDGET, `${f.total()} calls`);
      assert.ok(got.length > 0);
      assert.equal(got[0].n, 30);
    }
    assert.equal(got.length, 30);
    f.reset();
    await ask(many.map(x => x.number), true, T + 6000);
    assert.equal(f.total(), 0);   // all in memory
  }
});

test("the list is read again after five minutes, and another copy of the Worker takes it from the cache", async () => {
  const f = fake([issue(1, ["crash", "necesita-info"])]);
  await ask([1], true);
  freshCopy(); f.reset();
  assert.equal((await ask([1], true, T + 1000)).length, 1);
  assert.equal(f.calls.length, 0);
  await ask([1], true, T + FRESH_MS + 1);
  assert.ok(f.calls.length >= 3 && f.calls.every(c => c[1].includes("/issues?")), "the comments are not read again: the issue did not change");
  assert.equal((await ask([99], true, T + FRESH_MS + 2)).length, 0);
  f.reset();
  assert.deepEqual(await ask([], true), []);   // no report of its own: no call
  assert.equal(f.total(), 0);
});

test("GitHub down: not known (null) without a list, the last list for a day with one, no call after call", async () => {
  const f = fake([issue(1, ["crash", "necesita-info"]), issue(2, ["crash", "aviso"])]);
  f.down = true;
  assert.equal(await ask([1], true), null);
  f.reset();
  assert.equal(await ask([1], true, T + 1000), null);
  assert.equal(f.calls.length, 0);   // it failed a moment ago
  f.down = false;
  assert.equal((await ask([1], true, T + RETRY_MS + 1)).length, 1);
  f.down = true;
  assert.equal((await ask([1], true, T + RETRY_MS + FRESH_MS + 9)).length, 1);   // the last list
  assert.equal(await ask([2], true, T + RETRY_MS + FRESH_MS + 10), null);   // news there is, its words not read
  assert.equal(await ask([1], true, T + KEEP_MS + 2 * FRESH_MS), null);
});

test("comments that cannot be read are not taken for none, nor kept", async () => {
  const f = fake([issue(1, ["crash", "necesita-info"])]);
  f.downComments = true;
  assert.equal(await ask([1], true), null);
  f.downComments = false;
  assert.equal((await ask([1], true, T + 1000)).length, 1);
});

const env = { GITHUB_TOKEN: "t", FOLLOWUP_SECRET: "s" };
const post = (path, o) => new Request("https://w" + path, { method: "POST", body: JSON.stringify(o), headers: { "X-3decker-NX": "1" } });
async function keyFor(n) {   // a report's key, as /report answers it
  const f = globalThis.fetch;
  globalThis.fetch = async (url, init = {}) => init.method === "POST" && String(url).endsWith("/issues") ? new Response(JSON.stringify({ number: n, url: "u", html_url: "h" }), { status: 201 }) : new Response("[]", { status: 200 });
  const r = await (await worker.fetch(post("/report", { kind: "crash", title: "[Crash] G", report: "format: 1", what: "k" + n + Math.random() }), env, ctx)).json();
  globalThis.fetch = f;
  return r.key;
}

test("the routes: news only with news: 1 and the report's key; Still happens takes the label off and opens the report again", whole, async () => {
  const i = issue(42, ["crash", "aviso"], { state: "closed" }), f = fake([i]), key = await keyFor(42);
  const check = async o => (await (await worker.fetch(post("/followup/check", o), env, ctx)).json()).asks;
  assert.deepEqual(await check({ r: `42.${key}` }), []);
  assert.deepEqual(await check({ r: `42.${"0".repeat(32)}`, news: 1 }), []);
  const got = await check({ r: `42.${key}`, news: 1 });
  assert.equal(got[0].kind, "news");
  const old = await worker.fetch(new Request(`https://w/followup?r=42.${key}`, { headers: { "X-3decker-NX": "1" } }), env, ctx);   // 1.5.4
  assert.deepEqual((await old.json()).asks, []);
  f.reset();
  assert.equal((await worker.fetch(post("/followup", { n: 42, key, text: "Sigue pasando" }), env, ctx)).status, 200);
  assert.ok(f.calls.some(c => c[0] === "DELETE" && c[1].endsWith("/labels/aviso")));
  assert.ok(!f.calls.some(c => c[0] === "DELETE" && c[1].endsWith("/labels/necesita-info")));
  assert.ok(f.calls.some(c => c[0] === "PATCH" && c[2].state === "open"));
  assert.ok(f.calls.some(c => c[0] === "POST" && c[1].endsWith("/issues/42/labels") && c[2].labels.includes("respondido")));
  assert.ok(f.calls.some(c => c[0] === "POST" && c[1].endsWith("/issues/42/comments") && c[2].body.startsWith("### Respuesta de quien reportó")));
});

test("the route says 503 when GitHub does not answer, so every app asks again at its next start", whole, async () => {
  const f = fake([issue(42, ["crash", "necesita-info"])]), key = await keyFor(42);
  f.down = true;
  assert.equal((await worker.fetch(post("/followup/check", { r: `42.${key}` }), env, ctx)).status, 503);
});

test("a report with a sound problem is a performance one with the label sonido", whole, async () => {
  assert.equal(soundLabel("format: 1\ncategory: performance\nproblem: sound\ngame: G"), "sonido");
  assert.equal(soundLabel("format: 1\nproblem: sounds"), null);
  const f = fake([]);
  await worker.fetch(post("/report", { kind: "performance", title: "[Sound] G", report: "format: 1\ncategory: performance\nproblem: sound", what: "" }), env, ctx);
  assert.ok(f.calls.some(c => c[0] === "POST" && c[1].endsWith("/labels") && c[2].labels[0] === "sonido"));
});
