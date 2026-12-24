#!/usr/bin/env python3
"""3DECKER-NX (report #724): the memory of the shader split, in its log. Android closed a phone's split for low memory three times and the log could not say
who used it. While shader_split.py's main runs on the phone, a line at the start, every 15 s and at each new peak:
  memory: build 412 MB, peak 455, swap 120; helpers 2: 300 MB, swap 0; phone 5392 MB available, swap 2104 free; pressure some 0.12 full 0.00
build: this process (VmRSS, VmHWM, VmSwap); helpers: its child processes together, when it has any; phone: /proc/meminfo's MemAvailable and SwapFree;
pressure: /proc/pressure/memory's avg10, where Android lets an app read it. Numbers only. Nothing else reads the line, and nothing the split writes
depends on it; a number that cannot be read is left out and no error leaves this module."""
import os, sys, threading, time

TICK, EVERY, STEP = 1.0, 15.0, 64   # seconds between looks, seconds between lines, MB above the last line's peak that make a new one

def fields(path, names):
    """{name: MB} of a /proc file's 'Name:   123 kB' lines; PPid as it is"""
    out = {}
    try:
        with open(path, encoding='ascii', errors='replace') as f:
            for l in f:
                k, _, v = l.partition(':')
                if k in names and v.split(): out[k] = int(v.split()[0]) if k == 'PPid' else int(v.split()[0]) >> 10
    except (OSError, ValueError): pass
    return out

def children(proc, pid):
    """The status of each process started by pid, directly or through another"""
    try: ids = [int(d) for d in os.listdir(proc) if d.isdigit()]
    except OSError: return []
    st = {i: fields(f'{proc}/{i}/status', ('PPid', 'VmRSS', 'VmSwap')) for i in ids if i != pid}
    seen, todo = [], [pid]
    while todo:
        p = todo.pop()
        for i in [i for i, s in st.items() if s.get('PPid') == p]: seen.append(st.pop(i)); todo.append(i)
    return seen

def pressure(proc):
    out = []
    try:
        with open(f'{proc}/pressure/memory', encoding='ascii', errors='replace') as f:
            for l in f:
                w = l.split()
                if len(w) > 1 and w[0] in ('some', 'full') and w[1].startswith('avg10='): out.append(f'{w[0]} {float(w[1][6:]):.2f}')
    except (OSError, ValueError): pass
    return ' '.join(out)

def sample(proc='/proc', pid=None):
    """(the peak to compare, the line), None where there is no /proc"""
    me = fields(f'{proc}/self/status', ('VmRSS', 'VmHWM', 'VmSwap'))
    if 'VmRSS' not in me: return None
    kids = children(proc, os.getpid() if pid is None else pid)
    rss, swap = (sum(k.get(n, 0) for k in kids) for n in ('VmRSS', 'VmSwap'))
    parts = [f'build {me["VmRSS"]} MB, peak {me.get("VmHWM", me["VmRSS"])}, swap {me.get("VmSwap", 0)}']
    if kids: parts.append(f'helpers {len(kids)}: {rss} MB, swap {swap}')
    ph = fields(f'{proc}/meminfo', ('MemAvailable', 'SwapFree'))
    if 'MemAvailable' in ph: parts.append(f'phone {ph["MemAvailable"]} MB available' + (f', swap {ph["SwapFree"]} free' if 'SwapFree' in ph else ''))
    if p := pressure(proc): parts.append('pressure ' + p)
    # the most this process held (VmHWM also has a spike between two looks), or what all of them hold now with what went to swap
    return max(me.get('VmHWM', 0), me['VmRSS'] + me.get('VmSwap', 0) + rss + swap), 'memory: ' + '; '.join(parts)

def say(line):
    """The whole line in one write to the log's file: print's text and its line end are two, and a progress line of the split's thread could be cut by them"""
    b = (line + '\n').encode('ascii')
    try: fd = sys.stdout.fileno()
    except (AttributeError, OSError, ValueError): sys.stdout.write(line + '\n'); return
    os.write(fd, b)

class Watch:
    """with Watch(): the lines while the block runs; nothing off the phone (on: a test's)"""
    def __init__(self, on=None, proc='/proc', pid=None, out=say, clock=time.monotonic):
        self.on, self.proc, self.pid, self.out, self.clock = sys.platform == 'android' if on is None else on, proc, pid, out, clock
        self.top, self.at, self.end, self.thread = None, 0.0, threading.Event(), None

    def look(self):
        got = sample(self.proc, self.pid)
        if got is None: return False
        peak, line = got; now = self.clock()
        if self.top is None or now - self.at >= EVERY or peak >= self.top + STEP:
            self.out(line); self.at = now; self.top = max(peak, self.top or 0)
        return True

    def run(self):
        try:
            while not self.end.wait(TICK) and self.look(): pass
        except Exception: pass   # a line of the log is never worth the build

    def __enter__(self):
        try:
            if self.on and self.look():
                self.thread = threading.Thread(target=self.run, name='split-mem', daemon=True); self.thread.start()
        except Exception: pass
        return self

    def __exit__(self, *exc):
        self.end.set()
        if self.thread: self.thread.join(5)
        return False
