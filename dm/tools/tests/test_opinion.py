"""The app's opinion window (Opinion, OpinionForm, the Worker's /opinion in tools/reports/worker): when it asks and what it sends, on the JVM (skipped without a JDK);
the wiring, the texts' rows, the privacy page and the route are read from the source."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
J = REPO / 'android/app/src/main/java/dev/nxnative/android'
UI = REPO / 'android/app/src/main/java/dev/peanuts/ui'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/OpinionJvmTest.java'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'
WORKER = REPO / 'tools/reports/worker'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='opinion_'))
        javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.tmp), str(J / 'Feedback.java'), str(J / 'Opinion.java'), str(TEST)], check=True)
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-Dfile.encoding=UTF-8', '-cp', str(cls.tmp), 'dev.nxnative.android.OpinionJvmTest'],
                        capture_output=True, encoding='utf-8')
        assert r.returncode == 0, r.stderr
        cls.out = dict(l.split('\t', 1) for l in r.stdout.splitlines())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_when(self):
        for k, want in {'new installation': 'false', 'new installation, a week later': 'true', 'updated to the first version that asks': 'true', 'asked, same version': 'false',
                        'asked, a week later': 'true', 'asked, then updated': 'true', 'off': 'false', 'clock a little back': 'false', 'clock was far ahead': 'true'}.items():
            self.assertEqual(self.out[k], want, k)

    def test_what_goes(self):
        self.assertRegex(self.out['body'], r'^\{"kind":"opinion","stars":4,"text":"\\"Bien\\" ver <path>","app":"3decker-NX 1\.8\.0 standard","device":"P X","gpu":"Adreno 750","android":"16 \(SDK 36\)","lang":"es"\}$')
        self.assertEqual(self.out['cut'], 'true')
        self.assertEqual(self.out['lines'], 'stars: -|app: A|device: D|android: 16|lang: en stars: 5|app: A|device: D|gpu: G|android: 16|lang: en')


class Source(unittest.TestCase):
    form = (J / 'OpinionForm.java').read_text(encoding='utf-8')
    main = (J / 'MainActivity.java').read_text(encoding='utf-8')

    def test_only_a_home_with_nothing_else(self):
        self.assertIn('!SamsungTips.offer(this)) OpinionForm.later(this);', self.main)   # after every other window Home may offer
        later = self.form[self.form.index('static void later('):self.form.index('private static boolean due(')]
        for w in ('setupDone(a)', 'a.resumed', 'a.onHome()', 'a.hasWindowFocus()', '!dev.peanuts.Installer.gameRunning(a)'):
            self.assertIn(w, later)

    def test_kept_across_a_fold(self):
        self.assertIn('OpinionForm.resume(this);', self.main)
        self.assertIn('if (f.a.isChangingConfigurations()) show(a, f, f.asked);', self.form)

    def test_always_in_settings(self):
        self.assertIn('"Give us your opinion", v -> OpinionForm.open(this)', self.main)
        self.assertIn('r("Give us your opinion", "star")', (UI / 'SettingsSections.java').read_text(encoding='utf-8'))
        self.assertIn('put(m, "Give us your opinion", ', (UI / 'SettingsHelp.java').read_text(encoding='utf-8'))

    def test_rows_and_privacy(self):
        words = set(re.findall(r't\(a, "([^"]+)"\)', self.form)) | {'What went wrong? (optional)', 'Your comment (optional)', '1 star', '{} stars', 'Give us your opinion',
                                                                    'Stars and a comment on how the app is going for you'}
        self.assertGreater(len(words), 8)
        for l in ('es', 'pt'):
            rows = {r.split('\t')[0] for r in (I18N / f'{l}.tsv').read_text(encoding='utf-8').splitlines()}
            self.assertEqual(words - rows, set(), l)
        p = (REPO / 'PRIVACY.md').read_text(encoding='utf-8')
        self.assertIn('**Tu opinión de la app.**', p)
        self.assertIn('**Your opinion of the app.**', p)

    def test_worker(self):
        w = (WORKER / 'opinion.js').read_text(encoding='utf-8')
        self.assertIn('export const TEXT_MAX = 1000;', w)
        self.assertIn('static final int TEXT_MAX = 1000;', (J / 'Opinion.java').read_text(encoding='utf-8'))
        self.assertNotIn('LIMITS', w)   # no KV write: those are the reports'
        self.assertIn('+    if (url.pathname === "/opinion" && req.method === "POST") return opinion(', (WORKER / 'worker.js.opinion.patch').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
