// POST /thanks (app 1.8.3+): one "Thank you!" for each installation, once, with a comment if the player wrote one. It says how many installations really use the app, which
// GitHub's downloads do not (each update is one more). GET /thanks/stats: the totals and the comments, for the team only (secret THANKS_KEY). Goes beside worker.js in
// 3decker-NX-reports/worker (written in 3decker-NX's tools/reports/worker).
//
// Body: JSON {id: 32 hex digits the app made at random for this only, app: "1.8.3" ("1.8.3-test" from the test app, never in the totals), text}, header X-3decker-NX: 1.
// Nothing else is taken. The same id again counts once, so the app may send it until it gets an answer.
// What is kept: the id, the day, the version and the comment, in the one Durable Object ThanksBook (binding THANKS, SQLite, free plan). Nothing is published. To limit abuse,
// an HMAC of the sender's address with that day is counted and deleted once the day is over; it is kept apart from the ids.

import { readJson, scrubLog } from "./otheremu.js";

export const TEXT_MAX = 500, PER_SENDER = 200, PER_DAY = 25000;   // many phones of one mobile network share an address; the free plan writes 100,000 rows a day

// The fields checked: {id, app, text} or {error, status}
export function validate(d) {
  if (!d || typeof d !== "object") return { error: "bad json", status: 400 };
  if (typeof d.id !== "string" || !/^[0-9a-f]{32}$/.test(d.id)) return { error: "bad id", status: 400 };
  if (typeof d.app !== "string" || !/^\d{1,3}\.\d{1,3}\.\d{1,3}(-test)?$/.test(d.app)) return { error: "bad app", status: 400 };
  const text = String(d.text ?? "").trim();
  if (text.length > TEXT_MAX) return { error: "too long", status: 400 };
  return { id: d.id, app: d.app, text: scrubLog(text) };
}

// The day's posts of the other routes (worker.js overLimit), counted in the same class under another name ("limits"): KV's free plan writes 1,000 a day, so its count
// stopped every report at 300 on 2026-12-25; here the plan writes 100,000 rows a day. Answers "sender", "all", or null when the post may go on (it is counted then)
export const ALL_PER_DAY = { report: 5000, followup: 2000, other: 1000 };   // "other": each route not named here, on its own
export async function countPost(env, { day, who, pool, perSender }) {
  const all = ALL_PER_DAY[pool] || ALL_PER_DAY.other;
  const r = await env.THANKS.get(env.THANKS.idFromName("limits")).fetch("https://book/count", { method: "POST", body: JSON.stringify({ day, who: pool + ":" + who, all: "*" + pool, perSender, max: all }) });
  if (!r.ok) throw new Error("count " + r.status);
  return (await r.json()).full;
}

const book = env => env.THANKS.get(env.THANKS.idFromName("all"));

export async function thanks(req, env, h, now = new Date()) {
  if (req.headers.get("X-3decker-NX") !== "1") return h.json({ error: "forbidden" }, 403);
  const got = await readJson(req, 6000);
  if (got.error || !got.d) return h.json({ error: got.error || "bad json" }, got.status || 400);
  const v = validate(got.d);
  if (v.error) return h.json({ error: v.error }, v.status);
  if (!env.THANKS) return h.json({ error: "not set up" }, 503);
  const day = now.toISOString().slice(0, 10);
  let ip = req.headers.get("CF-Connecting-IP") || "";
  if (ip.includes(":")) ip = ip.split(":").slice(0, 4).join(":") + "::/64";
  const who = ip ? await h.hmacHex(h.keySecret(env) + "|thanks", day + "|" + ip, 24) : "";
  const r = await book(env).fetch("https://book/add", { method: "POST", body: JSON.stringify({ ...v, day, who }) });
  return h.json(await r.json(), r.status);
}

export async function thanksStats(req, env, h) {
  const key = env.THANKS_KEY || "", given = (req.headers.get("Authorization") || "").replace(/^Bearer /, "");
  if (key.length < 32 || !env.THANKS) return h.json({ error: "not found" }, 404);
  const [a, b] = await Promise.all([h.hmacHex(key, "thanks|" + given, 64), h.hmacHex(key, "thanks|" + key, 64)]);   // compared as hashes: the time says nothing about the key
  if (a !== b) return h.json({ error: "not found" }, 404);
  const r = await book(env).fetch("https://book/stats");
  return h.json(await r.json(), 200);
}

export class ThanksBook {
  constructor(state) {
    this.sql = state.storage.sql;
    this.sql.exec("CREATE TABLE IF NOT EXISTS thanks (id TEXT PRIMARY KEY, day TEXT NOT NULL, app TEXT NOT NULL, text TEXT NOT NULL) WITHOUT ROWID");
    this.sql.exec("CREATE TABLE IF NOT EXISTS senders (day TEXT NOT NULL, who TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (day, who)) WITHOUT ROWID");
  }

  // The tutorial page's answers (tutorial.js), in this class under another name ("tutorial"); its table is made there only
  tutorial({ id, help, part, lang, text, day, who, perSender, max }) {
    this.tutorialTable();
    const [, c] = this.count({ day, who, all: "*", perSender, max });
    if (c.full) return [429, { error: "limit" }];
    this.sql.exec("INSERT INTO tutorial (id, day, help, part, lang, text) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET day = excluded.day, help = excluded.help, part = excluded.part, lang = excluded.lang, text = excluded.text", id, day, help, part, lang, text);
    return [200, { ok: true }];
  }

