// POST /request and GET /request/count (app 1.6.4+): "Request this game". A player added a game that has no profile in the app (Switch 1 or Switch 2); the app
// sends its name, title ID, version and console, the app's version, the phone's model and its GPU, with no account. One issue per title ID, labeled
// pedido-juego: the first request opens it, each later one from another phone adds a comment and raises the count in its title ("· 3 jugadores"), so the
// owner sorts the most asked games. GET /request/count?id=<title ID> answers {id, count} (0 when nobody asked), which the app shows as "Already requested by
// N players". Goes beside worker.js in 3decker-NX-reports/worker (written in 3decker-NX's tools/reports/worker; see README.md there).
//
// Body: JSON {kind: "game_request", title_id, name, version, build, console, app, device, gpu} (build: the build ID of the player's copy, app 1.8.1+, only
// when the app knows it), header X-3decker-NX: 1. Nothing else is taken: no path, file name
// tag or game data (the app cleans the name; this checks it again). A phone is counted once per game: its address is kept only as an HMAC (KV, a year).
// KV (LIMITS, optional): req:id:<title ID> = {n: issue number, count}; req:seen:<title ID>:<hash> = 1. Without it there, the issue is found in the list of
// the issues labeled pedido-juego (one read of GitHub's list for every title ID, kept 5 minutes; not its search, whose 30 a minute a few made-up IDs used up)
// and its count read from its title.

import { readJson } from "./otheremu.js";

export const LABEL = "pedido-juego";
export const CONSOLES = ["Switch 1", "Switch 2"];
export const TITLE = "[Pedido de juego] ";
const ID = /^0[14]00[0-9A-F]{12}$/;
const YEAR = 31536000;

function line(s, max) { return String(s ?? "").replace(/[\u0000-\u001f\u007f]+/g, " ").replace(/\s+/g, " ").trim().slice(0, max); }

// A request's fields checked: {id, name, version, build, console, app, device, gpu} or {error, status}
export function validate(d) {
  if (!d || typeof d !== "object") return { error: "bad json", status: 400 };
  if (d.kind !== "game_request") return { error: "bad kind", status: 400 };
  const id = String(d.title_id || "").toUpperCase();
  if (!ID.test(id)) return { error: "bad title id", status: 400 };
  const cons = String(d.console || "");
  if (!CONSOLES.includes(cons)) return { error: "bad console", status: 400 };
  if ((cons === "Switch 2") !== id.startsWith("04")) return { error: "bad console", status: 400 };
  // the name a second time: no tag ([...] / {...}), no extension, never a path or a document address
  const raw = String(d.name || "");
  if (/(?:content|file):\/\/|(?:^|\s)\/(?:storage|sdcard|data|mnt)\/|\b[a-z]:[\\/]/i.test(raw)) return { error: "bad name", status: 400 };
  const name = line(raw.replace(/\[[^\]]*\]|\{[^}]*\}/g, " ").replace(/\.(nsp|xci|nup|nsz|xcz)$/i, ""), 120);
  const version = line(d.version, 40).replace(/[^0-9A-Za-z.+ \-]/g, "");
  const build = /^[0-9a-f]{32,64}$/i.test(String(d.build || "")) ? String(d.build).toLowerCase().slice(0, 32) : "";   // anything else is left out, the request goes on
  return { id, name: name || id, version, build, console: cons, app: line(d.app, 40), device: line(d.device, 80), gpu: line(d.gpu, 80) };
}

// The issue's title, with the count (the owner sorts by it)
export function issueTitle(v, count) {
  return `${TITLE}${v.name} · ${v.id} · ${count} ${count === 1 ? "jugador" : "jugadores"}`;
}

// The count a title says, 0 when none
export function countOf(title) {
  const m = /· (\d{1,7}) jugador(?:es)?$/.exec(String(title || ""));
  return m ? Number(m[1]) : 0;
}

