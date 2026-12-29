// node --test worked.test.mjs, beside worked.js and history.js (the Worker's folder)
import test from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import vm from "node:vm";

const skip = existsSync(new URL("./history.js", import.meta.url)) ? false : "needs history.js beside it";
const { workedData, workedHtml, workedAnswer } = skip ? {} : await import("./worked.js");
const { historyByGame } = skip ? {} : await import("./history.js");

const A = "0100AAAA00010000", B = "0400BBBB00020000", id = i => `0100${String(i).padStart(12, "0")}`;
const HISTORY = { games: { [A]: { name: "Alpha", console: "Switch 1" }, [B]: { name: "Zeta </script><b>", console: "Switch 2" } }, entries: [
  { version: "2.0.6", date: "-", games: [A, B], kind: "arreglo", status: "en prueba", text: { es: "Dos <i>juegos</i>", en: "Two <i>games</i>", pt: "Dois jogos" } },
  { version: "2.0.4", date: "2026-12-20", games: [A], kind: "nuevo", status: "arreglado", text: { es: "Solo Alpha" } } ] };
const many = Array.from({ length: 100 }, (_, i) => ({ tid: id(i), name: `G${i}`, console: "Switch 1", items: [{ version: "2.0.4", date: "-", kind: "nuevo", status: "mejorado", text: "x" }] }));

test("each text travels once; the page has the names and none of the texts", { skip }, () => {
  const hist = historyByGame(HISTORY, "en"), d = workedData("en", hist), h = workedHtml("en", hist);
  assert.deepEqual(d.g[A].map(n => d.t[n]), ["2.0.6 · fix · being tested", "Two <i>games</i>", "2.0.4 (2026-12-20) · new · fixed", "Solo Alpha"]);
  assert.deepEqual(d.g[B], d.g[A].slice(0, 2));
  assert.ok(h.includes("Alpha") && !h.includes("Solo Alpha") && !h.includes("Two "));
  assert.equal(workedHtml("en", []), "");
  for (const l of ["es", "en", "pt"]) assert.ok(!workedHtml(l, hist).includes("undefined"));
});

// The section's own script, on a stand-in for the few parts of the page it uses
function page(hist, { hash = "", q = true, answer } = {}) {
  const html = workedHtml("en", hist), ids = {}, on = {}, asked = [];
  const el = tag => ({ tag, children: [], hidden: false, value: "", own: "", listeners: {}, parentNode: null, scrolled: 0, shown: false,
    appendChild(c) { this.children.push(c); c.parentNode = this; }, addEventListener(n, f) { this.listeners[n] = f; }, focus() { this.focused = true; }, scrollIntoView() { this.scrolled++; },
    get open() { return this.shown; }, set open(v) { if (v !== this.shown) { this.shown = v; if (this.listeners.toggle) this.listeners.toggle(); } },
    get textContent() { return this.own + this.children.map(c => c.textContent).join("|"); }, set textContent(v) { this.own = String(v); for (const c of this.children) c.parentNode = null; this.children = []; } });
  for (const i of ["ww", "wm", "w0"].concat(q ? ["q"] : [])) ids[i] = el(i);
  const location = { hash };
  vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1], { document: { getElementById: i => ids[i] || null, createElement: el, addEventListener: (n, f) => { on[n] = f; } }, location,
    addEventListener: (n, f) => { on[n] = f; }, fetch: async (u, o) => { asked.push(u); return answer(o); }, AbortController, setTimeout: () => 0, clearTimeout() {} });
  const games = () => ids.ww.children;
  return { ids, on, asked, games, names: () => games().map(d => d.children[0].children[0].textContent), search(v) { ids.q.value = v; ids.q.listeners.input(); }, go(h) { location.hash = h; on.hashchange(); }, text: i => games()[i].children[1].textContent };
}
const wait = () => new Promise(r => setTimeout(r, 5));
const good = hist => async () => new Response(JSON.stringify(workedData("en", hist)));

test("nothing is asked until a game is opened, and then once", { skip }, async () => {
  const hist = historyByGame(HISTORY, "en"), p = page(hist, { answer: good(hist) });
  await wait(); assert.deepEqual(p.asked, []); assert.deepEqual(p.names(), ["Alpha", "Zeta </script><b>"]);   // a name is text, never markup
  p.games()[0].open = true; assert.equal(p.text(0), "Loading…");
  await wait(); assert.deepEqual(p.asked, ["?lang=en&history=1"]);
  assert.equal(p.text(0), "2.0.6 · fix · being tested|Two <i>games</i>|2.0.4 (2026-12-20) · new · fixed|Solo Alpha");
  p.games()[1].open = true; p.games()[0].open = false; p.games()[0].open = true;
  await wait(); assert.equal(p.asked.length, 1); assert.ok(p.text(1).includes("Two <i>games</i>"));
});