  tutorialTable() {
    this.sql.exec("CREATE TABLE IF NOT EXISTS tutorial (id TEXT PRIMARY KEY, day TEXT NOT NULL, help TEXT NOT NULL, part TEXT NOT NULL, lang TEXT NOT NULL, text TEXT NOT NULL) WITHOUT ROWID");
  }

  tutorialStats() {
    this.tutorialTable();
    return {
      total: this.rows("SELECT COUNT(*) AS n FROM tutorial")[0].n,
      help: this.rows("SELECT help, COUNT(*) AS n FROM tutorial GROUP BY help ORDER BY n DESC"),
      parts: this.rows("SELECT part, COUNT(*) AS n FROM tutorial WHERE part <> '' GROUP BY part ORDER BY n DESC"),
      langs: this.rows("SELECT lang, COUNT(*) AS n FROM tutorial GROUP BY lang ORDER BY n DESC"),
      comments: this.rows("SELECT day, help, part, lang, text FROM tutorial WHERE text <> '' ORDER BY day DESC LIMIT 2000"),
    };
  }

  // The answers on the app's next language (language.js), in this class under another name ("language"); its table is made there only
  language({ id, app, want, text, day, who, perSender, max }) {
    this.languageTable();
    const [, c] = this.count({ day, who, all: "*", perSender, max });
    if (c.full) return [429, { error: "limit" }];
    this.sql.exec("INSERT INTO language (id, day, app, want, text) VALUES (?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET day = excluded.day, app = excluded.app, want = excluded.want, text = excluded.text", id, day, app, want, text);
    return [200, { ok: true }];
  }

  languageTable() {
    this.sql.exec("CREATE TABLE IF NOT EXISTS language (id TEXT PRIMARY KEY, day TEXT NOT NULL, app TEXT NOT NULL, want TEXT NOT NULL, text TEXT NOT NULL) WITHOUT ROWID");
  }

  languageStats() {
    this.languageTable();
    const real = "app NOT LIKE '%-test'";
    return {
      total: this.rows(`SELECT COUNT(*) AS n FROM language WHERE ${real}`)[0].n,
      wants: this.rows(`SELECT want, COUNT(*) AS n FROM language WHERE ${real} GROUP BY want ORDER BY n DESC`),
      others: this.rows(`SELECT text, COUNT(*) AS n FROM language WHERE ${real} AND text <> '' GROUP BY text ORDER BY n DESC LIMIT 500`),
    };
  }

  rows(q, ...p) { return [...this.sql.exec(q, ...p)]; }

  add({ id, app, text, day, who }) {
    if (this.rows("SELECT 1 AS x FROM thanks WHERE id = ?", id).length) return [200, { ok: true, repeat: true }];
    this.sql.exec("DELETE FROM senders WHERE day < ?", day);
    const n = w => (this.rows("SELECT n FROM senders WHERE day = ? AND who = ?", day, w)[0] || { n: 0 }).n;   // "*": the whole day
    if (n("*") >= PER_DAY || (who && n(who) >= PER_SENDER)) return [429, { error: "limit" }];
    for (const w of who ? ["*", who] : ["*"]) this.sql.exec("INSERT INTO senders (day, who, n) VALUES (?, ?, 1) ON CONFLICT (day, who) DO UPDATE SET n = n + 1", day, w);
    this.sql.exec("INSERT INTO thanks (id, day, app, text) VALUES (?, ?, ?, ?)", id, day, app, text);
    return [200, { ok: true, repeat: false }];
  }

  count({ day, who, all, perSender, max }) {
    this.sql.exec("DELETE FROM senders WHERE day < ?", day);
    const n = w => (this.rows("SELECT n FROM senders WHERE day = ? AND who = ?", day, w)[0] || { n: 0 }).n;
    if (n(who) >= perSender) return [200, { full: "sender" }];
    if (n(all) >= max) return [200, { full: "all" }];
    for (const w of [all, who]) this.sql.exec("INSERT INTO senders (day, who, n) VALUES (?, ?, 1) ON CONFLICT (day, who) DO UPDATE SET n = n + 1", day, w);
    return [200, { full: null }];
  }

  stats() {
    const real = "app NOT LIKE '%-test'";
    return {
      total: this.rows(`SELECT COUNT(*) AS n FROM thanks WHERE ${real}`)[0].n,
      test: this.rows(`SELECT COUNT(*) AS n FROM thanks WHERE NOT (${real})`)[0].n,
      days: this.rows(`SELECT day, COUNT(*) AS n FROM thanks WHERE ${real} GROUP BY day ORDER BY day`),
      versions: this.rows(`SELECT app, COUNT(*) AS n FROM thanks WHERE ${real} GROUP BY app ORDER BY n DESC`),
      comments: this.rows(`SELECT day, app, text FROM thanks WHERE text <> '' ORDER BY day DESC LIMIT 2000`),
    };
  }

  async fetch(req) {
    const path = new URL(req.url).pathname;
    const [status, out] = path === "/add" ? this.add(await req.json()) : path === "/count" ? this.count(await req.json()) : path === "/tutorial" ? this.tutorial(await req.json())
      : path === "/tutorial/stats" ? [200, this.tutorialStats()] : path === "/language" ? this.language(await req.json()) : path === "/language/stats" ? [200, this.languageStats()] : [200, this.stats()];
    return new Response(JSON.stringify(out), { status, headers: { "Content-Type": "application/json" } });
  }
}
