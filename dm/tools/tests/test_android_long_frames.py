"""What caused a run's stutters, for the report and the game's page (LongFrames.java): the same numbers as dm/tools/longframes.py's summary() on real [longframe] lines
(longframes_real.log: one or two of each cause, from Switch 1 and Switch 2 runs), and on empty, cut and paused logs. The JVM part is skipped without a JDK.
LONGFRAMES_LOGS=<glob>[;<glob>] compares both on whole logs too."""
import glob
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools'))
import longframes

SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/LongFramesJvmTest.java'
REAL = (Path(__file__).with_name('longframes_real.log')).read_text(encoding='utf-8')
LATE = [l for l in REAL.splitlines() if longframes.summary([l])]


def line(n, t, ms, **k):
    """A real line's form with these numbers"""
    v = dict(gpu=1.0, pso=0, make=0.0, up=0.0, file=0.0, gw=0.0, busy='')
    v.update(k)
    return (f'[dm] [longframe] frame {n} ({t:.2f} s) whole frame {ms:.1f} ms, submit+present 0.1 ms, GPU {v["gpu"]} ms (busy; span {v["gpu"]} ms, 0.0 waiting for the recording); new pipelines {v["pso"]} '
            f'+ shader libraries 0, {v["make"]} ms in all; texture uploads 1 first + 0 re-uploads, 0.1 MB / {v["up"]} ms{v["busy"]}; draws with a hybrid pipeline 0; waits: GPU fences 0.0, acquire 0.0; '
            f"this thread's CPU 0.2, process CPU 9.0; page faults 0 major / 1 minor; files: read 0.0 MB {v['file']} ms, opens 0.0 ms; write faults 0; guest waits {v['gw']} (longest 0.0), sleeps 0.0, service waits 0.0")


SHADERS = [line(5000 + 10 * i, 70 + i, 216.7, pso=3, make=200.0) for i in range(10)]
LOGS = {
    'real': REAL,
    'crlf': REAL.replace('\n', '\r\n'),
    'empty': '',
    'no_lines': '[nxlaunch] build 3decker-nx-1.8.3\n[dm] [vk] fps: 60\n',
    'early': line(9, 12, 900.0, pso=1, make=800.0) + '\n',   # the first minute
    'shaders': '\n'.join(SHADERS) + '\n',
    'few': '\n'.join(SHADERS[:9]) + '\n',
    'mixed': '\n'.join(SHADERS + [line(6000 + i, 90, 216.7, gpu=200.0) for i in range(10)]) + '\n',
    'unknown': '\n'.join(line(6000 + i, 90, 216.7) for i in range(20)) + '\n',
    'gpu_only': line(7000, 90, 16.9, gpu=22.0) + '\n',   # printed for its GPU time: not a long frame
    'thread': line(7000, 90, 100.0, gw=99.0, busy="; busiest threads over 120 ms: 'vk-psopt' 118, '0x1002 GameThre' 80") + '\n',
    'app_thread': line(7000, 90, 100.0, gw=99.0, busy="; busiest threads over 120 ms: 'vk-psopt' 118, '0x1002 GameThre' 20") + '\n',
    # a pause of 40 s and one of 4 s: the frame that holds it comes up to 8 frames after the first line that follows it
    'paused': '\n'.join([SHADERS[0], '[dm] [nvn] graphics suspended: in-flight GPU work drained', '[dm] [nvn] graphics resumed', line(5010, 71, 25.0, gpu=20.0), line(5014, 75.2, 4000.0), line(5100, 80, 216.7, pso=1, make=200.0)]) + '\n',
    'very_long': line(5000, 90, 45000.0) + '\n',
}
for _n in (3, 40, 60, 110, 300, 700):   # the last line cut where the process ended, without its end of line: not counted
    LOGS[f'cut_{_n}'] = SHADERS[0] + '\n' + SHADERS[1][:_n]
    LOGS[f'cut_inside_{_n}'] = SHADERS[0] + '\n' + SHADERS[1][:_n] + '\n' + SHADERS[2] + '\n'


class Summary(unittest.TestCase):
    def test_real(self):
        got = longframes.summary(REAL.splitlines())
        self.assertEqual(int(got['stutter_count']), len(LATE))
        self.assertEqual(sum(int(v) for k, v in got.items() if k.endswith('_pct')), 100)
        self.assertEqual({k for k in longframes.KEYS if f'stutter_{k}_pct' in got}, set(longframes.KEYS))

    def test_cases(self):
        s = {k: longframes.summary(v.splitlines()) for k, v in LOGS.items()}
        for k in ('empty', 'no_lines', 'early', 'gpu_only', 'very_long'):
            self.assertEqual(s[k], {}, k)
        self.assertEqual(s['shaders'], {'stutter_count': '10', 'stutter_worst_ms': '217', 'stutter_lost_s': '2.0', 'stutter_shaders_pct': '100'})
        self.assertEqual((s['mixed']['stutter_shaders_pct'], s['mixed']['stutter_gpu_pct']), ('50', '50'))
        self.assertIn('stutter_cpu_pct', s['thread'])
        self.assertIn('stutter_unknown_pct', s['app_thread'])
        self.assertEqual((s['paused']['stutter_count'], s['paused']['stutter_worst_ms']), ('2', '217'))


