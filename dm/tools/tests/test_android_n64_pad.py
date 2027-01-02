"""3DECKER-NX: the Nintendo 64 buttons of a controller (N64PadMap, N64Pad with android/app/src/jvmtest's N64PadMapJvmTest, skipped without a JDK), the game screen's
and the menus' use of them read from the source, and the texts in every language."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

SRC = Path(__file__).resolve().parents[3] / 'android/app/src'
PKG = 'java/dev/nxnative/android'
LANGS = ('es', 'pt', 'id', 'ko', 'th', 'fr', 'ar', 'vi', 'ru')


def read(rel):
    return (SRC / rel).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_rules(self):
        with tempfile.TemporaryDirectory(prefix='n64pad_') as t:
            srcs = [SRC / 'main' / PKG / f for f in ('PadMap.java', 'N64PadMap.java', 'N64Pad.java', 'RetroKeys.java')] + [SRC / 'jvmtest' / PKG / 'N64PadMapJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.N64PadMapJvmTest'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class Screen(unittest.TestCase):
    def test_usual_buttons_keep_their_own_path(self):
        s = read('n64/' + PKG + '/N64Activity.java')
        self.assertIn('pads.put(lastPad, m.usual() ? null : new N64Pad(m, core));', s)
        self.assertIn('view.sendKeyEvent(e.getAction(), retroKey(k), 0);', s)
        self.assertIn('KeyEvent.KEYCODE_BUTTON_L2);', s)

    def test_nothing_stays_held(self):
        s = read('n64/' + PKG + '/N64Activity.java')
        body = s[s.index('private void buttonsChanged()'):]
        self.assertLess(body.index('letGo();'), body.index('pads.clear();'))
        gone = s[s.index('void onInputDeviceRemoved('):]
        self.assertLess(gone.index('letGo();'), gone.index('pads.remove(id);'))
        let_go = s[s.index('private void letGo()'):]
        self.assertIn('p.clear();', let_go[:let_go.index('\n    }')])

    def test_both_menus_open_it(self):
        self.assertIn('N64PadUi.open(this, lastPad, this::buttonsChanged, ', read('n64/' + PKG + '/N64Activity.java'))
        self.assertIn('.pad(() -> N64PadUi.open(a, 0, null, null))', read('main/' + PKG + '/ConsolesSheet.java'))

    def test_home_front_opens_it(self):
        """HomeFront has no Consoles sheet: Buttons is beside Add games and Picture, for Nintendo 64 only, in a row that wraps and follows the reading direction"""
        s = read('main/' + PKG + '/HomeFront.java')
        body = s[s.index('    private void actions() {'):]
        body = body[:body.index('\n    }')]
        self.assertEqual(body.count('N64PadUi.open('), 1)
        self.assertIn('if (OtherGames.N64K.equals(k)) action("Buttons", () -> N64PadUi.open(a, 0, null, null));', body)
        self.assertTrue(body.index('action("Add games"') < body.index('action("Picture"') < body.index('action("Buttons"'))
        self.assertIn('actions = new HistoryCard.Flow(a, 8);', s)
        self.assertIn('Ui.button(a, Lang.any(a, word), Ui.Kind.TONAL, v -> r.run())', s)   # an android Button: a controller's focus stops at it
        flow = read('main/' + PKG + '/HistoryCard.java')
        flow = flow[flow.index('static final class Flow'):]
        self.assertIn('getLayoutDirection() == LAYOUT_DIRECTION_RTL', flow[:flow.index('/** An expandable row')])
        ui = read('main/' + PKG + '/Ui.java')
        self.assertRegex(ui, r'static Button button\(')
        for lang in LANGS:
            rows = dict(l.split('\t')[:2] for l in read('main/assets/3decker-nx/i18n/%s.tsv' % lang).split('\n') if '\t' in l)
            for word in ('Add games', 'Picture', 'Buttons'):
                self.assertTrue(rows.get(word, '').strip(), (lang, word))

    def test_texts_in_every_language(self):
        ui = read('main/' + PKG + '/N64PadUi.java')
        texts = set(re.findall(r'Lang\.(?:any|format)\(a, "([^"]+)"', ui)) | {'Controller buttons'}
        names = re.search(r'NAMES = \{(.*?)\};', read('main/' + PKG + '/N64PadMap.java')).group(1)
        texts |= {n for n in re.findall(r'"([^"]+)"', names) if len(n) > 1}
        self.assertGreater(len(texts), 20)
        for lang in LANGS:
            keys = {l.split('\t')[0] for l in read('main/assets/3decker-nx/i18n/%s.tsv' % lang).split('\n') if '\t' in l}
            self.assertEqual(sorted(texts - keys), [], lang)


if __name__ == '__main__':
    unittest.main()
