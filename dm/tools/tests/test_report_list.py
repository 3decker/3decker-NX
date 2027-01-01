"""3DECKER-NX: this phone's reports (ReportList): the developer's window (a question or news), the earlier report offered in the form, "Does it work now?" and the lines that
the ratings are read from. Pure rules on the JVM, the wiring from the sources."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import javarun

REPO = Path(__file__).resolve().parents[3]
J = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/ReportListJvmTest.java'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'
A = '0100000000010000'


class OnTheJvm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='reportlist_'))
        stub = cls.tmp / 'BuildConfig.java'   # Readiness reads it and OnlineEnv
        stub.write_text('package dev.nxnative.android;\npublic final class BuildConfig { public static final String NX_FLAVOR = "standard"; }\n', encoding='utf-8', newline='')
        javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.tmp)] + [str(J / f'{n}.java') for n in
                    ('ReportList', 'Feedback', 'NewLines', 'ReportHints', 'Recommend', 'FrameCap', 'Upscalers', 'Readiness', 'SettingKeys', 'KnownDrivers')] + [str(stub), str(REPO / 'android/app/src/main/java/dev/peanuts/online/OnlineEnv.java'), str(TEST)], check=True)
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-Dfile.encoding=UTF-8', '-cp', str(cls.tmp), 'dev.nxnative.android.ReportListJvmTest'],
                        capture_output=True, encoding='utf-8')
        assert r.returncode == 0, r.stderr
        rows = [l.split('\t', 1) for l in r.stdout.splitlines()]
        cls.out = dict(rows)
        cls.texts = {v for k, v in rows if k == 'text'}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def same(self, **want):
        for k, v in want.items():
            self.assertEqual(self.out[k.replace('_', ' ')], v, k)

    def test_the_list(self):
        self.same(line=f'9|k|{A}|performance|1.8.0|sound', line_answer=f'9|k|{A}|works||followup', line_question='9|k||question|| 9|k||||', parse='70')

    def test_the_earlier_report(self):
        self.same(earlier='9 11 10 none none none')   # the same kind first, else another problem; never one that works, never for another game

    def test_does_it_work_now(self):
        self.same(asks='11', same_version_only='none', too_short='none', it_closed='none', asked='none', an_answer='none', another_game='none', works='none',
                  same='[9, 7]', older='truefalsefalsetruetrue', kind='SOUND WORKS BUILD CRASH')
        self.assertEqual(self.out["an older app's line"], '7')

    def test_the_developers_window(self):
        self.same(report_title='We need more information|The developer wrote to you|News about your report', kindOf='news report question question', shows='falsetruetrue',
                  still='Sigue pasando / Still happens (3decker-NX 1.8.0)||it closes Sigue pasando / Still happens (3decker-NX 1.8.0)')

    def test_the_lines_the_ratings_are_read_from(self):
        self.same(reasons='sound, slow, other||')
        self.assertIn('category: performance|rating: 2|problem: sound', self.out['sound report'])
        self.assertIn(' PERFORMANCE [Sound] G', self.out['sound report'])   # a kept "performance" stays performance
        self.assertIn('"\\nlow_reasons: "', (J / 'FeedbackFlow.java').read_text(encoding='utf-8'))
        for k in ('follow_up', 'continues'):
            self.assertIn(f'm.put("{k}", ', (J / 'WorksNow.java').read_text(encoding='utf-8'))

    def test_every_text_is_translated(self):
        words = set(self.texts)
        for f in ('WorksNow', 'FollowUp', 'FollowUpJob', 'FeedbackFlow'):
            src = (J / f'{f}.java').read_text(encoding='utf-8')
            words |= set(re.findall(r'\bt\(a, "((?:[^"\\]|\\.)+)"\)', src)) | set(re.findall(r'set(?:Positive|Negative|Neutral)Button\("([^"]+)"', src)) | set(re.findall(r'fold\(a, box, "([^"]+)"', src))
        words |= {'Your reports', 'When the developer asks something or has news about a report you sent', "GitHub's page needs an account.", 'Send a report', 'The sound is wrong',
                  "GitHub's page needs an account and does not take the log: with Send it goes.", 'Still happens',
                  'Tap Send: no account is needed. Reports are public: they help others with your phone and help improve the settings.',
                  'Report #{} was sent. It shows players with a phone like yours how this game runs.',
                  'Report #{} was sent. If the developer has a question or news about it, it shows here, in the app.',
                  "Your answer and the app's version are added to the public report on GitHub."}
        for lang in ('es', 'pt'):
            have = {l.split('\t')[0] for l in (I18N / f'{lang}.tsv').read_text(encoding='utf-8').splitlines()}
            self.assertEqual(sorted(w.replace('\\"', '"') for w in words if w.replace('\\"', '"') not in have), [], lang)


class Wiring(unittest.TestCase):
    follow = (J / 'FollowUp.java').read_text(encoding='utf-8')
    works = (J / 'WorksNow.java').read_text(encoding='utf-8')
    form = (J / 'OpinionForm.java').read_text(encoding='utf-8')

    def test_one_window_a_start(self):
        self.assertIn('if (shown) { owed = null; return; }', self.follow)
        self.assertIn('String busy = OpinionForm.busy(a);', self.follow)   # never over a game or another window
        self.assertIn('FollowUp.windowShown() || form != null) return false;', self.works)
        self.assertIn('if (FollowUp.windowShown()) { pending = false;', self.form)
        self.assertIn('if (FollowUp.owed())', self.form)   # reports before the opinion
        self.assertIn('OpinionForm.asked(a);', self.works)   # and it counts for the opinion's week

    def test_only_this_app_is_sent_news(self):
        self.assertEqual(self.follow.count(',\\"news\\":1}'), 1)

    def test_nothing_leaves_without_send(self):
        self.assertEqual(self.works.count('FeedbackFlow.send('), 1)
        self.assertLess(self.works.index('sh.setPositiveButton("Send"'), self.works.index('FeedbackFlow.send('))
        self.assertIn('sh.setNegativeButton("Not now", (d, w) -> done(a, f));', self.works)
        self.assertIn('"stopped".equals(run.get("state"))', self.works)

    def test_first_after_a_session(self):
        src = (J / 'AfterPlay.java').read_text(encoding='utf-8')
        self.assertLess(src.index('if (WorksNow.ask(a, g, m)) return true;'), src.index('if (offer30(a, g, m)) return true;'))
        self.assertIn('With a 30 fps limit it should run at its normal speed', src); self.assertNotIn('it runs at its normal speed', src)   # measured in two versions only, and the message is every version's


if __name__ == '__main__':
    unittest.main()
