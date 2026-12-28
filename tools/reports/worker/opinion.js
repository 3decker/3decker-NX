// POST /opinion (app 1.8.0+): how 3decker-NX is going for a player, 1 to 5 stars and a comment if they write one, with no account. The app asks at most
// once a week. Every opinion of an ISO week is one comment on that week's issue, labeled opinion, so they never fill the list of reports. Goes beside worker.js in
// 3decker-NX-reports/worker (written in 3decker-NX's tools/reports/worker).
//
// Body: JSON {kind: "opinion", stars, recommend ("yes", "maybe" or "no"; may be missing), problem (WHY, with 1 to 3 stars, app 1.8.6+), id (a random number of the
// installation, app 1.8.6+: only its HMAC is published, the same one each time, so stars.py counts the last opinion of each), text, app, device, gpu, android, lang}, header X-3decker-NX: 1. Nothing else is taken.
// Limits: PER_DAY opinions a sender and ALL_PER_DAY in all, counted from the day's own comments on GitHub, not in KV: the KV writes of a day (worker.js overLimit) stay for
// the reports, questions and requests. A comment carries a hidden mark: an HMAC, with the Worker's secret, of the sender and the day (another one the next day) and one of
// the whole post, so the same one sent twice is posted once. The address itself is never kept, and nothing can be read from the marks.

import { readJson, scrubLog } from "./otheremu.js";

export const LABEL = "opinion";
export const PER_DAY = 2, ALL_PER_DAY = 1000;   // read in pages of 100 of GitHub's comments; 100 a day was reached on 2026-12-25
export const TEXT_MAX = 1000;
export const WHY = ["start", "slow", "crash", "picture", "hard", "other"];   // Opinion.java's
const TITLE = "[Opiniones] Semana ";
const recent = [];   // {at, day, who, post, out}: this copy's own posts, which GitHub's list may not show yet

function line(s, max) { return scrubLog(String(s ?? "").replace(/[\u0000-\u001f\u007f]+/g, " ")).replace(/\s+/g, " ").trim().slice(0, max); }

// The fields checked: {stars, recommend (when answered), text, app, device, gpu, android, lang} or {error, status}
export function validate(d) {
  if (!d || typeof d !== "object") return { error: "bad json", status: 400 };
  if (d.kind !== "opinion") return { error: "bad kind", status: 400 };
  if (!Number.isInteger(d.stars) || d.stars < 1 || d.stars > 5) return { error: "bad stars", status: 400 };
  const recommend = d.recommend ?? "";
  if (!["", "yes", "maybe", "no"].includes(recommend)) return { error: "bad recommend", status: 400 };
  const problem = d.problem ?? "", id = d.id ?? "";
  if (problem !== "" && !WHY.includes(problem)) return { error: "bad problem", status: 400 };
  if (id !== "" && !/^[0-9a-f]{32}$/.test(typeof id === "string" ? id : "-")) return { error: "bad id", status: 400 };
  const raw = String(d.text ?? "").trim();
  if (raw.length > TEXT_MAX) return { error: "too long", status: 400 };
  return { stars: d.stars, ...(recommend ? { recommend } : {}), ...(problem && d.stars <= 3 ? { problem } : {}), ...(id ? { id } : {}), text: scrubLog(raw), app: line(d.app, 60), device: line(d.device, 80), gpu: line(d.gpu, 80), android: line(d.android, 40),
    lang: ["es", "en", "pt"].includes(d.lang) ? d.lang : "en" };
}

// The ISO week of a date (UTC), "2026-W52", and its Monday, "2026-12-21"
export function week(now) {
  const d = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate())), dow = d.getUTCDay() || 7;
  const monday = new Date(d.getTime() - (dow - 1) * 864e5), thursday = new Date(monday.getTime() + 3 * 864e5);
  const n = 1 + Math.floor((thursday - Date.UTC(thursday.getUTCFullYear(), 0, 1)) / 864e5 / 7);
  return { id: `${thursday.getUTCFullYear()}-W${String(n).padStart(2, "0")}`, monday: monday.toISOString().slice(0, 10) };
}

export function issueTitle(w) { return `${TITLE}${w.id} · desde ${w.monday}`; }

// No data box here: the compatibility table and community.tsv read issues' boxes, and an opinion is about no game
export function issueBody(w) {
  return `### Opiniones de los jugadores sobre la app, semana ${w.id} / Players' opinions of the app, week ${w.id}\n\n`
    + "Cada comentario es una opinión enviada desde la app: de 1 a 5 estrellas y, si el jugador quiso, unas palabras.\n"
    + "Each comment is one opinion sent from the app: 1 to 5 stars and, if the player wanted, a few words.\n\n"
    + "---\n_Enviado desde la app, sin cuenta de GitHub. / Sent from the app, without a GitHub account._\n";
}

export function commentBody(v, marks, h) {
  const box = [["stars", v.stars], ...(v.recommend ? [["recommend", v.recommend]] : []), ...(v.problem ? [["problem", v.problem]] : []), ["app", v.app], ["device", v.device], ["gpu", v.gpu], ["android", v.android], ["lang", v.lang]]
    .map(([k, x]) => `${k}: ${String(x).replace(/```/g, "'''")}`).join("\n");
  return `### ${"★".repeat(v.stars)}${"☆".repeat(5 - v.stars)} (${v.stars}/5)\n\n` + (v.text ? h.plain(v.text) + "\n\n" : "")
    + "```text\nformat: 1\ncategory: opinion\n" + h.quiet(box) + "\n```\n" + (marks ? `\n<!-- opinion ${marks.who} ${marks.post} -->\n` : "") + (marks && marks.voter ? `<!-- voter ${marks.voter} -->\n` : "");
}

