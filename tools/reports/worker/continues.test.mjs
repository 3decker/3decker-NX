// Tests for continues.js (POST /report's continues, app 1.7.0+): node --test continues.test.mjs
// The route's tests need worker.js (with worker.js.continues.patch applied) beside this file; in 3decker-NX's tools/reports/worker they are skipped
import { test } from "node:test";
import assert from "node:assert/strict";
import { answerOf, continuesOf, continuesLine, linkComment, findEarlier, mayLink, linkBoth, LABEL, CONT_PER_DAY, LINK_PREFIX } from "./continues.js";
import { pickAsk } from "./askdev.js";

let worker = null;
try { worker = (await import("./worker.js")).default; } catch { /* not beside */ }
const whole = { skip: worker ? false : "worker.js is not beside continues.js" };

const REPO = "3decker/3decker-NX-reports";
const API = `https://api.github.com/repos/${REPO}`;
const kvOf = () => { const m = new Map(); return { m, get: async k => m.get(k) ?? null, put: async (k, v) => { m.set(k, v); } }; };
const ok = o => new Response(JSON.stringify(o), { status: 200 });

test("the number the app sent: digits or #digits, else none", () => {
  assert.equal(continuesOf({ continues: 311 }), 311);
  assert.equal(continuesOf({ continues: "#311" }), 311);
  assert.equal(continuesOf({ continues: " # 311 " }), 311);
  for (const bad of [undefined, null, 0, -3, "", "#", "abc", "31a", "12345678", "3.5", "311; DROP", ["311"], { n: 1 }]) assert.equal(continuesOf({ continues: bad }), 0, String(bad));
  assert.equal(continuesOf(null), 0);
});

test("the lines it writes", () => {
  assert.equal(continuesLine(311), "**Continúa #311 / Continues #311**");
  assert.equal(linkComment(420), "Continuación desde la app: #420");
  assert.ok(linkComment(420).startsWith(LINK_PREFIX));
});

test("Does it work now?: the answer in the report's lines, its label and its words", () => {
  assert.equal(answerOf("format: 1\ncategory: works\nfollow_up: fixed\ncontinues: #311").label, "ya-funciona");
  assert.equal(answerOf("follow_up: better").label, "mejor-no-del-todo");
  assert.equal(answerOf("follow_up: same").label, "sigue-igual");
  for (const none of ["", null, "format: 1", "follow_up: -", "follow_up: fixedly", "x follow_up: same"]) assert.equal(answerOf(none), null, String(none));
  assert.equal(linkComment(420, answerOf("follow_up: same")), "Continuación desde la app: #420 (sigue igual / still the same)");
  // never taken for the developer's words
  assert.equal(pickAsk({ title: "t", labels: [{ name: "necesita-info" }], state: "open" }, [{ id: 1, author_association: "OWNER", body: linkComment(420, answerOf("follow_up: fixed")) }]), null);
});

test("only an existing issue of the reports repository counts: not a pull request, a missing number, a moved or locked issue", async () => {
  const issues = {
    311: { number: 311, url: `${API}/issues/311`, repository_url: API },
    5: { number: 5, url: `${API}/issues/5`, repository_url: API, pull_request: { url: "x" } },
    7: { number: 9, url: "elsewhere" },                                      // a redirect to another number
    8: { number: 8, url: "x", repository_url: "https://api.github.com/repos/o/other" },
    10: { number: 10, url: "x", repository_url: API, locked: true },
  };
  const h = { ghGet: async (env, url) => { const n = Number(url.split("/").pop()); return issues[n] ? ok(issues[n]) : new Response("{}", { status: 404 }); } };
  assert.deepEqual(await findEarlier({}, REPO, 311, h), { number: 311, url: `${API}/issues/311` });
  for (const n of [5, 7, 8, 10, 999, 0]) assert.equal(await findEarlier({}, REPO, n, h), null, String(n));
  assert.equal(await findEarlier({}, REPO, 311, { ghGet: async () => { throw new Error("offline"); } }), null);
});

test("at most CONT_PER_DAY link comments a day on one issue", async () => {
  const kv = kvOf();
  for (let i = 0; i < CONT_PER_DAY; i++) assert.equal(await mayLink({ LIMITS: kv }, 311), true);
  assert.equal(await mayLink({ LIMITS: kv }, 311), false);
  assert.equal(await mayLink({ LIMITS: kv }, 312), true);
  assert.equal(await mayLink({}, 311), true);
});

