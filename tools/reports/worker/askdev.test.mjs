// Tests for askdev.js (POST /ask, and the answers to the app's questions through /followup): node --test askdev.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { askFields, askTitle, askLabels, askBody, asksFor, pickAsk, LOG_MAX, REPLY_HEADING } from "./askdev.js";
import { ISSUE_MAX } from "./otheremu.js";
import { freshCopy } from "./news.js";
// The whole Worker's tests need worker.js beside this file (3decker-NX-reports/worker); in 3decker-NX's tools/reports/worker they are skipped
let worker = null;
try { worker = (await import("./worker.js")).default; } catch { /* not beside */ }
const whole = { skip: worker ? false : "worker.js is not beside askdev.js" };

const plain = s => s, quiet = s => s.replace(/@(?=\w)/g, "@\u200b");
const app = extra => ({ kind: "question", source: "app", topic: "performance", lang: "es", question: "¿Por qué va lento?", device: "Phone X, Adreno 750, Android 15, 3decker-NX 1.6.2", ...extra });

test("the web chat's question and idea keep their shape", () => {
  const v = askFields({ kind: "question", lang: "en", question: "How do I start?", contact: "me", device: "phone" });
  assert.equal(v.app, false);
  assert.equal(v.contact, "me");
  assert.deepEqual(askLabels(v), ["pregunta", "chat"]);
  assert.equal(askTitle(v), "[Pregunta] How do I start?");
  const body = askBody(v, { plain, quiet }, "_private_");
  assert.ok(body.includes("- Contacto / Contact: _private_"));
  assert.ok(body.includes("ayuda web"));
  assert.ok(!body.includes("Tema / Topic"));
  const i = askFields({ kind: "idea", question: "Dark mode", log: "x" });
  assert.deepEqual(askLabels(i), ["idea", "chat"]);
  assert.equal(i.log, "");   // only the app sends a log
});

test("the app's question: topic, log, no contact, labels", () => {
  const v = askFields(app({ contact: "kept?", log: "line" }));
  assert.equal(v.app, true);
  assert.equal(v.contact, "");
  assert.equal(v.topic, "performance");
  assert.deepEqual(askLabels(v), ["pregunta", "app", "log"]);
  assert.deepEqual(askLabels(askFields(app())), ["pregunta", "app"]);
  assert.equal(askFields(app({ topic: "constructor" })).topic, "other");
  const body = askBody(v, { plain, quiet }, "");
  assert.ok(body.includes("- Tema / Topic: Rendimiento / Performance"));
  assert.ok(body.includes("- Teléfono / Phone: Phone X"));
  assert.ok(!body.includes("Contacto"));
  assert.ok(body.includes("<details>") && body.includes("```text\nline\n```"));
});

test("bad requests are refused", () => {
  assert.equal(askFields(app({ question: "hi" })).error, "bad length");
  assert.equal(askFields(app({ question: "x".repeat(2001) })).error, "bad length");
  assert.equal(askFields(app({ device: "x".repeat(161) })).error, "bad length");
  assert.equal(askFields(app({ log: "x".repeat(LOG_MAX + 1) })).status, 413);
  assert.equal(askFields(null).error, "bad json");
});

test("the log is scrubbed again and the body stays under GitHub's limit", () => {
  const mail = ["a", "b.com"].join("@"), addr = [10, 0, 0, 1].join(".");   // built here, so the repo's pre-push check sees no address in the file
  const v = askFields(app({ log: `open /storage/emulated/0/x.nsp ${mail} ${addr}\n` + "L".repeat(LOG_MAX - 100) }));
  assert.ok(!v.log.includes(mail) && !v.log.includes(addr) && !v.log.includes("/storage/"));
  const body = askBody({ ...v, q: "q".repeat(2000) }, { plain, quiet }, "");
  assert.ok(body.length <= ISSUE_MAX, body.length);});

test("scrubbing a long token is quick (the Worker has little CPU time)", () => {
  const t = Date.now();
  askFields(app({ log: "L".repeat(LOG_MAX) }));
  assert.ok(Date.now() - t < 500, Date.now() - t);
});

const staff = (id, body) => ({ id, body, author_association: "OWNER", created_at: "2026-12-22T10:00:00Z" });

test("what /followup/check shows: a pregunta issue's newest own comment, open or closed; reports only with necesita-info", () => {
  const q = { title: "[Pregunta] x", state: "closed", labels: [{ name: "pregunta" }, { name: "app" }] };
  assert.equal(asksFor(q), "question");
  assert.equal(asksFor({ state: "closed", labels: [{ name: "necesita-info" }] }), null);
  assert.equal(asksFor({ state: "open", labels: [{ name: "crash" }] }), null);
  assert.equal(asksFor({ state: "open", labels: [{ name: "pregunta" }], pull_request: {} }), null);
  const comments = [staff(1, "Prueba esto"), { id: 2, body: "gracias", author_association: "NONE" }, staff(3, REPLY_HEADING + "\n\nok"), staff(4, "<details>log")];
  assert.deepEqual(pickAsk(q, comments), { id: 1, title: "[Pregunta] x", text: "Prueba esto", at: "2026-12-22T10:00:00Z", kind: "question" });
  assert.equal(pickAsk(q, [staff(3, REPLY_HEADING)]), null);
  assert.equal(pickAsk({ state: "open", labels: [{ name: "necesita-info" }] }, [staff(9, "¿Qué driver?")]).kind, "report");
});

