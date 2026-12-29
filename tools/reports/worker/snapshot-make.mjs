// node snapshot-make.mjs <snapshot.js to write> <issues.json> [highest number]: the older reports, already reduced to what /compat and /community.tsv
// count (see reports.js). issues.json: GitHub's pages of issues, [[…], […]]. Run by tools/release/reports_snapshot.py in 3decker-NX, beside compat.js and community.js.
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { fromIssue } from "./compat.js";
import { report } from "./community.js";

export const COMPAT_FIELDS = ["name", "tid", "cat", "gpu", "fps", "app", "elsewhere"];
export const COMMUNITY_FIELDS = ["id", "console", "name", "cat", "rating", "fps", "app", "gpu", "device", "elsewhere", "result"];

// Only what the two pages use stays: the GPU, phone, stars and fps of a report that does not say the game works are in no count (but a slow one's fps on /compat)
const table = i => { const r = fromIssue(i); return r && { ...r, gpu: r.cat === "works" ? r.gpu : "", fps: r.cat === "works" || r.cat === "performance" ? r.fps : 0 }; };
const list = i => { const r = report(i); return r && (r.cat === "works" ? r : { ...r, rating: 0, fps: 0, gpu: "", device: "" }); };

// The newest ones are left to the timer (grow.js) and to GitHub's list, so one marked invalid or duplicate soon after is not counted for good
export const LEAVE = 200;

export function snapshot(issues, made, to = Math.max(0, ...issues.map(i => i.number)) - LEAVE) {
  const by = new Map(issues.filter(i => i.number <= to).map(i => [i.number, i]));   // a report sent between two pages is in both
  const all = [...by.values()].sort((a, b) => b.number - a.number);
  if (!all.length) throw new Error("no reports");
  const rows = (read, fields) => "[\n" + all.map(read).filter(Boolean).map(r => JSON.stringify(fields.map(f => r[f]))).join(",\n") + "\n]";
  return `// Written by snapshot-make.mjs: do not edit. The reports up to #${all[0].number} (public data the two pages show; see reports.js)
export const COMPAT_FIELDS = ${JSON.stringify(COMPAT_FIELDS)};
export const COMMUNITY_FIELDS = ${JSON.stringify(COMMUNITY_FIELDS)};
export const SNAPSHOT = { to: ${all[0].number}, made: "${made}", compat: ${rows(table, COMPAT_FIELDS)}, community: ${rows(list, COMMUNITY_FIELDS)} };
`;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [out, file, to] = process.argv.slice(2);
  const text = snapshot(JSON.parse(readFileSync(file, "utf8")).flat(), new Date().toISOString().slice(0, 10), to ? Number(to) : undefined);
  writeFileSync(out, text);
  console.log(text.split("\n")[0].slice(3));
}
