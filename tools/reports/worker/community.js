// GET /community.tsv (app 1.7.0+, NOT DEPLOYED YET): what players report per game, in the format of the app's community.tsv
// (tools/compat/community.py in 3decker-NX: the same columns, the same rules), so the app's Does my game work? (GameFinder) can take a newer one than
// the snapshot its APK carries, once a day at most. Only what the app filled in is read: counts, stars, average fps, app version, GPU and phone model.
// Never a driver's maker handle, settings, the player's text or the author. Kept an hour in Cloudflare's cache. The request carries nothing of the
// player (the app sends no header but its User-Agent).
//
// Differences from community.py: a report without a title ID is kept by console and name (the Worker has no profile names to match it with), and the
// older "It works on my device" issues of 3decker-NX are not read (the APK's snapshot has them).

const MARK = "# 3decker-NX: what players report";
const COLUMNS = ["id", "console", "name", "works", "problems", "fails", "stars", "fps", "last", "gpus", "devices", "elsewhere_yes", "elsewhere_no",
  "other_works", "other_fails"];
const CATS = ["works", "performance", "graphics", "crash", "build", "other_emu"];

function box(body) {
  const m = /```text\n(format: \d+\n[\s\S]*?)```/.exec(String(body || "").replace(/\r\n/g, "\n"));
  if (!m) return null;
  const f = {};
  for (const line of m[1].split("\n")) { const i = line.indexOf(": "); if (i > 0) f[line.slice(0, i).trim()] = line.slice(i + 2).trim(); }
  return f;
}

export function gpuName(s) {
  const t = String(s || "").replace(/\((TM|R)\)|™|®/g, "").replace(/\s+/g, " ").trim();
  const m = /(Adreno|Mali|Xclipse|Immortalis|PowerVR|Maleoon)[^,()]*/.exec(t);
  return (m ? m[0] : t.replace(/^(ANGLE|Samsung|Qualcomm|ARM|Google)\s+/, "").replace(/^[\s()]+|[\s()]+$/g, "")).replace(/\s+/g, " ").trim().slice(0, 40);
}
function cell(s, n = 60) { return String(s || "").replace(/\s+/g, " ").trim().slice(0, n); }
function vkey(v) { return v ? v.split(".").map(Number) : []; }
function newer(a, b) { const x = vkey(a), y = vkey(b); for (let i = 0; i < Math.max(x.length, y.length); i++) { const d = (x[i] || 0) - (y[i] || 0); if (d) return d > 0; } return false; }
function fold(s) { return String(s).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim(); }
function elsewhere(v) { const s = String(v || "").trim().toLowerCase(); if (!s || s.startsWith("i did not try")) return ""; return /^no\b/.test(s) ? "no" : "yes"; }
function top(counter, n) { return [...counter.entries()].sort((a, b) => b[1] - a[1]).slice(0, n).map(e => e[0]).join(", ") || "-"; }

// One report from an issue, or null (left out: invalid, duplicate, spam, not planned, test ID 0, no game, another category)
export function report(issue) {
  if (issue.pull_request) return null;
  const labels = (issue.labels || []).map(l => typeof l === "string" ? l : l.name);
  if (labels.some(l => ["invalid", "duplicate", "spam"].includes(l)) || issue.state_reason === "not_planned") return null;
  const b = box(issue.body);
  if (!b || !CATS.includes(b.category)) return null;
  const g = /^(.+?) \(([0-9A-Fa-f]{16})\)$/.exec(b.game || "");
  const id = g ? g[2].toUpperCase() : "";
  if (id && /^0+$/.test(id)) return null;
  const name = g ? g[1] : String(b.game || "").trim();
  const console_ = b.console || (id.startsWith("04") ? "Switch 2" : id ? "Switch 1" : "");
  if (!name || (!id && !console_)) return null;
  const app = /(\d+(?:\.\d+)+)/.exec(b.app || "");
  return { id, console: console_, name, cat: b.category, rating: Number(b.rating) || 0, fps: Number(b.fps_avg) || 0, app: app ? app[1] : "",
    gpu: gpuName(b.gpu), device: cell(b.device), elsewhere: elsewhere(b.works_elsewhere), result: b.result || "" };
}

