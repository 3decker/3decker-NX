"""3DECKER-NX: a report that could not be sent stays on the phone (Unsent.java) and is offered when the app opens again (UnsentOffer.java), only sent with Send. The storage on
the JVM (UnsentJvmTest); that nothing but the player's Send posts one, and the texts in every language, by the source. The JVM half is skipped without a JDK."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/UnsentJvmTest.java'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'


def java(name): return (SRC / f'{name}.java').read_text(encoding='utf-8')


class Unsent(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_storage(self):
        with tempfile.TemporaryDirectory(prefix='unsent_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', t + '/classes', *(str(SRC / f'{n}.java') for n in ('Feedback', 'GpuStop', 'ExitNotice', 'NewLines', 'Unsent')), str(TEST)], check=True)
            run = Path(t, 'run'); run.mkdir()
            r = javarun.run(['java', '-Dfile.encoding=UTF-8', '-cp', t + '/classes', 'dev.nxnative.android.UnsentJvmTest', str(run)], capture_output=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_only_send_sends(self):
        offer = java('UnsentOffer')
        self.assertEqual(re.findall(r'^.*FeedbackFlow\.send.*$', offer, re.M), [next(l for l in offer.splitlines() if 'setPositiveButton("Send"' in l)])
        self.assertNotIn('HttpURLConnection', offer + java('Unsent'))
        users = [p.name for p in SRC.glob('*.java') if 'FeedbackFlow.sendKept(' in p.read_text(encoding='utf-8')]
        self.assertEqual(users, ['UnsentOffer.java'])
        self.assertIn('getNoBackupFilesDir', offer)
        self.assertRegex(offer, r'setNeutralButton\("Delete"')

    def test_kept_before_the_post_and_gone_after_it(self):
        s = java('FeedbackFlow')
        s = s[s.index('"report-send"') - 3500:s.index('"report-send"')]
        self.assertLess(s.index('UnsentOffer.keep(app, k, title, report, what, full, cont, true)'), s.index('post(Feedback.sendBody'))
        self.assertLess(s.rindex('post(Feedback.sendBody'), s.index('UnsentOffer.forget(app, title, report, what)'))

    def test_texts(self):
        texts = [m for m in re.findall(r'(?:\bt\(a, |format\(a, )"([^"]+)"', java('UnsentOffer'))]
        texts.append('The report stays on this phone, and the app offers it again when you open it. Nothing is sent until you press Send.')
        self.assertIn(texts[-1], java('FeedbackFlow'))
        self.assertGreaterEqual(len(texts), 6)
        for f in sorted(I18N.glob('*.tsv')):
            rows = dict(l.split('\t', 1) for l in f.read_text(encoding='utf-8').splitlines() if '\t' in l)
            for t in texts + ['Send', 'Delete', 'Later', 'Close']:
                self.assertTrue(rows.get(t), f'{f.name}: {t}')
                self.assertEqual(rows[t].count('{}'), t.count('{}'), f'{f.name}: {t}')


if __name__ == '__main__':
    unittest.main()
