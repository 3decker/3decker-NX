"""Ask the developer (AskDev, AskDevForm, FollowUp.answer, the Worker's /ask and /followup in tools/reports/worker): a question about the app, sent with no
account, whose answer comes back in the app. The pure-Java part runs on the JVM (skipped without a JDK); the wiring, the popup, the texts' rows and the
Worker's route are read from the source."""
import json
import re
import shutil
import tempfile
import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
J = REPO / 'android/app/src/main/java/dev/nxnative/android'
UI = REPO / 'android/app/src/main/java/dev/peanuts/ui'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/AskDevJvmTest.java'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'
WORKER = REPO / 'tools/reports/worker'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='askdev_'))
        javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.tmp), str(J / 'Feedback.java'), str(J / 'GpuStop.java'), str(J / 'ExitNotice.java'), str(J / 'NewLines.java'), str(J / 'AskDev.java'), str(TEST)], check=True)
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-Dfile.encoding=UTF-8', '-cp', str(cls.tmp), 'dev.nxnative.android.AskDevJvmTest'],
                        capture_output=True, encoding='utf-8')
        assert r.returncode == 0, r.stderr
        cls.out = dict(l.split('\t', 1) for l in r.stdout.splitlines())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_body(self):   # the question cleaned as a report's words (no paths): a path takes its last character with it, the device on one line
        self.assertEqual(self.out['body'], '{"kind":"question","source":"app","topic":"controls","lang":"es","question":"¿Cómo uso <path>","device":"Phone X Adreno 750","log":"l\\"1"}')
        self.assertEqual(self.out['nolog'], '{"kind":"question","source":"app","topic":"other","lang":"en","question":"hola","device":""}')
        self.assertEqual(self.out['device'], 'true')

    def test_what_is_sent_is_shown(self):
        """The window's text made again from the request alone; a field added to the request fails here until the window (Source.test_the_window) shows it"""
        for k, lang in (('sentes', 'es'), ('sent', 'en')):
            shown, body = self.out[k].split('\t')
            b = json.loads(body)
            self.assertEqual(b['lang'], lang)
            self.assertEqual(shown, f'{b["device"]}|Idioma: {b["lang"]}')
            self.assertEqual(set(b), {'kind', 'source', 'topic', 'lang', 'question', 'device', 'log'})

    def test_missing(self):
        self.assertEqual(self.out['missing'], 'Pick a topic first|Write your question first|The question is too long (at most 2000 characters)|null')

    def test_topics_and_reply(self):
        self.assertEqual(self.out['topics'], 'start other null null')
        self.assertEqual(self.out['reply'], '42 0123456789abcdef0123456789abcdef null null')


