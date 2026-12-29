// POST /other (app 1.6.2+): "Report from another emulator". A player tells how a game ran in another app (Cherry Native, Peanuts Native, Eden,
// Citron...) and sends that app's own logs and up to 3 pictures picked on the phone, so the owner no longer gathers them from Facebook by hand.
// Goes beside worker.js in 3decker-NX-reports/worker (the copy in 3decker-NX's tools/reports/worker is where it was written; see README.md there).
//
// Body: JSON {kind: "other_emu", title, report, what, log?, images?}, header X-3decker-NX: 1.
//   title   "[Other emulator] <game> · <emulator> <version> · <GPU>"
//   report  "key: value" lines (format, category: other_emu, result, game, console, emulator, emulator_version, driver, device, gpu, ...)
//   log     the logs' text, already cleaned on the phone (no folders, file names, e-mail, addresses or keys), at most LOG_MAX characters
//   images  up to 3 JPEGs in base64, each at most IMAGE_MAX bytes (the app makes them 1280 px, with no EXIF)
// What it does: the pictures (and, when it does not fit in the issue, the whole log) are committed to the branch `adjuntos` of the reports repo
// under adjuntos/<date>-<id>/ (GitHub's contents API; the branch is made from the default branch the first time), then the issue is opened with
// the report, the player's words, the pictures shown and the log in a folded block. Labels: the result's (works, crash, graphics, performance,
// no-arranca), automatico, log when there is one, and otro-emulador (added apart, so a refused label never loses the report).
//
// The GitHub token needs "Contents: Read and write" on 3decker-NX-reports for the pictures (besides "Issues: Read and write"). Without it the
// issue is still opened, with a line saying the pictures could not be saved.

import { sendMark, sentBefore, twinIssue, markLine, sent, forget } from "./twice.js";

export const LOG_MAX = 530000;          // characters of log (the app sends at most 512 KB)
export const IMAGE_MAX = 700 * 1024;    // bytes of one picture
export const IMAGES_MAX = 3;
export const BODY_MAX = 3500000;        // bytes of the whole request
export const ISSUE_MAX = 65000;         // GitHub refuses an issue body over 65,536 characters
export const BRANCH = "adjuntos";
export const RESULTS = { works: "works", crash: "crash", graphics: "graphics", slow: "performance", no_start: "no-arranca" };

// A request's fields checked: {title, report, what, log, images, result} or {error, status}
export function validate(d) {
  if (!d || typeof d !== "object") return { error: "bad json", status: 400 };
  if (d.kind !== "other_emu") return { error: "bad kind", status: 400 };
  const title = String(d.title || "").replace(/[\r\n]+/g, " ").trim();
  const report = String(d.report || "");
  const what = String(d.what || "").trim();
  const log = String(d.log || "").trim();
  const images = Array.isArray(d.images) ? d.images : [];
  if (!title.startsWith("[Other emulator] ") || title.length > 200) return { error: "bad title", status: 400 };
  if (!report.startsWith("format: ") || !/^category: other_emu$/m.test(report) || report.length > 12000) return { error: "bad report", status: 400 };
  const m = /^result: *(\w+)$/m.exec(report);
  if (!m || !RESULTS[m[1]]) return { error: "bad result", status: 400 };
  if (what.length > 3000) return { error: "too long", status: 400 };
  if (log.length > LOG_MAX) return { error: "log too long", status: 413 };
  if (images.length > IMAGES_MAX) return { error: "too many images", status: 400 };
  for (const im of images) {
    if (typeof im !== "string" || !/^[A-Za-z0-9+/]+={0,2}$/.test(im)) return { error: "bad image", status: 400 };
    if (!im.startsWith("/9j/")) return { error: "not a jpeg", status: 400 };   // base64 of FF D8 FF
    if (Math.floor(im.length * 3 / 4) > IMAGE_MAX) return { error: "image too big", status: 413 };
  }
  return { title: scrubNames(title), report: scrubNames(report), what: scrubNames(what), log: scrubLog(log), images, result: m[1] };
}

