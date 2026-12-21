#!/usr/bin/env python3
"""Smoke test on a phone: start each ready game, let it run, record whether it lived, its frame rate and a screenshot, then stop it.

Drives the app through its adb control interface (peanuts-docs/development/CONTROL.md): play, game do=stop, status.
Nothing is tapped; the game runs whatever its title screen or attract mode does. Standard library and adb only;
Pillow (when installed) adds the black-screen check and the picture comparison with an earlier run.

    python -I tools/smoke/smoke.py --out runs/2026-12-20 [--compare runs/2026-12-19] [--secs 75] [--games ID,ID]
           [--package dev.threedecker.nx.test] [--display ID]

Writes into --out: report.md, results.json, and per game <id>.png (the last screenshot), <id>-mid.png and <id>.log.
Exit status 1 when a game crashed or did not start.
"""
import argparse, json, os, re, subprocess, sys, time

def adb(*a, binary=False, timeout=60):
    r = subprocess.run(["adb", *a], capture_output=True, timeout=timeout)
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")

class Phone:
    def __init__(self, pkg, display):
        self.pkg, self.display, self.n = pkg, display, int(time.time())
        self.files = f"/sdcard/Android/data/{pkg}/files"

    def status(self):
        try: return json.loads(adb("shell", f"cat {self.files}/ctl/status.json"))
        except ValueError: return {}

    def cmd(self, name, wait=60, **extra):
        """One control command; waits for its answer (last_result with our token, not pending)"""
        self.n += 1; tok = f"smoke{self.n}"
        args = ["shell", "am", "start", "-n", f"{self.pkg}/dev.peanuts.ctl.Command", "-e", "cmd", name, "-e", "id", tok]
        for k, v in extra.items(): args += ["-e", k, str(v)]
        adb(*args)
        end = time.time() + wait
        while time.time() < end:
            time.sleep(1.5)
            for r in self.status().get("results") or []:
                if r.get("id") == tok and not r.get("pending"): return r
        return {"ok": False, "error": "no_answer_from_app"}

    def shot(self, path):
        a = ["exec-out", "screencap", "-p"] + (["-d", self.display] if self.display else [])
        data = adb(*a, binary=True)
        if data.startswith(b"\x89PNG"):
            open(path, "wb").write(data); return True
        return False

    def busy(self):
        """A build, Prepare job or game already running: the test must not cut it off"""
        s = self.status()
        if (s.get("build") or {}).get("running"): return "a build runs"
        if (s.get("job") or {}).get("state") == "running": return "a Prepare job runs"
        if (s.get("game") or {}).get("running"): return "a game runs"
        return None

FPS = re.compile(r"\[vk\] fps: ([\d.]+) game frames a second")
CRASH = re.compile(r"\[dm\] (CRASH .*|FATAL .*|fault: .*)")

def picture(path):
    """(mean brightness 0-255, share of near-black pixels, 32x18 grey thumbnail) or None without Pillow"""
    try:
        from PIL import Image
    except ImportError:
        return None
    im = Image.open(path).convert("L")
    if im.height > im.width: im = im.rotate(90, expand=True)
    small = im.resize((160, 90))
    px = list(small.getdata())
    return sum(px) / len(px), sum(p < 12 for p in px) / len(px), list(im.resize((32, 18)).getdata())

def differ(a, b):
    """Mean grey difference of two thumbnails, 0-255"""
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)

