// POST /tutorial (the page https://3decker.github.io/3decker-NX/tutorial/): did the tutorial help, and what to improve. GET /tutorial/stats: the totals and the comments, for
// the team only (secret THANKS_KEY, as /thanks/stats). Goes beside worker.js in 3decker-NX-reports/worker (written in 3decker-NX's tools/reports/worker).
//
// Body: JSON {id: 32 hex digits the page made at random for this only, help: "yes" | "some" | "no", part: the topic to improve or "", lang: "es" | "en" | "pt", text}. Only from
// the page's Origin. The same id again replaces its answer, so a reader may change it.
// What is kept: those fields and the day, in the Durable Object ThanksBook under the name "tutorial". Nothing is published. The senders are limited as in thanks.js.

import { readJson, scrubLog } from "./otheremu.js";
import { PAGE_ORIGIN } from "./hit.js";

export const TEXT_MAX = 500, PER_SENDER = 20, PER_DAY = 5000;
export const HELPS = ["yes", "some", "no"], LANGS = ["es", "en", "pt"];
export const PARTS = ["", "apk", "instalar", "claves", "juegos", "preparar", "jugar", "drivers", "consolas", "ayuda"];

export function validate(d) {
  if (!d || typeof d !== "object") return { error: "bad json", status: 400 };
  if (typeof d.id !== "string" || !/^[0-9a-f]{32}$/.test(d.id)) return { error: "bad id", status: 400 };
  if (!HELPS.includes(d.help) || !PARTS.includes(d.part ?? "") || !LANGS.includes(d.lang)) return { error: "bad answer", status: 400 };
  const text = String(d.text ?? "").trim();
  if (text.length > TEXT_MAX) return { error: "too long", status: 400 };
  return { id: d.id, help: d.help, part: d.part ?? "", lang: d.lang, text: scrubLog(text) };
}

const book = env => env.THANKS.get(env.THANKS.idFromName("tutorial"));
const cors = { "Access-Control-Allow-Origin": PAGE_ORIGIN, "Vary": "Origin" };
const answer = (o, status) => new Response(JSON.stringify(o), { status, headers: { ...cors, "Content-Type": "application/json; charset=utf-8" } });

export function tutorialOptions(req) {
  if (req.headers.get("Origin") !== PAGE_ORIGIN) return new Response(null, { status: 403 });
  return new Response(null, { status: 204, headers: { ...cors, "Access-Control-Allow-Methods": "POST", "Access-Control-Allow-Headers": "Content-Type", "Access-Control-Max-Age": "86400" } });
}

export async function tutorial(req, env, h, now = new Date()) {
  if (req.headers.get("Origin") !== PAGE_ORIGIN) return h.json({ error: "forbidden" }, 403);
  const got = await readJson(req, 6000);
  if (got.error || !got.d) return answer({ error: got.error || "bad json" }, got.status || 400);
  const v = validate(got.d);
  if (v.error) return answer({ error: v.error }, v.status);
  if (!env.THANKS) return answer({ error: "not set up" }, 503);
  const day = now.toISOString().slice(0, 10);
  let ip = req.headers.get("CF-Connecting-IP") || "";
  if (ip.includes(":")) ip = ip.split(":").slice(0, 4).join(":") + "::/64";
  const who = ip ? await h.hmacHex(h.keySecret(env) + "|tutorial", day + "|" + ip, 24) : "nobody";
  const r = await book(env).fetch("https://book/tutorial", { method: "POST", body: JSON.stringify({ ...v, day, who, perSender: PER_SENDER, max: PER_DAY }) });
  return answer(await r.json(), r.status);
}

export async function tutorialStats(req, env, h) {
  const key = env.THANKS_KEY || "", given = (req.headers.get("Authorization") || "").replace(/^Bearer /, "");
  if (key.length < 32 || !env.THANKS) return h.json({ error: "not found" }, 404);
  const [a, b] = await Promise.all([h.hmacHex(key, "tutorial|" + given, 64), h.hmacHex(key, "tutorial|" + key, 64)]);
  if (a !== b) return h.json({ error: "not found" }, 404);
  const r = await book(env).fetch("https://book/tutorial/stats");
  return h.json(await r.json(), 200);
}
