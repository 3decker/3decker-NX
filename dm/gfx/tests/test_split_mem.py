"""split_mem.py: the memory lines of the shader split's log (report #724), from a made-up /proc."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
import split_mem


class SplitMem(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.proc = Path(t.name); self.now = 0.0; self.lines = []
        self.me(412, 455, 120)
        self.put('meminfo', 'MemTotal:  8000000 kB\nMemAvailable:  5521408 kB\nSwapFree:  2154496 kB\n')
        self.put('pressure/memory', 'some avg10=0.12 avg60=0.00 avg300=0.00 total=1\nfull avg10=0.00 avg60=0.00 avg300=0.00 total=0\n')

    def put(self, name, text):
        p = self.proc / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding='ascii')

    def status(self, pid, ppid, rss, swap=0, hwm=0):
        self.put(f'{pid}/status', f'Name:\tx\nPPid:\t{ppid}\nVmHWM:\t{hwm << 10} kB\nVmRSS:\t{rss << 10} kB\nVmSwap:\t{swap << 10} kB\n')

    def me(self, rss, hwm, swap): self.status('self', 1, rss, swap, hwm)

    def watch(self, **k): return split_mem.Watch(on=True, proc=str(self.proc), pid=10, out=self.lines.append, clock=lambda: self.now, **k)

    def test_the_line(self):
        self.assertEqual(split_mem.sample(str(self.proc), 10)[1],
                         'memory: build 412 MB, peak 455, swap 120; phone 5392 MB available, swap 2104 free; pressure some 0.12 full 0.00')

    def test_children_of_children_and_no_others(self):
        self.status(11, 10, 100, 5); self.status(12, 11, 200); self.status(13, 1, 900)
        peak, line = split_mem.sample(str(self.proc), 10)
        self.assertIn('; helpers 2: 300 MB, swap 5; ', line)
        self.assertEqual(peak, 412 + 120 + 300 + 5)

    def test_what_cannot_be_read_is_left_out(self):
        (self.proc / 'pressure/memory').unlink(); (self.proc / 'meminfo').unlink()
        self.assertEqual(split_mem.sample(str(self.proc), 10)[1], 'memory: build 412 MB, peak 455, swap 120')
        (self.proc / 'self/status').unlink()
        with self.watch() as w: self.assertIsNone(w.thread)
        self.assertEqual(self.lines, [])

    def test_start_interval_and_peak(self):
        w = self.watch()
        def at(t): self.now = t; w.look(); return len(self.lines)
        self.assertEqual([at(0), at(1), at(14)], [1, 1, 1])
        self.assertEqual([at(15), at(16)], [2, 2])
        self.me(500, 532 + 63, 0); self.assertEqual(at(17), 2)
        self.me(500, 532 + 64, 0); self.assertEqual([at(18), at(19)], [3, 3])   # a spike between two looks: VmHWM has it
        self.assertIn('peak 596', self.lines[-1])
        self.assertEqual([at(32), at(33)], [3, 4])   # 15 s after the last line

    def test_the_thread_says_and_stops(self):
        with mock.patch.object(split_mem, 'TICK', 0.01), self.watch() as w:
            self.me(900, 900, 0)
            end = time.monotonic() + 10
            while len(self.lines) < 2 and time.monotonic() < end: time.sleep(0.01)
        self.assertFalse(w.thread.is_alive())
        self.assertEqual(len(self.lines), 2)

    def test_an_error_never_leaves(self):
        def bad(line): raise OSError('the log is gone')
        with split_mem.Watch(on=True, proc=str(self.proc), pid=10, out=bad): pass
        with self.assertRaises(KeyError):   # and the split's own errors pass
            with self.watch(): raise KeyError

    def test_nothing_off_the_phone(self):
        with split_mem.Watch(proc=str(self.proc), out=self.lines.append) as w: self.assertIsNone(w.thread)
        self.assertEqual(self.lines, [])

    def test_a_progress_line_is_not_cut(self):
        """The thread's line goes whole to the file while print holds half a line in its buffer"""
        code = ('import sys; sys.path.insert(0, sys.argv[1]); import split_mem; '
                'sys.stdout.write("progress: 3/20"); split_mem.say("memory: x"); sys.stdout.write("\\n"); sys.stdout.flush()')
        out = subprocess.run([sys.executable, '-c', code, str(REPO / 'dm/gfx/tools')], capture_output=True, text=True, check=True).stdout
        self.assertEqual(sorted(out.split()), ['3/20', 'memory:', 'progress:', 'x'])
        self.assertIn('progress: 3/20', out.splitlines())

    def test_the_app_neither_counts_nor_drops_it(self):
        """PackService's progress and stage patterns do not take the line, and a report's cleaning (Feedback.clean) has nothing in it to drop or cut"""
        self.status(11, 10, 100, 5)
        line = split_mem.sample(str(self.proc), 10)[1]
        self.assertIsNone(re.search(r'progress|stage|skipped|unreadable|\[RED\]|/|[0-9a-fA-F]{32}', line))
        self.assertLess(len(line), 200)

    def test_the_split_runs_inside_it(self):
        src = (REPO / 'dm/gfx/tools/shader_split.py').read_text(encoding='utf-8')
        self.assertIn('with split_mem.Watch(): main()', src)


if __name__ == '__main__': unittest.main()
