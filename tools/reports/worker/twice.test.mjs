// Tests for the same post sent twice (twice.js): node --test twice.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import worker from "./worker.js";
import { forget, sentBefore, WINDOW_MS } from "./twice.js";

const ctx = { waitUntil: p => p }, env = { GITHUB_TOKEN: "t", FOLLOWUP_SECRET: "s" };
const addr = n => [203, 0, 113, n].join(".");
const post = (path, o, ip = addr(1)) => new Request("https://w" + path, { method: "POST", body: JSON.stringify(o), headers: { "X-3decker-NX": "1", ...(ip ? { "CF-Connecting-IP": ip } : {}) } });
const report = (what, extra) => ({ kind: "crash", title: "[Crash] Game", report: "format: 1\ncategory: crash\ngame: Game", what, ...extra });
// GitHub with a memory: the issues opened, and what goes wrong
function github({ slow = 0, list = true, fail = 0 } = {}) {
  const issues = [], s = { issues, slow, list, fail };
  globalThis.caches = { default: { match: async () => undefined, put: async () => {}, delete: async () => false } };
  globalThis.fetch = async (url, init = {}) => {
    const method = init.method || "GET";
    if (method === "POST" && url.endsWith("/issues")) {
      if (s.slow) await new Promise(r => setTimeout(r, s.slow));
      if (s.fail-- > 0) return new Response("{}", { status: 502 });
      const n = 100 + issues.length, b = JSON.parse(init.body);
      issues.unshift({ number: n, url: "https://api.github.com/repos/o/r/issues/" + n, html_url: "h" + n, body: b.body, created_at: new Date().toISOString() });
      return new Response(JSON.stringify(issues[0]), { status: 201 });
    }
    if (url.includes("/issues?")) return s.list === true ? new Response(JSON.stringify(issues)) : s.list === "throws" ? Promise.reject(new Error("down")) : new Response("nope", { status: 500 });
    return new Response("{}");
  };
  return s;
}
const send = async (...a) => { const r = await worker.fetch(post(...a), env, ctx); return { status: r.status, ...(await r.json()) }; };
const markOf = i => /<!-- envio ([0-9a-f]{32}) -->/.exec(i.body)[1];

test("the same report again: the first one's number and key, one issue; at once or later", async () => {
  const g = github({ slow: 300 });
  const [a, b] = await Promise.all([send("/report", report("both", { log: "l" })), send("/report", report("both", { log: "l" }))]);
  const c = await send("/report", report("both", { log: "l" }));
  assert.equal(a.status, 200);
  assert.deepEqual(b, a); assert.deepEqual(c, a);
  assert.match(a.key, /^[0-9a-f]{32}$/);
  assert.equal(g.issues.length, 1);
});

test("another copy of the Worker took the first: found among the newest issues", async () => {
  const g = github();
  const a = await send("/report", report("elsewhere"));
  forget(markOf(g.issues[0]));
  assert.deepEqual(await send("/report", report("elsewhere")), a);
  assert.equal(g.issues.length, 1);
  forget(markOf(g.issues[0]));
  g.issues[0].created_at = new Date(Date.now() - WINDOW_MS - 1000).toISOString();   // long ago: a new report
  await send("/report", report("elsewhere"));
  assert.equal(g.issues.length, 2);
});

test("a different report is never held back: words, log, title, facts, continues or phone", async () => {
  const g = github();
  const all = [report("d"), report("d."), report("d", { log: "a" }), report("d", { log: "b" }), report("d", { title: "[Crash] Game 2" }), report("d", { kind: "works" }),
    report("d", { report: "format: 1\ncategory: crash\ngame: Game\nfps_avg: 30" }), report("d", { continues: 7 })];
  for (const r of all) assert.equal((await send("/report", r)).status, 200);
  await send("/report", report("d"), addr(2));
  assert.equal(g.issues.length, all.length + 1);
  assert.equal(new Set(g.issues.map(markOf)).size, g.issues.length);
});

test("it fails open: GitHub's list down, no sender's address", async () => {
  for (const list of ["throws", "500"]) {
    const g = github({ list });
    assert.equal((await send("/report", report("open " + list))).status, 200);
    forget(markOf(g.issues[0]));
    assert.equal((await send("/report", report("open " + list))).status, 200);
    assert.equal(g.issues.length, 2);
  }
  const g = github();
  await send("/report", report("none"), null); await send("/report", report("none"), null);
  assert.equal(g.issues.length, 2);
  assert.ok(!g.issues[0].body.includes("envio"));
});

test("a first post that failed is sent at the second try, at once; one that never ended is not waited for forever", async () => {
  const g = github({ fail: 1 });
  assert.equal((await send("/report", report("f"))).status, 502);
  const t = Date.now();
  assert.equal((await send("/report", report("f"))).status, 200);
  assert.ok(Date.now() - t < 1000);
  assert.equal(g.issues.length, 1);
  assert.equal(await sentBefore("m"), null);
  assert.equal(await sentBefore("m", 200, 20), null);
});

test("/ask and /other too", async () => {
  const g = github();
  const q = { kind: "question", source: "app", topic: "other", question: "why does it stop", device: "d" };
  assert.deepEqual(await send("/ask", q), await send("/ask", q));
  assert.equal(g.issues.length, 1);
  await send("/ask", { ...q, question: "why does it stop?" });
  assert.equal(g.issues.length, 2);
  const o = { kind: "other_emu", title: "[Other emulator] G", report: "format: 1\ncategory: other_emu\nresult: works", what: "ok" };
  assert.deepEqual(await send("/other", o), await send("/other", o));
  assert.equal(g.issues.length, 3);
});
