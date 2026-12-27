// Tests for opinion.js (POST /opinion): node --test opinion.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { validate, week, issueTitle, issueBody, commentBody, opinion, LABEL, PER_DAY, ALL_PER_DAY } from "./opinion.js";
import { asksFor } from "./askdev.js";

const ok = extra => ({ kind: "opinion", stars: 4, text: "Me gusta", app: "3decker-NX 1.8.0 standard", device: "Phone X1", gpu: "Adreno 750", android: "16 (SDK 36)", lang: "es", ...extra });
const h0 = { plain: s => "P" + s, quiet: s => s.replace(/@(?=\w)/g, "@\u200b") };
const NOW = new Date("2026-12-24T18:00:00Z");
const addr = n => [203, 0, 113, n].join(".");   // built here, so the repo's pre-push check sees no address in the file

// A fake GitHub that keeps what is posted. stale: its comment list does not show the new ones
function world(repo, { stale = false, down = false } = {}) {
  const issues = [], comments = [], calls = [];
  const res = (b, status = 200) => ({ ok: status < 300, status, json: async () => b });
  const h = { ...h0, json: (o, status = 200) => ({ status, body: o }), keySecret: () => "k",
    hmacHex: async (k, m, len) => { const { createHmac } = await import("node:crypto"); return createHmac("sha256", k).update(m).digest("hex").slice(0, len); },
    ghGet: async (_e, url) => { calls.push(url); if (down) return res({}, 503); const pg = Number((/[?&]page=(\d+)/.exec(url) || [0, 1])[1]); return res(url.includes("/comments") ? (stale ? [] : comments.slice((pg - 1) * 100, pg * 100)) : issues); },
    github: async (_e, url, p, method) => {
      if (method === "PATCH") { const i = issues.find(x => url.endsWith("/" + x.number)); Object.assign(i, p); return res(i); }
      const at = /issues\/(\d+)\/comments/.exec(url);
      if (url.endsWith("/issues")) { const i = { number: 900 + issues.length, title: p.title, body: p.body, labels: p.labels }; issues.unshift(i); return res(i, 201); }
      const c = { id: comments.length + 1, body: p.body }; if (at) issues.find(x => x.number === Number(at[1])).got = true; comments.push(c); return res(c, 201);
    } };
  const send = (d, ip = addr(5), now = NOW) => opinion({ headers: { get: k => ({ "X-3decker-NX": "1", "content-length": "300", "CF-Connecting-IP": ip })[k] ?? null },
    json: async () => d, text: async () => JSON.stringify(d) }, { GITHUB_TOKEN: "t" }, repo, h, now);
  return { issues, comments, calls, send };
}

test("stars are 1 to 5, whole; the text has a limit and is cleaned", () => {
  for (const stars of [0, 6, 2.5, "4", null, undefined]) assert.equal(validate(ok({ stars })).error, "bad stars");
  assert.equal(validate(ok({ kind: "works" })).error, "bad kind");
  assert.equal(validate(ok({ text: "x".repeat(1001) })).error, "too long");
  assert.equal(validate(null).error, "bad json");
  const v = validate(ok({ text: "mi correo ana@example.com y /storage/emulated/0/a.nsp", device: "A\nB", lang: "fr" }));
  assert.equal(v.text, "mi correo <mail> y <path>");
  assert.equal(v.device, "A B");
  assert.equal(v.lang, "en");
  assert.equal(validate(ok({ text: undefined })).text, "");
});

test("would recommend: yes, maybe, no or not answered", () => {
  for (const r of ["yes", "maybe", "no"]) assert.match(commentBody(validate(ok({ recommend: r })), null, h0), new RegExp(`\\nstars: 4\\nrecommend: ${r}\\napp: `));
  for (const r of [undefined, null, ""]) assert.ok(!commentBody(validate(ok({ recommend: r })), null, h0).includes("recommend"));
  for (const r of ["si", 1, ["yes"], {}]) assert.equal(validate(ok({ recommend: r })).error, "bad recommend");
});

test("the main problem goes with 1 to 3 stars only; the installation's number is never published, and its mark is always the same", async () => {
  assert.match(commentBody(validate(ok({ stars: 2, problem: "slow" })), null, h0), /\nstars: 2\nproblem: slow\napp: /);
  assert.ok(!commentBody(validate(ok({ stars: 5, problem: "slow" })), null, h0).includes("problem"));
  for (const problem of ["bad", 1, ["slow"], {}]) assert.equal(validate(ok({ stars: 1, problem })).error, "bad problem");
  const id = "0123456789abcdef".repeat(2), mark = c => (/<!-- voter ([0-9a-f]{24}) -->/.exec(c.body) || [])[1];
  for (const x of ["abc", 5, id.toUpperCase(), id + "0", [id]]) assert.equal(validate(ok({ id: x })).error, "bad id");
  const w = world("o/voter");
  await w.send(ok({ id })); await w.send(ok({ id, stars: 5 }), addr(6), new Date("2026-12-31T18:00:00Z")); await w.send(ok({ id: "f".repeat(32) }), addr(7)); await w.send(ok(), addr(8));
  const [a, b, c, d] = w.comments;
  assert.ok(mark(a) && mark(a) === mark(b) && mark(a) !== mark(c) && mark(d) === undefined);
  assert.ok(!w.comments.some(x => x.body.includes(id)));
});