// A request's JSON body of at most max bytes: {d} or {error, status}. The bytes are counted as they arrive, so a body with no content-length (chunked) or a
// false one is stopped at max too, before it fills the Worker's memory
export async function readJson(req, max) {
  const big = { error: "too big", status: 413 }, bad = { error: "bad json", status: 400 };
  if (Number(req.headers.get("content-length") || 0) > max) return big;
  try {
    if (!req.body) return { d: await req.json() };
    const parts = [], from = req.body.getReader();
    let n = 0;
    for (;;) {
      const { done, value } = await from.read();
      if (done) break;
      if ((n += value.byteLength) > max) { await from.cancel().catch(() => null); return big; }
      parts.push(value);
    }
    const all = new Uint8Array(n);
    let at = 0;
    for (const p of parts) { all.set(p, at); at += p.byteLength; }
    return { d: JSON.parse(new TextDecoder().decode(all)) };
  } catch { return bad; }
}

// A JPEG (base64) without what a camera or an editor wrote in it: every APP1 to APP13 and APP15 block (EXIF with the place, XMP, IPTC, a thumbnail) but the
// colour profile (APP2 ICC_PROFILE), the comments, and anything after the end of the picture. The app sends none of these (it draws the picture anew); this is
// for a sender that is not the app. null when it is not a whole JPEG. Works on the binary string (atob, indexOf), so a 700 KB picture costs little CPU
export function cleanJpeg(b64) {
  let s;
  try { s = atob(b64); } catch { return null; }
  if (!s.startsWith("\xff\xd8\xff")) return null;
  const out = ["\xff\xd8"];
  let i = 2, scans = 0;
  while (i + 1 < s.length) {
    if (s.charCodeAt(i) !== 0xff) return null;
    const m = s.charCodeAt(i + 1);
    if (m === 0xff) { i++; continue; }   // a fill byte
    if (m === 0xd9) { if (!scans) return null; out.push("\xff\xd9"); return btoa(out.join("")); }
    if (i + 4 > s.length) return null;
    const len = s.charCodeAt(i + 2) << 8 | s.charCodeAt(i + 3);
    let end = i + 2 + len;
    if (len < 2 || end > s.length) return null;
    const app = m >= 0xe1 && m <= 0xef && m !== 0xee, profile = m === 0xe2 && s.startsWith("ICC_PROFILE\0", i + 4);
    if (m === 0xda) {   // the picture's data: to the next marker that is not a stuffed 0 or a restart
      scans++;
      for (;;) {
        end = s.indexOf("\xff", end);
        if (end < 0 || end + 1 >= s.length) return null;
        const x = s.charCodeAt(end + 1);
        if (x === 0 || x >= 0xd0 && x <= 0xd7) { end += 2; continue; }
        if (x === 0xff) { end++; continue; }
        break;
      }
    }
    if (!(app && !profile) && m !== 0xfe) out.push(s.slice(i, end));
    i = end;
  }
  return null;
}

