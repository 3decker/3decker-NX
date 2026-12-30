// A [Works] report has nothing left to do: it is closed as completed once everything is on it (labels, link, log). Never "not_planned": the lists of
// games leave those out as junk. It stays open when the player says something is still wrong (better but not completely, the same, the sound).
const WRONG = new Set(["mejor-no-del-todo", "sigue-igual", "sonido"]);

export function closesItself(kind, labels) { return kind === "works" && !(labels || []).some(l => WRONG.has(l)); }

// h: {github}. If GitHub refuses, the report just stays open
export async function closeDone(env, issue, kind, labels, h) {
  if (!closesItself(kind, labels)) return false;
  const r = await h.github(env, issue.url, { state: "closed", state_reason: "completed" }, "PATCH").catch(() => null);
  return !!(r && r.ok);
}