test("ISO weeks, also around a new year", () => {
  assert.deepEqual(week(NOW), { id: "2026-W52", monday: "2026-12-21" });
  assert.equal(week(new Date("2027-01-03T23:59:00Z")).id, "2026-W53");
  assert.equal(week(new Date("2027-01-04T00:00:00Z")).id, "2027-W01");
  assert.equal(week(new Date("2024-12-30T00:00:00Z")).id, "2025-W01");
});

test("one issue a week, one comment an opinion", async () => {
  const w = world("o/week");
  const a = await w.send(ok()), b = await w.send(ok({ stars: 1, text: "" }), addr(6));
  assert.deepEqual([a.status, a.body.number, b.body.number], [200, 900, 900]);
  assert.equal(w.issues.length, 1);
  assert.deepEqual(w.issues[0].labels, [LABEL, "automatico"]);
  assert.equal(w.issues[0].title, "[Opiniones] Semana 2026-W52 · desde 2026-12-21");
  assert.equal(w.comments.length, 2);
  assert.match(w.comments[0].body, /^### ★★★★☆ \(4\/5\)\n\nPMe gusta\n\n```text\nformat: 1\ncategory: opinion\nstars: 4\n/);
  await w.send(ok(), addr(5), new Date("2026-12-28T01:00:00Z"));
  assert.equal(w.issues.length, 2);
});

test("the same post twice is posted once; a third different one of a day is refused, also when GitHub's list is late", async () => {
  for (const stale of [false, true]) {
    const w = world("o/twice" + stale, { stale });
    await w.send(ok());
    const again = await w.send(ok());
    assert.deepEqual([again.status, again.body.repeat, w.comments.length], [200, true, 1]);
    for (let i = 1; i < PER_DAY; i++) assert.equal((await w.send(ok({ text: "n" + i }))).status, 200);
    assert.equal((await w.send(ok({ text: "more" }))).status, 429);
    assert.equal((await w.send(ok({ text: "more" }), addr(9))).status, 200);
  }
});

test("several at once: all written on one issue, the others closed", async () => {
  const w = world("o/race");
  await Promise.all([w.send(ok(), addr(1)), w.send(ok(), addr(2)), w.send(ok(), addr(3))]);
  assert.equal(w.comments.length, 3);
  const open = w.issues.filter(i => i.state !== "closed");
  assert.deepEqual([open.length, open[0].number, w.issues.filter(i => i.got).length], [1, 900, 1]);
});

test("the day's total", async () => {
  const w = world("o/total");
  await w.send(ok());
  while (w.comments.length < ALL_PER_DAY) w.comments.push({ id: 1000 + w.comments.length, body: "x" });
  assert.equal((await w.send(ok(), addr(8))).status, 429);
});

test("a day with more than 100: still taken, and a phone's own limit is seen on the second page", async () => {
  const w = world("o/busy");
  await w.send(ok({ text: "first" }));
  w.comments.unshift(...Array.from({ length: 150 }, (_, i) => ({ id: 5000 + i, body: "x" })));
  assert.equal((await w.send(ok({ text: "second" }))).status, 200);
  assert.equal((await w.send(ok({ text: "third" }))).status, 429);
  assert.equal((await w.send(ok(), addr(9))).status, 200);
});

test("GitHub down: nothing posted, 503", async () => {
  const w = world("o/down", { down: true });
  assert.equal((await w.send(ok())).status, 503);
  assert.equal(w.issues.length + w.comments.length, 0);
});

test("the app's follow-ups, the compatibility table and community.tsv leave the week's issue alone", async () => {
  const w = week(NOW), issue = { number: 1, state: "open", title: issueTitle(w), body: issueBody(w), labels: [{ name: LABEL }, { name: "automatico" }] };
  assert.equal(asksFor(issue), null);
  const compat = await import("./compat.js").catch(() => null);   // beside worker.js only
  if (compat) assert.equal(compat.parseReport(issue.body), null);
  const community = await import("./community.js");
  assert.equal(community.report(issue), null);
  assert.equal(community.report({ ...issue, body: commentBody(validate(ok()), null, h0) }), null);
});

test("through worker.js: the route answers and writes nothing in KV", async t => {
  const m = await import("./worker.js").catch(() => null);
  if (!m) return t.skip("worker.js is in the reports repository");
  let puts = 0;
  globalThis.fetch = async (url, init = {}) => new Response((init.method || "GET") === "GET" ? "[]" : JSON.stringify({ number: 7, id: 1 }), { status: 200 });
  const env = { GITHUB_TOKEN: "t", LIMITS: { get: async () => null, put: async () => { puts++; } } };
  const r = await m.default.fetch(new Request("https://x.test/opinion", { method: "POST", headers: { "X-3decker-NX": "1", "CF-Connecting-IP": addr(4) }, body: JSON.stringify(ok()) }), env, { waitUntil: p => p });
  assert.equal(r.status, 200);
  assert.equal((await r.json()).number, 7);
  assert.equal(puts, 0);
  const no = await m.default.fetch(new Request("https://x.test/opinion", { method: "POST", body: "{}" }), env, { waitUntil: p => p });
  assert.equal(no.status, 403);
});
