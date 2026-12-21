#!/usr/bin/env python3
"""Group the community's crash reports by the same crash, so one fix is aimed at the crash that hits the most players.

Reads the reports of 3decker/3decker-NX-reports (through `gh`, or a folder made by --save) and, for each report labelled
`crash`, the app's fields (game, version, GPU, driver, app version, crash_android) and the attached game log's crash
lines: `[dm] CRASH sig=… pc=… lr=…`, `[dm] fault: …`, `[dm] crash thread: …`, `[dm] bt: …`. A crash's fingerprint is the
game, the signal, where it stopped (pc: a module and offset; addresses inside the app's library are kept as offsets)
and the thread's name. Reports with no crash line in their log are grouped by the tombstone's line the app adds (crash_native: thread, signal,
first frame) when there is one, else by Android's exit reason.

Standard library only; run with `python -I`. Prints Markdown (or --json).
  python -I tools/reports/group_crashes.py                       # read the reports through gh
  python -I tools/reports/group_crashes.py --save DIR            # also keep them in DIR (issues.json, c<N>.json)
  python -I tools/reports/group_crashes.py --from DIR            # read DIR instead of GitHub
  python -I tools/reports/group_crashes.py --since 1.5.3         # only reports from that app version on
"""
import argparse, json, os, re, subprocess, sys
from collections import defaultdict

REPO = "3decker/3decker-NX-reports"   # the app's Send button: the Worker opens the issue here
FORMS = "3decker/3decker-NX"            # Open GitHub: the player's own account, the app repo's issue forms
# Android's ApplicationExitInfo reasons (https://developer.android.com/reference/android/app/ApplicationExitInfo)
REASONS = {"1": "exited by itself", "2": "killed by a signal", "3": "low memory", "4": "Java crash", "5": "native crash",
           "6": "not responding (ANR)", "10": "stopped by the user", "13": "Android cleaned up empty processes"}


def gh(*args):
    return subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout


def load(src, save):
    if src:
        issues = json.load(open(os.path.join(src, "issues.json"), encoding="utf-8"))
        comments = {i["number"]: json.load(open(os.path.join(src, f"c{i['number']}.json"), encoding="utf-8")) for i in issues}
        return issues, comments
    issues, comments = [], {}
    for repo, off in ((REPO, 0), (FORMS, 100000)):   # the forms' issues get numbers past the reports' so the two never mix
        for i in json.loads(gh("issue", "list", "-R", repo, "-s", "all", "-L", "1000", "--json", "number,title,labels,state,createdAt,body")):
            crash = any(l["name"] == "crash" for l in i["labels"]) or (repo == FORMS and re.search(r"crash|cierra|se cerr", i["title"], re.I))
            if not crash:
                continue
            if repo == FORMS:
                i["labels"] = i["labels"] + [{"name": "crash"}]
            comments[i["number"] + off] = json.loads(gh("api", f"repos/{repo}/issues/{i['number']}/comments", "--paginate") or "[]")
            i["number"] += off
            issues.append(i)
    if save:
        os.makedirs(save, exist_ok=True)
        json.dump(issues, open(os.path.join(save, "issues.json"), "w", encoding="utf-8"))
        for n, c in comments.items():
            json.dump(c, open(os.path.join(save, f"c{n}.json"), "w", encoding="utf-8"))
    return issues, comments


def field(body, key):
    m = re.search(r"^" + re.escape(key) + r": (.*)$", body, re.M)
    return m.group(1).strip() if m else ""


def vkey(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3]) or (0,)


def where(s):
    """pc=main+0x2621b0 / pc=0x6cb489319c (libnxhost.so+0x47d19c) -> the module+offset part"""
    m = re.search(r"\(([\w.]+\+0x[0-9a-f]+)\)", s)
    if m:
        return m.group(1)
    m = re.match(r"([\w.]+\+0x[0-9a-f]+)", s)
    return m.group(1) if m else re.sub(r"0x[0-9a-f]+", "0x…", s)


