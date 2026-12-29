// "What was worked on in each game", on /compat: the page carries only the names, and the texts (nine tenths of its weight) come from
// /compat?lang=<es|en|pt>&history=1 the first time a game is opened, once a visit. When they cannot be loaded the game says so, with a button to try
// again and the link to the notes of each version. The links #h-<title ID> open that game.

import { historyByGame, fetchHistory, kindName, statusName } from "./history.js";

const NOTES = "https://github.com/3decker/3decker-NX/releases";

const T = {
  es: {
    h: "Lo que se ha trabajado en cada juego", sub: "Lo mismo que muestra la página del juego en la app, de las notas de cada versión. «En prueba»: aún no se probó en un teléfono; si lo pruebas, repórtalo.",
    one: "1 cambio", many: "{n} cambios", more: "Ver más", none: "Ningún juego con ese nombre.", wait: "Cargando…",
    bad: "No se pudo cargar ahora mismo. En la app está lo mismo, en la página del juego.", again: "Probar otra vez", notes: "Notas de cada versión", js: "Para verlo aquí hace falta JavaScript. En la app está lo mismo, en la página del juego.",
  },
  en: {
    h: "What was worked on in each game", sub: "The same the game's page shows in the app, from each version's notes. “Being tested”: not tried on a phone yet; if you try it, report it.",
    one: "1 change", many: "{n} changes", more: "Show more", none: "No game with that name.", wait: "Loading…",
    bad: "It could not be loaded right now. The app has the same, on the game's page.", again: "Try again", notes: "Each version's notes", js: "Seeing it here needs JavaScript. The app has the same, on the game's page.",
  },
  pt: {
    h: "O que foi trabalhado em cada jogo", sub: "O mesmo que a página do jogo mostra no app, das notas de cada versão. «Em teste»: ainda não testado num celular; se testar, envie um relatório.",
    one: "1 mudança", many: "{n} mudanças", more: "Ver mais", none: "Nenhum jogo com esse nome.", wait: "Carregando…",
    bad: "Não foi possível carregar agora. No app está o mesmo, na página do jogo.", again: "Tentar de novo", notes: "Notas de cada versão", js: "Para ver aqui é preciso JavaScript. No app está o mesmo, na página do jogo.",
  },
};

const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// historyByGame()'s games -> { t: [texts and headings, each once], g: { title ID: [heading, text, heading, text…] } }, numbers of t; newest first
export function workedData(lang, hist) {
  const t = [], at = new Map(), g = {};
  const n = s => { if (!at.has(s)) { at.set(s, t.length); t.push(s); } return at.get(s); };
  for (const h of hist) g[h.tid] = h.items.flatMap(i => [n(`${i.version}${i.date && i.date !== "-" ? ` (${i.date})` : ""} · ${kindName(lang, i.kind)} · ${statusName(lang, i.status)}`), n(i.text)]);
  return { t, g };
}

