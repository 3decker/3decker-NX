// node --test games.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
import { gameList, gamesHtml, addedText, newer, tsv, fetchGames } from "./games.js";

const HEAD = "# list\nid\tconsole\tname\tversions\tstatus\twhy\tadded\n", A = "0100AAAA00010000", B = "0400BBBB00020000", C = "0100CCCC00030000", D = "0100DDDD00040000";
const GAMES = HEAD + `${A}\tSwitch 1\tOld Game\t1.0.0\ttested\tteam\t1.4.0-\n${B}\tSwitch 2\tZeta </script><b>\tv0\tuntested\treadme\t2.0.4\n${C}\tSwitch 1\tAlpha\t1.0.0\tprofile\t\t2.0.4\n${D}\tSwitch 1\tTen\t1.0.0\tprofile\t\t2.0.10\n`;
const PLAYERS = `# players\nid\tconsole\tname\tworks\tproblems\tfails\n${C}\tSwitch 1\tAlpha\t2\t1\t0\n`;
const row = (tid, works, bad) => ({ tid, n: works + bad, cats: { works, crash: bad } });

test("games by version, newest first, with what is known of each", () => {
  const l = gameList(GAMES, PLAYERS, []);
  assert.equal(l.known, true);
  assert.deepEqual(l.games.map(g => [g.id, g.added, g.state, g.s2]), [[D, "2.0.10", "u", false], [C, "2.0.4", "m", false], [B, "2.0.4", "u", true], [A, "1.4.0-", "t", false]]);
  assert.ok(newer("1.4.0-", "1.4.1") > 0); assert.ok(newer("2.0.10", "2.0.4") < 0);
});

test("a newer report on the page counts, a crash too: somebody tried it", () => {
  const l = gameList(GAMES, PLAYERS, [row(B, 0, 1), row(D, 1, 0), row(C, 1, 0)]);
  const s = Object.fromEntries(l.games.map(g => [g.id, g.state]));
  assert.deepEqual(s, { [A]: "t", [B]: "i", [C]: "m", [D]: "w" });   // C: community.tsv saw more reports than the page
});

test("without the reports nothing is called not tested", () => {
  const l = gameList(GAMES, "", null);
  assert.equal(l.known, false);
  assert.deepEqual(l.games.map(g => g.state), ["", "", "", "t"]);
  const h = gamesHtml("en", l);
  assert.ok(!h.includes('id="gu"') && !h.includes("neither we"));
});

test("a list without versions shows nothing", () => {
  assert.equal(gameList("# x\nid\tconsole\tname\n" + A + "\tSwitch 1\tOld\n", PLAYERS, []), null);
  assert.equal(gameList("<html>404</html>", PLAYERS, []), null);
  assert.equal(gameList(HEAD + `${A}\tSwitch 1\tOld\t1\ttested\tteam\t?\n`, PLAYERS, []), null);   // no version known: left out, not guessed
  assert.equal(gamesHtml("es", null), "");
});

test("the words, in the page's three languages", () => {
  assert.equal(addedText("es", "2.0.4"), "Añadido en la 2.0.4"); assert.equal(addedText("en", "1.4.0-"), "Added in 1.4.0 or earlier");
  assert.equal(addedText("pt", "1.4.0-"), "Adicionado na 1.4.0 ou antes"); assert.equal(addedText("fr", "2.0.4"), "Added in 2.0.4");
  for (const l of ["es", "en", "pt"]) { const h = gamesHtml(l, gameList(GAMES, PLAYERS, [])); assert.ok(!h.includes("undefined")); assert.ok(h.includes('<option value="0" selected>2.0.10 (1)')); }
});

