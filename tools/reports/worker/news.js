// What the app looks for on a phone's own reports (GET /followup, POST /followup/check, worker.js): a question from the developer, the answer to a question the player
// asked, and, for apps from 1.8.0 on, news about a report. Goes beside worker.js in 3decker-NX-reports/worker (written in 3decker-NX's tools/reports/worker).
//
// What an issue's labels mean to the player's app; the text is always the owner's newest own comment (askdev.js newestOwn):
//   pregunta (Ask the developer)     open or closed   kind "question": the answer to the player's question
//   necesita-info                    open             kind "report":   something is asked about the report
//   aviso                            open or closed   kind "news":     something to tell, nothing to answer ("fixed in 1.8.0"); never on a report labeled works
// An issue with two of them gives the first in this order. News go only to an app that says it can show them ({r, news: 1}): an older one would title them as a question,
// so it gets exactly what it got before.
//
// How it is read: the labelled issues as one list (LISTS, at most 9 pages), kept FRESH_MS, and the comments only of the phone's own reports that are in it. Before, each of the
// up to 30 reports of a phone took its own call to GitHub, over the free plan's 50 calls a request. Kept in this copy of the Worker's memory and in Cloudflare's cache; where the
// cache keeps nothing, a check still takes at most BUDGET calls. No KV: its writes are the reports'.
// GitHub not answering: the last list (up to KEEP_MS old) is used; with none, or when a comment could not be read and there is nothing else to show, the answer is null and the
// route says 503: the app then shows nothing and asks again at its next start, instead of taking it for "nothing new".

import { asksFor, newestOwn, ASK_LABEL, QUESTION_LABEL } from "./askdev.js";

export const NEWS_LABEL = "aviso";
export const FRESH_MS = 5 * 60 * 1000, KEEP_MS = 24 * 3600 * 1000, RETRY_MS = 60 * 1000, COMMENT_MS = 3600 * 1000;
export const BUDGET = 46;   // of the 50 calls (GitHub and cache) a request may make
const NEWS_DAYS = 60;       // an issue nobody touched for longer has no news
const LISTS = [
  { label: QUESTION_LABEL, state: "all", pages: 2 },
  { label: ASK_LABEL, state: "open", pages: 4 },
  { label: NEWS_LABEL, state: "all", pages: 3, days: NEWS_DAYS },
];
const LIST_KEY = "https://followup.cache/list2";
const mem = { list: null, retry: 0, texts: new Map() };   // values only, never a promise of another request

const names = i => (i.labels || []).map(l => typeof l === "string" ? l : l.name);

// Whether the issue carries news for the player who sent it
export function newsFor(issue) {
  if (!issue || issue.pull_request) return false;
  const l = names(issue);
  return l.includes(NEWS_LABEL) && !l.includes("works") && !l.includes(QUESTION_LABEL);
}

// {at, items: {<number>: [ask ("question", "report" or ""), news (0 or 1), updated_at, title]}}, or a throw when GitHub did not give all of it
async function readList(env, repo, h, now) {
  const items = {};
  await Promise.all(LISTS.map(async w => {
    const since = w.days ? "&since=" + new Date(now - w.days * 864e5).toISOString().slice(0, 10) + "T00:00:00Z" : "";
    for (let p = 1; p <= w.pages; p++) {
      const r = await h.ghGet(env, `https://api.github.com/repos/${repo}/issues?labels=${w.label}&state=${w.state}&sort=updated&direction=desc&per_page=100&page=${p}${since}`);
      if (!r.ok) throw new Error("GitHub " + r.status);
      const got = await r.json();
      if (!Array.isArray(got)) throw new Error("not a list");
      for (const i of got) {
        const ask = asksFor(i) || "", news = newsFor(i) ? 1 : 0;
        if (ask || news) items[i.number] = [ask, news, String(i.updated_at || ""), String(i.title || "").slice(0, 200)];
      }
      if (got.length < 100) break;
    }
  }));
  return { at: now, items };
}

function cacheOf() { return typeof caches !== "undefined" ? caches.default : null; }
const kept = (o, ms) => new Response(JSON.stringify(o), { headers: { "Content-Type": "application/json", "Cache-Control": `public, max-age=${ms / 1000}` } });

