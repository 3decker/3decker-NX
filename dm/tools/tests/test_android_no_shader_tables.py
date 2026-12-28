"""3DECKER-NX: a game whose profile says it has no NVN shaders and ships no shader_map.tsv, and is not a guest Vulkan game (Minecraft, report #304).

Its Prepare converted the game's code and split its files for minutes, then stopped at the shaders step with "cannot compare the dump's shaders with the app's
list: .../shader_map.tsv" and "Tap Retry" (PackService.splitMatchesProfile read a table the profile does not have). Skipping that comparison would not have
helped: the library build reads the same table, and a pack without a library does not play. The job now stops before the rewrite with one sentence and no
Retry (ShaderLibs.noShaderTables, PrepareText.noDrawPath); the PC's pack_android.py stops the same way (require_shaders), and reads every shader_note row.
"""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android/ShaderLibs.java'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/ShaderLibsJvmTest.java'
PACK_SERVICE = REPO / 'android/app/src/ondevice/java/dev/nxnative/android/PackService.java'
PREPARE_TEXT = REPO / 'android/app/src/main/java/dev/nxnative/android/PrepareText.java'
MINECRAFT = '0100D71004694000'
SENTENCE = ('{} draws with its own Vulkan or OpenGL shaders, and this app version cannot build that kind of game for Android yet. Retrying will not help: '
            'a later app version will say when it can.')

sys.path.insert(0, str(REPO / 'scripts'))
import pack_android as pa   # noqa: E402


def game_tsv(d, *rows):
    d.mkdir(parents=True, exist_ok=True)
    (d / 'game.tsv').write_text(''.join(r + '\n' for r in rows), encoding='utf-8')
    return d


def guest(profile):
    rows = [l.split('\t', 1)[0] for l in (profile / 'game.tsv').read_text(encoding='utf-8').splitlines()]
    return 'guest_vulkan' in rows or 'guest_spirv' in rows


class Launcher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (shutil.which('javac') and shutil.which('java')): raise unittest.SkipTest('no JDK')
        cls.tmp = Path(tempfile.mkdtemp(prefix='notables_'))
        javarun.run(['javac', '-Xlint:all', '-Werror', '-d', str(cls.tmp / 'classes'), str(SRC), str(TEST)], check=True, capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def notables(self, d):
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-cp', str(self.tmp / 'classes'), 'dev.nxnative.android.ShaderLibsJvmTest', 'notables', str(d)],
                        capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_cases(self):
        note = 'shader_note\tno NVN shaders: the game draws through Vulkan'
        # the note in a second shader_note row, as Minecraft has it
        self.assertEqual(self.notables(game_tsv(self.tmp / 'a', 'shader_note\tRenderDragon SPIR-V', note)), 'notables true')
        b = game_tsv(self.tmp / 'b', note)
        (b / 'shader_map.tsv').write_text('# no rows\n', encoding='utf-8')   # an empty table (Balatro, Galaxy): the shaders step has a list, as before
        self.assertEqual(self.notables(b), 'notables false')
        self.assertEqual(self.notables(game_tsv(self.tmp / 'c', 'name\tA game')), 'notables false')   # no table, no note: an NVN game whose tables are missing
        c = game_tsv(self.tmp / 'd', 'name\tA GL game')
        (c / 'gl_capture.tsv').write_text('', encoding='utf-8')
        self.assertEqual(self.notables(c), 'notables true')

    def test_minecraft(self):
        self.assertEqual(self.notables(REPO / 'dm/games' / MINECRAFT), 'notables true')


class Sources(unittest.TestCase):
    def test_the_job_stops_before_the_rewrite(self):
        src = PACK_SERVICE.read_text(encoding='utf-8')
        work = src[src.index('private void work()'):]
        at = work.index('ShaderLibs.noShaderTables(')
        self.assertLess(work.index('Kits.place('), at, 'after a build kit may have brought the tables')
        self.assertLess(at, work.index('while ((i = nextStep(j)) >= 0)'), 'before any step runs')
        cond = work[work.rindex('if (', 0, at):at]
        self.assertIn('!Pack.guestVulkan(j.titleId())', cond, 'a guest Vulkan game has no tables and plays')
        self.assertIn('j.fail(PrepareText.noDrawPath(', work[at:at + 800])

    def test_no_retry_and_translated(self):
        src = PREPARE_TEXT.read_text(encoding='utf-8')
        body = src[src.index('static Failure noDrawPath('):]
        body = body[:body.index('\n    }\n')]
        self.assertIn('FIX_NONE', body)
        made = ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', body[body.index('new Failure('):]))
        self.assertEqual('{}' + made, SENTENCE, 'the table row is the text the app makes, with the name in place of {}')
        for lang in ('es', 'pt'):
            rows = (REPO / f'android/app/src/main/assets/3decker-nx/i18n/{lang}.tsv').read_text(encoding='utf-8').splitlines()
            row = [l for l in rows if l.startswith(SENTENCE + '\t')]
            self.assertEqual(len(row), 1, lang)
            self.assertTrue(row[0].split('\t')[1].startswith('{} '), lang)


class Pc(unittest.TestCase):
    def test_every_shader_note_row(self):
        self.assertTrue(pa.no_nvn_shaders(pa.game.load(MINECRAFT)), 'the note is in its second shader_note row')

    def test_require_shaders_stops(self):
        with self.assertRaises(pa.Error) as e: pa.require_shaders(pa.game.load(MINECRAFT))
        self.assertIn('cannot build it for Android yet', str(e.exception))

    def test_which_profiles(self):
        """The shipped profiles this applies to today: no shader_map.tsv, not guest Vulkan. Each one is a game the phone cannot draw until its profile gets a
        guest_vulkan row (checked on a phone) or tables; a new one here should be a decision, not an accident"""
        line = [l for l in (REPO / 'android/app/gradle.properties').read_text(encoding='utf-8').splitlines() if l.startswith('nxGames=')]
        games = line[0].split('=', 1)[1].split(',')
        found = sorted(t.strip() for t in games if t.strip() and (REPO / 'dm/games' / t.strip() / 'game.tsv').is_file()
                       and not (REPO / 'dm/games' / t.strip() / 'shader_map.tsv').is_file() and not guest(REPO / 'dm/games' / t.strip())
                       and pa.no_nvn_shaders(pa.game.load(t.strip())))   # the others take the dump's tables (test_android_adopt_split_tables.py)
        self.assertEqual(found, ['0100D71004694000', '0100D800117F4000'])   # Minecraft, Re:ZERO. (Fate/stay night REMASTERED draws with OpenGL, which has a window since 2026-12-28)


if __name__ == '__main__':
    unittest.main()