// The page's own script, on a stand-in for the few parts of the page it uses
function page(html, hash = "") {
  const ids = {}, on = {};
  const el = tag => ({ tag, children: [], style: {}, value: "", checked: false, hidden: false, own: "", listeners: {}, appendChild(c) { this.children.push(c); }, addEventListener(n, f) { this.listeners[n] = f; }, focus() {}, scrollIntoView() {},
    get textContent() { return this.own + this.children.map(c => c.textContent).join("|"); }, set textContent(v) { this.own = String(v); this.children = []; } });
  for (const i of ["q", "gv", "gu", "gl", "gn", "gm", "g0", "new"]) if (i === "q" || html.includes(`id="${i}"`)) ids[i] = el(i);
  ids.gv.value = "0";
  const js = html.match(/<script>([\s\S]*?)<\/script>/)[1];
  vm.runInNewContext(js, { document: { getElementById: i => ids[i] || null, createElement: el }, location: { hash }, addEventListener: (n, f) => { on[n] = f; } });
  return { ids, on, names: () => ids.gl.children.map(li => li.children[0].children[0].textContent) };
}

test("the page: the newest version first, a search looks in all of them, only the not tested ones", () => {
  const p = page(gamesHtml("en", gameList(GAMES, PLAYERS, [])));
  assert.deepEqual(p.names(), ["Ten"]); assert.equal(p.ids.gn.textContent, "1 game");
  p.ids.q.value = "old"; p.ids.q.listeners.input();
  assert.deepEqual(p.names(), ["Old Game"]);
  p.ids.q.value = "nothing"; p.ids.q.listeners.input();
  assert.equal(p.ids.g0.hidden, false);
  p.ids.q.value = ""; p.ids.q.listeners.input();
  assert.deepEqual(p.names(), ["Ten"]);
  p.ids.gv.value = "1"; p.ids.gv.listeners.change();
  assert.deepEqual(p.names(), ["Alpha", "Zeta </script><b>"]);   // a name is text, never markup
  p.ids.gu.checked = true; p.ids.gu.listeners.change();
  assert.deepEqual(p.names(), ["Zeta </script><b>"]);
});

test("the page: its links, and Show more", () => {
  const html = gamesHtml("en", gameList(GAMES, PLAYERS, []));
  assert.equal(page(html, "#new-2.0.4").names().length, 2);
  assert.deepEqual(page(html, "#new-2.0.4-untested").names(), ["Zeta </script><b>"]);
  assert.equal(page(html, "#new-untested").names().length, 2);
  assert.deepEqual(page(html, "#new-9.9.9").names(), ["Ten"]);
  const many = HEAD + Array.from({ length: 30 }, (_, i) => `0100${String(i).padStart(12, "0")}\tSwitch 1\tG${i}\t1\tprofile\t\t2.0.4`).join("\n");
  const p = page(gamesHtml("en", gameList(many, PLAYERS, [])));
  assert.equal(p.names().length, 12); assert.equal(p.ids.gm.hidden, false);
  p.ids.gm.listeners.click();
  assert.equal(p.names().length, 30); assert.equal(p.ids.gm.hidden, true);
});

test("the two files: the list is needed, the reports are not", async () => {
  const real = globalThis.fetch, answer = bad => async u => new Response(u.includes("games.tsv") ? GAMES : PLAYERS, { status: u.includes(bad) ? 404 : 200 });
  try {
    globalThis.fetch = answer("community.tsv"); assert.deepEqual(await fetchGames(), { games: GAMES, community: "" });
    globalThis.fetch = answer("games.tsv"); await assert.rejects(fetchGames(), /games\.tsv 404/);
  } finally { globalThis.fetch = real; }
});

test("the app's own list has a version for every game", () => {
  const f = n => new URL("../../../android/app/src/main/assets/3decker-nx/" + n, import.meta.url);
  let games, players;
  try { games = readFileSync(f("games.tsv"), "utf8"); players = readFileSync(f("community.tsv"), "utf8"); } catch { return; }   // beside worker.js the app is not here
  const l = gameList(games, players, []);
  assert.equal(l.games.length, tsv(games).length);
  assert.ok(gamesHtml("es", l).length < 90000);   // light on a phone
});
