// POST /ask: a question or an idea, opened as an issue the owner gets by email (GitHub's notification). Two senders:
//   - the web help chat (help.js): {kind: "question" | "idea", lang, question, contact?, device?}, labeled pregunta (or idea) and chat, as before;
//   - the app's Ask the developer (app 1.6.2+, AskDevForm.java): {kind: "question", source: "app", topic, lang, question, device, log?}, labeled pregunta
//     and app (and log when there is one). The log is the newest game log, cleaned on the phone (no folders, file names, keys) and here again
//     (otheremu.js scrubLog), at most LOG_MAX characters, folded in the issue.
// Both answer {number, url, key}: key is the follow-up key (worker.js reportKey). The app keeps it, so the owner's newest comment on a pregunta issue
// comes back to the player at the app's start (/followup/check, pickAsk below; no necesita-info label needed, open or closed) and the player's reply is
// posted with POST /followup under REPLY_HEADING. A contact (the web chat's) stays private (KV contact/<number>), as before.
// Goes beside worker.js in 3decker-NX-reports/worker (written in 3decker-NX's tools/reports/worker; see README.md there).

import { scrubLog, scrubNames, fitLog, readJson, ISSUE_MAX } from "./otheremu.js";
import { sendMark, sentBefore, twinIssue, markLine, sent, forget } from "./twice.js";

