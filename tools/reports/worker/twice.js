// The same post sent twice (a second tap, a request the phone's network layer repeated): #512 and #513 were one report 5 seconds apart. The second is answered with
// the first one's number, url and key, and nothing is posted. Goes beside worker.js in 3decker-NX-reports/worker.
//
// "The same" is an HMAC, with the Worker's secret, of the sender, the route and every field as sent, log and pictures included: one different character is another
// report, and so is the same text from another phone. The mark is written in the issue as an HTML comment, which GitHub does not show; nothing can be read from it, and
// it does not link two different reports of one phone. It is looked for in two places, neither of which costs a KV write:
//   - this copy of the Worker's memory: a first post still on its way is waited for;
//   - the newest issues of the repository (one read), when another copy of the Worker took the first.
// Only posts of the last WINDOW_MS count. Whatever fails here (no secret, GitHub slow or down) means "not sent before": a report twice, never a report lost.

export const WINDOW_MS = 10 * 60 * 1000;
export const WAIT_MS = 12000;   // the app waits 30 s for an answer
const KEEP = 200;
const seen = new Map();   // mark -> {at, out}: out null while the first post is on its way

const pause = ms => new Promise(r => setTimeout(r, ms));

// h: worker.js's helpers {hmacHex, keySecret, ghGet, reportKey}. null when there is nothing to tell a sender by
export async function sendMark(req, env, route, fields, h) {
  try {
    let ip = req.headers.get("CF-Connecting-IP") || "";
    if (!ip) return null;
    if (ip.includes(":")) ip = ip.split(":").slice(0, 4).join(":") + "::/64";
    return await h.hmacHex(h.keySecret(env) + "|twice", JSON.stringify([route, ip, ...fields]), 32);
  } catch { return null; }
}

// The first post's answer when this copy of the Worker took it, or null: this one is the first (or the first failed), and it is marked as on its way
export async function sentBefore(mark, wait = WAIT_MS, step = 250) {
  if (!mark) return null;
  const until = Date.now() + wait;
  for (;;) {
    const was = seen.get(mark), now = Date.now();
    if (!was || now - was.at > WINDOW_MS) break;
    if (was.out) return was.out;
    if (now >= until) break;   // the first never ended: this one goes
    await pause(step);
  }
  seen.delete(mark);
  seen.set(mark, { at: Date.now(), out: null });
  while (seen.size > KEEP) seen.delete(seen.keys().next().value);
  return null;
}

// The issue already opened by the same post, as its answer {number, url, key}, or null
export async function twinIssue(env, repo, mark, h) {
  if (!mark) return null;
  try {
    const ask = h.ghGet(env, `https://api.github.com/repos/${repo}/issues?state=all&sort=created&direction=desc&per_page=15`);
    const r = await Promise.race([ask, pause(4000)]);
    const list = r && r.ok ? await r.json() : null;
    if (!Array.isArray(list)) return null;
    const i = list.find(x => String(x.body || "").includes(markLine(mark).trim()) && Date.now() - Date.parse(x.created_at) < WINDOW_MS);
    return i ? sent(mark, { number: i.number, url: i.html_url, key: await h.reportKey(env, i.number) }) : null;
  } catch { return null; }
}

export function markLine(mark) { return mark ? `\n<!-- envio ${mark} -->\n` : ""; }

export function sent(mark, out) { if (mark) seen.set(mark, { at: Date.now(), out }); return out; }
// The post failed: the same one may be sent again at once
export function forget(mark) { if (mark) seen.delete(mark); }
