// POST /request and GET /request/count (app 1.6.4+): "Request this game". A player added a game that has no profile in the app (Switch 1 or Switch 2); the app
// sends its name, title ID, version and console, the app's version, the phone's model and its GPU, with no account. One issue per title ID, labeled
// pedido-juego: the first request opens it, each later one from another phone adds a comment and raises the count in its title ("· 3 jugadores"), so the
// owner sorts the most asked games. GET /request/count?id=<title ID> answers {id, count} (0 when nobody asked), which the app shows as "Already requested by
// N players". Goes beside worker.js in 3decker-NX-reports/worker (written in 3decker-NX's tools/reports/worker; see README.md there).
//
// Body: JSON {kind: "game_request", title_id, name, version, console, app, device, gpu}, header X-3decker-NX: 1. Nothing else is taken: no path, file name
// tag or game data (the app cleans the name; this checks it again). A phone is counted once per game: its address is kept only as an HMAC (KV, a year).
// KV (LIMITS, optional): req:id:<title ID> = {n: issue number, count}; req:seen:<title ID>:<hash> = 1. Without KV the issue is found by GitHub's search and
// its count read from its title.

export const LABEL = "pedido-juego";
export const CONSOLES = ["Switch 1", "Switch 2"];
export const TITLE = "[Pedido de juego] ";
const ID = /^0[14]00[0-9A-F]{12}$/;
const YEAR = 31536000;

function line(s, max) { return String(s ?? "").replace(/[\u0000-\u001f\u007f]+/g, " ").replace(/\s+/g, " ").trim().slice(0, max); }

// A request's fields checked: {id, name, version, console, app, device, gpu} or {error, status}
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
  return { id, name: name || id, version, console: cons, app: line(d.app, 40), device: line(d.device, 80), gpu: line(d.gpu, 80) };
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
  return "```text\nformat: 1\ncategory: game_request\n" + [["game", v.name], ["title_id", v.id], ["console", v.console], ["version", v.version], ["app", v.app],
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

// The issue of a title ID: {n, count, state} or null. KV first, else GitHub's search (open or closed)
export async function findIssue(env, repo, id, h) {
  if (env.LIMITS) {
    const kept = await env.LIMITS.get("req:id:" + id).catch(() => null);
    if (kept) { try { const k = JSON.parse(kept); if (k && k.n) return { n: k.n, count: Number(k.count || 0) }; } catch { /* rebuilt below */ } }
  }
  const q = encodeURIComponent(`repo:${repo} is:issue label:${LABEL} in:title ${id}`);
  const r = await h.ghGet(env, `https://api.github.com/search/issues?q=${q}&per_page=5`).catch(() => null);
  if (!r || !r.ok) return null;
  const items = ((await r.json()).items || []).filter(i => String(i.title || "").includes(id));
  if (!items.length) return null;
  items.sort((a, b) => a.number - b.number);
  return { n: items[0].number, count: countOf(items[0].title) || 1 };
}

async function remember(env, id, n, count) {
  if (env.LIMITS) await env.LIMITS.put("req:id:" + id, JSON.stringify({ n, count }), { expirationTtl: YEAR * 3 }).catch(() => null);
  if (typeof caches !== "undefined") await caches.default.delete(new Request(`https://request.cache/${id}`)).catch(() => null);
}

// POST /request. h: worker.js's helpers {json, overLimit, plain, quiet, github, ghGet, hmacHex, keySecret}
export async function requestGame(req, env, repo, h) {
  if (req.headers.get("X-3decker-NX") !== "1") return h.json({ error: "forbidden" }, 403);
  if (Number(req.headers.get("content-length") || 0) > 4000) return h.json({ error: "too big" }, 413);
  let d;
  try { d = await req.json(); } catch { return h.json({ error: "bad json" }, 400); }
  const v = validate(d);
  if (v.error) return h.json({ error: v.error }, v.status);
  if (!env.GITHUB_TOKEN) return h.json({ error: "not set up" }, 503);
  const found = await findIssue(env, repo, v.id, h);
  // the same phone asking again: counted once, nothing posted
  const seenKey = env.LIMITS ? "req:seen:" + v.id + ":" + await senderMark(req, env, v.id, h) : null;
  if (seenKey && found && await env.LIMITS.get(seenKey).catch(() => null))
    return h.json({ number: found.n, url: `https://github.com/${repo}/issues/${found.n}`, count: found.count, repeat: true });
  const limited = await h.overLimit(req, env, "request");
  if (limited) return h.json({ error: "limit", message: limited }, 429);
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
  if (cache) ctx.waitUntil(cache.put(key, new Response(JSON.stringify(out), { headers: { "Cache-Control": "public, max-age=600" } })));
  return h.json(out);
}