export function communityTsv(reports, when) {
  const games = new Map();
  for (const r of reports) {
    const key = r.id || r.console + "|" + fold(r.name);
    let g = games.get(key);
    if (!g) games.set(key, g = { id: r.id || "-", console: r.console || "-", name: cell(r.name, 120), works: 0, problems: 0, fails: 0, stars: [], fps: [],
      last: "", any: "", gpus: new Map(), devices: new Map(), elsewhere_yes: 0, elsewhere_no: 0, other_works: 0, other_fails: 0 });
    if (r.cat === "other_emu") { if (["works", "playable", "perfect", "great"].includes(r.result)) g.other_works++; else g.other_fails++; }
    else if (r.cat === "works") {
      g.works++;
      if (r.rating) g.stars.push(r.rating);
      if (r.fps > 0) g.fps.push(r.fps);
      if (r.gpu) g.gpus.set(r.gpu, (g.gpus.get(r.gpu) || 0) + 1);
      if (r.device) g.devices.set(r.device, (g.devices.get(r.device) || 0) + 1);
      if (r.app && (!g.last || newer(r.app, g.last))) g.last = r.app;
    } else if (r.cat === "performance" || r.cat === "graphics") g.problems++;
    else g.fails++;
    if (r.cat !== "other_emu" && r.app && (!g.any || newer(r.app, g.any))) g.any = r.app;
    if (r.elsewhere === "yes") g.elsewhere_yes++; else if (r.elsewhere === "no") g.elsewhere_no++;
  }
  const rows = [...games.values()].map(g => ({ ...g,
    stars: g.stars.length ? (g.stars.reduce((a, b) => a + b, 0) / g.stars.length).toFixed(1) : "-",
    fps: g.fps.length ? String(Math.round(g.fps.reduce((a, b) => a + b, 0) / g.fps.length)) : "-",
    last: g.last || g.any || "-", gpus: top(g.gpus, 12), devices: top(g.devices, 3) }));
  rows.sort((a, b) => (a.works === 0) - (b.works === 0) || a.name.toLowerCase().localeCompare(b.name.toLowerCase()) || a.id.localeCompare(b.id));
  return [`${MARK}, per game (GameFinder), written by the reports Worker from the reports. Snapshot ${when}.`, COLUMNS.join("\t"),
    ...rows.map(r => COLUMNS.map(c => String(r[c]).replace(/\t/g, " ")).join("\t"))].join("\n") + "\n";
}

async function unread(cache, lastKey) {
  const last = await cache.match(lastKey);
  if (last) return new Response(last.body, { headers: { "Content-Type": "text/tab-separated-values; charset=utf-8", "Cache-Control": "public, max-age=60" } });
  return new Response("unavailable\n", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" } });
}

export async function communityPage(req, env, ctx, repo) {
  const cache = caches.default;
  const key = new Request("https://community.cache/v1");
  const hit = await cache.match(key);
  if (hit) return hit;
  const failKey = new Request("https://community.cache/failed"), lastKey = new Request("https://community.cache/last");
  if (await cache.match(failKey)) return unread(cache, lastKey);
  const reports = [];
  try {
    for (let page = 1; page <= 10; page++) {
      const r = await fetch(`https://api.github.com/repos/${repo}/issues?state=all&per_page=100&page=${page}`, {
        headers: { "Authorization": `Bearer ${env.GITHUB_TOKEN}`, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "3decker-NX-reports-worker" },
      });
      if (!r.ok) throw new Error(`github ${r.status}`);
      const list = await r.json();
      for (const it of list) { const p = report(it); if (p) reports.push(p); }
      if (list.length < 100) break;
    }
  } catch (e) {
    // GitHub does not answer: not asked again for a minute, and the last good copy (a day at most) is served meanwhile
    ctx.waitUntil(cache.put(failKey, new Response("failed", { headers: { "Cache-Control": "public, max-age=60" } })));
    return unread(cache, lastKey);
  }
  const res = new Response(communityTsv(reports, new Date().toISOString().slice(0, 10)), {
    headers: { "Content-Type": "text/tab-separated-values; charset=utf-8", "Cache-Control": "public, max-age=3600" },
  });
  ctx.waitUntil(cache.put(key, res.clone()));
  ctx.waitUntil(cache.put(lastKey, new Response(res.clone().body, { headers: { "Content-Type": "text/tab-separated-values; charset=utf-8", "Cache-Control": "public, max-age=86400" } })));
  return res;
}
