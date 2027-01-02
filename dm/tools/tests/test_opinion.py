"""The app's opinion window (Opinion, OpinionForm, the Worker's /opinion in tools/reports/worker): when it asks and what it sends, on the JVM (skipped without a JDK);
the wiring, the texts' rows, the privacy page and the route are read from the source."""
import hashlib
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

import json
import os
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools/release'))
import survey

NODE = os.environ.get('NODE') or shutil.which('node')
# the Worker's plain(), whose file is not in this repository (worker.js); what it writes before a player's words is what survey.py has to read
PLAIN = r"""function plain(s) { return String(s).replace(/[\\`*_\[\]<>|~!]/g, "\\$&").replace(/^(\s*)([#>+-])/gm, "$1\\$2").replace(/^(\s*\d+)\./gm, "$1\\."); }"""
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
        javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.tmp), str(J / 'Feedback.java'), str(J / 'GpuStop.java'), str(J / 'ExitNotice.java'), str(J / 'NewLines.java'), str(J / 'Opinion.java'), str(J / 'ShareLink.java'), str(TEST)], check=True)
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-Dfile.encoding=UTF-8', '-cp', str(cls.tmp), 'dev.nxnative.android.OpinionJvmTest'],
                        capture_output=True, encoding='utf-8')
        assert r.returncode == 0, r.stderr
        cls.out = dict(l.split('\t', 1) for l in r.stdout.splitlines())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_when(self):
        for k, want in {'new installation': 'false', 'new installation, a week later': 'true', 'updated to the first version that asks': 'true', 'asked': 'false',
                        'asked, a week later': 'true', 'asked, then updated': 'false', 'asked, updated, a week later': 'true', 'off': 'false', 'clock a little back': 'false', 'clock was far ahead': 'true',
                        'asked while the page was full': 'true', 'asked while the page was full, off': 'false', 'asked the evening before': 'false', 'asked once it was mended': 'false',
                        'kept, an hour later': 'false', 'kept, a day later': 'true'}.items():
            self.assertEqual(self.out[k], want, k)
            self.assertEqual(self.out['why ' + k] == 'null', want == 'true', k)   # the log has a reason exactly when it is not time
        self.assertEqual(self.out['why asked'], 'already shown 144 h ago, less than a week')
        self.assertEqual(self.out['why new installation'], 'new installation, 24 h ago')
        self.assertEqual(self.out['why off'], "Don't ask again was picked")

    def test_what_goes(self):
        self.assertRegex(self.out['body'], r'^\{"kind":"opinion","stars":4,"text":"\\"Bien\\" ver <path>","id":"0123456789abcdef0123456789abcdef","app":"3decker-NX 1\.8\.0 standard","device":"P X","gpu":"Adreno 750","android":"16 \(SDK 36\)","lang":"es"\}$')
        i = '0123456789abcdef0123456789abcdef'
        self.assertEqual(self.out['thanks'], '{"id":"%s","app":"1.8.3","text":"\\u00a1Feliz \\"Navidad\\"! <path>"}'.replace('\\u00a1', '\u00a1') % i)
        self.assertEqual(self.out['thanks, test app'], '{"id":"%s","app":"1.8.3-test","text":""}' % i)
        self.assertEqual(self.out['cut'], 'true')
        self.assertEqual(self.out['lines'], 'stars: -|app: A|device: D|android: 16|lang: en stars: 5|recommend: yes|app: A|device: D|gpu: G|android: 16|lang: en')

        self.assertEqual(self.out['recommend'], 'true')
        self.assertEqual(self.out['low lines'], 'stars: 2|problem: crash|app: A|device: D|android: 16|lang: en')
        self.assertTrue(self.out['low body'].startswith('{"kind":"opinion","stars":3,"recommend":"no","problem":"other","text":"x","id":"ab",'))
        self.assertEqual(self.out['ready'], 'falsetruefalsetruefalsetrue')   # 1 to 3 stars need the problem, and something else needs words

    def test_survey(self):
        self.assertEqual(self.out['survey turn'], 'truetruefalsefalse')   # once, and once more after Not now; never once sent
        self.assertEqual(self.out['survey line'], '[survey 1] likes: interface, chat | dislikes: mods | lang: en')
        self.assertEqual(self.out['survey none'], '[survey 1] likes: - | dislikes: none | lang: fr#[survey 1] likes: - | dislikes: saves | lang: fr')
        self.assertEqual(self.out['survey picks'], '3truefalse')
        self.assertEqual(self.out['survey ready'], 'falsefalsetruetrue')
        self.assertIn('"text":"[survey 1] likes: mods | dislikes: chat | lang: es | why: Es *r\u00e1pida* / y <path> <mail> bien | change: M\u00e1s [colores]"', self.out['survey words'])

    @unittest.skipUnless(NODE, 'no Node.js')
    def test_survey_through_the_worker(self):
        """What the app sends is taken by the /opinion route as it is, and survey.py reads its line back from the comment it writes; stars.py keeps what the survey does not ask"""
        bodies = [v for k, v in self.out.items() if k == 'survey words' or k.startswith('survey longest')]
        self.assertEqual(len(bodies), 5)
        plain = re.search(r'^function plain\(s\) .*$', PLAIN, re.M).group(0)
        js = self.tmp / 'survey.mjs'
        js.write_text(f"import {{ validate, commentBody }} from '{(WORKER / 'opinion.js').as_uri()}';\nconst quiet = s => s;\n{plain}\n"
                      "const out = JSON.parse(process.argv[2]).map((b, i) => { const v = validate(JSON.parse(b)); if (v.error) throw new Error(v.error); "
                      "return commentBody(v, { who: 'ab', post: 'cd', voter: 'ef' + i }, { plain, quiet }); });\nprocess.stdout.write(JSON.stringify(out));\n", encoding='utf-8')
        r = javarun.run([NODE, str(js), json.dumps(bodies)], capture_output=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        got = survey.answers(json.loads(r.stdout))
        self.assertEqual(len(got), 5)
        self.assertEqual(got[0], {'likes': ['mods'], 'dislikes': ['chat'], 'lang': 'es', 'why': 'Es *r\u00e1pida* / y <path> <mail> bien', 'change': 'M\u00e1s [colores]', 'stars': '4', 'app': '2.1.8'})
        for a in got[1:]:
            self.assertEqual((a['likes'], a['dislikes'], a['lang']), (['interface', 'textures', 'translation'],) * 2 + ('ko',))
            self.assertTrue(a['why'] and a['change'])
        said = survey.report(got)
        self.assertIn('5 answers', said)
        self.assertRegex(said, r'mods +1 +0\n')
        self.assertIn('Language es: 1 answers', said)
        self.assertIn('change: M\u00e1s [colores]', said)
        self.assertNotIn('why:', survey.report(got, False))
        mine = json.loads(r.stdout)[0]
        before = mine[mine.index('```text'):].replace('stars: 4', 'stars: 2\nrecommend: yes\nproblem: slow')
        n = survey.stars.count([before, mine])
        self.assertEqual((n['4'], n['2'], n['yes'], n.get('why slow')), (1, 0, 1, None))   # its new stars, the answer to "recommend" as it was, no problem with 4 stars

    def test_share(self):
        self.assertEqual(self.out['tap'], '{"what":"tap","ch":"copiar"}')   # nothing about the player
        self.assertEqual(self.out['link'], 'https://3decker.github.io/3decker-NX/?s=qr')
        self.assertEqual(self.out['offer'], 'truefalsetruetrue')
        rows = self.out['qr'].strip('/').split('/')
        self.assertEqual((len(rows), {len(r) for r in rows}), (31, {31}))
        # the picture was made from this very link and read back with a decoder: a new link needs a new picture
        self.assertEqual(hashlib.sha256((self.out['link'] + self.out['qr']).encode()).hexdigest()[:16], '3c41a781220ca737')


class Source(unittest.TestCase):
    form = (J / 'OpinionForm.java').read_text(encoding='utf-8')
    main = (J / 'MainActivity.java').read_text(encoding='utf-8')

    def test_only_a_home_with_nothing_else(self):
        self.assertIn('!SamsungTips.offer(this)) OpinionForm.later(this); else OpinionForm.notNow();', self.main)   # after every other window Home may offer
        later = self.form[self.form.index('static void later('):self.form.index('private static void say(')]
        for w in ('setupDone(a)', 'a.resumed', 'a.onHome()', 'a.advancedOpen', 'HomeTour.shows(a)', 'ReleasePage.shows(a)', 'a.hasWindowFocus()', 'dev.peanuts.Installer.gameRunning(a)'):
            self.assertIn(w, later)

    def test_tries_again_when_home_is_free(self):
        self.assertIn('if (focus) OpinionForm.again(this);', self.main)   # a slow start, another window closed
        self.assertIn('{ Ondevice.resume(this); OpinionForm.again(this); }', self.main)   # back from Settings or a game's page
        self.assertIn('if (HomeTour.back()) { OpinionForm.again(this); return; }', self.main)
        self.assertIn('OpinionForm.again((MainActivity) a)', (J / 'HomeTour.java').read_text(encoding='utf-8'))
        self.assertIn('if (ReleasePage.back(this)) { OpinionForm.again(this); return; }', self.main)   # the update's page over Home, by Back or by its buttons
        self.assertIn('OpinionForm.again((MainActivity) a)', (J / 'ReleasePage.java').read_text(encoding='utf-8'))
        self.assertIn('if (pending && a.resumed) later(a);', self.form)
        self.assertIn('"opinion window not shown: "', self.form)

    def test_survey_has_one_turn(self):
        f = self.form
        later = f[f.index('static void later('):f.index('/** Which window has')]
        self.assertEqual(later.count('show(a, f, true)'), 1)   # the survey or the opinion, never both
        self.assertLess(later.index('f.survey && working()'), later.index('pending = false;\n            String late'))   # it stays owed while a game is prepared
        self.assertIn('Opinion.survey(p.getBoolean(SURVEY_SENT, false), p.getInt(SURVEY_OFFERED, 0))', f)
        self.assertIn('if (f.asked && !f.offered) {', f)   # a fold does not count as a second offer
        for w in ('BuildPipeline.busy()', 'ModBuildPipeline.running() != 0', 'Phase.RUNNING', 'Phase.INSTALLING'):
            self.assertIn(w, f[f.index('boolean working()'):f.index('boolean working()') + 500])
        self.assertEqual(f.count('asked(a);'), 1)   # either window counts for the week
        self.assertEqual(f.count('send(a, f)'), 1)   # closing it sends nothing: only Send does
        self.assertIn('sh.setPositiveButton("Send", (d, w) -> send(a, f));', f)
        self.assertIn('sh.setNegativeButton(asked ? "Not now" : "Cancel", null);', f)
        self.assertIn('if (f.survey) Prefs.of(from).edit().remove(SURVEY_KEPT).putBoolean(SURVEY_SENT, true).apply();', f)
        self.assertIn('"Survey about the app", v -> OpinionForm.survey(this)', self.main)
        java = (J / 'Opinion.java').read_text(encoding='utf-8')
        self.assertEqual(tuple(re.findall(r'"(\w+)"', re.search(r' PARTS = \{([^}]+)\}', java).group(1))), survey.PARTS)
        words = re.findall(r'"([^"]+)"', re.search(r'PARTS_WORDS = \{([^}]+)\}', java, re.S).group(1))
        self.assertEqual(len(words), len(survey.PARTS))
        show = f[f.index('private static void showSurvey('):f.index('/** One question')]
        words += re.findall(r't\(a, "([^"]+)"\)', show) + re.findall(r'words\(a, "([^"]+)"', show) + ['Nothing, I like it all', 'Survey about the app', 'What you like most, and what we should improve']
        for l in ('es', 'pt', 'fr', 'id', 'ko', 'th', 'ar'):
            rows = {r.split('\t')[0] for r in (I18N / f'{l}.tsv').read_text(encoding='utf-8').splitlines()}
            self.assertEqual(set(words) - rows, set(), l)
        p = (REPO / 'PRIVACY.md').read_text(encoding='utf-8')
        self.assertIn('**La encuesta sobre la app.**', p)
        self.assertIn('**The survey about the app.**', p)

    def test_not_closed_unseen(self):
        self.assertEqual(self.form.count('setCanceledOnTouchOutside(false)'), 2)   # the form, and Could not send it

    def test_kept_across_a_fold(self):
        self.assertIn('OpinionForm.resume(this);', self.main)
        self.assertIn('if (!f.a.isChangingConfigurations()) return;', self.form)
        self.assertIn('if (f.failed != 0) notSent(a, f, f.failed); else show(a, f, f.asked);', self.form)

    def test_always_in_settings(self):
        self.assertIn('"Give us your opinion", v -> OpinionForm.open(this)', self.main)
        self.assertIn('r("Give us your opinion", "star")', (UI / 'SettingsSections.java').read_text(encoding='utf-8'))
        self.assertIn('put(m, "Give us your opinion", ', (UI / 'SettingsHelp.java').read_text(encoding='utf-8'))

    def test_share_offer(self):
        self.assertIn('ShareApp.thanks(a, f.stars);', self.form)
        self.assertIn('ShareApp.resume(a);', self.form)
        self.assertIn('"Share 3decker-NX", v -> ShareApp.menu(this)', self.main)
        self.assertIn('r("Share 3decker-NX", "share")', (UI / 'SettingsSections.java').read_text(encoding='utf-8'))
        hit = (WORKER / 'hit.js').read_text(encoding='utf-8')
        link = (J / 'ShareLink.java').read_text(encoding='utf-8')
        for way in re.search(r'CHANNELS = \[([^\]]+)\]', hit).group(1).replace('"', '').split(', '):
            if way != 'otro':
                self.assertIn(f'"{way}"', link)
        for kept in ('CF-Connecting-IP', 'LIMITS'):
            self.assertNotIn(kept, hit)

    def test_rows_and_privacy(self):
        share = (J / 'ShareApp.java').read_text(encoding='utf-8')
        words = set(re.findall(r't\(a, "([^"]+)"\)', self.form + share)) | {'Yes', 'Maybe', 'No', 'Share 3decker-NX', 'Pass the link to a friend, or show them a QR code'}
        words |= set(re.findall(r'"([^"]+)"', re.search(r'WHY_WORDS = \{([^}]+)\}', (J / 'Opinion.java').read_text(encoding='utf-8')).group(1))) | {'Tell us what happened'}
        words |= set(re.findall(r'"(I\'m using [^"]+)"', share)) | {'What went wrong? (optional)', 'Your comment (optional)', '1 star', '{} stars', 'Give us your opinion',
                                                                    'Stars and a comment on how the app is going for you'}
        self.assertGreater(len(words), 8)
        for l in ('es', 'pt'):
            rows = {r.split('\t')[0] for r in (I18N / f'{l}.tsv').read_text(encoding='utf-8').splitlines()}
            self.assertEqual(words - rows, set(), l)
        p = (REPO / 'PRIVACY.md').read_text(encoding='utf-8')
        self.assertIn('**Tu opinión de la app.**', p)
        self.assertIn('**Your opinion of the app.**', p)
        self.assertIn('**Compartir la app.**', p)
        self.assertIn('**Sharing the app.**', p)

    def test_worker(self):
        w = (WORKER / 'opinion.js').read_text(encoding='utf-8')
        self.assertIn('export const TEXT_MAX = 1000;', w)
        java = (J / 'Opinion.java').read_text(encoding='utf-8')
        self.assertEqual(re.search(r'WHY = \{([^}]+)\}', java).group(1), re.search(r'WHY = \[([^\]]+)\]', w).group(1))
        self.assertIn('static final int TEXT_MAX = 1000;', (J / 'Opinion.java').read_text(encoding='utf-8'))
        self.assertNotIn('LIMITS', w)   # no KV write: those are the reports'
        self.assertIn('+    if (url.pathname === "/opinion" && req.method === "POST") return opinion(', (WORKER / 'worker.js.opinion.patch').read_text(encoding='utf-8'))

    def test_thanks(self):
        """The team's thank-you window (Wishes): what is sent, its words in both languages, the policy, the Worker's own limits"""
        w = (J / 'Wishes.java').read_text(encoding='utf-8')
        words = set(re.findall(r'(?:t\(a, |season \? |: )"([^"\n]{12,})"', w)) | set(re.findall(r'"([^"\n]*[!])"', w))
        self.assertEqual(len(words), 10, words)
        for l in ('es', 'pt'):
            rows = {r.split('\t')[0] for r in (I18N / f'{l}.tsv').read_text(encoding='utf-8').splitlines()}
            self.assertEqual(words - rows, set(), l)
        p = (REPO / 'PRIVACY.md').read_text(encoding='utf-8')
        self.assertIn('**El «¡Gracias!» de bienvenida.**', p)
        self.assertIn('**The welcome "Thank you!".**', p)
        js = (WORKER / 'thanks.js').read_text(encoding='utf-8')
        self.assertIn('export const TEXT_MAX = 500,', js)
        self.assertIn('static final int THANKS_MAX = 500;', (J / 'Opinion.java').read_text(encoding='utf-8'))
        self.assertNotIn('LIMITS', js)

    def test_the_thanks_closes_without_sending(self):
        """Wishes' Close and Back, in every app: no thank-you is made or sent and the window does not come back; Thank you! still sends"""
        w = (J / 'Wishes.java').read_text(encoding='utf-8')
        self.assertEqual(w.count('"Close"'), 1)
        counts = w[w.index('if (count) {'):w.index('} else sh.setMessage(words);')]   # the window that sends, no other
        self.assertIn('sh.setNegativeButton("Close", (x, b) -> close(a));', counts)
        self.assertIn('sh.setOnCancelListener(x -> close(a));', counts)
        self.assertNotIn('setCancelable(false)', w)
        self.assertIn('if (count) dialog.setCanceledOnTouchOutside(false);', w)
        close = w[w.index('private static void close('):w.index('private static void thank(')]
        self.assertIn('putBoolean(CLOSED, true)', close)
        self.assertNotRegex(close.split('{', 1)[1], r'\b(thank|send)\(|OWED|\bID\b')
        due = w[w.index('private static int due('):w.index('/** Home may be free now')]
        self.assertIn('if (Prefs.of(a).getBoolean(CLOSED, false)) return NOT_DUE;', due)
        self.assertLess(due.index('CLOSED'), due.index('if (!thanked(a)) return w;'))
        yes = w[w.index('sh.setPositiveButton("Thank you!"'):w.index('sh.setOnDismissListener(')]
        self.assertRegex(yes, r'if \(!count\) return;\s+thank\(a\);\s+send\(a\);')
        for l in I18N.glob('*.tsv'):
            rows = {r.split('\t')[0] for r in l.read_text(encoding='utf-8').splitlines()}
            self.assertEqual({'Close', 'Thank you!'} - rows, set(), l.name)


if __name__ == '__main__':
    unittest.main()