// The whole Worker with GitHub and the cache faked: the app's question, its key, the owner's answer, the asker's reply
function fake(issue, comments) {
  const calls = [];
  const store = new Map();
  freshCopy();   // nothing kept from the test before
  globalThis.caches = { default: { match: async k => store.get(k.url), put: async (k, r) => { store.set(k.url, r); }, delete: async k => store.delete(k.url) } };
  globalThis.fetch = async (url, init = {}) => {
    const method = init.method || "GET";
    calls.push([method, url, init.body ? JSON.parse(init.body) : null]);
    if (method === "POST" && url.endsWith("/issues")) return new Response(JSON.stringify({ number: 42, url: "https://api.github.com/repos/o/r/issues/42", html_url: "https://github.com/o/r/issues/42" }), { status: 201 });
    const label = /\/issues\?labels=([a-z-]+)&state=(\w+)/.exec(url);   // the follow-up's lists (news.js)
    if (method === "GET" && label) return new Response(JSON.stringify(issue.labels.some(l => l.name === label[1]) && (label[2] === "all" || issue.state === "open") ? [issue] : []), { status: 200 });
    if (method === "GET" && url.endsWith("/issues/42")) return new Response(JSON.stringify(issue), { status: 200 });
    if (method === "GET" && url.includes("/issues/42/comments")) return new Response(JSON.stringify(comments), { status: 200 });
    return new Response("{}", { status: 200 });
  };
  return calls;
}
const ctx = { waitUntil: p => p };
const post = (path, o) => {
  const body = JSON.stringify(o);
  return new Request("https://w" + path, { method: "POST", body, headers: { "X-3decker-NX": "1", "content-length": String(new TextEncoder().encode(body).length) } });
};
const env = { GITHUB_TOKEN: "t", FOLLOWUP_SECRET: "s" };

test("the route: /ask from the app answers number, url and key; the answer and the reply go through /followup", whole, async () => {
  const issue = { number: 42, title: "[Pregunta] ¿Por qué va lento?", state: "closed", labels: [{ name: "pregunta" }, { name: "app" }] };
  const calls = fake(issue, [staff(7, "Usa el driver del sistema")]);
  const r = await worker.fetch(post("/ask", app({ log: "boom" })), env, ctx);
  assert.equal(r.status, 200);
  const got = await r.json();
  assert.equal(got.number, 42);
  assert.equal(got.url, "https://github.com/o/r/issues/42");
  assert.match(got.key, /^[0-9a-f]{32}$/);
  const made = calls.find(c => c[1].endsWith("/issues"));
  assert.deepEqual(made[2].labels, ["pregunta", "app", "log"]);

  const c = await worker.fetch(post("/followup/check", { r: [`42.${got.key}`, "43." + "0".repeat(32)] }), env, ctx);
  const asks = (await c.json()).asks;
  assert.equal(asks.length, 1);
  assert.equal(asks[0].n, 42);
  assert.equal(asks[0].id, 7);
  assert.equal(asks[0].kind, "question");
  assert.equal(asks[0].text, "Usa el driver del sistema");

  const bad = await worker.fetch(post("/followup", { n: 42, key: "0".repeat(32), text: "x" }), env, ctx);
  assert.equal(bad.status, 403);
  calls.length = 0;
  const a = await worker.fetch(post("/followup", { n: 42, key: got.key, text: "Ya funciona, gracias" }), env, ctx);
  assert.equal(a.status, 200);
  const comment = calls.find(x => x[0] === "POST" && x[1].endsWith("/issues/42/comments"));
  assert.ok(comment[2].body.startsWith(REPLY_HEADING));
  assert.ok(calls.some(x => x[0] === "PATCH" && x[1].endsWith("/issues/42") && x[2].state === "open"));   // closed: opened again
  assert.ok(calls.some(x => x[1].endsWith("/issues/42/labels") && x[2].labels.includes("respondido")));
  assert.ok(!calls.some(x => x[0] === "DELETE"));   // no necesita-info to take off
});

test("the web chat's /ask still works, with its contact kept private", whole, async () => {
  const issue = { number: 42, state: "open", labels: [{ name: "pregunta" }, { name: "chat" }] };
  const calls = fake(issue, []);
  const kv = new Map();
  const r = await worker.fetch(post("/ask", { kind: "question", lang: "en", question: "Where is the APK?", contact: "me at somewhere" }),
    { ...env, LIMITS: { get: async k => kv.get(k) ?? null, put: async (k, v) => { kv.set(k, v); } } }, ctx);
  assert.equal(r.status, 200);
  assert.equal((await r.json()).number, 42);
  const made = calls.find(c => c[1].endsWith("/issues"));
  assert.deepEqual(made[2].labels, ["pregunta", "chat"]);
  assert.ok(!made[2].body.includes("somewhere"));
  assert.equal(kv.get("contact/42"), "me at somewhere");
});

test("a report keeps the necesita-info rules", whole, async () => {
  const issue = { number: 42, title: "[Crash] x", state: "open", labels: [{ name: "crash" }] };
  fake(issue, [staff(5, "a comment")]);
  const key = (await (await worker.fetch(post("/ask", app()), env, ctx)).json()).key;
  const c = await worker.fetch(post("/followup/check", { r: `42.${key}` }), env, ctx);
  assert.deepEqual((await c.json()).asks, []);
  const a = await worker.fetch(post("/followup", { n: 42, key, text: "x" }), env, ctx);
  assert.equal(a.status, 409);
});
