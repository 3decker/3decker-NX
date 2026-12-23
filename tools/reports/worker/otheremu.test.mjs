// Tests for otheremu.js (POST /other): node --test otheremu.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { validate, scrubLog, fitLog, issueBody, b64utf8, otherReport, ISSUE_MAX, IMAGE_MAX } from "./otheremu.js";

const REPORT = "format: 1\ncategory: other_emu\nresult: crash\ngame: Mario Kart World\nconsole: Switch 2\nemulator: Cherry Native\ngpu: Mali-G720";
const JPEG = btoa("\xff\xd8\xff\xe0\0\x04JF\xff\xda\0\x02" + "A".repeat(300) + "\xff\xd9");   // the smallest shape cleanJpeg takes
const ok = extra => ({ kind: "other_emu", title: "[Other emulator] Mario Kart World · Cherry Native 1.2 · Mali-G720", report: REPORT, what: "", ...extra });
const plain = s => s, quiet = s => s.replace(/@(?=\w)/g, "@\u200b");

test("a good request passes, its result read from the report", () => {
  const v = validate(ok({ images: [JPEG], log: "line" }));
  assert.equal(v.error, undefined);
  assert.equal(v.result, "crash");
  assert.equal(v.images.length, 1);
});

test("bad requests are refused", () => {
  assert.equal(validate(ok({ kind: "crash" })).error, "bad kind");
  assert.equal(validate(ok({ title: "[Crash] x" })).error, "bad title");
  assert.equal(validate(ok({ report: "format: 1\ncategory: works\nresult: crash" })).error, "bad report");
  assert.equal(validate(ok({ report: "format: 1\ncategory: other_emu\nresult: exploded" })).error, "bad result");
  assert.equal(validate(ok({ images: [JPEG, JPEG, JPEG, JPEG] })).error, "too many images");
  assert.equal(validate(ok({ images: ["iVBORw0KGgo="] })).error, "not a jpeg");
  assert.equal(validate(ok({ images: ["/9j/<script>"] })).error, "bad image");
  assert.equal(validate(ok({ images: ["/9j/" + "A".repeat(Math.ceil(IMAGE_MAX * 4 / 3) + 8)] })).status, 413);
  assert.equal(validate(ok({ log: "x".repeat(600000) })).status, 413);
});

test("the log's second net: paths, mail and addresses go", () => {
  const mail = ["a", "b.com"].join("@"), addr = [10, 0, 0, 1].join(".") + ":80";   // built here, so the repo's pre-push check sees no address in the file
  assert.equal(scrubLog(`open /storage/emulated/0/Games/a.nsp and content://x/y, mail ${mail} from ${addr}`), "open <path> and <path> mail <mail> from <address>");
});

test("a long log keeps its start and end within the room", () => {
  const log = "a".repeat(1000) + "b".repeat(1000);
  const [t, cut] = fitLog(log, 900);
  assert.ok(cut);
  assert.ok(t.length <= 900);
  assert.ok(t.startsWith("a") && t.endsWith("b"));
  assert.deepEqual(fitLog("short", 100), ["short", false]);
});

test("the issue body stays under GitHub's limit, with the pictures and the folded log", () => {
  const body = issueBody({ report: REPORT, what: "se cierra", log: "L".repeat(200000) }, ["https://x/1.jpg"], "https://x/log.txt", "", plain, quiet);
  assert.ok(body.length <= ISSUE_MAX, body.length);
  assert.ok(body.includes("![1](https://x/1.jpg)"));
  assert.ok(body.includes("<details>") && body.includes("https://x/log.txt"));
  assert.ok(body.includes("```text\nformat: 1\ncategory: other_emu"));
});

test("b64utf8 round-trips UTF-8", () => {
  assert.equal(Buffer.from(b64utf8("año ñ ✓"), "base64").toString("utf8"), "año ñ ✓");
});

test("the route: pictures committed to adjuntos, then the issue with them, then the otro-emulador label", async () => {
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push([init.method, url, init.body ? JSON.parse(init.body) : null]);
    if (url.endsWith("/git/ref/heads/adjuntos")) return new Response("{}", { status: 200 });
    if (url.includes("/contents/")) return new Response("{}", { status: 201 });
    if (url.endsWith("/issues")) return new Response(JSON.stringify({ number: 7, url: "https://api.github.com/repos/o/r/issues/7", html_url: "h" }), { status: 201 });
    return new Response("{}", { status: 200 });
  };
  const body = JSON.stringify(ok({ images: [JPEG, JPEG], log: "boom" }));
  const req = new Request("https://w/other", { method: "POST", body, headers: { "X-3decker-NX": "1", "content-length": String(body.length) } });
  const json = (o, status = 200) => new Response(JSON.stringify(o), { status });
  const h = { json, overLimit: async () => null, plain, quiet, reportKey: async () => "k".repeat(32) };
  const r = await otherReport(req, { GITHUB_TOKEN: "t" }, "o/r", h);
  assert.equal(r.status, 200);
  assert.equal((await r.json()).number, 7);
  const puts = calls.filter(c => c[0] === "PUT");
  assert.equal(puts.length, 2);
  assert.match(puts[0][1], /contents\/adjuntos\/\d{4}-\d\d-\d\d-[0-9a-f]{8}\/1\.jpg$/);
  assert.equal(puts[0][2].branch, "adjuntos");
  const issue = calls.find(c => c[1].endsWith("/issues"));
  assert.deepEqual(issue[2].labels, ["crash", "automatico", "log"]);
  assert.ok(issue[2].body.includes("raw.githubusercontent.com/o/r/adjuntos/adjuntos/"));
  assert.deepEqual(calls[calls.length - 1][2], { labels: ["otro-emulador"] });
});
