"""dm/tools/longframes.py: the fields and the cause of a [longframe] line, in today's form (the line dm/host/tests/t_longframe.c checks the host writes) and in the form before
2026-12-24, whose fields stood further back; log_digest.py's and log_rules.tsv's regexes on the same lines."""
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools'))
import log_digest
import longframes

NEW = '[dm] [longframe] ' + ''.join(re.findall(r'"([^"\n]*)"', re.search(r'static const char LINE\[\] = (.*?);\n', (REPO / 'dm/host/tests/t_longframe.c').read_text(encoding='utf-8'), re.S).group(1)))
OLD = ('[dm] [longframe] frame 33304 (1598.30 s) whole frame 388.9 ms, submit+present 0.1 ms, GPU 6.0 ms (busy; span 6.0 ms, 0.0 waiting for the recording); new pipelines 0 + shader libraries 0, '
       '0.0 ms in all; texture uploads 0 first + 0 re-uploads, 0.0 MB / 0.0 ms; draws with a hybrid pipeline 0; waits: GPU fences 0.0, acquire 23.6; this thread\'s CPU 5.0, process CPU 38.4; page '
       'faults 0 major / 0 minor; files: read 0.0 MB 0.0 ms, opens 0.0 ms; write faults 0; guest waits 0.0 (longest 0.0), sleeps 0.0, service waits 1.4; game waited for the replay worker 12.5, '
       'replay recording 380.0 (its CPU 300.0); new images 2, 3.0 ms with their first content')


class LongFrames(unittest.TestCase):
    def test_new_line(self):
        r = longframes.parse(NEW)
        want = {'frame': 33303, 'fr': 373.7, 'gpu': 6.0, 'span': 6.0, 'tlock': 357.5, 'prep': 360.0, 'prep_top': 350.0, 'prep_n': 12, 'new_n': 3, 'new_ms': 8.0, 'up': 3, 'up_ms': 341.0, 'fence': 0.0}
        self.assertEqual({k: r.get(k) for k in want}, want)
        self.assertEqual(r['prep_what'], 'changed textures')
        self.assertIn("'vk-replay' 402", r['busy'])
        self.assertNotIn('room', r)
        self.assertEqual(longframes.cause(r), 'texture uploads')
        r['up_ms'] = 0.0
        self.assertEqual(longframes.cause(r), 'texture prepare: changed textures')

    def test_cut_line(self):
        """a report keeps 500 characters of a line"""
        r = longframes.parse(NEW[:500])
        self.assertEqual((r['tlock'], r['prep'], r['up_ms']), (357.5, 360.0, 341.0))

    def test_every_wait(self):
        r = longframes.parse(NEW.replace('waited for the texture lock 357.5', 'waited for the replay worker 1.5, the texture lock 2.5, the texture lock to register 3.5, the present queue 300.0').replace('prepare 360.0', 'prepare 3.0').replace('/ 341.0', '/ 0.0'))
        self.assertEqual((r['room'], r['tlock'], r['tlreg'], r['pq']), (1.5, 2.5, 3.5, 300.0))
        self.assertEqual(longframes.cause(r), 'game waiting for the present queue')

    def test_records(self):
        """the replay's slow kinds of record, as dm/host/tests/t_rectime.c checks the hosts write them: named, and no other field reads their numbers"""
        want = "buffer to texture copies 238.0 ms (17), dispatches 3.4 ms (17); of the recording, waits for the GPU's results 221.0 ms (17)"
        self.assertIn(f'replay: {want})', (REPO / 'dm/host/tests/t_rectime.c').read_text(encoding='utf-8'))
        for plain, line in ((NEW, NEW.replace('new images 3, 8.0 ms)', f'new images 3, 8.0 ms; replay: {want})')), (OLD, OLD.replace('(its CPU 300.0)', f'(its CPU 300.0; {want})'))):
            self.assertNotEqual(plain, line)
            r = longframes.parse(line)
            self.assertEqual(r.pop('records'), want)
            self.assertEqual(r, longframes.parse(plain))

    def test_records_same_file(self):
        """the three engines hold the same vka_rectime.h, and each times its records"""
        one = (REPO / 'dm/gfx/vk_android/vka_rectime.h').read_bytes()
        for e in ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali', 's2/dm/gfx/vk_android'):
            self.assertEqual((REPO / e / 'vka_rectime.h').read_bytes(), one, e)
            src = (REPO / e / 'vka_exec.c').read_text(encoding='utf-8')
            self.assertEqual((src.count('rct_class(h.op)'), src.count('rct_add(&g_rct, rct, now_ns() - rct_t0)')), (1, 1), e)

    def test_old_line(self):
        r = longframes.parse(OLD)
        self.assertEqual((r['room'], r['rec'], r['rec_cpu'], r['new_n'], r['new_ms'], r['acq']), (12.5, 380.0, 300.0, 2, 3.0, 23.6))
        self.assertNotIn('prep', r)

    def test_digest(self):
        rule = next(l.split('\t')[2] for l in (REPO / 'dm/tools/log_rules.tsv').read_text(encoding='utf-8').splitlines() if l.startswith('game-catchup-stall\t'))
        for line in (NEW, OLD):
            self.assertEqual(log_digest.LONG_RX.match(line).group(3), '373.7' if line is NEW else '388.9')
            self.assertTrue(log_digest.TIME_RX.match(line))
            stall = re.sub(r'texture uploads \d+ first', 'texture uploads 0 first', line).split('; waits:')[0] + '; guest waits 350.0 (longest 349.0: condvar'
            self.assertRegex(stall, rule)


if __name__ == '__main__':
    unittest.main()