def run_game(ph, g, out, secs):
    tid = g["title_id"]; res = {"title_id": tid, "name": g["name"]}
    r = ph.cmd("play", wait=90, title_id=tid)
    if not r.get("ok"):
        res.update(verdict="did not start", why=f"{r.get('error')}: {r.get('message') or ''}".strip(": ")); return res
    t0 = time.time(); game = {}
    started_ms = int(t0 * 1000) - 5000   # the run record's "since" is the phone's clock: allow a little skew
    while time.time() - t0 < 60:   # its process comes up (or already ended: a crash in the first seconds is a crash, not "did not start")
        game = ph.status().get("game") or {}
        if game.get("title_id") == tid and (game.get("running") or (game.get("since") or 0) >= started_ms): break
        time.sleep(2)
    else:
        res.update(verdict="did not start", why="no game process within 60 s"); return res
    res["log"] = game.get("log")
    died, mid = (None if game.get("running") else (game.get("ended_as") or "ended")), False
    while not died and time.time() - t0 < secs:
        time.sleep(5)
        game = ph.status().get("game") or {}
        if not game.get("running"):
            died = game.get("ended_as") or "ended"; break
        if not mid and time.time() - t0 > secs / 2:
            mid = ph.shot(os.path.join(out, f"{tid}-mid.png"))
    res["secs"] = round(time.time() - t0)
    if not died: ph.shot(os.path.join(out, f"{tid}.png"))
    log = adb("shell", f"cat {ph.files}/logs/{res['log']}", timeout=120) if res.get("log") else ""
    if log: open(os.path.join(out, f"{tid}.log"), "w", encoding="utf-8").write(log)
    fps = [float(x) for x in FPS.findall(log)]
    res["fps"] = {"last": fps[-1], "min": min(fps[len(fps) // 2:]), "n": len(fps)} if fps else None
    res["crash"] = CRASH.findall(log)[:3]
    if died:
        res.update(verdict="crashed" if res["crash"] or died not in ("stopped",) else "ended", why=died)
    else:
        a = ph.cmd("game", wait=30, do="stop", confirm="true")
        time.sleep(4)
        res["verdict"] = "ran"
        if not a.get("ok"): res["why"] = "stop: " + str(a.get("error"))
    return res

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--compare")
    ap.add_argument("--secs", type=int, default=75)
    ap.add_argument("--games", help="title ids, comma separated (default: every ready game)")
    ap.add_argument("--package", default="dev.threedecker.nx.test")
    ap.add_argument("--display", help="screencap display id (a foldable's cover screen)")
    o = ap.parse_args()
    os.makedirs(o.out, exist_ok=True)
    ph = Phone(o.package, o.display)
    ph.cmd("status")
    if (b := ph.busy()): sys.exit(f"smoke: {b} on the phone; not starting (it would be cut off)")
    st = ph.status()
    games = [g for g in st.get("library") or [] if g.get("state") == "ready"]
    if o.games:
        want = set(o.games.split(",")); games = [g for g in games if g["title_id"] in want]
    app = st.get("app") or {}
    results = []
    for g in games:
        print(f"smoke: {g['name']} …", flush=True)
        r = run_game(ph, g, o.out, o.secs)
        p = os.path.join(o.out, f"{g['title_id']}.png")
        if os.path.exists(p) and (pic := picture(p)):
            r["bright"], r["black"] = round(pic[0], 1), round(pic[1], 3)
            if r["black"] > 0.97: r["verdict"] = "black screen"
            if o.compare and os.path.exists(q := os.path.join(o.compare, f"{g['title_id']}.png")) and (old := picture(q)):
                r["diff"] = round(differ(pic[2], old[2]), 1)
        print(f"   {r['verdict']}" + (f", {r['fps']['last']} fps" if r.get("fps") else ""), flush=True)
        results.append(r)
    prev = {}
    if o.compare and os.path.exists(pj := os.path.join(o.compare, "results.json")):
        prev = {r["title_id"]: r for r in json.load(open(pj, encoding="utf-8"))["results"]}
    json.dump({"app": app.get("build_id"), "commit": app.get("commit"), "driver": app.get("gpu_driver"), "secs": o.secs,
               "results": results}, open(os.path.join(o.out, "results.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    with open(os.path.join(o.out, "report.md"), "w", encoding="utf-8") as f:
        f.write(f"# Smoke test: {app.get('build_id')} ({app.get('commit')})\n\nDriver: {app.get('gpu_driver')}. Each game ran {o.secs} s untouched.\n\n")
        f.write("| Game | Result | fps (last / lowest) | Before | Picture change |\n|---|---|---|---|---|\n")
        for r in results:
            fp = f"{r['fps']['last']} / {r['fps']['min']}" if r.get("fps") else "–"
            b = prev.get(r["title_id"], {})
            bf = f"{b.get('verdict')}" + (f", {b['fps']['last']} fps" if b.get("fps") else "") if b else "–"
            dv = "–" if "diff" not in r else f"{r['diff']}" + (" ⚠" if r["diff"] > 60 else "")
            why = f" ({r['why']})" if r.get("why") else ""
            f.write(f"| {r['name']} | {r['verdict']}{why} | {fp} | {bf} | {dv} |\n")
        bad = [r for r in results if r["verdict"] in ("crashed", "did not start", "black screen")]
        for r in bad:
            f.write(f"\n## {r['name']}: {r['verdict']}\n\n")
            for l in r.get("crash") or []: f.write(f"    {l}\n")
        f.write("\nPicture change: mean grey difference of the last screenshot against the earlier run (0-255); a title screen moves, so only a large change (⚠) is worth a look.\n")
    print(f"smoke: {sum(r['verdict'] == 'ran' for r in results)} of {len(results)} ran; {os.path.join(o.out, 'report.md')}")
    sys.exit(1 if any(r["verdict"] in ("crashed", "did not start") for r in results) else 0)

if __name__ == "__main__":
    main()
