// node --test language.test.mjs (Node 22.5+: node:sqlite stands in for the Durable Object's SQLite)
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { createHmac } from "node:crypto";
import { language, languageStats, WANTS, TEXT_MAX } from "./language.js";
import { ThanksBook } from "./thanks.js";

const h = { json: (o, s = 200) => new Response(JSON.stringify(o), { status: s }), keySecret: () => "k", hmacHex: async (k, m, n) => createHmac("sha256", k).update(m).digest("hex").slice(0, n) };
const KEY = "x".repeat(40), id = n => n.toString(16).padStart(32, "0");
function setup() {
  const db = new DatabaseSync(":memory:");
  const b = new ThanksBook({ storage: { sql: { exec: (q, ...p) => { const s = db.prepare(q); return /^\s*SELECT/i.test(q) ? s.all(...p) : (s.run(...p), []); } } } });
  return { THANKS_KEY: KEY, THANKS: { idFromName: n => n, get: () => ({ fetch: (u, i) => b.fetch(new Request(u, i)) }) } };
}
const post = (env, body, app = "1") => language(new Request("https://w/language", { method: "POST", body: JSON.stringify(body), headers: { "X-3decker-NX": app, "CF-Connecting-IP": "1.2.3.4" } }), env, h);
const stats = (env, key = KEY) => languageStats(new Request("https://w/language/stats", { headers: { Authorization: "Bearer " + key } }), env, h);

test("one answer for each installation, the last one", async () => {
  const env = setup();
  assert.equal((await post(env, { id: id(1), app: "1.9.1", want: "id" })).status, 200);
  await post(env, { id: id(1), app: "1.9.1", want: "fr", text: "not kept" });
  await post(env, { id: id(2), app: "1.9.1", want: "other", text: " Català " });
  await post(env, { id: id(3), app: "1.9.1-test", want: "de" });
  const s = await (await stats(env)).json();
  assert.equal(s.total, 2);
  assert.deepEqual(s.wants.map(x => x.want).sort(), ["fr", "other"]);
  assert.deepEqual(s.others, [{ text: "Català", n: 1 }]);
});

test("what is not the app's is refused, and only the team reads the totals", async () => {
  const env = setup();
  assert.equal((await post(env, { id: id(1), app: "1.9.1", want: "id" }, "0")).status, 403);
  for (const d of [{}, { id: "x", app: "1.9.1", want: "id" }, { id: id(1), app: "1.9.1", want: "xx" }, { id: id(1), app: "<b>", want: "id" }, { id: id(1), app: "1.9.1", want: "other", text: "a".repeat(TEXT_MAX + 1) }])
    assert.equal((await post(env, d)).status, 400);
  assert.equal((await post({}, { id: id(1), app: "1.9.1", want: "id" })).status, 503);
  assert.equal((await stats(env, "wrong")).status, 404);
});

test("the app's list is the same", () => {
  const j = readFileSync(new URL("../../../android/app/src/main/java/dev/nxnative/android/LanguageAsk.java", import.meta.url), "utf8");
  assert.deepEqual([...j.matchAll(/^\s+\{"([a-z]+)", /gm)].map(m => m[1]), WANTS);
});
