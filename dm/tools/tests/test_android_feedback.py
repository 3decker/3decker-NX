"""The app's Send a report (Feedback.java): no paths, file names, e-mail or addresses in a report; the report's lines read back; a link GitHub accepts. The
reports repository's tools/weekly.py reads the same "key: value" lines. Skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android/Feedback.java'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/FeedbackJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Reports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='feedback_'))
        javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.tmp / 'classes'), str(SRC), str(TEST)], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_java(self, *args):
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-Dfile.encoding=UTF-8', '-cp', str(self.tmp / 'classes'), 'dev.nxnative.android.FeedbackJvmTest', *args],
                           capture_output=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        return [l.split('\t', 1) for l in r.stdout.splitlines()]

    def scrub(self, s): return self.run_java(s)[0][1]

    def test_paths_and_files_go(self):
        self.assertEqual(self.scrub('crashed reading /storage/emulated/0/Download/Games/Some Game [0100ABC][v0].nsp at 0x7f'), 'crashed reading <path><file> at 0x7f')
        self.assertEqual(self.scrub('open C:\\Users\\someone\\games\\x.xci failed'), 'open <path> failed')
        self.assertEqual(self.scrub('Some Game & More [01006D0017F7A000][USA][v0][Base](eShop).nsp'), '<file>')
        self.assertEqual(self.scrub('content://com.android.externalstorage/tree/primary%3AGames'), '<path>')
        self.assertEqual(self.scrub('mail me someone@example.com'), 'mail me <mail>')
        for x in ('nup', 'gba', 'gbc', 'gb', 'nds', 'z64', 'n64', 'v64', 'gcz', 'wia', 'wad', 'wud', 'wuhb', '3dsx', 'z3dsx', 'srm'):   # every console's files, spaces and all
            self.assertEqual(self.scrub(f'open /storage/emulated/0/My Own Game.{x} failed'), 'open <path><file> failed', x)
        for ip in ('fe80::1c2d:3eff:fe4f:5a6b', '2001:db8:85a3::8a2e:370:7334', 'fd12:3456:789a:1::1'):
            self.assertEqual(self.scrub(f'peer {ip} left'), 'peer <address> left')
        for t in ('at 12:34:56', 'on 2026:12:23', 'frame 2048: 16.6 ms', 'main+0x2f00:0x10', 'std::abs', '12 GB free, 1.5 gba'):   # not addresses, not files
            self.assertEqual(self.scrub(t), t)

    def test_facts_stay(self):
        self.assertEqual(self.scrub('SIGSEGV in libnxhost.so at pc 1234'), 'SIGSEGV in libnxhost.so at pc 1234')
        self.assertEqual(self.scrub('Adreno 750, Turnip (27.0.0-R2)'), 'Adreno 750, Turnip (27.0.0-R2)')

    def test_report_link_and_ram(self):
        out = dict(self.run_java())
        import json
        sent = json.loads(out['send'])
        self.assertEqual(sent, {'kind': 'works', 'title': '[Works] "Q"', 'report': 'format: 1\nk: v', 'what': 'line one\\ <path>'}, 'Send: valid JSON, notes scrubbed')
        self.assertEqual(out['parsed'], '{format=1, category=performance, rating=4, game=Game (0100000000000001), gpu=Adreno 750, settings=Resolution: 1x; Upscaler: SGSR 1}')
        self.assertEqual(out['title'], '[Performance] Game \u00b7 Adreno 750 \u00b7 System driver \u00b7 \u2605\u2605\u2605\u2605')
        self.assertEqual(out['long'], 'true true')
        self.assertEqual(out['ram'], '8 12')
        self.assertEqual(out['words'], 'Probé otra copia, el archivo FIFA 23 <file> solamente, no deja <path> <file> y <mail>')   # report #128: not "copia,<file> solamente"


    def test_log_excerpt(self):
        out = dict(self.run_java())
        self.assertEqual(out['logx'], ' '.join(['true'] * 11))
        self.assertEqual(out['sendlog'], 'true')
        self.assertEqual(out['logpre'], ' '.join(['true'] * 8))   # the lines before a crash and its [RED] lines, past a long thread dump
        self.assertEqual(out['logspam'], ' '.join(['true'] * 11))   # a repeated block of six (report #65) as one copy and a count; the useful lines kept

    def test_continues_an_earlier_report(self):
        """A report may continue an earlier one: its number typed as 311 or #311 (0: none typed, -1: not a number), sent as "continues" only when there is one"""
        out = dict(self.run_java())
        self.assertEqual(out['contnum'], '0 0 311 311 311 -1 -1 -1 -1 -1 -1 42')
        self.assertEqual(out['sendcont'], 'true true')

    def test_build_log_carries_the_failed_steps_log(self):
        """Report #217: a build report's log carries the end of the failed step's own log (logs/rewrite.log) with its traceback, cleaned; not for a run log,
        another step without its log, or a newest run that did not fail"""
        out = dict(self.run_java())
        self.assertEqual(out['steplog'], ' '.join(['true'] * 14))
        self.assertEqual(out['stepnone'], 'true true true')
        self.assertEqual(out['stepcrash'], ' '.join(['true'] * 5))

    def test_the_importers_reason_stays(self):
        """Report #470: the line that says why an import stopped was taken for a key's, as it names an NCA (32 hex digits) and title.keys"""
        self.assertEqual(dict(self.run_java())['ncaline'], ' '.join(['true'] * 5))


class StaticWiring(unittest.TestCase):
    def test_send_waits_for_a_valid_report_number(self):
        src = (REPO / 'android/app/src/main/java/dev/nxnative/android/FeedbackFlow.java').read_text(encoding='utf-8')
        self.assertIn('Math.max(0, Feedback.continuesNumber(cont.getText().toString()))', src)
        self.assertIn('sendButton.setEnabled(ok)', src)
        self.assertEqual(src.count('cont), got0, body0)'), 3, 'every retry of the send keeps the number')

    """The places that attach a build's log: a build report (FeedbackFlow) and the answer to a question about one (FollowUp, which remembers the category)"""
    def test_followup_offers_the_build_log(self):
        src = (REPO / 'android/app/src/main/java/dev/nxnative/android/FollowUp.java').read_text(encoding='utf-8')
        self.assertIn('"(?m)^category: ([a-z]+)$"', src)
        self.assertIn('FeedbackFlow.buildLog(a, tid)', src)
        self.assertIn('show(a, n, f[1], f[2], f.length > 3 ? f[3] : null, id, title, text)', src)

    def test_pack_android_keeps_the_traceback(self):
        src = (REPO / 'scripts/pack_android.py').read_text(encoding='utf-8')
        self.assertNotIn("splitlines()[-20:]", src)
        self.assertIn("tail = log_tail(out / f'rewrite_{m}.log')", src)


if __name__ == '__main__':
    unittest.main()