def crash_of(log):
    c = {}
    for ln in log.split("\n"):
        if ln.startswith("[dm] CRASH ") and "pc" not in c:
            m = re.search(r"sig=(\d+) addr=(\S+) pc=(.*?) lr=(.*?) sp=", ln)
            if m:
                c.update(sig=m.group(1), addr=m.group(2), pc=where(m.group(3)), lr=where(m.group(4)))
        elif ln.startswith("[dm] fault: ") and "fault" not in c:
            c["fault"] = ln[len("[dm] fault: "):].split(",")[0]
        elif ln.startswith("[dm] crash thread: ") and "thread" not in c:
            m = re.search(r"'([^']*)'", ln)
            name = m.group(1) if m else ln[len("[dm] crash thread: "):].split(";")[0]
            c["thread"] = re.sub(r"0x[0-9A-Fa-f]{6,}", "0x…", name)
        elif ln.startswith("[dm] bt: ") and "bt" not in c:
            c["bt"] = " ".join(where(x) for x in ln[len("[dm] bt: "):].split()[:6] if "+" in x or x.startswith("("))
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="src")
    ap.add_argument("--save")
    ap.add_argument("--since", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    issues, comments = load(a.src, a.save)
    groups = defaultdict(list)
    for i in issues:
        if not any(l["name"] == "crash" for l in i["labels"]):
            continue
        b = i["body"]
        app = field(b, "app")
        if a.since and vkey(app) < vkey(a.since):
            continue
        log = "\n".join(x.get("body", "") for x in comments.get(i["number"], []))
        c = crash_of(log)
        game = re.sub(r"\s*\(0100[0-9A-F]+\)$", "", field(b, "game")) or i["title"]
        if "pc" in c:
            key = (game, f"signal {c['sig']} at {c['pc']}", c.get("thread", "?"))
        elif c.get("bt"):   # logs before 1.5.5 could lose the CRASH line in the trim, but keep the backtrace
            key = (game, f"crash in {c['bt'].split()[0]} (the log lost its CRASH line)", c.get("thread", "?"))
        elif field(b, "crash_native"):   # 1.6.1 on: Android's tombstone of a native crash (thread, signal, fault, first frames), for a log with no crash line
            w = field(b, "crash_native")
            sig = re.search(r"(?:^|, )(SIG[A-Z0-9]+|signal \d+)", w)
            top = w.split("; ", 1)[1].split(" ")[0] if "; " in w else "?"
            top = "code outside any library (the game's?)" if top.startswith("0x") else top   # an address differs from run to run
            th = re.match(r"thread '([^']*)'", w)
            key = (game, f"{sig.group(1) if sig else 'native crash'} at {top} (Android's tombstone, no crash line in the log)", th.group(1) if th else "?")
        else:
            r = field(b, "crash_android")
            code = r.split(",")[0].replace("reason ", "")
            st = re.search(r"status (\d+)", r)
            why = REASONS.get(code, f"reason {code}" if code else "no exit reason")
            key = (game, f"no crash line in the log; Android: {why}" + (f", status {st.group(1)}" if st and st.group(1) != "0" else ""), "")
        groups[key].append(dict(n=i["number"], state=i["state"], app=app, gpu=field(b, "gpu"), driver=field(b, "driver")[:40],
                                version=field(b, "game_version"), log=len(log), **c))
    out = sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    if a.json:
        json.dump([dict(game=k[0], where=k[1], thread=k[2], reports=v) for k, v in out], sys.stdout, indent=1, ensure_ascii=False)
        return
    print(f"# Crash groups ({sum(len(v) for _, v in out)} reports, {len(out)} groups)\n")
    for (game, w, thread), rs in out:
        print(f"## {game}: {len(rs)} report(s)\n- **Where:** {w}" + (f", thread «{thread}»" if thread else ""))
        bt = next((r["bt"] for r in rs if r.get("bt")), "")
        if bt:
            print(f"- **Backtrace:** `{bt}`")
        f = next((r["fault"] for r in rs if r.get("fault")), "")
        if f:
            print(f"- **Fault:** {f}; addresses {', '.join(sorted({r['addr'] for r in rs if r.get('addr')}))}")
        print(f"- **App versions:** {', '.join(sorted({r['app'] for r in rs}, key=vkey))}")
        print(f"- **GPUs:** {', '.join(sorted({r['gpu'] for r in rs}))}")
        print(f"- **Reports:** {', '.join(('#%d' % r['n'] if r['n'] < 100000 else 'app #%d' % (r['n'] - 100000)) + ('' if r['state'] == 'OPEN' else ' (closed)') for r in sorted(rs, key=lambda r: r['n']))}\n")


if __name__ == "__main__":
    main()