// The section, with its style and script; "" without a history. It answers the page's search box (#q)
export function workedHtml(lang, hist) {
  if (!hist.length) return "";
  const t = T[lang] || T.en;
  const data = { g: hist.map(h => [h.tid, h.name, h.console === "Switch 2" ? 2 : 1, h.items.length, h.items[0].version]), u: `?lang=${encodeURIComponent(lang)}&history=1`, l: NOTES,
    one: t.one, many: t.many, wait: t.wait, bad: t.bad, again: t.again, notes: t.notes };
  return `
<style>#ww summary{padding:10px 0}#ww details{padding:0}#ww button,#wm{font:inherit;min-height:44px;padding:0 14px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--fg);cursor:pointer}#wm{width:100%;margin-top:10px}#ww p a{display:inline-block;padding:10px 0;margin-left:14px}</style>
<h2>${esc(t.h)}</h2><p class="sub">${esc(t.sub)}</p>
<div id="ww"></div><button type="button" id="wm" hidden>${esc(t.more)}</button><p class="note" id="w0" hidden>${esc(t.none)}</p>
<noscript><p class="note">${esc(t.js)} <a href="${NOTES}">${esc(t.notes)}</a></p></noscript>
<script>(function(){var D=${JSON.stringify(data).replace(/</g, "\\u003c")},$=function(i){return document.getElementById(i)},q=$("q"),max=12,first="",E={},P=null;
function el(n,x){var e=document.createElement(n);if(x)e.textContent=x;return e}
function get(){if(!P){var c=new AbortController(),w=setTimeout(function(){c.abort()},20000);P=fetch(D.u,{signal:c.signal}).then(function(r){if(!r.ok)throw new Error(r.status);return r.json()});P.then(function(){clearTimeout(w)},function(){clearTimeout(w);P=null})}return P}
function fill(d,id){if(d.busy||d.done)return;d.busy=true;var b=d.children[1];b.textContent="";b.appendChild(el("p",D.wait));
get().then(function(r){var a=r.g[id],u=el("ul"),i,li;if(!a)throw new Error(id);for(i=0;i<a.length;i+=2){li=el("li");li.appendChild(el("small",r.t[a[i]]));li.appendChild(el("div",r.t[a[i+1]]));u.appendChild(li)}b.textContent="";b.appendChild(u);d.done=true})
.catch(function(){var p=el("p",D.bad),k=el("button",D.again),l=el("a",D.notes),z=el("p");p.className="note";k.type="button";k.addEventListener("click",function(){fill(d,id)});l.href=D.l;z.appendChild(k);z.appendChild(l);b.textContent="";b.appendChild(p);b.appendChild(z)}).then(function(){d.busy=false})}
function row(g){var d=E[g[0]],s;if(d)return d;d=E[g[0]]=el("details");d.id="h-"+g[0];s=el("summary");s.appendChild(el("b",g[1]));s.appendChild(el("small"," Switch "+g[2]+" · "+(g[3]===1?D.one:D.many.replace("{n}",g[3]))+" · "+g[4]));d.appendChild(s);d.appendChild(el("div"));d.addEventListener("toggle",function(){if(d.open)fill(d,g[0])});return d}
function draw(){var s=q?q.value.trim().toLowerCase():"",l=D.g.filter(function(g){return g[0]!==first&&(!s||(g[1]+" "+g[0]).toLowerCase().indexOf(s)>=0)}),top=D.g.filter(function(g){return g[0]===first}),box=$("ww");
box.textContent="";top.concat(l.slice(0,max)).forEach(function(g){box.appendChild(row(g))});$("wm").hidden=l.length<=max;$("w0").hidden=top.length+l.length>0}
function show(h){var m=/^#h-([0-9A-F]{16})$/i.exec(h),id=m&&m[1].toUpperCase();if(!id||!D.g.some(function(g){return g[0]===id}))return;if(!E[id]||!E[id].parentNode){first=id;draw()}E[id].open=true;E[id].scrollIntoView()}
if(q)q.addEventListener("input",function(){first="";max=12;draw()});
$("wm").addEventListener("click",function(){var n=$("ww").children.length;max+=q?60:D.g.length;draw();var e=$("ww").children[n];if(e)e.children[0].focus({preventScroll:true})});
addEventListener("hashchange",function(){show(location.hash)});
document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest('a[href^="#h-"]');if(a)show(a.getAttribute("href"))});
draw();show(location.hash)})()</script>`;
}

// GET /compat?history=1: the texts, kept an hour like the page; an answer that failed is not kept
export async function workedAnswer(ctx, lang) {
  const cache = caches.default, key = new Request(`https://compat.cache/v5/history/${lang}`);
  const hit = await cache.match(key);
  if (hit) return hit;
  let data;
  try { data = workedData(lang, historyByGame(await fetchHistory(), lang)); } catch (e) { return new Response("{}", { status: 503, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } }); }
  const res = new Response(JSON.stringify(data), { headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "public, max-age=3600" } });
  ctx.waitUntil(cache.put(key, res.clone()));
  return res;
}
