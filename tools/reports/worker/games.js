// The games by the version that added them, on /compat: "New in 2.0.4" and "Not tested yet", so whoever wants to test a version sees what is new in it.
// Read from the public repository's main branch, as history.js does (a release pushes it there with the code): games.tsv, whose "added" column is made by
// tools/compat/added.py in 3decker-NX, and community.tsv, what players had reported at that release. The newer reports are the page's own rows.
// Nothing is guessed: a games.tsv without that column (before 2.0.6) shows no list, "1.4.0-" is "1.4.0 or earlier", and when no report can be read
// nothing is called not tested. The list travels as one small table and the phone draws only the rows it shows.

const RAW = "https://raw.githubusercontent.com/3decker/3decker-NX/main/android/app/src/main/assets/3decker-nx/";
export const FIRST = "1.4.0-";   // 1.4.0 or earlier

const T = {
  es: {
    h: "Juegos nuevos en cada versión", sub: "Elige una versión para ver qué juegos añadió. «Sin probar»: ni nosotros ni ningún jugador ha contado aún cómo va; si lo pruebas, repórtalo.",
    ver: "Añadidos en", all: "Todas las versiones", first: "1.4.0 o antes", only: "Solo los que nadie ha probado", more: "Ver más", none: "Ningún juego con ese filtro.",
    one: "1 juego", many: "{n} juegos", added: v => `Añadido en la ${v}`, reports: "Lo que cuentan los jugadores",
    u: "Sin probar", t: "Probado por nosotros", w: "Funciona", m: "Funciona con problemas", i: "Problemas",
  },
  en: {
    h: "New games in each version", sub: "Choose a version to see the games it added. “Not tested”: neither we nor any player has said how it runs yet; if you try it, report it.",
    ver: "Added in", all: "Every version", first: "1.4.0 or earlier", only: "Only the ones nobody has tested", more: "Show more", none: "No game with that filter.",
    one: "1 game", many: "{n} games", added: v => `Added in ${v}`, reports: "What players report",
    u: "Not tested", t: "Tested by us", w: "Works", m: "Works with issues", i: "Issues",
  },
  pt: {
    h: "Jogos novos em cada versão", sub: "Escolha uma versão para ver os jogos que ela trouxe. «Não testado»: nem nós nem nenhum jogador contou ainda como roda; se testar, envie um relatório.",
    ver: "Adicionados na", all: "Todas as versões", first: "1.4.0 ou antes", only: "Só os que ninguém testou", more: "Ver mais", none: "Nenhum jogo com esse filtro.",
    one: "1 jogo", many: "{n} jogos", added: v => `Adicionado na ${v}`, reports: "O que contam os jogadores",
    u: "Não testado", t: "Testado por nós", w: "Funciona", m: "Funciona com problemas", i: "Problemas",
  },
};

const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const nums = v => v === FIRST ? [0] : v.split(".").map(Number);
export function newer(a, b) { const x = nums(a), y = nums(b); for (let i = 0; i < 3; i++) { const d = (y[i] || 0) - (x[i] || 0); if (d) return d; } return 0; }

export function tsv(text) {
  const lines = String(text || "").split(/\r?\n/).filter(l => l && !l.startsWith("#")).map(l => l.split("\t"));
  const cols = lines.shift() || [];
  return lines.map(c => Object.fromEntries(cols.map((k, i) => [k, c[i] || ""])));
}

const verdict = (good, bad) => good ? bad ? "m" : "w" : bad ? "i" : "";

// games.tsv, community.tsv ("" when it could not be read) and the page's rows (null when they could not) ->
// { games: [{ id, name, s2, added, state }] by version, newest first, then by name; known: whether "not tested" can be said } or null without versions
export function gameList(gamesText, communityText, rows) {
  const ours = tsv(gamesText).filter(g => /^[0-9A-F]{16}$/.test(g.id) && (g.added === FIRST || /^\d+\.\d+\.\d+$/.test(g.added || "")));
  if (!ours.length) return null;
  const said = new Map();   // title ID -> { n, state }: of the two counts, the one that saw more reports
  const put = (id, good, bad) => { const n = good + bad; if (n && n > (said.get(id) || { n: 0 }).n) said.set(id, { n, state: verdict(good, bad) }); };
  const players = tsv(communityText);
  for (const c of players) put(c.id, Number(c.works) || 0, (Number(c.problems) || 0) + (Number(c.fails) || 0));
  for (const r of rows || []) put(r.tid, r.cats.works || 0, r.n - (r.cats.works || 0));
  const known = players.length > 0;   // the page's rows alone may lack reports (gap)
  const games = ours.map(g => ({ id: g.id, name: g.name, s2: g.console === "Switch 2", added: g.added, state: (said.get(g.id) || {}).state || (g.status === "tested" ? "t" : known ? "u" : "") }));
  return { known, games: games.sort((a, b) => newer(a.added, b.added) || a.name.localeCompare(b.name)) };
}

export function addedText(lang, version) { const t = T[lang] || T.en; return t.added(version === FIRST ? t.first : version); }

