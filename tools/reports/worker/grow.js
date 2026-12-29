// The Worker's timer (scheduled in worker.js, once an hour): the reports newer than snapshot.js, reduced to the same rows, are kept in KV (LIMITS, key
// snap:rows), so /compat and /community.tsv never fall behind when nobody deploys a new snapshot. Public data only, the same the two pages show.
// Reports of the last HOLD hours are not kept yet: the pages read them from GitHub, so one marked invalid or duplicate meanwhile is left out.
// When the pages of GitHub do not reach the kept ones, nothing is written: a hole would never be seen again; the pages say how many are missing.
import { readReports, kept, KEY } from "./reports.js";
import { fromIssue } from "./compat.js";
import { report } from "./community.js";
import { SNAPSHOT, COMPAT_FIELDS, COMMUNITY_FIELDS } from "./snapshot.js";

export const HOLD = 6 * 3600e3;

// The same as snapshot-make.mjs: only what the two pages use stays
const table = i => { const r = fromIssue(i); return r && { ...r, gpu: r.cat === "works" ? r.gpu : "", fps: r.cat === "works" || r.cat === "performance" ? r.fps : 0 }; };
const list = i => { const r = report(i); return r && (r.cat === "works" ? r : { ...r, rating: 0, fps: 0, gpu: "", device: "" }); };
const row = (r, fields) => r && fields.map(f => r[f]);

export async function grow(env, repo, now = Date.now()) {
  const old = await kept(env, true);   // an unreadable KV throws: writing then would lose the rows kept before
  const state = await readReports(env, repo, i => ({ n: i.number, at: Date.parse(i.created_at), c: row(table(i), COMPAT_FIELDS), m: row(list(i), COMMUNITY_FIELDS) }), old.to);
  if (state.gap) throw new Error(`reports #${state.gap.from} to #${state.gap.to} were not reached: nothing kept`);
  const add = state.reports.filter(r => r.at <= now - HOLD);
  if (!add.length) return { to: old.to, added: 0 };
  const to = Math.max(old.to, ...add.map(r => r.n));
  const rows = add.concat(old.rows).filter(r => r.n > SNAPSHOT.to).map(({ n, c, m }) => ({ n, c, m }));
  await env.LIMITS.put(KEY, JSON.stringify({ to, from: SNAPSHOT.to, rows }));
  return { to, added: add.length };
}
