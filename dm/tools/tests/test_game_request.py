"""Request this game (GameRequest, GameRequestUi, the Worker's /request in tools/reports/worker): a game added with no profile stays as a Not supported yet card in
All consoles, and its request goes with no account (the prefilled GitHub form when the Worker is not there). The pure-Java part runs on the JVM (skipped
without a JDK); the wiring, what is sent (never a path, a document address or a file name's tags), the texts' rows and the Worker's route are read from
the source. The Worker's own tests are tools/reports/worker/request.test.mjs (node --test)."""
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
S2 = REPO / 's2/android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/GameRequestJvmTest.java'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'
WORKER = REPO / 'tools/reports/worker'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='gamerequest_'))
        javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.tmp), str(J / 'Feedback.java'), str(J / 'GameRequest.java'), str(TEST)], check=True)
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-Dfile.encoding=UTF-8', '-cp', str(cls.tmp), 'dev.nxnative.android.GameRequestJvmTest'],
                        capture_output=True, encoding='utf-8')
        assert r.returncode == 0, r.stderr
        cls.out = dict(l.split('\t', 1) for l in r.stdout.splitlines())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_entry(self):   # the title ID in capitals, the console from it, the name without its tags or extension
        self.assertEqual(self.out['entry'], '0100ABCD00010000|Switch 1|Some Game')
        self.assertEqual(self.out['console2'], 'Switch 2')

    def test_body_sends_no_file(self):
        body = self.out['body']
        self.assertEqual(body, '{"kind":"game_request","title_id":"0100ABCD00010000","name":"Some Game","version":"v131072","console":"Switch 1",'
                               '"app":"1.6.4","device":"Phone X1","gpu":"Adreno (TM) 750"}')
        for never in ('storage', '.nsp', '[', 'file'):
            self.assertNotIn(never, body)

    def test_build_id(self):   # the copy's build ID: sent and kept only when known, 32 hex digits, never anything else
        b = '0123456789abcdef0123456789abcdef'
        self.assertIn(f'"version":"v0","build":"{b}","console":"Switch 1"', self.out['buildbody'])
        self.assertEqual(self.out['buildstore'], f'0100ABCD00010000|Switch 1|Some Game|v0||5|0|{b}~ {b}')
        self.assertEqual(self.out['buildkey'], b + '|||')

    def test_clean(self):
        self.assertEqual(self.out['clean'], 'Game Name||1.2.0x')
        self.assertEqual(self.out['id'], 'true true false false')
        self.assertEqual(self.out['count'], '12 -1 -1')

    def test_store(self):   # one line a card; the same title ID replaces its card and keeps whether it was requested; bad lines are skipped
        self.assertEqual(self.out['format'], '0100ABCD00010000|Switch 1|Some Game|v196608|/other.nsp|11|0~0400ABCD00020000|Switch 2|A B C||content://x/y|9|1~')
        self.assertEqual(self.out['parse'], '2 v196608 /other.nsp true A B C')
        self.assertEqual(self.out['without'], '1')

    def test_converted(self):   # a Switch 2 game a PC tool converted for the original Switch: its own Switch 2 ID, one this app has, and never a real game's
        self.assertEqual(self.out['converted'], '040074A01BF12000 0400C3F00006E000 null null')
        rows = re.findall(r'\{"(01[0-9A-F]{14})", "(04[0-9A-F]{14})"\}', (J / 'GameRequest.java').read_text(encoding='utf-8'))
        self.assertEqual(len(rows), 8)
        for old, new in rows:
            self.assertTrue((REPO / 's2/dm/games' / new / 'game.tsv').is_file(), new)
            self.assertFalse((REPO / 'dm/games' / old).exists(), old)

    def test_urls(self):
        self.assertEqual(self.out['url'], 'https://3decker-nx-reports.3deckertool.workers.dev/request '
                                          'https://3decker-nx-reports.3deckertool.workers.dev/request/count?id=0100ABCD00010000')