function box(v) {
  return "```text\nformat: 1\ncategory: game_request\n" + [["game", v.name], ["title_id", v.id], ["console", v.console], ["version", v.version], ...(v.build ? [["build", v.build]] : []), ["app", v.app],
    ["device", v.device], ["gpu", v.gpu]].map(([k, x]) => `${k}: ${String(x).replace(/```/g, "'''")}`).join("\n") + "\n```\n";
}

export function issueBody(v, plain) {
  return "### Pedido de juego (lo llenó la app) / Game request (filled in by the app)\n\n" + box(v) + "\n"
    + `**${plain(v.name)}** (\`${v.id}\`, ${v.console}) no tiene perfil en la app. Cada jugador que lo pide desde otro teléfono suma un comentario y el número del título.\n`
    + `${plain(v.name)} has no profile in the app. Each player who asks from another phone adds a comment and raises the count in the title.\n\n`
    + "---\n_Enviado desde la app (Pedir este juego), sin cuenta de GitHub. / Sent from the app (Request this game), without a GitHub account._\n";
}

export function plusOne(v, count) {
  return `### +1 (${count})\n\n` + box(v);
}

// A sender's mark for one game: an HMAC of its address (an IPv6 one by its /64), never the address
export async function senderMark(req, env, id, h) {
  let ip = req.headers.get("CF-Connecting-IP") || "unknown";
  if (ip.includes(":")) ip = ip.split(":").slice(0, 4).join(":") + "::/64";
  return h.hmacHex(h.keySecret(env) + "|request", id + "|" + ip, 24);
}

const LIST = "https://request.cache/list";
// Every requested game: {<title ID>: {n, count}} from the issues labeled pedido-juego, open or closed, the oldest issue of each. fresh: not the kept copy.
// null when GitHub does not answer
export async function requested(env, repo, h, fresh = false) {
  const cache = typeof caches !== "undefined" ? caches.default : null;
  const hit = cache && !fresh ? await cache.match(new Request(LIST)).catch(() => null) : null;
  if (hit) return (await hit.json()).games;
  const games = {};
  let whole = false;
  for (let page = 1; page <= 10 && !whole; page++) {
    const r = await h.ghGet(env, `https://api.github.com/repos/${repo}/issues?labels=${LABEL}&state=all&sort=created&direction=asc&per_page=100&page=${page}`).catch(() => null);
    const list = r && r.ok ? await r.json().catch(() => null) : null;
    if (!Array.isArray(list)) {   // not asked again for a minute (a fresh look keeps the copy there is)
      if (cache && !fresh) await cache.put(new Request(LIST), kept({ games: null }, 60)).catch(() => null);
      return null;
    }
    for (const i of list) {
      const m = i.pull_request ? null : /0[14]00[0-9A-F]{12}/.exec(String(i.title || ""));
      if (m && !games[m[0]]) games[m[0]] = { n: i.number, count: countOf(i.title) || 1 };
    }
    whole = list.length < 100;
  }
  if (cache) await cache.put(new Request(LIST), kept({ games }, 300)).catch(() => null);
  return games;
}
function kept(o, seconds) { return new Response(JSON.stringify(o), { headers: { "Cache-Control": `public, max-age=${seconds}` } }); }

// The issue of a title ID: {n, count}, null when nobody asked for it, or undefined when GitHub could not say. KV first, else the list
export async function findIssue(env, repo, id, h, fresh = false) {
  if (env.LIMITS) {
    const kept = await env.LIMITS.get("req:id:" + id).catch(() => null);
    if (kept) { try { const k = JSON.parse(kept); if (k && k.n) return { n: k.n, count: Number(k.count || 0) }; } catch { /* rebuilt below */ } }
  }
  const games = await requested(env, repo, h, fresh);
  return games ? games[id] || null : undefined;
}