export const TOPICS = {
  start: "Primeros pasos / Getting started",
  prepare: "Preparar juegos / Preparing games",
  performance: "Rendimiento / Performance",
  controls: "Controles / Controls",
  consoles: "Otras consolas / Other consoles",
  other: "Otro / Other",
};
export const LOG_MAX = 64000;       // characters of log from the app (it sends at most 48,000)
export const BODY_MAX = 300000;     // bytes of a request (the log's JSON escapes and UTF-8 included); the web chat's stay under 8,000
export const QUESTION_LABEL = "pregunta";
export const ASK_LABEL = "necesita-info";
// The heading of the asker's reply from the app (pickAsk leaves these out: the Worker posts them with the owner's token)
export const REPLY_HEADING = "### Respuesta de quien preguntó (desde la app) / Asker's reply (from the app)";
const STAFF = ["OWNER", "MEMBER", "COLLABORATOR"];
// 1.7.0+: also the link a continuing report leaves on the earlier one (continues.js LINK_PREFIX), never a question to the player
const APP_POSTS = /^(<details>|### Respuesta del jugador|### Respuesta de quien reportó|### Respuesta de quien preguntó|Continuación desde la app: #)/;

// A request's fields checked: {kind, app, lang, q, contact, device, topic, log} or {error, status}
export function askFields(d) {
  if (!d || typeof d !== "object") return { error: "bad json", status: 400 };
  const kind = d.kind === "idea" ? "idea" : "question";
  const app = kind === "question" && d.source === "app";
  const lang = ["es", "en", "pt"].includes(d.lang) ? d.lang : "es";
  const q = scrubNames(String(d.question || "").trim());
  const contact = app ? "" : String(d.contact || "").replace(/[\r\n]+/g, " ").trim();   // the app asks for none: the answer comes back in it
  const device = String(d.device || "").replace(/[\r\n]+/g, " ").trim();
  if (q.length < 3 || q.length > 2000 || contact.length > 120 || device.length > 160) return { error: "bad length", status: 400 };
  const topic = app ? (Object.prototype.hasOwnProperty.call(TOPICS, d.topic) ? d.topic : "other") : "";
  const log = app ? String(d.log || "").trim() : "";
  if (log.length > LOG_MAX) return { error: "log too long", status: 413 };
  return { kind, app, lang, q, contact, device, topic, log: scrubLog(log) };
}

export function askTitle(v) {
  const first = v.q.replace(/\s+/g, " ").slice(0, 80);
  return (v.kind === "idea" ? "[Idea] " : "[Pregunta] ") + first + (v.q.length > 80 ? "…" : "");
}

export function askLabels(v) {
  if (v.kind === "idea") return ["idea", "chat"];
  if (!v.app) return [QUESTION_LABEL, "chat"];
  return v.log ? [QUESTION_LABEL, "app", "log"] : [QUESTION_LABEL, "app"];
}

// The issue's body, under GitHub's 65,536 characters (a long log keeps its start and end). h: {plain, quiet}; contactNote: the contact line's value
export function askBody(v, h, contactNote) {
  let body = (v.kind === "idea" ? "### Idea para la app / Idea for the app\n\n" : "### Pregunta / Question\n\n") + h.plain(v.q) + "\n\n";
  if (v.app) body += "- Tema / Topic: " + TOPICS[v.topic] + "\n";
  body += "- Idioma / Language: " + v.lang + "\n";
  if (v.device) body += (v.app ? "- Teléfono / Phone: " : "- Teléfono y juego / Phone and game: ") + h.plain(v.device) + "\n";
  if (!v.app) body += "- Contacto / Contact: " + contactNote + "\n";
  body += "\n";
  const foot = v.app
    ? "---\n_Enviado desde la app (Preguntar al desarrollador), sin cuenta de GitHub. Un comentario tuyo aquí le llega a quien preguntó, en la app. / "
      + "Sent from the app (Ask the developer), without a GitHub account. Your comment here reaches the asker, in the app._\n"
    : "---\n_Enviado desde la ayuda web (chat), sin cuenta de GitHub. / Sent from the web help chat, without a GitHub account._\n";
  if (v.log) {
    const open = "<details><summary>Registro más reciente (limpiado por la app) / Newest log (cleaned by the app)</summary>\n\n```text\n";
    const close = "\n```\n</details>\n\n";
    const room = ISSUE_MAX - body.length - open.length - close.length - foot.length - 200;
    const [text] = fitLog(h.quiet(v.log.replace(/```/g, "'''")), room);
    body += open + text + close;
  }
  return body + foot;
}

// What /followup/check looks for on an issue: "question" (a pregunta issue, open or closed: the owner's newest comment is an answer), "report" (an
// open report labeled necesita-info: the newest comment is a question), or null
export function asksFor(issue) {
  if (!issue || issue.pull_request) return null;
  const names = (issue.labels || []).map(l => typeof l === "string" ? l : l.name);
  if (names.includes(QUESTION_LABEL)) return "question";
  if (issue.state === "open" && names.includes(ASK_LABEL)) return "report";
  return null;
}

// The owner's newest own comment {id, text, at}, or null: not the logs and the players' replies this Worker posts with the same account
export function newestOwn(comments) {
  const staff = (comments || []).filter(c => STAFF.includes(c.author_association) && !APP_POSTS.test(String(c.body || "")));
  const c = staff[staff.length - 1];
  return c ? { id: c.id, text: String(c.body || "").slice(0, 4000), at: c.created_at } : null;
}

// The same for the app's window ({id, title, text, at, kind}), or null when the issue's labels ask for none (news.js reads the labels of many issues at once).
// The app keeps the comment's id once shown and answered or closed, so it is not shown twice
export function pickAsk(issue, comments) {
  const kind = asksFor(issue), c = kind ? newestOwn(comments) : null;
  if (!c) return null;
  return { id: c.id, title: String(issue.title || "").slice(0, 200), text: c.text.slice(0, kind === "question" ? 4000 : 2000), at: c.at, kind };
}

// The route. h: worker.js's helpers {json, overLimit, plain, quiet, reportKey, github, ghGet, hmacHex, keySecret, keepContact, contactNote}
export async function ask(req, env, repo, h) {
  if (req.headers.get("X-3decker-NX") !== "1") return h.json({ error: "forbidden" }, 403);
  const got = await readJson(req, BODY_MAX);
  if (got.error) return h.json({ error: got.error }, got.status);
  const v = askFields(got.d);
  if (v.error) return h.json({ error: v.error }, v.status);
  const mark = await sendMark(req, env, "ask", [v.kind, v.app, v.lang, v.topic, v.q, v.contact, v.device, v.log], h);
  const was = await sentBefore(mark);
  if (was) return h.json(was);
  const limited = await h.overLimit(req, env, "ask", v.contact ? 3 : 2);
  if (limited) { forget(mark); return h.json({ error: "limit", message: limited }, 429); }
  if (!env.GITHUB_TOKEN) { forget(mark); return h.json({ error: "not set up" }, 503); }
  const twin = await twinIssue(env, repo, mark, h);
  if (twin) return h.json(twin);
  const note = v.contact ? (env.LIMITS ? h.contactNote : "_no guardado / not kept_") : "_ninguno / none_";
  const gh = await h.github(env, `https://api.github.com/repos/${repo}/issues`, { title: h.quiet(askTitle(v)), body: askBody(v, h, note) + markLine(mark), labels: askLabels(v) }).catch(e => { forget(mark); throw e; });
  if (!gh.ok) { forget(mark); return h.json({ error: "github", status: gh.status }, 502); }
  const issue = await gh.json();
  await h.keepContact(env, issue.number, v.contact);
  return h.json(sent(mark, { number: issue.number, url: issue.html_url, key: await h.reportKey(env, issue.number) }));
}