test("linkBoth: the label on the new issue, then one comment on the earlier one; nothing else", async () => {
  const calls = [];
  const h = { github: async (env, url, payload, method = "POST") => { calls.push([method, url, payload]); return ok({}); } };
  await linkBoth({}, REPO, { number: 311 }, { number: 420, url: `${API}/issues/420` }, h);
  assert.deepEqual(calls, [
    ["POST", `${API}/issues/420/labels`, { labels: [LABEL] }],
    ["POST", `${API}/issues/311/comments`, { body: "Continuación desde la app: #420" }],
  ]);
});

test("the link comment is never shown to a player as the developer's question", () => {
  const issue = { title: "[Crash] x", state: "open", labels: [{ name: "necesita-info" }] };
  const own = (id, body) => ({ id, body, author_association: "OWNER", created_at: "2026-12-22T10:00:00Z" });
  assert.equal(pickAsk(issue, [own(1, "¿Qué driver usas?"), own(2, linkComment(420))]).id, 1);
  assert.equal(pickAsk(issue, [own(2, linkComment(420))]), null);
});

// The whole route with GitHub faked
function fake(earlier) {
  const calls = [];
  globalThis.caches = { default: { match: async () => undefined, put: async () => {}, delete: async () => true } };
  globalThis.fetch = async (url, init = {}) => {
    const method = init.method || "GET";
    calls.push([method, url, init.body ? JSON.parse(init.body) : null]);
    if (method === "POST" && url === `${API}/issues`) return new Response(JSON.stringify({ number: 420, url: `${API}/issues/420`, html_url: `https://github.com/${REPO}/issues/420` }), { status: 201 });
    if (method === "GET" && url.startsWith(`${API}/issues/`)) {
      const n = Number(url.split("/").pop());
      return earlier[n] ? ok(earlier[n]) : new Response("{}", { status: 404 });
    }
    return ok({});
  };
  return calls;
}
const ctx = { waitUntil: p => p };
const post = o => {
  const body = JSON.stringify(o);
  return new Request("https://w/report", { method: "POST", body, headers: { "X-3decker-NX": "1", "content-length": String(new TextEncoder().encode(body).length) } });
};
const env = { GITHUB_TOKEN: "t", FOLLOWUP_SECRET: "s" };
const report = extra => ({ kind: "crash", title: "[Crash] Game", report: "format: 1\ncategory: crash\ngame: Game", what: "sigue igual", ...extra });
const earlier = { 311: { number: 311, url: `${API}/issues/311`, repository_url: API }, 312: { number: 312, url: `${API}/issues/312`, repository_url: API, pull_request: {} } };

test("the route: a report continuing #311 says so, is labeled continuacion, and #311 gets only the link", whole, async () => {
  const calls = fake(earlier);
  const r = await worker.fetch(post(report({ continues: 311 })), env, ctx);
  assert.equal(r.status, 200);
  const got = await r.json();
  assert.equal(got.number, 420);
  assert.match(got.key, /^[0-9a-f]{32}$/);   // the new issue's follow-up key, as before
  const made = calls.find(c => c[0] === "POST" && c[1] === `${API}/issues`);
  assert.ok(made[2].body.startsWith("**Continúa #311 / Continues #311**\n\n### Datos del reporte"));
  assert.ok(calls.some(c => c[1] === `${API}/issues/420/labels` && c[2].labels.includes("continuacion")));
  const on311 = calls.filter(c => c[0] !== "GET" && c[1].includes("/issues/311"));
  assert.deepEqual(on311, [["POST", `${API}/issues/311/comments`, { body: "Continuación desde la app: #420" }]]);
});

test("the route: a pull request, a missing issue or no number leave the report as it was", whole, async () => {
  for (const extra of [{ continues: 312 }, { continues: 999 }, { continues: "abc" }, {}]) {
    const calls = fake(earlier);
    const r = await worker.fetch(post(report(extra)), env, ctx);
    assert.equal(r.status, 200, JSON.stringify(extra));
    const made = calls.find(c => c[0] === "POST" && c[1] === `${API}/issues`);
    assert.ok(made[2].body.startsWith("### Datos del reporte"), JSON.stringify(extra));
    assert.ok(!calls.some(c => c[0] !== "GET" && /\/issues\/(312|999)\b/.test(c[1])));
    assert.ok(!calls.some(c => c[2] && c[2].labels && c[2].labels.includes("continuacion")));
  }
});

test("the route: the report's own limits come before any lookup of #N", whole, async () => {
  const calls = fake(earlier);
  const r = await worker.fetch(post(report({ continues: 311, kind: "nope" })), env, ctx);
  assert.equal(r.status, 400);
  assert.equal(calls.length, 0);
});
