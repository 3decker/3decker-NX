// The team's answers to a player's comment (app 1.9.3+), with no account: a comment with stars (/opinion) or in the thank-you window (/thanks). The answer shows in that
// player's app and nowhere else. Goes beside worker.js in 3decker-NX-reports/worker (written in 3decker-NX's tools/reports/worker).
//
// The team (Authorization: Bearer THANKS_KEY, as /thanks/stats; anyone else gets 404):
//   POST /reply {kind: "opinion"|"thanks", to, text, about?}   to: the voter mark of the opinion's comment on GitHub, or the ref /thanks/stats gives with each comment.
//     text: one text, or {es, en, pt} (any of them). about: the player's words it answers (an opinion's; a thank-you's are in the book). Answers {ok, n}
//   GET /reply: those kept; DELETE /reply?n=5: takes one back (an app that already has it keeps it)
// The app: POST /reply/check {o?, t?, after}, header X-3decker-NX: 1. o, t: this installation's random numbers of the opinion and of the thank-you, in the body, not in a URL
//   that logs keep; after: the last answer it has. Answers {replies: [{n, kind, day, text, about}]}, and quiet: true when that thank-you came without a comment, so the app
//   stops asking for it. Nothing is written or counted.
// Kept in the Durable Object ThanksBook (thanks.js) for DAYS days, never published.

import { readJson } from "./otheremu.js";
import { voterOf } from "./opinion.js";
import { teamOk } from "./thanks.js";

export const TEXT_MAX = 800, ABOUT_MAX = 1000, DAYS = 90, PER_PLAYER = 10, ALL = 2000;
const LANGS = ["es", "en", "pt"];

const words = s => typeof s === "string" ? s.replace(/\r\n?/g, "\n").replace(/[\u0000-\u0009\u000b-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2066-\u2069]/g, " ").trim() : "";

// The team's answer checked: {kind, to, text: {es?, en?, pt?} or {any}, about} or {error}
export function validate(d) {
  if (!d || typeof d !== "object") return { error: "bad json" };
  if (d.kind !== "opinion" && d.kind !== "thanks") return { error: "bad kind" };
  if (typeof d.to !== "string" || !(d.kind === "opinion" ? /^[0-9a-f]{24}$/ : /^[0-9a-f]{16}$/).test(d.to)) return { error: "bad to" };
  const text = {};
  if (typeof d.text === "string") { if (words(d.text)) text.any = words(d.text); }
  else if (d.text && typeof d.text === "object" && !Array.isArray(d.text)) {
    for (const [k, v] of Object.entries(d.text)) {
      if (!LANGS.includes(k) || typeof v !== "string") return { error: "bad text" };
      if (words(v)) text[k] = words(v);
    }
  }
  const all = Object.values(text);
  if (!all.length) return { error: "bad text" };
  const about = words(d.about);
  if (all.some(t => t.length > TEXT_MAX) || about.length > ABOUT_MAX) return { error: "too long" };
  return { kind: d.kind, to: d.to, text, about };
}

const since = now => new Date(now.getTime() - DAYS * 864e5).toISOString().slice(0, 10);   // the oldest day kept
const book = (env, path, body) => env.THANKS.get(env.THANKS.idFromName("all")).fetch("https://book" + path, { method: "POST", body: JSON.stringify(body) });
const pass = async (r, h) => h.json(await r.json(), r.status);

// POST, GET and DELETE /reply
export async function reply(req, env, h, url, now = new Date()) {
  if (!(await teamOk(req, env, h))) return h.json({ error: "not found" }, 404);
  if (req.method === "GET") return pass(await book(env, "/reply/list", { since: since(now) }), h);
  if (req.method === "DELETE") {
    const n = Number(url.searchParams.get("n"));
    return Number.isInteger(n) && n > 0 ? pass(await book(env, "/reply/delete", { n }), h) : h.json({ error: "bad number" }, 400);
  }
  const got = await readJson(req, 24000);
  if (got.error || !got.d) return h.json({ error: got.error || "bad json" }, got.status || 400);
  const v = validate(got.d);
  if (v.error) return h.json({ error: v.error }, 400);
  return pass(await book(env, "/reply/add", { ...v, day: now.toISOString().slice(0, 10), since: since(now), perPlayer: PER_PLAYER, max: ALL }), h);
}

// POST /reply/check
export async function replyCheck(req, env, h, now = new Date()) {
  if (req.headers.get("X-3decker-NX") !== "1") return h.json({ error: "forbidden" }, 403);
  const got = await readJson(req, 1000), d = got.d;
  if (got.error || !d) return h.json({ error: got.error || "bad json" }, got.status || 400);
  const ok = x => typeof x === "string" && /^[0-9a-f]{32}$/.test(x), after = d.after ?? 0;
  if ((!ok(d.o) && !ok(d.t)) || (d.o !== undefined && !ok(d.o)) || (d.t !== undefined && !ok(d.t)) || !Number.isInteger(after) || after < 0) return h.json({ error: "bad request" }, 400);
  if (!env.THANKS) return h.json({ error: "not set up" }, 503);
  return pass(await book(env, "/reply/check", { voter: d.o ? await voterOf(env, d.o, h) : "", id: d.t || "", after, since: since(now) }), h);
}
