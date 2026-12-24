// POST /report's "continues an earlier report" (app 1.7.0+): a player types the number of an earlier report (311 or #311) in the report form
// (FeedbackFlow.java), and the app sends it as `continues`. When it is an issue of the reports repository (not a pull request), the new report is
// opened as before with a line "Continúa #N / Continues #N" above its data box and the label `continuacion` (added apart, so a refused label never
// loses the report), and one short comment on #N links the new one ("Continuación desde la app: #M"). Nothing else is written to #N: no label,
// state or edit. A number that is not an existing issue, a pull request, or a lookup that fails: the report is opened as before, unlinked.
// Guards: the /report route's own checks and counts (overLimit "report") run first; besides, #N gets at most CONT_PER_DAY such comments a day
// (KV LIMITS, key cont:<day>:<N>); past it the new report still says "Continúa #N" but no comment is posted. The follow-up key (reportKey) is the
// new issue's, as for any report: nothing here touches it.
// Goes beside worker.js in 3decker-NX-reports/worker (written in 3decker-NX's tools/reports/worker; see README.md there).

export const LABEL = "continuacion";
export const CONT_PER_DAY = 5;
// "Does it work now?" (app 1.8.0+, WorksNow.java): the player was asked after the game ran in a newer version. The new report says follow_up: fixed, better or same and gets
// one of these labels; the comment on #N says it in words. #N itself is not reopened, whatever the answer: anybody can type a number, and the new report is open and linked
export const ANSWERS = {
  fixed: { label: "ya-funciona", words: "ya funciona / it works now" },
  better: { label: "mejor-no-del-todo", words: "mejor, pero no del todo / better, but not completely" },
  same: { label: "sigue-igual", words: "sigue igual / still the same" },
};
// The comment on #N; askdev.js's APP_POSTS leaves it out of /followup/check (the Worker posts it with the owner's token)
export const LINK_PREFIX = "Continuación desde la app: #";

// The earlier report's number the app sent (a number, or "311" / "#311"), or 0 for none or anything else
export function continuesOf(d) {
  if (!d || typeof d !== "object" || (typeof d.continues !== "number" && typeof d.continues !== "string")) return 0;
  const m = /^#?\s*(\d{1,7})$/.exec(String(d.continues).trim());
  if (!m) return 0;
  const n = Number(m[1]);
  return n > 0 ? n : 0;
}

// The new issue's first line (a real reference, so GitHub links the two)
export function continuesLine(n) { return `**Continúa #${n} / Continues #${n}**`; }

export function linkComment(m, answer) { return `${LINK_PREFIX}${m}` + (answer ? ` (${answer.words})` : ""); }

// The answer in a report's lines (its follow_up), or null
export function answerOf(report) {
  const m = /^follow_up: *(fixed|better|same)$/m.exec(String(report || ""));
  return m ? ANSWERS[m[1]] : null;
}

// #n when it is an issue of repo (open or closed, not a pull request, not locked), else null. h: {ghGet}
export async function findEarlier(env, repo, n, h) {
  if (!n) return null;
  const r = await h.ghGet(env, `https://api.github.com/repos/${repo}/issues/${n}`).catch(() => null);
  if (!r || !r.ok) return null;
  let i;
  try { i = await r.json(); } catch { return null; }
  if (!i || i.pull_request || i.number !== n || i.locked) return null;
  if (i.repository_url && !String(i.repository_url).endsWith("/repos/" + repo)) return null;   // moved to another repository
  return { number: n, url: i.url };
}

// Whether #n may get one more link comment today (KV; without KV: yes, the route's own count still holds)
export async function mayLink(env, n) {
  if (!env.LIMITS) return true;
  const key = `cont:${new Date().toISOString().slice(0, 10)}:${n}`;
  const had = Number(await env.LIMITS.get(key).catch(() => 0) || 0);
  if (had >= CONT_PER_DAY) return false;
  await env.LIMITS.put(key, String(had + 1), { expirationTtl: 172800 }).catch(() => null);
  return true;
}

// After the new issue m is open: its label, then the one comment on #n. h: {github}. Failures are ignored: the report is already there
export async function linkBoth(env, repo, earlier, issue, h, answer = null) {
  await h.github(env, issue.url + "/labels", { labels: [LABEL] }).catch(() => null);
  if (!(await mayLink(env, earlier.number))) return false;
  const c = await h.github(env, `https://api.github.com/repos/${repo}/issues/${earlier.number}/comments`, { body: linkComment(issue.number, answer) }).catch(() => null);
  return !!(c && c.ok);
}