// The section, with its style and script, and the heading of the table of reports after it; "" without a list. It answers the page's search box (#q) and #new, #new-2.0.4, #new-untested, #new-2.0.4-untested
export function gamesHtml(lang, list, reports = true) {
  if (!list) return "";
  const t = T[lang] || T.en, versions = [], count = new Map();
  for (const g of list.games) { if (!count.has(g.added)) versions.push(g.added); count.set(g.added, (count.get(g.added) || 0) + 1); }
  const data = { v: versions, s: { u: t.u, t: t.t, w: t.w, m: t.m, i: t.i }, a: versions.map(v => addedText(lang, v)), one: t.one, many: t.many,
    g: list.games.map(g => [g.name, g.id, g.s2 ? 2 : 1, versions.indexOf(g.added), g.state]) };
  return `
<style>.new{margin:4px 0 20px}.pick{display:flex;flex-wrap:wrap;gap:6px 18px;align-items:center;margin:10px 0}.pick label{display:flex;gap:8px;align-items:center;min-height:44px}
.pick select{font:inherit;min-height:44px;max-width:100%;padding:0 10px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--fg)}.pick input{width:22px;height:22px;margin:0;flex:none}
#gl{list-style:none;margin:0;padding:0}#gl li{display:flex;gap:10px;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--line)}#gl span:first-child{min-width:0;overflow-wrap:anywhere}#gl small{display:block}
#gm{font:inherit;width:100%;min-height:44px;margin-top:10px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--fg);cursor:pointer}</style>
<section class="new" id="new"><h2>${esc(t.h)}</h2>${list.known ? `<p class="sub">${esc(t.sub)}</p>` : ""}
<div class="pick"><label>${esc(t.ver)} <select id="gv"><option value="">${esc(t.all)} (${list.games.length})</option>${versions.map((v, i) => `<option value="${i}"${i ? "" : " selected"}>${esc(v === FIRST ? t.first : v)} (${count.get(v)})</option>`).join("")}</select></label>
${list.known ? `<label><input type="checkbox" id="gu"> ${esc(t.only)}</label>` : ""}</div>
<p class="sum" id="gn" aria-live="polite"></p><ul id="gl"></ul><button type="button" id="gm" hidden>${esc(t.more)}</button><p class="note" id="g0" hidden>${esc(t.none)}</p></section>
<script>(function(){var D=${JSON.stringify(data).replace(/</g, "\\u003c")},C={u:"#57606a",t:"#1f6feb",w:"#2ea043",m:"#d29922",i:"#da3633"},$=function(i){return document.getElementById(i)},max=12,chose=false,q=$("q"),v=$("gv"),u=$("gu"),N={};D.g.forEach(function(g){N[g[0]]=(N[g[0]]||0)+1});
function el(n,x){var e=document.createElement(n);if(x)e.textContent=x;return e}
function draw(){var s=q?q.value.trim().toLowerCase():"",l=D.g.filter(function(g){return(v.value===""||g[3]==v.value)&&(!u||!u.checked||g[4]==="u")&&(!s||(g[0]+" "+g[1]).toLowerCase().indexOf(s)>=0)}),box=$("gl");
box.textContent="";l.slice(0,max).forEach(function(g){var li=el("li"),a=el("span"),c;a.appendChild(el("b",g[0]));a.appendChild(el("small","Switch "+g[2]+" · "+(N[g[0]]>1?g[1]+" · ":"")+D.a[g[3]]));li.appendChild(a);if(g[4]){c=el("span",D.s[g[4]]);c.className="st";c.style.background=C[g[4]];li.appendChild(c)}box.appendChild(li)});
$("gn").textContent=l.length===1?D.one:D.many.replace("{n}",l.length);$("gm").hidden=l.length<=max;$("g0").hidden=l.length>0}
function again(){max=12;draw()}
function hash(){var m=/^#new(?:-(\\d+\\.\\d+\\.\\d+))?(-untested)?$/.exec(location.hash);if(!m)return;var i=m[1]?D.v.indexOf(m[1]):-1;v.value=i>=0?String(i):m[1]?"0":m[2]?"":"0";chose=true;if(u)u.checked=!!m[2];again();$("new").scrollIntoView()}
v.addEventListener("change",function(){chose=true;again()});if(u)u.addEventListener("change",again);
if(q)q.addEventListener("input",function(){if(!chose)v.value=q.value.trim()?"":"0";again()});
$("gm").addEventListener("click",function(){var n=max;max+=60;draw();var e=$("gl").children[n];if(e){e.tabIndex=-1;e.focus({preventScroll:true})}});
addEventListener("hashchange",hash);draw();hash()})()</script>${reports ? `
<h2>${esc(t.reports)}</h2>` : ""}`;
}

async function text(name) {
  const r = await fetch(RAW + name, { cf: { cacheTtl: 3600, cacheEverything: true }, headers: { "User-Agent": "3decker-NX-reports-worker" } });
  if (!r.ok) throw new Error(`${name} ${r.status}`);
  return r.text();
}

// { games, community }: the two files' text; without community.tsv the list says nothing of what is not tested
export async function fetchGames() {
  const [g, c] = await Promise.allSettled([text("games.tsv"), text("community.tsv")]);
  if (g.status !== "fulfilled") throw g.reason;
  return { games: g.value, community: c.status === "fulfilled" ? c.value : "" };
}