test("when it cannot be loaded it says so, and it can be tried again", { skip }, async () => {
  const hist = historyByGame(HISTORY, "en"); let answer = async () => new Response("{}", { status: 503 });
  const p = page(hist, { answer: () => answer() }), body = () => p.games()[0].children[1];
  for (const bad of [answer, async () => { throw new TypeError("offline"); }, async () => new Response("<html>"), async () => new Response('{"t":[],"g":{}}')]) {
    answer = bad; p.games()[0].open = false; p.games()[0].open = true; await wait();
    assert.match(p.text(0), /could not be loaded.*Try again\|Each version's notes/); assert.match(body().children[1].children[1].href, /^https:\/\/github\.com\/3decker\/3decker-NX\/releases$/);
  }
});

test("Try again loads it", { skip }, async () => {
  const hist = historyByGame(HISTORY, "en"); let ok = false;
  const p = page(hist, { answer: async () => ok ? good(hist)() : new Response("", { status: 500 }) });
  p.games()[0].open = true; await wait(); ok = true;
  p.games()[0].children[1].children[1].children[0].listeners.click(); await wait();
  assert.ok(p.text(0).includes("Solo Alpha")); assert.equal(p.asked.length, 2);
});

test("a request that never ends is given up", { skip }, async () => {
  const hist = historyByGame(HISTORY, "en"); let signal;
  page(hist, { answer: o => { signal = o.signal; return new Promise(() => {}); } }).games()[0].open = true;
  assert.ok(signal instanceof AbortSignal);
});

test("the old links: at the start, from the table, and to a game that is not drawn", { skip }, async () => {
  const p = page(many, { hash: "#h-" + id(77), answer: good(many) });
  assert.equal(p.names()[0], "G77"); assert.equal(p.games()[0].open, true); assert.equal(p.games()[0].scrolled, 1); assert.equal(p.games()[0].id, "h-" + id(77));
  assert.equal(p.games().length, 13); await wait(); assert.ok(p.text(0).includes("improved"));
  p.go("#h-" + id(3)); assert.equal(p.games().find(d => d.id === "h-" + id(3)).open, true);
  p.search("g5"); assert.ok(!p.names().includes("G77"));
  const a = { closest: () => ({ getAttribute: () => "#h-" + id(77) }) };
  p.on.click({ target: a }); assert.equal(p.names()[0], "G77");   // the same link again: no hashchange
  p.on.click({ target: { closest: () => null } }); p.on.click({ target: {} });
  p.go("#h-0100FFFF00000000"); p.go("#new-2.0.4"); p.go("");
  assert.equal(p.names()[0], "G77");
});

test("the search box and Show more", { skip }, () => {
  const p = page(many, {});
  assert.equal(p.games().length, 12); p.ids.wm.listeners.click(); assert.equal(p.games().length, 72); assert.equal(p.games()[12].children[0].focused, true);
  p.search("g99"); assert.deepEqual(p.names(), ["G99"]); assert.equal(p.ids.wm.hidden, true);
  p.search(id(42).toLowerCase()); assert.deepEqual(p.names(), ["G42"]);
  p.search("nothing"); assert.equal(p.ids.w0.hidden, false);
  p.search(""); assert.equal(p.games().length, 12); assert.equal(p.ids.w0.hidden, true);
  const n = page(many, { q: false }); n.ids.wm.listeners.click(); assert.equal(n.games().length, 100);   // no reports, no search box: all at once
});

test("the Worker's answer: kept an hour; a failed one is not kept", { skip }, async () => {
  const realFetch = globalThis.fetch, realCaches = globalThis.caches, kept = new Map(), ctx = { waitUntil: p => p };
  globalThis.caches = { default: { match: async k => kept.get(k.url)?.clone(), put: async (k, r) => { kept.set(k.url, r); } } };
  try {
    globalThis.fetch = async () => new Response("no", { status: 500 });
    const bad = await workedAnswer(ctx, "es"); assert.equal(bad.status, 503); assert.equal(bad.headers.get("cache-control"), "no-store"); assert.equal(kept.size, 0);
    globalThis.fetch = async () => new Response(JSON.stringify(HISTORY));
    const ok = await workedAnswer(ctx, "es"); assert.equal(ok.headers.get("cache-control"), "public, max-age=3600"); assert.ok((await ok.json()).t.includes("Dos <i>juegos</i>"));
    globalThis.fetch = async () => { throw new Error("asked again"); };
    assert.equal((await workedAnswer(ctx, "es")).status, 200); assert.equal((await workedAnswer(ctx, "pt")).status, 503);
  } finally { globalThis.fetch = realFetch; globalThis.caches = realCaches; }
});

test("the page: /compat?history=1 answers the texts, and the page's links have their game", { skip: skip || !existsSync(new URL("./compat.js", import.meta.url)) }, async () => {
  const { compatPage, compatHtml, buildTable } = await import("./compat.js");
  const rows = buildTable([{ name: "Alpha", tid: A, cat: "works", gpu: "", rating: 5, fps: 60, app: "2.0.4", elsewhere: "" }]);
  const h = compatHtml("es", rows, false, historyByGame(HISTORY, "es"));
  assert.ok(h.includes(`href="#h-${A}"`) && h.includes('id="ww"') && !h.includes("Solo Alpha"));
  const realFetch = globalThis.fetch, realCaches = globalThis.caches;
  globalThis.caches = { default: { match: async () => undefined, put: async () => {} } }; globalThis.fetch = async () => new Response(JSON.stringify(HISTORY));
  try { const r = await compatPage(new Request("https://x/compat?lang=es&history=1"), {}, { waitUntil() {} }, "es"); assert.match(r.headers.get("content-type"), /json/); assert.ok((await r.json()).g[A]); }
  finally { globalThis.fetch = realFetch; globalThis.caches = realCaches; }
});
