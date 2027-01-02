"""What a report carries of the Switch 2 engine's log: nothing the engine writes only since 2.0.5 goes with it until the owner says so (Feedback.logKinds, kind engine2), nor what the
Switch 1 engine and the app write only since 2.1.4. A line added to an engine makes the first test fail: dm/tools/report_lines.py --write puts it in NewLines.java, so that it stays on the phone too."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import javarun  # noqa: E402
import report_lines  # noqa: E402

JAVA = report_lines.ROOT / 'android/app/src'
P = 'java/dev/nxnative/android'


def sample(fmt, n=0):
    """A line as the format makes it"""
    def value(m):
        c = m.group(0)[-1]
        return '%' if c == '%' else ('gate', 'compute 5', '')[n % 3] if c == 's' else ('7f12a0', '0')[n % 2] if c in 'xXp' else ('12.5', '-0.1')[n % 2] if c in 'fgeE' else ('42', '-1')[n % 2]
    return report_lines.CONV.sub(value, fmt)


class Lines(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.rows, cls.tools = report_lines.new_texts(), report_lines.new_tool_texts()

    def test_the_apps_list_is_the_sources(self):
        self.assertEqual(report_lines.OUT.read_text(encoding='utf-8').replace('\r', ''), report_lines.java(self.rows, self.tools),
                         'the engines, the app or its tools write other lines than NewLines.java has: run python dm/tools/report_lines.py --write')

    def test_reader(self):
        t = ('x\nLOG("[RED] a %d "\n    "b", 1); // LOG("no")\n// LOG("no")\nVRED_ONCE("c %" PRIu64 " d", v);\nfprintf(stderr, "[dm] e\\n"); fprintf(f, "no");\n'
             'snprintf(b, n, "; g %d", 1); snprintf(p, n, "%s/x y.bin", d); if (LOG_ON(vk)) x("no");\n')
        self.assertEqual(report_lines.texts([('s2/dm/host/x.c', t)]), {'a %d b': ('s2/dm/host/x.c:2', 'line'), 'c %s d': ('s2/dm/host/x.c:5', 'line'), 'e': ('s2/dm/host/x.c:6', 'line'),
                                                                     '; g %d': ('s2/dm/host/x.c:7', 'piece')})
        self.assertEqual(report_lines.texts([('X.java', 'n("[nxlaunch] h " + i);\n// "[nxlaunch] no"\n')]), {'[nxlaunch] h ': ('X.java:1', 'java')})

    def test_the_peanuts_files_of_the_engine_are_read(self):
        self.assertIn('dm/peanuts/peanuts_amiibo.c', {n for n, _ in report_lines.tree_files(report_lines.OLDER)})
        self.assertIn('amiibo: the game unmounted the tag', report_lines.texts(report_lines.tree_files(('dm/peanuts',))), 'its lines are read, so a new one is found')

    def test_kinds_word_is_not_there(self):
        kinds = re.search(r'static String logKinds = "([^"]*)"', (JAVA / 'main' / P / 'Feedback.java').read_text(encoding='utf-8')).group(1).split()
        for k in 'engine2', 'build': self.assertNotIn(k, kinds, "sending them needs the owner's yes")

    def test_reader_of_the_builds_texts(self):
        java = ('import android.app.Activity;\nclass X { String label = "a label of the screen";\n// log("not this one, a comment");\n'
                'void f() { log("prepare: the job " + id(a, b) + " ended in " + n + " s"); throw new IOException("the list is damaged, tap Retry.\\n" + name + ": it ends before its end"); } }')
        py = '"""The file\'s own text, not this"""\nRULE = {"name": "a fix with a name of its own"}\ndef f(n):\n    """nor this one of a function"""\n    print(f"[RED] {n}: left out {n:#x} of 100% " "of them"); print("short one")\n'
        self.assertEqual(report_lines.tool_texts([('android/app/src/main/java/X.java', java), ('dm/tools/x.py', py)]), {
            'prepare: the job %s ended in %s s': ('android/app/src/main/java/X.java:4', 'tool'), 'the list is damaged, tap Retry.': ('android/app/src/main/java/X.java:4', 'tool'),
            '%s: it ends before its end': ('android/app/src/main/java/X.java:4', 'tool'), 'a fix with a name of its own': ('dm/tools/x.py:2', 'tool'), '%s: left out %s of 100%% of them': ('dm/tools/x.py:5', 'tool')})

    def test_the_builds_sources_are_read(self):
        names = {n for n, _ in report_lines.tool_files()}
        for n in ('android/app/src/main/java/dev/peanuts/build/Prepare.java', 'android/app/src/main/java/dev/peanuts/build/BuildService.java', 'android/app/src/ondevice/java/dev/nxnative/android/PackService.java',
                  'scripts/pack_android.py', 'dm/tools/patch_nso.py', 'dm/tools/sdk_patches.py', 'dm/gfx/tools/vk_android_build.py', 'dm/games/game.py', 'dm/peanuts/reuse/shader_reuse.py'): self.assertIn(n, names)
        for n in ('s2/android/app/src/main/java/dev/nxnative/android/ShaderCounts.java', 's2/android/app/src/ondevice/java/dev/nxnative/android/PackService.java', 's2/scripts/pack_android.py', 's2/dm/gfx/tools/shader_split.py',
                  's2/dm/tools/patch_nso.py'): self.assertIn(n, names)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Reports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='reportlines_'))
        srcs = [JAVA / 'main' / P / f'{n}.java' for n in ('Feedback', 'GpuStop', 'ExitNotice', 'SendOnce', 'NewLines')] + [JAVA / 'jvmtest' / P / 'ReportLinesJvmTest.java']
        javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.tmp / 'classes'), *map(str, srcs)], check=True)
        cls.rows, cls.tools = report_lines.new_texts(), report_lines.new_tool_texts()

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def sent(self, lines, *words):
        (self.tmp / 'in.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='')
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-Dfile.encoding=UTF-8', '-cp', str(self.tmp / 'classes'), 'dev.nxnative.android.ReportLinesJvmTest',
                         str(self.tmp / 'in.txt'), *words], capture_output=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        out = [l.split('\t', 1) for l in r.stdout.splitlines()]
        self.assertEqual(len(out), len(lines)); return out

    def sent_log(self, text):
        """what a report has of these lines together, in one log: the test's program takes them as one line, with a mark for each break"""
        out = self.sent([text.replace('\r', '<CR>').replace('\n', '<LF>')]); return out[0]

    def test_no_new_line_goes(self):
        for n in range(6):
            tag = ('[dm] ', '[dm] [RED] vk: ', '[dm] [vk] ', '12-29 05:01:02.003  4321  4400 I nx: [dm] ', '[dm] [RED] ', '[dm] [nvn] ')[n]
            lines = [('' if f.startswith('[nxlaunch]') else tag) + sample(f, n) for f, _, how in self.rows if how != 'piece']
            for l, (kind, text) in zip(lines, self.sent(lines)): self.assertEqual((kind, text), ('perms' if 'fs: a file the game keeps c' in l else 'engine2', ''), l)   # perms: the line both engines have, a kind of its own

    def test_the_line_of_a_game_that_stopped_stays(self):
        """fs_reads.h writes the log through a parameter (LOG_OUT): its new line is found and stays on the phone"""
        self.assertIn('fs: the game stopped; %s: %s%s', {f for f, *_ in self.rows})
        lines = [f'[dm] fs: the game stopped; {a}: {b}' for a in ('the file it names', 'a file whose first bytes it read as zeros') for b in ('as it was imported (its SHA-256 matches)', 'not checked: too large')]
        for l, (kind, text) in zip(lines, self.sent(lines)): self.assertEqual((kind, text), ('engine2', ''), l)

    def test_no_new_text_of_a_build_goes(self):
        """as the build log has it (a time, a run's words before it), as a tool prints it, and as its error ends; and from a step's own log"""
        self.assertTrue(self.tools)
        for n, before in enumerate(('2026-12-31 05:01:02.003 ', '2026-12-31 05:01:02.003 [end] failed: ', '[RED] main: ', 'SystemExit: ', '')):
            lines = [before + sample(f, n) for f, *_ in self.tools]
            for l, (kind, text) in zip(lines, self.sent(lines)): self.assertIn(kind, ('build', 'engine2'), l); self.assertEqual(text, '', l)
        lines = ['ValueError: ' + sample(f) for f, *_ in self.tools]
        for l, (_, text) in zip(lines, self.sent(lines, 'step')): self.assertEqual(text, '', l)
        lines = ['2026-12-31 05:01:02.003 ' + sample(f) for f, *_ in self.tools if 'key' not in f and '/' not in f]
        for l, (_, text) in zip(lines, self.sent(lines, 'build')): self.assertNotEqual(text, '', l)

    def test_a_builds_older_lines_still_go(self):
        lines = ['2026-12-31 05:01:02.003 [start] Preparing', '2026-12-31 05:01:02.003 prepare: the job failed at rewrite', '2026-12-31 05:01:02.003 [end] failed: The app\'s list for this game is damaged.',
                 '[RED] main: rule ue3_task_ring: none found', 'ValueError: original bytes do not match at 0x10', 'shaders 4000: ok 3999, failed 1']
        for how in ((), ('step',)):
            for l, (_, text) in zip(lines, self.sent(lines, *how)): self.assertTrue(text, l)

    def test_with_the_word_they_go(self):
        lines = ['[dm] [vk] ' + sample(f) for f, _, how in self.rows if how == 'line' and 'key' not in f.lower()][:80]
        for l, (_, text) in zip(lines, self.sent(lines, 'engine2')): self.assertNotEqual(text, '', l)

    def test_androids_text_on_a_run_that_ended_stays(self):
        """BuildService writes why Android ended the last run, with Android's description: a report has our words for it (Feedback.queueEnd)"""
        line = "queue: the last run of A Game ended with the app's process in its rewrite step (%s, status 0%s); start 2 of 3"
        for d, want in ((', AnaSecreta com.otra.app (x, y)', ''), (', [OOM KILL] com.otra.app', ', out of memory kill'), (', zoom, in the thread importer', ', in the thread importer'), ('', '')):
            self.assertEqual([t for _, t in self.sent([line % ('low_memory', d)])], [line % ('low_memory', want)], d)
        self.assertEqual([t for _, t in self.sent([(line % ('low_memory', ', AnaSecreta')).split('; start')[0]])], [(line % ('low_memory', '')).split(')')[0]], 'a shape it does not know')

    def test_androids_text_with_a_line_break_stays(self):
        """a log of an older version: BuildLog gave each part of the description a line"""
        at, line = '2026-12-31 05:01:02.003 ', "queue: the last run of A Game ended with the app's process in its rewrite step (low_memory, status 0%s); start 2 of 3"
        for br in '\n' + at, '\n' + at + 'com.otra.app\n' + at, '\r', '\r\n' + at:
            _, text = self.sent_log(at + line % f', [OOM KILL] AnaSecreta{br}BeaSecreta' + '\n2026-12-31 05:01:02.004 prepare: after it')
            self.assertEqual(text, at + line % ', out of memory kill' + '|2026-12-31 05:01:02.004 prepare: after it', repr(br))
        _, text = self.sent_log(at + line.split('%s')[0] + f', AnaSecreta\n{at}BeaSecreta\n2026-12-31 05:01:02.004 prepare: after it')
        self.assertEqual(text, at + line.split('%s')[0] + '|2026-12-31 05:01:02.004 prepare: after it', 'the end of the line is not there')

    def test_androids_text_on_the_packers_end_stays(self):
        """Prepare's three lines with PackerEnd.text"""
        for line in ("prepare: the packer's process ended at shaders (4 of 9) and the job has not changed for 5 minutes since (crash_native, status 11%s): the job is kept as paused",
                     'prepare: the packer does not run the job since its file was out of reach (its last end: crash_native, status 11%s): starting it again',
                     "prepare: the job file stays out of reach: no such file; the packer's last end: crash_native, status 11%s"):
            for d, want in ((', AnaSecreta (x); otra (y)', ''), (', [OOM KILL] AnaSecreta', ', out of memory kill'), ('', '')):
                for rest in '', ', 2 crashes in this run', "; thread 'pack', SIGSEGV (SEGV_MAPERR), fault 0x10; libx.so+0x10", ", 2 crashes in this run; SIGABRT; abort message: Scudo ERROR":
                    self.assertEqual([t for _, t in self.sent([line % (d + rest)])], [line % (want + rest)], line % (d + rest))

    def test_an_older_line_goes_without_its_new_pieces(self):
        pieces = [f for f, _, how in self.rows if how == 'piece' and f[0] in ';,']
        self.assertTrue(pieces)
        got = self.sent([f'[dm] [vk] pace up to frame 300: 30.0 fps{sample(f, n)}; the rest 1.5 ms' for n in (0, 1) for f in pieces])
        for f, (kind, text) in zip(pieces * 2, got): self.assertEqual((kind, text), ('null', '[dm] [vk] pace up to frame 300: 30.0 fps; the rest 1.5 ms'), f)

    def test_what_the_game_does_with_an_amiibo_goes_and_not_which(self):
        steps = ["[dm] amiibo: the game looked at the tag's UID", '[dm] amiibo: the game mounted the tag (target 3)', '[dm] amiibo: the game unmounted the tag', '[dm] amiibo: the game stopped looking with the tag on the stand (mounted)']
        for l, (_, text) in zip(steps, self.sent(steps)): self.assertEqual(text, l)
        sources = (report_lines.ROOT / 'dm/peanuts/peanuts_amiibo.c').read_text(encoding='utf-8')
        self.assertEqual(sources.count('STEP_LOG("amiibo: the game '), 4)
        self.assertEqual(sources.count('STEP_LOG('), 5, 'another of these lines needs a look at what it says')   # and the macro
        p = (report_lines.ROOT / 'PRIVACY.md').read_text(encoding='utf-8')
        self.assertIn('qué hace el juego con un amiibo', p); self.assertIn('what the game does with an amiibo', p)
        self.assertIn('no qué figura es', p); self.assertIn('not which figure it is', p)

    def test_which_amiibo_was_placed_does_not_go(self):
        lines = ['[dm] amiibo: 0102030405060702-04a1b2c3d4e5f6 placed (the game was searching); game data on it: 0a0b0c0d', 'I 3decker: amiibo: Nubecita77 (azul) placed (found)',
                 '[dm] [RED] amiibo: cannot write /data/user/0/x/files/amiibo/0102030405060702-04a1b2c3d4e5f6/common.txt.tmp: No space left on device', "[dm] amiibo: placed in advance, found by the game's search"]
        got = [text for _, text in self.sent(lines)]
        for text in got:
            for who in ('0102030405060702', '04a1b2c3d4e5f6', 'Nubecita77', 'azul'): self.assertNotIn(who, text)
        self.assertEqual(got[0], '[dm] amiibo: <amiibo> placed (the game was searching); game data on it: 0a0b0c0d')
        self.assertEqual(got[1], 'I 3decker: amiibo: <amiibo> placed (found)')
        self.assertEqual(got[3], lines[3])

    def test_what_went_before_still_goes(self):
        lines = ['[nxlaunch] settings: x', '[dm] [vk] driver: turnip Mesa driver (Mesa 27.0.0), driver ID 18', '[dm] CRASH signal 11', '[dm] audio #1 AAudio stream: 48000 Hz',
                 '[dm] [RED] vk: GPU hang: gate 5 (submission 9) pending: its event 0x7f wants 1 1 and holds 0; made 3.0 ms before; the GPU had done the work before it (tick 4, done 4) x',
                 '[dm] [RED] vk: GPU hang: device lost; fence 12 not reached in 5.0 s (done up to 11, 13 handed to the queue, 13 reserved): nothing more is submitted, every fence reads as done']
        for l, (kind, text) in zip(lines, self.sent(lines)): self.assertNotEqual(kind, 'engine2', l); self.assertTrue(text, l)


if __name__ == '__main__': unittest.main()