// The names a player typed: the app's users (Settings > Users), what was typed in a game's keyboard, a co-op partner's console name, and the user or nickname lines of
// other emulators' logs. Apps up to 1.7.0 send them (DM_USERS=<uid>:<name>,... and the engines' account lines). Same rules as the app's Feedback.names. Each line keeps
// what helps: how many users, which one started, the game's own texts
export function scrubNames(s) {
  return scrubSecrets(String(s)
    .replace(/\bDM_USERS=(.*)/g, (m, v) => "DM_USERS=" + v.split(",").map(() => "<name>").join(","))   // a comma inside a name comes percent-encoded
    .replace(/\bDM_USER=[0-9a-f]{32}\b/gi, "DM_USER=<hex>")
    .replace(/\b(DM_NICK|DM_KBD)=.+/g, "$1=<name>")
    .replace(/(\baccount: \d+ user\(s\), the game starts with )(?!user \d+ \()(.*)/g, (m, a, v) => a + "<name>" + (/ \((?:<hex>|[0-9a-f]{32})\)\s*$/i.exec(v) || [""])[0])
    .replace(/(\baccount: user selector: )(?!user \d+ \().{0,600}( \(\d+ of \d+ offered\))/g, "$1<name>$2")
    .replace(/(\baccount: DM_USERS entry )".*/g, "$1<name>")
    .replace(/(\bswkbd: title '.{0,600}?' initial )'.{0,600}'( limit -?\d+ min -?\d+)/g, "$1<name>$2")
    // typed text: to the quote that ends its line, over a few lines when the player typed several (a log line starts with [)
    .replace(/(\bswkbd: .{0,900}?\bOK )'(?:.*(?:\n(?!\[)(?!```).*){0,20}'(?=[ \t\r]*(?:\n|$))|.*)/g, "$1<name>")
    .replace(/(\bswkbd: the game's text check asks to confirm )'.{0,600}'( \(")/g, "$1<name>$2")
    .replace(/(\bswkbd: the game's text check refused )'.{0,600}'( \(result )/g, "$1<name>$2")
    .replace(/(\bmp: (?:node|join from link) \d+ (?:joins )?\()".{0,600}"(, LocalCommunicationVersion)/g, "$1<name>$2")
    // "WebService.x_username: Ana", "called, username='Ana', timestamp=...", nickname = "Ana": a quoted value alone, else the rest of the line
    .replace(/((?:user|nick|player|profile|account)[ _-]?name["']?[ \t]*(?:=|:(?!:))[ \t]*)(?:"[^"\n]*"(?=[ \t]*(?:[,;)}\]]|$))|'[^'\n]*'(?=[ \t]*(?:[,;)}\]]|$))|(?!<name>)\S.*)/gim, "$1<name>"));
}

// What opens a door or names a device, by the word before it or by its shape. Same rules as the app's Feedback.SECRETS
const VALUE = "(?:\"[^\"\\n]*\"|'[^'\\n]*'|[^\\s\"',;&)}\\]]+)";
const SECRETS = [
  // [the rule, what it leaves, a quicker look that says whether the text can have it (the Worker has little CPU time)]
  // internet play's room code lets anyone in: four groups of four, one of them with a digit, or 16 symbols after the word
  [new RegExp("\\b(DM_COOP_ROOM[\"']?[ \\t]*[=:][ \\t]*)" + VALUE, "gi"), "$1<code>"],
  [/(?<![\w-])(?=[a-z-]*\d)[a-z0-9]{4}(?:-[a-z0-9]{4}){3}(?![\w-])/gi, "<code>", /-[a-z0-9]{4}-[a-z0-9]{4}-/i],
  [/(\brooms?(?:[ _-]?codes?)?["']?(?: is| was)?[ \t]*[=:]?[ \t]*["']?)(?:[a-z0-9]{4}(?:-[a-z0-9]{4}){3}|(?=[a-z]*\d)[a-z0-9]{16})(?![\w-])/gi, "$1<code>"],
  [/(\b[Rr]ooms?(?:[ _-]?[Cc]odes?)?["']?(?: is| was)?[ \t]*[=:]?[ \t]*["']?)[A-Z0-9]{4}(?: [A-Z0-9]{4}){3}(?![\w-])/g, "$1<code>"],
  [/(\bauthorization["']?[ \t]*[=:][ \t]*["']?(?:(?:bearer|basic|token)[ \t]+)?)[^\s"',;]+/gi, "$1<secret>"],
  [/(\bbearer[ \t]+)[\w.~+/=-]{16,}/gi, "$1<secret>"],
  [new RegExp("(\\b(?:(?:access|refresh|id|auth|session|api|bearer|user)[ _-]?token|(?:api|client|access|auth|private)[ _-]?(?:key|secret))[\"']?[ \\t]*[=:][ \\t]*)" + VALUE, "gi"), "$1<secret>"],
  [/([?&](?:key|token|sig|signature|auth|code|pass|password|secret|session|user)=)[^&\s"']+/gi, "$1<secret>"],
  [/(\b[a-z][a-z0-9+.-]{1,15}:\/\/)[^/\s@]{1,200}@/gi, "$1<secret>@", /:\/\/[^/\s@]{1,200}@/],
  [/\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|AIza[\w-]{20,}|eyJ[\w-]{8,}\.[\w-]{4,}(?:\.[\w-]*)?)/g, "<secret>"],
  [new RegExp("(\\b(?:ro\\.(?:boot\\.)?serialno|(?:device|phone|hardware)[ _-]serial(?:[ _-]?(?:number|no))?|serial (?:number|no))[\"']?\\]?[ \\t]*[=:][ \\t]*\\[?)" + VALUE, "gi"), "$1<id>"],
  [/(\b(?:android[ _-]?id|imei\d?|meid)["']?[ \t]*[=:]?[ \t]*)(?:"[^"\n]*"|(?=[a-f]*\d)[0-9a-f]{14,16}\b)/gi, "$1<id>"],
  [/(\bb?ssid["']?[ \t]*[=:]?[ \t]*)"[^"\n]*"/gi, "$1<name>"],
  [/(\bssid[ \t]*[=:][ \t]*)[^,;"\s][^,;"\n]*/gi, "$1<name>"],
];
export function scrubSecrets(s) {
  for (const [re, to, may] of SECRETS) if (!may || may.test(s)) s = s.replace(re, to);
  return s;
}

// A driver's four-number version stays (conformance 1.4.0.0); never a home network's address or one with a port, whatever the word before it
const VERSION_BEFORE = /\b(?:conformance|version|driver|vulkan|api|firmware|sdk)[ :=]{0,3}v?$/i;
const HOME = /^(?:10|127|192\.168|169\.254|172\.(?:1[6-9]|2\d|3[01])|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.|:/;
const address = (m, at, all) => !HOME.test(m) && VERSION_BEFORE.test(all.slice(Math.max(0, at - 24), at)) ? m : "<address>";

// The app cleans the log; this is a second net for a path, a file name, an e-mail or an address it missed (the same rules as the app's Feedback.scrub), and for the players' names
export function scrubLog(s) {
  return noFileNames(scrubNames(s)
    .replace(/(?:content|file|smb|s?ftp|nfs):\/\/\S*/gi, "<path>")
    .replace(/(?:\b(?:tree|document)\/)?\b(?:primary|[0-9a-f]{4}-[0-9a-f]{4})%3A\S*|\b(?:tree|document)\/(?:primary|[0-9a-f]{4}-[0-9a-f]{4}):\S*/gi, "<path>")
    .replace(/(?<![\w.:])(?:\/home\/[^\s/]+\/|\/Users\/|\/Volumes\/)\S*|(?<![\w:\\])\\\\[\w.$-]+\\\S*/g, "<path>")
    .replace(/(?<![\w.])\/(?:storage|sdcard|data|mnt)(?:\/\S*)?/g, "<path>")
    .replace(/\b[a-z]:[\\/]\S*/gi, "<path>")
    .replace(/[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+/g, "<mail>")   // bounded: an unbounded run before @ took seconds on a long token
    .replace(/\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b/g, address)
    .replace(/(?<![\w:])(?:fe80:(?:[0-9a-f]{0,4}:){1,6}|(?:2[0-9a-f]{3}|f[cd][0-9a-f]{2}):(?:[0-9a-f]{0,4}:){2,6})[0-9a-f]{1,4}(?![\w:])/gi, "<address>")
    .replace(/\b[0-9a-f]{2}(?::[0-9a-f]{2}){5}\b|(?<![\w-])[0-9a-f]{2}(?:-[0-9a-f]{2}){5}(?![\w-])/gi, "<address>"));
}

// The files a player has (games of every console, saves, keys); not .nso, .npdm, .log or .tsv: the names the engine's own lines use
const FILE_EXT = /\.(?:nsp|nsz|xci|xcz|nup|nca|ncz|nro|rar|zip|7z|iso|wbfs|rvz|gcz|gcm|ciso|wia|wad|tgc|nfs|dol|wua|wud|wux|wuhb|rpx|cia|zcia|3ds|3dsx|z3dsx|cci|zcci|cxi|zcxi|gb|gbc|gba|nds|dsi|z64|n64|v64|srm|keys|sav)\b/gi;
const NAME_END = /[\s<>\/\\:;=,"']/;
// Each word that ends in one of them as <file>. The extension is looked for first and the word walked back from it: a pattern that begins with the word took
// seconds on a long one
function noFileNames(s) {
  let out = "", from = 0;
  for (const m of s.matchAll(FILE_EXT)) {
    if (m.index < from) continue;
    let a = m.index;
    while (a > from && !NAME_END.test(s[a - 1])) a--;
    out += s.slice(from, a) + "<file>";
    from = m.index + m[0].length;
  }
  return out + s.slice(from);
}

// The log for the issue: all of it when it fits in room, else its start and end with a line between; [text, whether it was cut]
export function fitLog(log, room) {
  if (log.length <= room) return [log, false];
  const mark = "\n… (cortado aquí; el registro completo, si se pudo guardar, está en el enlace de arriba / cut here; the whole log, if it could be saved, is at the link above) …\n";
  const keep = Math.max(0, room - mark.length);
  const head = Math.floor(keep / 3);
  return [log.slice(0, head) + mark + log.slice(log.length - (keep - head)), true];
}

// The issue's body: the report box (read back by the weekly summary like the other reports), the player's words, the pictures, the log folded
export function issueBody({ report, what, log }, pics, logUrl, savedNote, plain, quiet) {
  let body = "### Datos del reporte (los llenó la app) / Report data (filled in by the app)\n\n```text\n" + report.replace(/```/g, "'''") + "\n```\n\n"
    + "### ¿Qué pasó? / What happened?\n\n" + (what ? plain(what) : "_No response_") + "\n\n";
  if (pics.length) body += "### Capturas / Pictures\n\n" + pics.map((u, i) => `![${i + 1}](${u})`).join("\n") + "\n\n";
  if (savedNote) body += savedNote + "\n\n";
  const foot = "---\n_Enviado desde la app (Reportar desde otro emulador), sin cuenta de GitHub. / Sent from the app (Report from another emulator), without a GitHub account._\n";
  if (log) {
    const open = "<details><summary>Registro del otro emulador (limpiado por la app) / The other emulator's log (cleaned by the app)</summary>\n\n"
      + (logUrl ? `Registro completo / Whole log: ${logUrl}\n\n` : "") + "```text\n";
    const close = "\n```\n</details>\n\n";
    const room = ISSUE_MAX - body.length - open.length - close.length - foot.length - 200;
    const [text] = fitLog(quiet(log.replace(/```/g, "'''")), room);
    body += open + text + close;
  }
  return body + foot;
}

export function b64utf8(s) {
  const bytes = new TextEncoder().encode(s);
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}

// The branch `adjuntos`, made from the default branch's head when it is not there yet; true when it is there
async function ensureBranch(gh, repo) {
  const r = await gh("GET", `https://api.github.com/repos/${repo}/git/ref/heads/${BRANCH}`);
  if (r.ok) return true;
  if (r.status !== 404) return false;
  const info = await gh("GET", `https://api.github.com/repos/${repo}`);
  if (!info.ok) return false;
  const def = (await info.json()).default_branch || "main";
  const head = await gh("GET", `https://api.github.com/repos/${repo}/git/ref/heads/${def}`);
  if (!head.ok) return false;
  const sha = (await head.json()).object.sha;
  const made = await gh("POST", `https://api.github.com/repos/${repo}/git/refs`, { ref: `refs/heads/${BRANCH}`, sha });
  return made.ok || made.status === 422;   // 422: made meanwhile
}

async function putFile(gh, repo, path, b64, message) {
  const r = await gh("PUT", `https://api.github.com/repos/${repo}/contents/${path}`, { message, content: b64, branch: BRANCH });
  return r.ok;
}

// The route. h: worker.js's helpers {json, overLimit, plain, quiet, reportKey, ghGet, hmacHex, keySecret}
export async function otherReport(req, env, repo, h) {
  if (req.headers.get("X-3decker-NX") !== "1") return h.json({ error: "forbidden" }, 403);
  const got = await readJson(req, BODY_MAX);
  if (got.error) return h.json({ error: got.error }, got.status);
  const v = validate(got.d);
  if (v.error) return h.json({ error: v.error }, v.status);
  const mark = await sendMark(req, env, "other", [v.title, v.report, v.what, v.log, ...v.images], h);
  const was = await sentBefore(mark);
  if (was) return h.json(was);
  const limited = await h.overLimit(req, env, "other");
  if (limited) { forget(mark); return h.json({ error: "limit", message: limited }, 429); }
  if (!env.GITHUB_TOKEN) { forget(mark); return h.json({ error: "not set up" }, 503); }

  const twin = await twinIssue(env, repo, mark, h);
  if (twin) return h.json(twin);
  const gh = (method, url, payload) => fetch(url, {
    method,
    headers: { "Authorization": `Bearer ${env.GITHUB_TOKEN}`, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "3decker-NX-reports-worker", ...(payload ? { "Content-Type": "application/json" } : {}) },
    body: payload ? JSON.stringify(payload) : undefined,
  });

  const folder = `adjuntos/${new Date().toISOString().slice(0, 10)}-${crypto.randomUUID().slice(0, 8)}`;
  const raw = p => `https://raw.githubusercontent.com/${repo}/${BRANCH}/${p}`;
  const pics = [];
  let logUrl = "", lost = 0;
  const logTooBig = v.log.length > ISSUE_MAX - 16000;   // a log that will not fit in the issue is kept whole as a file
  if (v.images.length || logTooBig) {
    const ok = await ensureBranch(gh, repo).catch(() => false);
    for (let i = 0; i < v.images.length; i++) {
      const p = `${folder}/${i + 1}.jpg`;
      const clean = ok ? cleanJpeg(v.images[i]) : null;   // no camera data, whoever sent it; not a whole JPEG: not saved
      if (clean && await putFile(gh, repo, p, clean, `Report picture ${i + 1}`).catch(() => false)) pics.push(raw(p));
      else lost++;
    }
    if (logTooBig && ok && await putFile(gh, repo, `${folder}/log.txt`, b64utf8(h.quiet(v.log)), "Report log").catch(() => false))
      logUrl = `https://github.com/${repo}/blob/${BRANCH}/${folder}/log.txt`;
  }
  const note = lost ? `_${lost} captura(s) no se pudieron guardar / ${lost} picture(s) could not be saved._` : "";
  const body = issueBody(v, pics, logUrl, note, h.plain, h.quiet);
  const labels = v.log ? [RESULTS[v.result], "automatico", "log"] : [RESULTS[v.result], "automatico"];
  const made = await gh("POST", `https://api.github.com/repos/${repo}/issues`, { title: h.quiet(v.title), body: body + markLine(mark), labels }).catch(e => { forget(mark); throw e; });
  if (!made.ok) { forget(mark); return h.json({ error: "github", status: made.status }, 502); }
  const issue = await made.json();
  await gh("POST", issue.url + "/labels", { labels: ["otro-emulador"] }).catch(() => null);
  return h.json(sent(mark, { number: issue.number, url: issue.html_url, key: await h.reportKey(env, issue.number) }));
}
