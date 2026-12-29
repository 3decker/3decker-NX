// node --test grow.test.mjs : the timer that keeps the newest reports in KV (grow.js), beside the Worker's modules
import test from "node:test";
import assert from "node:assert/strict";
import { grow, HOLD } from "./grow.js";
import { KEY, kept, PAGES } from "./reports.js";
import { communityPage } from "./community.js";
import { compatPage } from "./compat.js";
import { SNAPSHOT } from "./snapshot.js";
import worker from "./worker.js";

const NOW = Date.parse("2026-12-30T12:00:00Z"), base = SNAPSHOT.to;
const issue = (n, hoursOld, o = {}) => ({ number: n, created_at: new Date(NOW - hoursOld * 3600e3).toISOString(), labels: o.labels || [], body:
  "x\n```text\nformat: 1\ncategory: " + (o.cat || "works") + "\ngame: Test Game Q (0100AAAAAAAAA000)\napp: 3decker-NX 2.0.4 standard\ndevice: Some Phone\ngpu: Adreno 750\nrating: 4\nfps_avg: 50\n```\n" });
function world(issues, fail) {   // GitHub's list, KV and the cache
  const data = new Map(), asked = [];
  const kv = { fail: false, writes: 0, async get(k, t) { if (kv.fail) throw new Error("kv"); const v = data.get(k); return v === undefined ? null : t === "json" ? JSON.parse(v) : v; }, async put(k, v) { kv.writes++; data.set(k, v); } };
  globalThis.fetch = async u => {
    const url = new URL(typeof u === "string" ? u : u.url);
    if (url.hostname !== "api.github.com" || !url.pathname.endsWith("/issues")) return new Response("no", { status: 404 });
    if (fail && fail.on) return new Response("no", { status: 500 });
    const p = Number(url.searchParams.get("page")); asked.push(p);
    return Response.json([...issues].sort((a, b) => b.number - a.number).slice((p - 1) * 100, p * 100));
  };
  globalThis.caches = { default: { async match() { return undefined; }, async put() {} } };
  return { env: { LIMITS: kv, GITHUB_TOKEN: "t" }, kv, data, asked, issues };
}
const older = n => Array.from({ length: n }, (_, i) => issue(base - i, 100));
const page = async w => { const waits = []; const r = await communityPage(new Request("https://x/community.tsv"), w.env, { waitUntil: p => waits.push(p) }, "a/b"); const t = await r.text(); await Promise.all(waits); return { h: r.headers, line: t.split("\n").find(l => l.startsWith("0100AAAAAAAAA000")) }; };

test("keeps what is older than the hold, and the pages count each report once", async () => {
  const w = world([...older(150), issue(base + 1, 20), issue(base + 2, 10, { cat: "crash" }), issue(base + 3, 1)]);
  const before = await page(w);
  assert.deepEqual(await grow(w.env, "a/b", NOW), { to: base + 2, added: 2 });
  const after = await page(w);
  assert.equal(after.line, before.line);
  assert.match(after.line, /\t2\t0\t1\t/);   // works, problems, fails
  assert.equal(after.h.get("X-Reports-Snapshot"), String(base + 2));
  assert.equal(after.h.get("X-Reports-Missing"), "0");
});

test("a second run adds only the new ones; with nothing new it writes nothing", async () => {
  const w = world([...older(150), issue(base + 1, 20)]);
  await grow(w.env, "a/b", NOW);
  assert.deepEqual(await grow(w.env, "a/b", NOW), { to: base + 1, added: 0 });
  assert.equal(w.kv.writes, 1);
  w.issues.push(issue(base + 2, 8));
  await grow(w.env, "a/b", NOW);
  assert.deepEqual(JSON.parse(w.data.get(KEY)).rows.map(r => r.n), [base + 2, base + 1]);
});

test("a report marked duplicate within the hold is not counted", async () => {
  const w = world([...older(150), issue(base + 1, 20, { labels: [{ name: "duplicate" }] }), issue(base + 2, 19)]);
  await grow(w.env, "a/b", NOW);
  assert.match((await page(w)).line, /\t1\t0\t0\t/);
});

test("more than the pages reach: nothing is written and the kept rows stay", async () => {
  const w = world([...older(150), issue(base + 1, 90)]);
  await grow(w.env, "a/b", NOW);
  const had = w.data.get(KEY);
  for (let i = 0; i <= PAGES * 100; i++) w.issues.push(issue(base + 2 + i, 20));
  await assert.rejects(grow(w.env, "a/b", NOW), /were not reached/);
  assert.equal(w.data.get(KEY), had);
});

test("KV or GitHub failing loses nothing", async () => {
  const f = { on: false }, w = world([...older(150), issue(base + 1, 20)], f);
  await grow(w.env, "a/b", NOW);
  const had = w.data.get(KEY);
  f.on = true; await assert.rejects(grow(w.env, "a/b", NOW)); f.on = false;
  w.kv.fail = true;
  await assert.rejects(grow(w.env, "a/b", NOW));
  assert.match((await page(w)).line, /\t1\t0\t0\t/);   // read from GitHub instead
  w.kv.fail = false;
  assert.equal(w.data.get(KEY), had);
});

test("rows a newer snapshot already has are dropped", async () => {
  const w = world(older(150));
  w.data.set(KEY, JSON.stringify({ to: base - 5, rows: [{ n: base - 5, c: null, m: null }] }));
  assert.deepEqual(await kept(w.env), { to: base, rows: [] });
  w.data.set(KEY, JSON.stringify({ to: base + 1, from: base - 5, rows: [{ n: base + 1, c: null, m: null }, { n: base, c: null, m: null }] }));
  assert.equal((await kept(w.env)).rows.length, 1);
});

test("the timer is wired, and /compat shows the kept reports", async () => {
  const w = world([...older(150), issue(base + 1, 24 * 400)]);
  await worker.scheduled({}, w.env, {});
  assert.equal(w.kv.writes, 1);
  const waits = [], r = await compatPage(new Request("https://x/compat"), w.env, { waitUntil: p => waits.push(p) }, "en");
  assert.match(await r.text(), /Test Game Q/);
  assert.equal(r.headers.get("X-Reports-Snapshot"), String(base + 1));
});

test("an older Worker put back after a newer snapshot dropped rows: the missing ones are said, not hidden", async () => {
  const w = world([...older(150), ...Array.from({ length: 900 }, (_, i) => issue(base + 1 + i, 20))]);
  w.data.set(KEY, JSON.stringify({ to: base + 900, from: base + 500, rows: [{ n: base + 900, c: null, m: null }] }));   // kept by a Worker whose snapshot.js went up to base + 500
  assert.deepEqual(await kept(w.env), { to: base, rows: [] });
  assert.equal((await page(w)).h.get("X-Reports-Missing"), "100");
  await assert.rejects(grow(w.env, "a/b", NOW), /were not reached/);
  assert.equal(JSON.parse(w.data.get(KEY)).to, base + 900);
});