async function remember(env, id, n, count) {
  if (env.LIMITS) await env.LIMITS.put("req:id:" + id, JSON.stringify({ n, count }), { expirationTtl: YEAR * 3 }).catch(() => null);
  if (typeof caches !== "undefined") for (const k of [`https://request.cache/${id}`, LIST]) await caches.default.delete(new Request(k)).catch(() => null);
}

// POST /request. h: worker.js's helpers {json, overLimit, plain, quiet, github, ghGet, hmacHex, keySecret}
export async function requestGame(req, env, repo, h) {
  if (req.headers.get("X-3decker-NX") !== "1") return h.json({ error: "forbidden" }, 403);
  const got = await readJson(req, 4000);
  if (got.error) return h.json({ error: got.error }, got.status);
  const v = validate(got.d);
  if (v.error) return h.json({ error: v.error }, v.status);
  if (!env.GITHUB_TOKEN) return h.json({ error: "not set up" }, 503);
  let found = await findIssue(env, repo, v.id, h);
  // the same phone asking again: counted once, nothing posted
  const seenKey = env.LIMITS ? "req:seen:" + v.id + ":" + await senderMark(req, env, v.id, h) : null;
  if (seenKey && found && await env.LIMITS.get(seenKey).catch(() => null))
    return h.json({ number: found.n, url: `https://github.com/${repo}/issues/${found.n}`, count: found.count, repeat: true });
  const limited = await h.overLimit(req, env, "request", 4);
  if (limited) return h.json({ error: "limit", message: limited }, 429);
  if (!found) found = await findIssue(env, repo, v.id, h, true);   // asked for a moment ago, perhaps: a second issue for the same game is never opened
  if (found === undefined) return h.json({ error: "github", status: 503 }, 502);   // not known whether it has one: try again
  let n, count;
  if (found) {
    count = found.count + 1;
    n = found.n;
    const c = await h.github(env, `https://api.github.com/repos/${repo}/issues/${n}/comments`, { body: h.quiet(plusOne(v, count)) });
    if (!c.ok) return h.json({ error: "github", status: c.status }, 502);
    await h.github(env, `https://api.github.com/repos/${repo}/issues/${n}`, { title: h.quiet(issueTitle(v, count)) }, "PATCH").catch(() => null);
  } else {
    count = 1;
    const made = await h.github(env, `https://api.github.com/repos/${repo}/issues`, { title: h.quiet(issueTitle(v, count)), body: issueBody(v, h.plain), labels: [LABEL, "automatico"] });
    if (!made.ok) return h.json({ error: "github", status: made.status }, 502);
    n = (await made.json()).number;
  }
  await remember(env, v.id, n, count);
  if (seenKey) await env.LIMITS.put(seenKey, "1", { expirationTtl: YEAR }).catch(() => null);
  return h.json({ number: n, url: `https://github.com/${repo}/issues/${n}`, count, repeat: false });
}

// GET /request/count?id=<title ID>: {id, count}; cached ten minutes
export async function requestCount(req, env, ctx, repo, h, url) {
  if (req.headers.get("X-3decker-NX") !== "1") return h.json({ error: "forbidden" }, 403);
  const id = String(url.searchParams.get("id") || "").toUpperCase();
  if (!ID.test(id)) return h.json({ error: "bad title id" }, 400);
  const cache = typeof caches !== "undefined" ? caches.default : null, key = new Request(`https://request.cache/${id}`);
  const hit = cache ? await cache.match(key) : null;
  if (hit) return h.json(await hit.json());
  if (!env.GITHUB_TOKEN && !env.LIMITS) return h.json({ error: "not set up" }, 503);
  const found = await findIssue(env, repo, id, h);
  const out = { id, count: found ? found.count : 0 };
  if (cache) ctx.waitUntil(cache.put(key, new Response(JSON.stringify(out), { headers: { "Cache-Control": found === undefined ? "public, max-age=60" : "public, max-age=600" } })));
  return h.json(out);
}
