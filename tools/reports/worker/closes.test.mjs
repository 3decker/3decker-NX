// node --test closes.test.mjs beside the whole Worker; without worker.js only the first two run
import test from "node:test";
import assert from "node:assert/strict";
import { closesItself, closeDone } from "./closes.js";

test("only a works report with nothing wrong closes itself", () => {
  assert.equal(closesItself("works", []), true);
  assert.equal(closesItself("works", ["ya-funciona", "funciona-en-otro-emulador"]), true);
  for (const l of ["mejor-no-del-todo", "sigue-igual", "sonido"]) assert.equal(closesItself("works", [l]), false);
  for (const k of ["crash", "build", "graphics", "performance"]) assert.equal(closesItself(k, []), false);
});
test("a refusal of GitHub is not an error", async () => {
  assert.equal(await closeDone({}, { url: "u" }, "works", [], { github: async () => { throw new Error("x"); } }), false);
});

const worker = await import("./worker.js").then(m => m.default, () => null), NONE = worker ? false : "no worker.js here";   // the reports repository
async function send(kind, extra, patchOk = true) {
  const calls = [], was = globalThis.fetch;
  globalThis.caches ??= { default: { match: async () => undefined, put: async () => {}, delete: async () => true } };
  globalThis.fetch = async (u, o = {}) => {
    const m = o.method || "GET", b = o.body ? JSON.parse(o.body) : null; calls.push({ m, u: String(u), b });
    if (m === "GET") return Response.json([]);
    if (m === "PATCH" && !patchOk) return new Response("no", { status: 500 });
    return Response.json({ number: 7, url: "https://api.github.com/repos/x/y/issues/7", html_url: "https://h/7" }, { status: 201 });
  };
  try {
    const req = new Request("https://w/report", { method: "POST", headers: { "X-3decker-NX": "1", "CF-Connecting-IP": "10.0.0." + Math.floor(Math.random() * 250) }, body: JSON.stringify({ kind, title: `[${kind}] Test ${Math.random()}`, report: "format: 1\ngame: Test\n" + extra, what: "" }) });
    const r = await worker.fetch(req, { GITHUB_TOKEN: "t", FOLLOWUP_SECRET: "s" }, { waitUntil() {} });
    return { r, body: await r.json(), patches: calls.filter(c => c.m === "PATCH"), last: calls.filter(c => c.m !== "GET").at(-1) };
  } finally { globalThis.fetch = was; }
}
test("the Worker closes a works report last, as completed", { skip: NONE }, async () => {
  const a = await send("works", "");
  assert.equal(a.r.status, 200); assert.equal(a.body.number, 7);
  assert.equal(a.patches.length, 1); assert.deepEqual(a.patches[0].b, { state: "closed", state_reason: "completed" }); assert.equal(a.last.m, "PATCH");
});
test("a crash, or a works report that is still the same, stays open", { skip: NONE }, async () => {
  assert.equal((await send("crash", "")).patches.length, 0);
  assert.equal((await send("works", "follow_up: same\n")).patches.length, 0);
});
test("the player's report is accepted even if it cannot be closed", { skip: NONE }, async () => {
  const a = await send("works", "", false); assert.equal(a.r.status, 200); assert.equal(a.body.number, 7);
});