class Source(unittest.TestCase):
    ui = (J / 'GameRequestUi.java').read_text(encoding='utf-8')

    def test_add_game_keeps_a_card(self):
        main = (J / 'MainActivity.java').read_text(encoding='utf-8')
        self.assertIn('GameRequestUi.added(this, new GameRequest.Entry(id, GameRequest.SWITCH1, name, dev.peanuts.ui.GameSearch.fileVersion(name),', main)
        self.assertIn('if (!e.file.isEmpty() && GameRequest.converted(e.titleId) == null) keep(a, e);', self.ui)
        s2 = (J / 'S2.java').read_text(encoding='utf-8')
        self.assertIn('GameRequestUi.added(a, new GameRequest.Entry(id, GameRequest.SWITCH2, name, version, file, System.currentTimeMillis(), false).withBuild(x.length > 4 ? x[4] : null), null);', s2)
        s2main = (S2 / 'MainActivity.java').read_text(encoding='utf-8')
        self.assertIn('requestGame(k.game.getName(), k.id, null, pickedUri != null ? pickedUri.toString() : k.game.getAbsolutePath(), k.build);', s2main)

    def test_build_id_is_shown(self):   # on the sheet, before the button that sends it
        shown = self.ui.index('if (!e.build.isEmpty()) box.note(')
        self.assertLess(shown, self.ui.index('sh.setPositiveButton(t(a, "Request this game")'))

    def test_all_consoles_cards(self):
        all_games = (J / 'AllGamesActivity.java').read_text(encoding='utf-8')
        self.assertIn('for (GameRequest.Entry w : GameRequestUi.cards(c)) {', all_games)
        self.assertIn('if (listed.contains(w.titleId)) { GameRequestUi.remove(c, w.titleId); continue; }', all_games, 'added again: the card goes')
        self.assertIn('if (it.wanted != null && !it.supportedNow) box.setAlpha(0.45f);', all_games)
        self.assertIn('if (it.wanted != null) { wanted(it); return; }', all_games)
        self.assertIn('GameRequestUi.sheet(this, w, true, add, this::scan, null);', all_games)

    def test_library_page(self):
        self.assertIn('dev.nxnative.android.GameRequestUi.forLibrary(a, title.titleId, title.name, title.version())', (UI / 'GameSheet.java').read_text(encoding='utf-8'))

    def test_sheet(self):
        self.assertIn('"Request this game sends its name, title ID, version and console, the app\'s version, your phone\'s model and its GPU. Never your game files, keys or folders."', self.ui)
        self.assertIn('if (n <= 0) return;', self.ui, 'the count only when the Worker answers')
        self.assertIn('if (GameRequest.URL.isEmpty()) { github(a, e); return; }', self.ui)
        self.assertIn('.setPositiveButton(t(a, "Open on GitHub"), (d, w) -> github(a, e))', self.ui, 'a failed send offers the GitHub form')

    def test_converted_sheet(self):   # nothing to request, no card kept: the sheet says which game the app runs
        i, j = self.ui.index('GameRequest.converted(e.titleId);\n'), self.ui.index('sh.setPositiveButton(t(a, "Request this game")')
        self.assertLess(i, j)
        self.assertIn('return;', self.ui[i:j])

    def test_rows(self):
        texts = ['A converted Switch 2 game', '{} ({}) is a Switch 2 game converted for the original Switch with a PC tool. This app does not run converted games.',
                 'It runs the Switch 2 game itself: add your own dump of it ({}) on the Switch 2 side.',
                 'Request this game', 'Add it now', 'Not supported yet', 'Supported now: add it', 'Open on GitHub', 'You already requested it from this phone.',
                 '{} has a profile in 3decker-NX now. Add it again to play it.', 'Already requested by 1 player', 'Already requested by {} players',
                 '{} ({}) does not have a profile in 3decker-NX yet, so it cannot be played for now.',
                 'It stays in All consoles as Not supported yet. When an update brings its profile, you can add it from there.',
                 "Request this game sends its name, title ID, version and console, the app's version, your phone's model and its GPU. Never your game files, keys or folders.",
                 "It also sends the build ID of your copy, which says exactly which version of the game's code it is: {}",
                 'Your request was sent. {} players have asked for this game.', 'Your request was sent to the developer.',
                 'You can also ask for it on GitHub, with a GitHub account: the form opens filled in.']
        for lang in ('es', 'pt'):
            rows = dict(l.split('\t', 1) for l in (I18N / (lang + '.tsv')).read_text(encoding='utf-8').splitlines() if '\t' in l and not l.startswith('#'))
            for t in texts:
                self.assertIn(t, rows, lang)
        self.assertEqual(dict(l.split('\t', 1) for l in (I18N / 'es.tsv').read_text(encoding='utf-8').splitlines() if '\t' in l)['Not supported yet'], 'Sin soporte todavía')

    def test_worker(self):
        js = (WORKER / 'request.js').read_text(encoding='utf-8')
        self.assertIn('export async function requestGame(req, env, repo, h)', js)
        self.assertIn('export async function requestCount(req, env, ctx, repo, h, url)', js)
        self.assertIn('export const LABEL = "pedido-juego";', js)
        self.assertIn('["build", v.build]', js)
        patch = (WORKER / 'worker.js.request.patch').read_text(encoding='utf-8')
        self.assertIn('+import { requestGame, requestCount } from "./request.js";', patch)
        self.assertIn('if (url.pathname === "/request/count" && req.method === "GET")', patch)
        self.assertTrue((WORKER / 'request.test.mjs').is_file())


if __name__ == '__main__':
    unittest.main()
