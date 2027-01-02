"""The save folder of a game of a collection (SavePick; Super Mario Sunshine in 3D All-Stars): the folder picked on its card is the one its start plays, the
player is asked first when that would open another save, and Back up, Restore, Import and the storage page work on the folder the game plays. Every state and
the copy, also killed in the middle, run on the JVM (SavePickJvmTest; skipped without a JDK). After Peanuts Native's 3af28cb9 and c4e8254d."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

PKG = 'java/dev/nxnative/android'
SRC = REPO / 'android/app/src/main' / PKG
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'


def read(name):
    return (SRC / name).read_text(encoding='utf-8')


def between(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_states_and_copy(self):
        test = REPO / 'android/app/src/jvmtest' / PKG / 'SavePickJvmTest.java'
        with tempfile.TemporaryDirectory() as t:
            out, data = Path(t, 'c'), Path(t, 'd')
            out.mkdir(), data.mkdir()
            srcs = [SRC / f for f in ('SaveStore.java', 'CopyTree.java', 'SaveMigrate.java', 'SavePick.java')] + [test]
            r = javarun.run(['javac', '-Xlint:all,-try', '-Werror', '-encoding', 'UTF-8', '-d', str(out), *map(str, srcs)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', str(out), 'dev.nxnative.android.SavePickJvmTest', str(data)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
            self.assertIn('PASS', r.stdout)


class Wiring(unittest.TestCase):
    def test_every_start_asks_first(self):
        m = read('MainActivity.java')
        self.assertIn('if (Folders.askSave(this, g, () -> { if (plain) withoutMods.add(asked.gameDir); launch(asked); })) return;', m, 'Play without mods stays so')
        self.assertIn('if (!Folders.askSave(this, switched.game, go)) go.run();', m, 'a program switch')
        self.assertLess(read('FrontendLaunch.java').index('Folders.saveChoice(this, g)'), read('FrontendLaunch.java').index('new Intent(this, GameActivity.class)'))

    def test_the_start_opens_no_save_unasked(self):
        d = between(read('GameActivity.java'), 'private File saveDir(', 'holdLock(dir);')
        self.assertIn('Folders.saveChoice(this, cardId, id, game.getPath())', d)
        self.assertLess(d.index('throw new IOException(dev.peanuts.ui.Lang.any(this, "This game has a save in two folders.'), d.index('defaultSave(game, id)'))
        self.assertIn('saveDir(files, game, saveId, id)', read('GameActivity.java'))

    def test_pages_use_the_folder_the_game_plays(self):
        f = read('Folders.java')
        self.assertIn('static File save(Context a, Game g) { return g == null ? null : saveChoice(a, g).dir(); }', f)
        self.assertIn('return saveChoice(a, titleId, id, gameDir).dir();', f)
        for name in ('SaveUi.java', 'UserSaves.java', 'SaveBulk.java', 'UpdateSavesUi.java', 'AutoBackup.java', 'StorageUi.java'):
            self.assertNotIn('Prefs.folder(a, "save_"', read(name), name)
            self.assertRegex(read(name), r'Folders\.save\(|UserSaves\.save\(', name)
        self.assertIn('ids.add(SavePick.application(id))', read('StorageUi.java'), "the application's save is protected")

    def test_the_switch_2_module(self):
        """A Switch 2 Edition's program 1 with a card of its own (0400…001) plays its application's save (0100…000) too"""
        s2 = REPO / 's2/android/app/src/main' / PKG
        r = {n: (s2 / n).read_text(encoding='utf-8') for n in ('SavePick.java', 'Folders.java', 'GameActivity.java', 'MainActivity.java', 'FrontendLaunch.java', 'StorageUi.java')}
        self.assertEqual(r['SavePick.java'], read('SavePick.java'))
        self.assertIn('static File save(Context a, Game g) { return g == null ? null : saveChoice(a, g).dir(); }', r['Folders.java'])
        self.assertNotIn('copyTree(', r['Folders.java'])
        self.assertIn('saveDir(files, game, saveId, id)', r['GameActivity.java'])
        self.assertIn('throw new IOException(Tx.s(R.string.save_pick_from_home));', r['GameActivity.java'])
        self.assertIn('if (Folders.askSave(this, g, () -> launch(asked, artCard))) return;', r['MainActivity.java'])
        self.assertIn('Folders.saveChoice(this, g)', r['FrontendLaunch.java'])
        self.assertIn('ids.add(SavePick.application(id))', r['StorageUi.java'])
        res = REPO / 's2/android/app/src/main/res'
        for d in ('values', 'values-es', 'values-pt-rBR'):
            have = (res / d / 'strings.xml').read_text(encoding='utf-8')
            for k in set(re.findall(r'R\.string\.(save_pick_\w+)', r['Folders.java'] + r['GameActivity.java'])):
                self.assertIn('name="%s"' % k, have, d)

    def test_the_question(self):
        q = between(read('Folders.java'), 'private static void question(', 'private static void copySave(')
        for word in ('saved(tp, SaveMove.size(picked))', 'saved(tu, SaveMove.size(used))', '"Keep the one played until now"', '"Play the folder I picked"', '"Copy it to my folder"', '"Start a new save there"'):
            self.assertIn(word, q)
        c = between(read('Folders.java'), 'private static void copySave(', 'private static File strayed(')
        self.assertLess(c.index('SavePick.copy(from, to);'), c.index('pickSave(a, g.titleId, to.getPath());'), 'the folder counts only once the copy is whole')
        self.assertNotIn('copyTree(', read('Folders.java'), 'no copy that a closed app leaves half made')

    def test_words_in_every_table(self):
        src = read('Folders.java') + read('GameActivity.java') + read('SaveUi.java')
        rows = {l: {r.split('\t')[0] for r in (I18N / l).read_text(encoding='utf-8').splitlines() if '\t' in r} for l in ('es.tsv', 'pt.tsv', 'id.tsv', 'ko.tsv', 'th.tsv', 'fr.tsv', 'ar.tsv', 'vi.tsv', 'ru.tsv')}
        for text in WORDS:
            self.assertIn(text, src)
            for l, have in rows.items():
                self.assertIn(text, have, l)


WORDS = (
    'You picked a save folder for {}, but the app kept playing the save in another folder. That is corrected now, so choose which save plays.',
    'The folder you picked for {} holds a save, and so does the one the game plays now. Choose which save plays.',
    r'The folder you picked: {}\nSaved {} (newer)', r'The folder you picked: {}\nSaved {}', r'The folder you picked: {}\nIt has no save',
    r'The folder played until now: {}\nSaved {} (newer)', r'The folder played until now: {}\nSaved {}',
    'The other save stays in its folder: nothing is deleted or copied.',
    'The save played until now stays in its folder: nothing is deleted. It is copied only if you choose to copy it.',
    'Which save do you want to play?', 'Keep the one played until now', 'Play the folder I picked', 'Copy it to my folder', 'Start a new save there',
    "The times come from the save's files, and a folder that another app or a sync app writes can keep old times, so check them.",
    'Copying the save', 'Save copied', 'Save not copied', 'The save folder was not changed, and your save is where it was.',
    'You picked {}: Play asks which save to use.', 'Another save of this game', r'{}\nSaved {}. The game does not play it.', 'Use this folder',
    'This game has a save in two folders. Start it from Home, which asks which one plays. The game was not started.',
    'The other games of the collection keep their progress in this same save.',
)


if __name__ == '__main__':
    unittest.main()
