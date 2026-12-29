// node snapshot.test.mjs, beside snapshot.js, reports.js, compat.js and community.js (the reports repository, or a folder with the Worker to deploy)
import test from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";

const skip = existsSync(new URL("./snapshot.js", import.meta.url)) && existsSync(new URL("./compat.js", import.meta.url)) ? false : "needs snapshot.js and compat.js beside it";

const body = (o = {}) => "```text\n" + Object.entries({ format: 1, game: "A Game (0100AAAA00010000)", category: "works", app: "3decker-NX 2.0.1", gpu: "Adreno 740", device: "x y", rating: 5, fps_avg: 60, ...o }).map(([k, v]) => `${k}: ${v}`).join("\n") + "\n```";
const issue = (number, o, more) => ({ number, body: body(o), labels: [], ...more });

test("made from the pages: newest first, each report once, the invalid ones out", { skip }, async () => {
  const { snapshot } = await import("./snapshot-make.mjs");
  const text = snapshot([issue(2), issue(4, { category: "crash" }), issue(4, { category: "crash" }), issue(3, {}, { labels: [{ name: "invalid" }] }), { number: 5, body: "a question", labels: [] }], "2026-12-29", 5);
  const m = await import("data:text/javascript," + encodeURIComponent(text));
  assert.equal(m.SNAPSHOT.to, 5);
  assert.deepEqual(m.SNAPSHOT.compat.map(r => r[2]), ["crash", "works"]); assert.deepEqual(m.SNAPSHOT.community.map(r => r[3]), ["crash", "works"]);
  assert.deepEqual(m.SNAPSHOT.compat[0].slice(3, 5), ["", 0]); assert.deepEqual(m.SNAPSHOT.community[0].slice(4, 9), [0, 0, "2.0.1", "", ""]);   // what no page shows is not kept
  assert.equal(m.SNAPSHOT.community[1][8], "x y");
  assert.match(snapshot([issue(1), issue(200 + 1), issue(200 + 2)], "2026-12-29"), /to: 1,/);   // the newest 200 are left out
  assert.throws(() => snapshot([], "2026-12-29"));
});

test("the snapshot beside the Worker is whole", { skip }, async () => {
  const s = await import("./snapshot.js"), make = await import("./snapshot-make.mjs");
  const { buildTable } = await import("./compat.js"), { communityTsv } = await import("./community.js"), { fromRow } = await import("./reports.js");
  assert.deepEqual(s.COMPAT_FIELDS, make.COMPAT_FIELDS); assert.deepEqual(s.COMMUNITY_FIELDS, make.COMMUNITY_FIELDS);
  const { to, made, compat, community } = s.SNAPSHOT;
  assert.ok(Number.isInteger(to) && to > 0); assert.match(made, /^\d{4}-\d\d-\d\d$/);
  assert.ok(compat.length > 0 && compat.length <= to && community.length <= to);
  for (const r of compat) { assert.equal(r.length, s.COMPAT_FIELDS.length); assert.match(r[1], /^[0-9A-F]{16}$/); assert.ok(["works", "performance", "graphics", "crash", "build"].includes(r[2])); }
  for (const r of community) { assert.equal(r.length, s.COMMUNITY_FIELDS.length); assert.ok(r[0] === "" || /^[0-9A-F]{16}$/.test(r[0])); }
  const rows = buildTable(compat.map(r => fromRow(s.COMPAT_FIELDS, r)));
  assert.equal(rows.reduce((a, g) => a + g.n, 0), compat.length);
  assert.ok(communityTsv(community.map(r => fromRow(s.COMMUNITY_FIELDS, r)), made).split("\n").length > 2);
});
