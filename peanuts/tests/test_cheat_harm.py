"""The cheats known to damage a save (dev.peanuts.mods.CheatHarm): each row is found by its code whatever the cheat's name, in its game and build only, and the
cheats beside them are not; the page and the in-game tab ask before one is turned on, and never block it. javac/java only, the pattern of test_cheat_loader.py."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent))
sys.path.append(str(Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)
from test_cheat_loader import APP, CORE, LAUNCHER, MODS, compile_mistel  # noqa: E402

ZA, DIAMOND, PEARL = '0100F43008C44000', '0100000011D90000', '010018E011D92000'
V202, V100 = 'B1F12FD919EAE86A', '7222E13ECF6ADB32'
MAX_ITEMS = '080A0000 03163FF8 1763D8B3 F9000102\n080A0000 03163FF0 B3607D42 52807CEA\n040A0000 00A5A2C4 149C274B'   # as the player of a report had it
SHARDS = '580F0000 041F0B00\n580F1000 000002A8\n580F1000 00000010\n780F0000 0000A3E4\n640F0000 00000008 00000384'

CASES = [   # title, build, code, the answer
    (ZA, V202, MAX_ITEMS, 'NEW_ITEMS'),
    (ZA.lower(), V202.lower(), MAX_ITEMS.lower(), 'NEW_ITEMS'),
    (ZA, '8A1C86C437394B69', '080A0000 0315EFF8 1763EB13 F9000102\n080A0000 0315EFF0 B3607D42 52807CEA\n040A0000 00A59C44 149C14EB', 'NEW_ITEMS'),   # the same code in another version
    (ZA, V100, SHARDS, 'BAG'),
    (ZA, V100, '58000000 041F0A60\n78000000 0000A3BC\n64000000 00000008 000003E7', 'BAG'),
    (ZA, V100, '040A0000 00152794 14B9D2B0\n040A0000 02FC7254 52807094', 'AUTHOR'),
    (DIAMOND, 'EA058A067CBD6943', '040E0000 0238B180 14250337', 'AUTHOR'),
    (ZA, V202, '040A0000 007B3188 D503201F', 'null'),                      # Items dont decrease: nothing is written
    (ZA, V202, '580F0000 047DB900\n780F0000 0000A3B8\n680F0000 00000384 00000002', 'null'),   # Mega Shard 900: the pocket with the count
    (ZA, V202, '040A0000 00152794 14B9D2B0', 'null'),                      # another build's address
    (ZA, 'null', '040A0000 00152794 14B9D2B0', 'null'),                    # no build known
    (PEARL, 'EA058A067CBD6943', '040E0000 0238B180 14250337', 'null'),     # another game
    (ZA, V202, '080A0000 03163FF0 52807CEA B3607D42', 'null'),             # the words in another order
    (ZA, V202, '080A0000 03163FF0 B3607D42', 'null'),                      # the code cut short
]

RUNNER = r'''package dev.peanuts.mods;
public final class CheatHarmTest {
    public static void main(String[] a) {   // (title build code)...
        for (int i = 0; i + 3 <= a.length; i += 3)
            System.out.println(CheatHarm.of(a[i], a[i + 1].equals("null") ? null : a[i + 1], CheatFile.parse("[Any name]\n" + a[i + 2].replace('/', '\n') + "\n", -1).cheats.get(0)));
    }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'needs a JDK')
class Known(unittest.TestCase):
    def test_by_game_build_and_code(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            compile_mistel(d / 'classes')
            (d / 'CheatHarmTest.java').write_text(RUNNER, encoding='utf-8')
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-cp', str(d / 'classes'), '-d', str(d / 'classes'), *map(str, CORE),
                             str(MODS / 'CheatHarm.java'), str(d / 'CheatHarmTest.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            args = [x for title, build, code, _ in CASES for x in (title, build, code.replace('\n', '/'))]
            r = javarun.run(['java', '-cp', str(d / 'classes'), 'dev.peanuts.mods.CheatHarmTest', *args], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.split(), [c[3] for c in CASES])


class Asks(unittest.TestCase):
    page = (MODS / 'CheatsPage.java').read_text(encoding='utf-8')
    tab = (MODS / 'ModsTab.java').read_text(encoding='utf-8')

    def test_the_page_asks_before_the_switch_is_kept(self):
        row = self.page[self.page.index('CheatHarm.Why harm = can'):]
        self.assertLess(row.index('askHarm('), row.index('CheatsBridge.on(a, m.g.titleId, key, x)'))
        ask = self.page[self.page.index('private static void askHarm'):]
        ask = ask[:ask.index('\n    }\n')]
        for button in ('"Turn on"', '"Back up saves"', '"Cancel"'):
            self.assertIn(button, ask)
        self.assertIn('SaveUi.backup(', (LAUNCHER / 'CheatsBridge.java').read_text(encoding='utf-8'))

    def test_the_tab_asks_before_the_host_is_told(self):
        sw = self.tab[self.tab.index('private static void switched('):]
        self.assertLess(sw.index('askHarm(s, b, harm)'), sw.index('CheatsBridge.set('))
        self.assertIn('"Turn on"', sw[:sw.index('CheatsBridge.set(')])

    def test_every_sentence_in_every_language(self):
        src = (MODS / 'CheatHarm.java').read_text(encoding='utf-8')
        said = re.findall(r'(?:NEW_ITEMS|BAG|AUTHOR)\("([^"]+)"\)|static final String (?:CHIP|TITLE|AFTER|BACK_UP|IN_GAME) = "([^"]+)"', src)
        said = [a or b for a, b in said]
        self.assertEqual(len(said), 8)
        for lang in ('es', 'pt', 'fr', 'id', 'ko', 'th', 'ar', 'vi', 'ru'):
            rows = (APP / f'main/assets/3decker-nx/i18n/{lang}.tsv').read_text(encoding='utf-8').splitlines()
            have = {r.split('\t', 1)[0] for r in rows if '\t' in r}
            self.assertEqual([s for s in said if s not in have], [], lang)


if __name__ == '__main__':
    unittest.main()
