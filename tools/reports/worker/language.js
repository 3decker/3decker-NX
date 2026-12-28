// POST /language (app 1.9.1+): which language the app should speak next, one answer for each installation. GET /language/stats: the totals, for the team only (secret
// THANKS_KEY, as /thanks/stats). Goes beside worker.js in 3decker-NX-reports/worker (written in 3decker-NX's tools/reports/worker).
//
// Body: JSON {id: 32 hex digits the app made at random for this only, app: "1.9.1" ("1.9.1-test" from the test app, never in the totals), want: one of WANTS, text: the
// language's name with "other"}, header X-3decker-NX: 1. The same id again replaces its answer.
// What is kept: those fields and the day, in the Durable Object ThanksBook under the name "language". Nothing is published. The senders are limited as in thanks.js.

import { readJson, scrubLog } from "./otheremu.js";

export const TEXT_MAX = 40, PER_SENDER = 200, PER_DAY = 25000;
export const WANTS = ["fine", "id", "fr", "de", "it", "ru", "tr", "ar", "hi", "vi", "th", "ja", "ko", "zh", "pl", "other"];   // LanguageAsk.java's

export function validate(d) {
  if (!d || typeof d !== "object") return { error: "bad json", status: 400 };
  if (typeof d.id !== "string" || !/^[0-9a-f]{32}$/.test(d.id)) return { error: "bad id", status: 400 };
  if (typeof d.app !== "string" || !/^\d{1,3}\.\d{1,3}\.\d{1,3}(-test)?$/.test(d.app)) return { error: "bad app", status: 400 };
  if (!WANTS.includes(d.want)) return { error: "bad answer", status: 400 };
  const text = d.want === "other" ? String(d.text ?? "").replace(/\s+/g, " ").trim() : "";
  if (text.length > TEXT_MAX) return { error: "too long", status: 400 };
  return { id: d.id, app: d.app, want: d.want, text: scrubLog(text) };
}

const book = env => env.THANKS.get(env.THANKS.idFromName("language"));

export async function language(req, env, h, now = new Date()) {
  if (req.headers.get("X-3decker-NX") !== "1") return h.json({ error: "forbidden" }, 403);
  const got = await readJson(req, 2000);
  if (got.error || !got.d) return h.json({ error: got.error || "bad json" }, got.status || 400);
  const v = validate(got.d);
  if (v.error) return h.json({ error: v.error }, v.status);
  if (!env.THANKS) return h.json({ error: "not set up" }, 503);
  const day = now.toISOString().slice(0, 10);
  let ip = req.headers.get("CF-Connecting-IP") || "";
  if (ip.includes(":")) ip = ip.split(":").slice(0, 4).join(":") + "::/64";
  const who = ip ? await h.hmacHex(h.keySecret(env) + "|language", day + "|" + ip, 24) : "nobody";
  const r = await book(env).fetch("https://book/language", { method: "POST", body: JSON.stringify({ ...v, day, who, perSender: PER_SENDER, max: PER_DAY }) });
  return h.json(await r.json(), r.status);
}

export async function languageStats(req, env, h) {
  const key = env.THANKS_KEY || "", given = (req.headers.get("Authorization") || "").replace(/^Bearer /, "");
  if (key.length < 32 || !env.THANKS) return h.json({ error: "not found" }, 404);
  const [a, b] = await Promise.all([h.hmacHex(key, "language|" + given, 64), h.hmacHex(key, "language|" + key, 64)]);
  if (a !== b) return h.json({ error: "not found" }, 404);
  const r = await book(env).fetch("https://book/language/stats");
  return h.json(await r.json(), 200);
}