class Source(unittest.TestCase):
    form = (J / 'AskDevForm.java').read_text(encoding='utf-8')
    pure = (J / 'AskDev.java').read_text(encoding='utf-8')
    follow = (J / 'FollowUp.java').read_text(encoding='utf-8')
    main = (J / 'MainActivity.java').read_text(encoding='utf-8')

    def test_help_row_in_both_places(self):
        self.assertIn('"Ask the developer", v -> AskDevForm.open(this)', self.main)
        self.assertLess(self.main.index('"Report from another emulator", v -> OtherEmuReport.open(this, null)'), self.main.index('"Ask the developer", v -> AskDevForm.open(this)'))
        sections = (UI / 'SettingsSections.java').read_text(encoding='utf-8')
        self.assertIn('new Group("Talk to us", r("Ask the developer", "question"), r("Help chat", "question")', sections)
        self.assertIn('put(m, "Ask the developer", ', (UI / 'SettingsHelp.java').read_text(encoding='utf-8'))

    def test_the_window(self):
        """"This is what will be sent": the topic, the question, the phone with the language, and the log, all of them the draft that Send sends"""
        p = self.form[self.form.index('private static void preview('):self.form.index('private static void send(')]
        for w in ('d.topicWords', 'Lang.exact(d.question)', 'Lang.exact(AskDev.about(d.device, t(a, "Language"), d.lang))', 'SentLogUi.button(a, d.log)'): self.assertIn(w, p)
        self.assertEqual(self.form.count('AskDev.sendBody(d.topic, d.lang, d.question, d.device, '), 3)
        self.assertEqual(self.form.count('Lang.web('), 1)
        for f in sorted(I18N.glob('*.tsv')): self.assertIn('\nLanguage\t', f.read_text(encoding='utf-8'), f.name)
        self.assertGreaterEqual(len(list(I18N.glob('*.tsv'))), 7)

    def test_key_kept_and_answer_shown(self):
        self.assertIn('FollowUp.remember(a.getApplicationContext(), n, key, "category: " + AskDev.CATEGORY)', self.form)
        self.assertIn('static final String CATEGORY = "question";', self.pure)
        self.assertIn('if (ReportList.QUESTION.equals(i.kind)) answer(a, i);', self.follow)
        # answered, closed or opened on GitHub: that comment is not shown again
        body = self.follow[self.follow.index('static void answer(MainActivity a'):self.follow.index('private static void seen(')]
        self.assertIn('sh.setNegativeButton("Close", (d, w) -> seen(a, n, id));', body)
        self.assertIn('seen(a, n, id); a.openLink(', body)
        self.assertIn('send(a, n, key, id, Feedback.scrubWords(', body)
        self.assertIn('if (got / 100 == 2 || got == 409) seen(a, n, id);', self.follow)
        self.assertIn('ReportList.notice(q.kind, q.text)', (J / 'FollowUpJob.java').read_text(encoding='utf-8'))

    def test_a_question_is_told_only_when_its_notification_can_show(self):
        job = (J / 'FollowUpJob.java').read_text(encoding='utf-8')
        self.assertLess(job.index('if (!canTell(app)) return;'), job.index('FollowUp.newQuestion(app)'))
        self.assertIn('notify(app, q); FollowUp.told(app, q);', job)
        new = self.follow[self.follow.index('static Ask newQuestion('):self.follow.index('static void told(')]
        self.assertNotIn('.edit()', new)

    def test_log_and_privacy(self):
        self.assertIn('Feedback.logExcerpt(log, AskDev.LOG_MAX)', self.form)
        self.assertIn('static final int LOG_MAX = 48_000, LOG_SMALL = 16_000;', self.pure)
        self.assertIn('Questions are public on GitHub', self.form)
        p = (REPO / 'PRIVACY.md').read_text(encoding='utf-8')
        self.assertIn('**Preguntas al desarrollador.**', p)
        self.assertIn('**Questions to the developer.**', p)

    def test_worker(self):
        w = (WORKER / 'askdev.js').read_text(encoding='utf-8')
        self.assertIn('export async function ask(req, env, repo, h)', w)
        self.assertIn('export const LOG_MAX = 64000;', w)
        self.assertRegex(w, r'\{ number: issue\.number, url: issue\.html_url, key: await h\.reportKey\(env, issue\.number\) \}')   # what the app reads back (sent through the double-send guard)
        self.assertIn('if (names.includes(QUESTION_LABEL)) return "question";', w)
        self.assertRegex(w, r'TOPICS = \{\s*start: .*\s*prepare: .*\s*performance: .*\s*controls: .*\s*consoles: .*\s*other: ')
        for k, _ in re.findall(r'\{"(\w+)", "([^"]+)"\}', self.pure):   # every topic the app sends is one the Worker knows
            self.assertRegex(w, r'\n  %s: "' % k)

    def test_rows(self):
        for l in ('es', 'pt'):
            rows = {r.split('\t')[0] for r in (I18N / f'{l}.tsv').read_text(encoding='utf-8').split('\n')}
            for w in ('Ask the developer', 'A question about the app: the answer comes back here', 'What is it about?', 'Your question', 'Preparing games',
                      'Pick a topic first', 'Write your question first', 'The developer answered your question #{}:', 'The developer answered your question #{}',
                      'Answer from the developer', 'Your reply (optional)', 'Thank you! Your reply was added to your question #{}.',
                      'Your question #{} was sent to the developer. The answer shows here when you open the app.'):
                self.assertIn(w, rows, (l, w))


if __name__ == '__main__':
    unittest.main()