// The list, its calls taken from use.left; null when GitHub does not answer and none is kept
async function labelled(env, ctx, repo, h, use, now) {
  if (mem.list && now - mem.list.at < FRESH_MS) return mem.list;
  const cache = cacheOf();
  if (cache) {
    use.left--;
    const hit = await cache.match(new Request(LIST_KEY)).catch(() => undefined), o = hit ? await hit.json().catch(() => null) : null;
    if (o && o.items && (!mem.list || o.at > mem.list.at)) mem.list = o;
    if (mem.list && now - mem.list.at < FRESH_MS) return mem.list;
  }
  const old = mem.list && now - mem.list.at < KEEP_MS ? mem.list : null;
  if (now < mem.retry) return old;   // it failed a moment ago
  use.left -= LISTS.reduce((n, w) => n + w.pages, 0) + 1;
  try { mem.list = await readList(env, repo, h, now); }
  catch { mem.retry = now + RETRY_MS; return old; }
  mem.retry = 0;
  if (cache) ctx.waitUntil(cache.put(new Request(LIST_KEY), kept(mem.list, KEEP_MS)).catch(() => null));
  return mem.list;
}

// The owner's newest own comment {id, text, at} on issue n as it was at u; null: none; undefined: GitHub did not say
async function textOf(env, ctx, repo, h, use, n, u, now) {
  const key = n + "|" + u, was = mem.texts.get(key);
  if (was && now - was.at < COMMENT_MS) return was.c;
  const cache = cacheOf(), at = new Request(`https://followup.cache/text/${n}/${encodeURIComponent(u)}`);
  const keep = c => { mem.texts.delete(key); mem.texts.set(key, { at: now, c }); while (mem.texts.size > 300) mem.texts.delete(mem.texts.keys().next().value); return c; };
  if (cache) {
    use.left--;
    const hit = await cache.match(at).catch(() => undefined), o = hit ? await hit.json().catch(() => null) : null;
    if (o) return keep(o.c);
  }
  use.left -= cache ? 2 : 1;
  const r = await h.ghGet(env, `https://api.github.com/repos/${repo}/issues/${n}/comments?per_page=100`).catch(() => null);
  const list = r && r.ok ? await r.json().catch(() => null) : null;
  if (!Array.isArray(list)) return undefined;
  const c = newestOwn(list);
  if (cache) ctx.waitUntil(cache.put(at, kept({ c }, COMMENT_MS)).catch(() => null));
  return keep(c);
}

// What the app shows for these report numbers (their keys checked by worker.js), newest report first: [{n, id, title, text, at, kind}]; null: not known now
export async function asksOf(env, ctx, repo, numbers, news, h, now = Date.now()) {
  if (!numbers.length) return [];
  const use = { left: BUDGET }, list = await labelled(env, ctx, repo, h, use, now);
  if (!list) return null;
  const out = [];
  let missed = 0;
  for (const n of [...new Set(numbers)].sort((a, b) => b - a)) {
    const i = Object.prototype.hasOwnProperty.call(list.items, n) ? list.items[n] : null;
    const kind = i ? i[0] || (news && i[1] ? "news" : "") : "";
    if (!kind) continue;
    if (use.left < 3 || missed > 1) { missed++; break; }   // the rest at the next check: what was read now is kept
    const c = await textOf(env, ctx, repo, h, use, n, i[2], now);
    if (c === undefined) { missed++; continue; }
    if (c) out.push({ n, id: c.id, title: i[3], text: c.text.slice(0, kind === "question" ? 4000 : 2000), at: c.at, kind });
  }
  return !out.length && missed ? null : out;
}

// After a player's answer: the labels changed, so the next check reads them again
export async function forgetList() {
  if (mem.list) mem.list.at = Math.min(mem.list.at, Date.now() - FRESH_MS);
  const cache = cacheOf();
  if (cache) await cache.delete(new Request(LIST_KEY)).catch(() => null);
}

// For the tests: a new copy of the Worker
export function freshCopy() { mem.list = null; mem.retry = 0; mem.texts.clear(); }
