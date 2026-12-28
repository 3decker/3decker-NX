// POST /thanks (app 1.8.3+): one "Thank you!" for each installation, once, with a comment if the player wrote one. It says how many installations really use the app, which
// GitHub's downloads do not (each update is one more). GET /thanks/stats: the totals and the comments, for the team only (secret THANKS_KEY). Goes beside worker.js in
// 3decker-NX-reports/worker (written in 3decker-NX's tools/reports/worker).
//
// Body: JSON {id: 32 hex digits the app made at random for this only, app: "1.8.3" ("1.8.3-test" from the test app, never in the totals), text}, header X-3decker-NX: 1.
// Nothing else is taken. The same id again counts once, so the app may send it until it gets an answer.
// What is kept: the id, the day, the version and the comment, in the one Durable Object ThanksBook (binding THANKS, SQLite, free plan). Nothing is published. To limit abuse,
// an HMAC of the sender's address with that day is counted and deleted once the day is over; it is kept apart from the ids.
// The team can answer a comment (reply.js): its answers are kept in the same Durable Object, and the stats name each comment by a reference, never by the id.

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

// Whether the request carries the team's key. Compared as hashes: the time says nothing about the key
export async function teamOk(req, env, h) {
  const key = env.THANKS_KEY || "", given = (req.headers.get("Authorization") || "").replace(/^Bearer /, "");
  if (key.length < 32 || !env.THANKS) return false;
  const [a, b] = await Promise.all([h.hmacHex(key, "thanks|" + given, 64), h.hmacHex(key, "thanks|" + key, 64)]);
  return a === b;
}

export async function thanksStats(req, env, h) {
  if (!(await teamOk(req, env, h))) return h.json({ error: "not found" }, 404);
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

  // The team's answers (reply.js) and, for each thank-you's comment, a reference made at random, so that the team never sees the installation's number. Two tables of their
  // own, made when first needed: the installations' table stays as it is
  replyTables() {
    this.sql.exec("CREATE TABLE IF NOT EXISTS refs (id TEXT PRIMARY KEY, ref TEXT NOT NULL UNIQUE) WITHOUT ROWID");
    this.sql.exec("CREATE TABLE IF NOT EXISTS replies (n INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, who TEXT NOT NULL, day TEXT NOT NULL, text TEXT NOT NULL, about TEXT NOT NULL)");
    this.sql.exec("CREATE INDEX IF NOT EXISTS replies_who ON replies (kind, who)");
  }

  // who: the installation's number of a thank-you, or the voter mark of an opinion. The same answer sent again is kept once
  replyAdd({ kind, to, text, about, day, since, perPlayer, max }) {
    this.replyTables();
    const who = kind === "thanks" ? (this.rows("SELECT id FROM refs WHERE ref = ?", to)[0] || {}).id : to, words = JSON.stringify(text);
    if (!who) return [404, { error: "no such comment" }];
    this.sql.exec("DELETE FROM replies WHERE day < ?", since);
    const same = this.rows("SELECT n FROM replies WHERE kind = ? AND who = ? AND text = ?", kind, who, words)[0];
    if (same) return [200, { ok: true, n: same.n, repeat: true }];
    if (this.rows("SELECT COUNT(*) AS n FROM replies WHERE kind = ? AND who = ?", kind, who)[0].n >= perPlayer || this.rows("SELECT COUNT(*) AS n FROM replies")[0].n >= max) return [429, { error: "limit" }];
    this.sql.exec("INSERT INTO replies (kind, who, day, text, about) VALUES (?, ?, ?, ?, ?)", kind, who, day, words, about);
    return [200, { ok: true, n: this.rows("SELECT MAX(n) AS n FROM replies")[0].n, repeat: false }];
  }

  replyDelete({ n }) {
    this.replyTables();
    if (!this.rows("SELECT n FROM replies WHERE n = ?", n).length) return [404, { error: "no such reply" }];
    this.sql.exec("DELETE FROM replies WHERE n = ?", n);
    return [200, { ok: true }];
  }

  replyList({ since }) {
    this.replyTables();
    this.sql.exec("DELETE FROM replies WHERE day < ?", since);
    return [200, { replies: this.rows("SELECT r.n, r.kind, CASE r.kind WHEN 'thanks' THEN COALESCE(f.ref, '') ELSE r.who END AS who, r.day, r.text, r.about FROM replies r LEFT JOIN refs f ON r.kind = 'thanks' AND f.id = r.who ORDER BY r.n")
      .map(({ who, ...x }) => ({ ...x, to: who, text: JSON.parse(x.text) })) }];
  }

  // An app's question: the answers after the last one it has. Reads only
  replyCheck({ voter, id, after, since }) {
    this.replyTables();
    const own = id ? this.rows("SELECT text FROM thanks WHERE id = ?", id)[0] : null, out = [];
    for (const [kind, who] of [["opinion", voter], ["thanks", id]])
      if (who) for (const r of this.rows("SELECT n, kind, day, text, about FROM replies WHERE kind = ? AND who = ? AND n > ? AND day >= ?", kind, who, after, since))
        out.push({ ...r, text: JSON.parse(r.text), about: r.about || (kind === "thanks" && own ? own.text : "") });
    return [200, { replies: out.sort((a, b) => a.n - b.n), ...(own && !own.text ? { quiet: true } : {}) }];
  }

  // The thank-yous' comments, each with its reference (made here the first time) and how many answers it has
  comments() {
    this.replyTables();
    const list = this.rows("SELECT t.id, t.day, t.app, t.text, f.ref FROM thanks t LEFT JOIN refs f ON f.id = t.id WHERE t.text <> '' ORDER BY t.day DESC LIMIT 2000");
    const answers = new Map(this.rows("SELECT who, COUNT(*) AS n FROM replies WHERE kind = 'thanks' GROUP BY who").map(r => [r.who, r.n]));
    return list.map(({ id, ref, ...c }) => {
      if (!ref) {
        ref = [...crypto.getRandomValues(new Uint8Array(8))].map(x => x.toString(16).padStart(2, "0")).join("");
        this.sql.exec("INSERT INTO refs (id, ref) VALUES (?, ?)", id, ref);
      }
      return { ...c, ref, replies: answers.get(id) || 0 };
    });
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
      comments: this.comments(),
    };
  }

  async fetch(req) {
    const path = new URL(req.url).pathname;
    const replies = { "/reply/add": "replyAdd", "/reply/delete": "replyDelete", "/reply/list": "replyList", "/reply/check": "replyCheck" }[path];
    const [status, out] = replies ? this[replies](await req.json()) : path === "/add" ? this.add(await req.json()) : path === "/count" ? this.count(await req.json()) : path === "/tutorial" ? this.tutorial(await req.json())
      : path === "/tutorial/stats" ? [200, this.tutorialStats()] : path === "/language" ? this.language(await req.json()) : path === "/language/stats" ? [200, this.languageStats()] : [200, this.stats()];
    return new Response(JSON.stringify(out), { status, headers: { "Content-Type": "application/json" } });
  }
}