class Wiring(unittest.TestCase):
    def read(self, n):
        return (SRC / n).read_text(encoding='utf-8')

    def test_both_consoles_send_it_and_the_sheet_says_what_it_is(self):
        f = self.read('FeedbackFlow.java')
        self.assertIn('f.putAll(LongFrames.of(SessionStats.logOf(c, last)).facts());', f)
        self.assertIn('f.putAll(LongFrames.of(runLog).facts());', f)
        self.assertIn('t(a, STUTTER_NOTE)', f)
        for f in ('dm', 's2/dm'):   # the line that leaves a pause out is always written (a Switch 2 log group is off on a phone)
            self.assertIn(' LOG("[nvn] graphics resumed");', (REPO / f / 'gfx/nvn/hle_nvn.c').read_text(encoding='utf-8'), f)

    def test_words_in_every_language(self):
        texts = re.findall(r'^        "(.*)",$', self.read('LongFrames.java'), re.M) + re.findall(r'STUTTER_NOTE = "(.*)";', self.read('FeedbackFlow.java'))
        self.assertEqual(len(texts), 6)
        for lang in ('es', 'pt'):
            keys = {l.split('\t', 1)[0] for l in (REPO / f'android/app/src/main/assets/3decker-nx/i18n/{lang}.tsv').read_text(encoding='utf-8').splitlines() if '\t' in l}
            for t in texts:
                self.assertIn(t, keys, lang)

    def test_privacy(self):
        p = (REPO / 'PRIVACY.md').read_text(encoding='utf-8')
        self.assertIn('qué causó los tirones', p)
        self.assertIn('what caused the stutters', p)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='longframes_'))
        javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(cls.tmp / 'classes')] + [str(SRC / n) for n in ('LongFrames.java', 'Feedback.java', 'GpuStop.java', 'ExitNotice.java', 'NewLines.java', 'SendOnce.java')] + [str(TEST)], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def java(self, paths):
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-cp', str(self.tmp / 'classes'), 'dev.nxnative.android.LongFramesJvmTest', *map(str, paths)], capture_output=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = [l.split('\t') for l in r.stdout.splitlines()]
        self.assertEqual(len(rows), len(paths))
        return [(dict(x.split('=') for x in m[1:-1].split(', ') if x), None if w == 'null' else w, int(ms)) for m, w, ms in rows]

    def files(self, logs):
        out = []
        for k, v in logs.items():
            p = self.tmp / (k + '.log')
            p.write_bytes(v.encode('utf-8'))
            out.append(p)
        return out

    def test_same_as_the_tool(self):
        got = self.java(self.files(LOGS))
        for (k, text), (facts, _, _) in zip(LOGS.items(), got):
            self.assertEqual(facts, longframes.summary(text[:text.rfind('\n') + 1].splitlines()), k)
        self.assertEqual(got[list(LOGS).index('cut_700')][0]['stutter_count'], '1')

    def test_each_real_line(self):
        for l, (facts, _, _) in zip(LATE, self.java(self.files({f'line{i}': l + '\n' for i, l in enumerate(LATE)}))):
            self.assertEqual(facts, longframes.summary([l]), l[:80])

    def test_words_only_when_clear(self):
        w = {k: r[1] for k, r in zip(LOGS, self.java(self.files(LOGS)))}
        self.assertIn('preparing graphics', w.pop('shaders'))
        self.assertEqual({k for k, v in w.items() if v}, set())

    def test_no_file(self):
        self.assertEqual(self.java([self.tmp / 'none.log'])[0][:2], ({}, None))

    def test_long_log_keeps_its_end(self):
        """more than 8 MB: the end counts, from the first whole line"""
        pad = ('[dm] frame ok ' + 'x' * 100 + '\n') * 80000
        facts, _, _ = self.java(self.files({'long': '\n'.join(SHADERS) + '\n' + pad + SHADERS[0] + '\n'}))[0]
        self.assertEqual(facts['stutter_count'], '1')

    @unittest.skipUnless(os.environ.get('LONGFRAMES_LOGS'), 'LONGFRAMES_LOGS: no whole logs given')
    def test_whole_logs(self):
        fs = [f for g in os.environ['LONGFRAMES_LOGS'].split(';') for f in sorted(glob.glob(g))]
        for f, (facts, words, ms) in zip(fs, self.java(fs)):
            b = Path(f).read_bytes()
            b = b[-(8 << 20):].split(b'\n', 1)[1] if len(b) > 8 << 20 else b
            b = b[:b.rfind(b'\n') + 1]
            self.assertEqual(facts, longframes.summary(b.decode('utf-8', 'replace').split('\n')), f)
            print(Path(f).name, len(b) >> 10, 'KB', ms, 'ms', facts, words)


if __name__ == '__main__':
    unittest.main()
