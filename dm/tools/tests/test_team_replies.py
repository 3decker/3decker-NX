"""The team's answers to a player's comment (Replies, TeamReplies, the Worker's reply.js): when the app asks, what it sends and what the phone keeps, on the JVM (skipped
without a JDK); the wiring, the texts' rows, the privacy page and the route are read from the source."""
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
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/RepliesJvmTest.java'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'
WORKER = REPO / 'tools/reports/worker'
ID = '0123456789abcdef0123456789abcdef'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_all(self):
        with tempfile.TemporaryDirectory(prefix='replies_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', t, str(J / 'Replies.java'), str(TEST)], check=True)
            r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-Dfile.encoding=UTF-8', '-cp', t, 'dev.nxnative.android.RepliesJvmTest'],
                            capture_output=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        out = dict(l.split('\t', 1) for l in r.stdout.splitlines())
        for k, want in {'may': 'true true false false',   # a comment, one an older app may have sent, none, no number
                        'time': 'true false true true false',   # never, within a day, a day later, the clock was ahead, half a year after the last comment
                        'body': f'{{"o":"{ID}","after":0}}{{"t":"{ID}","after":7}}{{"o":"{ID}","t":"{ID}","after":7}}',
                        'empty': '0 0 null []', 'kept': '2 5 true mi comentario suyo truefalse', 'same': 'true', 'language': 'Gracias Thanks Thanks',
                        'next': '3', 'then': '5', 'none': 'null', 'newest': '20 30 49', 'quote': '“hola” true 302'}.items():
            self.assertEqual(out[k], want, k)


class Source(unittest.TestCase):
    team = (J / 'TeamReplies.java').read_text(encoding='utf-8')
    follow = (J / 'FollowUp.java').read_text(encoding='utf-8')
    form = (J / 'OpinionForm.java').read_text(encoding='utf-8')
    wishes = (J / 'Wishes.java').read_text(encoding='utf-8')
    main = (J / 'MainActivity.java').read_text(encoding='utf-8')

    def test_takes_turns(self):
        """One window a start, over a free Home, after a report's and before the thank-you's"""
        again = self.team[self.team.index('static void again('):self.team.index('private static void words(')]
        for w in ('FollowUp.windowShown()', 'FollowUp.owed()', 'OpinionForm.showing()', 'OpinionForm.busy(a) != null'):
            self.assertIn(w, again)
        self.assertIn('FollowUp.windowIsShown();', self.team)
        self.assertIn('else FollowUp.windowGone();', self.team)   # a fold
        i = [self.form.index(x) for x in ('FollowUp.again(a);', 'TeamReplies.again(a);', 'Wishes.again(a);')]
        self.assertEqual(i, sorted(i))
        wait = lambda s: int(re.search(r'WAIT_MS = (\d+)', s)[1])
        self.assertLess(600, wait(self.team))
        self.assertLess(wait(self.team), min(wait(self.wishes), wait(self.form)))

    def test_asks_behind_the_reports_check(self):
        checked = self.follow[self.follow.index('private static void checked('):]
        self.assertLess(checked.index('TeamReplies.check('), checked.index('checking = false'))   # the other windows wait for its answer
        self.assertIn('if (TeamReplies.due(a)) new Thread(() -> checked(a), "reply-check").start(); else checking = false;', self.follow)

    def test_only_who_commented(self):
        self.assertIn('TeamReplies.said(from, TeamReplies.OPINION_SAID, f.survey ? (f.text.trim() + " " + f.change.trim()).trim() : f.text);', self.form)   # the survey: only the player's own words count, not the boxes
        self.assertIn('.putString(TeamReplies.OPINION_SAID, "")', self.form)   # a new number: stars alone ask nothing
        self.assertIn('TeamReplies.said(a, TeamReplies.THANKS_SAID, typed);', self.wishes)
        self.assertLess(self.wishes.index('TeamReplies.THANKS_SAID, typed'), self.wishes.index('typed = "";\n        tried = false;'.replace('\n', '\r\n' if '\r\n' in self.wishes else '\n')))

    def test_plain_text(self):
        for w in ('Linkify', 'autoLink', 'fromHtml', 'openLink'):
            self.assertNotIn(w, self.team)

    def test_said_where_a_comment_is_asked_for(self):
        for f in (self.form, self.wishes):
            self.assertIn('box.note(t(a, TeamReplies.MAY_ANSWER));', f)

    def test_stays_in_settings(self):
        self.assertIn('if (TeamReplies.any(this)) help.addView(new Ui.Setting(this, "💌", "Answers from the team", v -> TeamReplies.open(this))', self.main)
        self.assertIn('r("Answers from the team", "info")', (UI / 'SettingsSections.java').read_text(encoding='utf-8'))
        self.assertIn('put(m, "Answers from the team", ', (UI / 'SettingsHelp.java').read_text(encoding='utf-8'))

    def test_rows_and_privacy(self):
        words = set(re.findall(r't\(a, "([^"]+)"\)', self.team)) | set(re.findall(r'Button\("([^"]+)"', self.team)) | {re.search(r'MAY_ANSWER = "([^"]+)"', self.team)[1]}
        self.assertEqual(len(words), 7, words)
        for l in ('es', 'pt'):
            rows = {r.split('\t')[0] for r in (I18N / f'{l}.tsv').read_text(encoding='utf-8').splitlines()}
            self.assertEqual(words - rows, set(), l)
        p = (REPO / 'PRIVACY.md').read_text(encoding='utf-8')
        self.assertIn('**Respuestas del equipo.**', p)
        self.assertIn('**Answers from the team.**', p)

    def test_worker(self):
        w = (WORKER / 'reply.js').read_text(encoding='utf-8')
        self.assertIn('DAYS = 90', w)
        self.assertNotIn('github', w.lower().replace('comment on github', ''))   # never published
        patch = (WORKER / 'worker.js.reply.patch').read_text(encoding='utf-8')
        self.assertIn('+    if (url.pathname === "/reply/check" && req.method === "POST") return replyCheck(', patch)


if __name__ == '__main__':
    unittest.main()
