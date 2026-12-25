"""3DECKER-NX: Request a game with the version the file name gives (GameSearch.fileVersion, which GameSearchJvmTest runs on the JVM): Does my game work?'s
prefilled form, and Add game's No profile yet sheet (GameRequestUi, test_game_request.py). The Switch 2 side reaches the app's sheet through its
S2Hooks.requestGame hook (S2.requestGame, console Switch 2) from its Not a tested game sheet and Add game's no-profile case, only when the app set it
(Asterwake's own build has no button). The texts have their es/pt rows, so S2Hooks.t gives them in the app's language."""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
APP = REPO / 'android/app/src/main/java/dev/nxnative/android'
S2 = REPO / 's2/android/app/src/main/java/dev/nxnative/android'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'


class RequestGame(unittest.TestCase):
    def test_switch1(self):
        main = (APP / 'MainActivity.java').read_text(encoding='utf-8')
        self.assertIn('GameRequest.SWITCH1, name, dev.peanuts.ui.GameSearch.fileVersion(name),', main)
        self.assertIn('dev.peanuts.ui.GameSearch.fileVersion(typed), null)', (APP / 'GameFinder.java').read_text(encoding='utf-8'))

    def test_switch2_hook(self):
        hooks = (S2 / 'S2Hooks.java').read_text(encoding='utf-8')
        self.assertIn('public static volatile java.util.function.BiConsumer<android.app.Activity, String[]> requestGame;', hooks)
        s2 = (APP / 'S2.java').read_text(encoding='utf-8')
        self.assertIn('Class.forName(HOOKS).getField("requestGame").set(null, request);', s2)

    def test_switch2_sheets(self):
        main = (S2 / 'MainActivity.java').read_text(encoding='utf-8')
        untested = main[main.index('if (TitleProbe.untested(id)) {'):]
        untested = untested[:untested.index('return;')]
        self.assertIn('if (S2Hooks.requestGame != null) b.setNeutralButton(S2Hooks.t(this, "Request this game"), (d, w) -> requestGame(game.getName(), id, null, null, null));', untested)
        self.assertIn('else if (k.unsupported && S2Hooks.requestGame != null && Profile.otherPrograms(k.id).isEmpty()) requestGame(', main)

    def test_translated(self):
        for lang in ('es', 'pt'):
            rows = {l.split('\t', 1)[0] for l in (I18N / (lang + '.tsv')).read_text(encoding='utf-8').splitlines() if '\t' in l}
            for en in ('No profile yet', 'Request a game', 'Request this game'):
                self.assertIn(en, rows, lang)


if __name__ == '__main__':
    unittest.main()