// The mark of an installation's opinions, by which the team also answers one (reply.js): the same one every time
export const voterOf = (env, id, h) => h.hmacHex(h.keySecret(env) + "|opinion", "voter|" + id, 24);

async function marksOf(req, env, v, day, h) {
  let ip = req.headers.get("CF-Connecting-IP") || "";
  if (!ip) return null;
  if (ip.includes(":")) ip = ip.split(":").slice(0, 4).join(":") + "::/64";
  const key = h.keySecret(env) + "|opinion";
  const [who, post, voter] = await Promise.all([h.hmacHex(key, "who|" + day + "|" + ip, 24), h.hmacHex(key, JSON.stringify([day, ip, v]), 24), v.id ? voterOf(env, v.id, h) : ""]);
  return { who, post, voter };
}

// The week's issue: its number, null when there is none, undefined when GitHub could not say. The oldest one, should there ever be two
async function findIssue(env, repo, w, h) {
  const r = await h.ghGet(env, `https://api.github.com/repos/${repo}/issues?labels=${LABEL}&state=all&sort=created&direction=desc&per_page=20`).catch(() => null);
  const list = r && r.ok ? await r.json().catch(() => null) : null;
  if (!Array.isArray(list)) return undefined;
  const mine = list.filter(i => !i.pull_request && String(i.title || "").startsWith(TITLE + w.id)).map(i => i.number);
  return mine.length ? Math.min(...mine) : null;
}

const LATER = "Opinions cannot be taken right now. Try again later.";
// The route. h: worker.js's helpers {json, plain, quiet, github, ghGet, hmacHex, keySecret}
export async function opinion(req, env, repo, h, now = new Date()) {
  if (req.headers.get("X-3decker-NX") !== "1") return h.json({ error: "forbidden" }, 403);
  const got = await readJson(req, 8000);
  if (got.error || !got.d) return h.json({ error: got.error || "bad json" }, got.status || 400);
  const v = validate(got.d);
  if (v.error) return h.json({ error: v.error }, v.status);
  if (!env.GITHUB_TOKEN) return h.json({ error: "not set up" }, 503);
  return post(req, env, repo, h, v, now);   // never queued behind another request: on Cloudflare a request that waits for another one's promise can hang
}

async function post(req, env, repo, h, v, now) {
  const day = now.toISOString().slice(0, 10), w = week(now);
  const marks = await marksOf(req, env, v, day, h);
  while (recent.length && (recent[0].day !== day || recent.length > 300)) recent.shift();
  let n = await findIssue(env, repo, w, h);
  if (n === undefined) return h.json({ error: "unavailable", message: LATER }, 503);
  if (n === null) n = (recent.find(x => x.repo === repo && x.week === w.id) || {}).n || null;   // opened a moment ago
  let today = [];
  if (n) {
    for (let page = 1; page <= ALL_PER_DAY / 100; page++) {
      const r = await h.ghGet(env, `https://api.github.com/repos/${repo}/issues/${n}/comments?since=${day}T00:00:00Z&per_page=100&page=${page}`).catch(() => null);
      const some = r && r.ok ? await r.json().catch(() => null) : null;
      if (!Array.isArray(some)) return h.json({ error: "unavailable", message: LATER }, 503);   // not counted: not posted
      today = today.concat(some);
      if (some.length < 100) break;
    }
  }
  const own = recent.filter(x => x.repo === repo), ids = new Set(today.map(c => c.id)), extra = own.filter(x => !ids.has(x.id));
  const url = `https://github.com/${repo}/issues/${n}`;
  if (marks) {
    const all = today.map(c => /<!-- opinion ([0-9a-f]+) ([0-9a-f]+) -->/.exec(String(c.body || ""))).filter(Boolean).map(m => ({ who: m[1], post: m[2] })).concat(extra);
    if (all.some(x => x.post === marks.post)) return h.json({ ok: true, number: n, url, repeat: true });
    if (all.filter(x => x.who === marks.who).length >= PER_DAY)
      return h.json({ error: "limit", message: "Too many opinions from this phone today. Try again tomorrow." }, 429);
  }
  if (today.length + extra.length >= ALL_PER_DAY) return h.json({ error: "limit", message: "Too many opinions today. Try again tomorrow." }, 429);
  if (!n) {
    const made = await h.github(env, `https://api.github.com/repos/${repo}/issues`, { title: issueTitle(w), body: issueBody(w), labels: [LABEL, "automatico"] });
    if (!made.ok) return h.json({ error: "github", status: made.status }, 502);
    const mine = n = (await made.json()).number;
    const first = await findIssue(env, repo, w, h);   // two phones at once opened two: both write on the older one, and the newer one is closed
    if (first && first < mine) { n = first; await h.github(env, `https://api.github.com/repos/${repo}/issues/${mine}`, { state: "closed" }, "PATCH").catch(() => null); }
  }
  const c = await h.github(env, `https://api.github.com/repos/${repo}/issues/${n}/comments`, { body: commentBody(v, marks, h) });
  if (!c.ok) return h.json({ error: "github", status: c.status }, 502);
  const id = (await c.json().catch(() => ({}))).id;
  recent.push({ repo, day, week: w.id, n, id, who: marks ? marks.who : "", post: marks ? marks.post : "" });
  return h.json({ ok: true, number: n, url: `https://github.com/${repo}/issues/${n}`, repeat: false });
}
