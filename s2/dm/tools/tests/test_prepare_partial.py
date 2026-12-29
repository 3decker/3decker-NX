"""The shaders step's second try for a game with no bundled profile: a library without the shaders that did not build, and the list of them beside it."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / 'dm/gfx/tools'), str(REPO / 'dm/games')]
with patch.dict(os.environ, DM_GAME='0400486024DEC000'):
    import prepare_partial as partial
    import prepare_shaders

GOOD, BAD = '00000000000000aa', '00000000000000bb'


class Partial(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.table = self.root / 'shader_map.tsv'
        self.table.write_text(f'package\tindex\tstage\tdm_ctl_sha16\tsource\ncs_a.bin\t0\tcompute\t{GOOD}\t/a\nps_a.bin\t0\tpixel\t{BAD}\t/a\n', encoding='utf-8')
        self.lib = partial.library_folder(self.root / 'lib'); self.lib.mkdir(parents=True)

    def build(self, *status, stop=None, anyway=None):
        """Runs the tool with a build that ends with status rows (key, status, error) → its output"""
        def main():
            self.assertEqual(os.environ['DMSH_VK_REQUIRE_ALL'], '0')
            self.assertFalse((self.lib / partial.RECORD).exists(), 'an earlier list never speaks for this library')
            if stop: sys.exit(stop)
            (self.lib / partial.LIBRARY).write_bytes(b'lib'); (self.lib / partial.dmsh_chain.STAMP).write_text('stamp')
            (self.lib / partial.STATUS).write_text(json.dumps([dict(key=k, st=s, err=e) for k, s, e in status]))
        out, table = io.StringIO(), self.table
        class Game:
            def table(self, name): return table
        argv = ['prepare_partial.py', '', '', '--target', 'vulkan', 'pkg', str(self.root / 'lib')]
        with patch.object(sys, 'argv', argv), patch.dict(os.environ, DMSH_VK_REQUIRE_ALL='1', DM_SHADERS_ANYWAY='1' if anyway else '0'), patch.object(prepare_shaders, 'main', main), \
                patch.object(prepare_shaders.split, 'GAME', Game()), contextlib.redirect_stdout(out): partial.main()
        return out.getvalue()

    def test_version_is_the_tree_s(self):
        self.assertRegex(self.lib.name, '^v-[0-9a-f]{12}$')
        self.assertIn(f'"{self.lib.name[2:]}"', (REPO / 'dm/gfx/nvn/dmsh_chain_vk.h').read_text(encoding='utf-8'))

    def test_failed_shader_is_listed_and_the_rest_play(self):
        said = self.build((GOOD, 'ok', None), (BAD, 'translation failed', 'unknown\tinstruction\nline 2'))
        self.assertIn('[RED] 1 of 2 shaders did not build: the library is written without them', said)
        self.assertEqual((self.lib / partial.RECORD).read_text(encoding='utf-8'), f'{BAD}\tpixel\ttranslation failed\tunknown instruction line 2\n')
        self.assertTrue((self.lib / partial.LIBRARY).is_file())
        self.build((GOOD, 'ok', None), (BAD, 'ok', None))
        self.assertFalse((self.lib / partial.RECORD).exists(), 'a complete library has no list')

    def test_no_shader_built_leaves_no_library(self):
        with self.assertRaisesRegex(SystemExit, r'\[RED\] none of 2 shaders did build'): self.build((GOOD, 'x', 'no tool'), (BAD, 'x', 'no tool'))
        self.assertFalse((self.lib / partial.LIBRARY).exists()); self.assertFalse((self.lib / partial.dmsh_chain.STAMP).exists())
        java = (REPO / 'android/app/src/main/java/dev/nxnative/android/PrepareText.java').read_text(encoding='utf-8')
        self.assertIn('red.contains("none of ") && red.contains("shaders did build")', java)

    def rows(self, bad, total):
        return [(f'{i:016x}', 'translation failed' if i < bad else 'ok', 'x' if i < bad else None) for i in range(total)]

    def test_many_failed_shaders_leave_no_library(self):
        for bad, total in ((2, 3), (5, 6), (6, 119), (3384, 8157), (45000, 45863)):
            with self.subTest(bad=bad, total=total):
                with self.assertRaisesRegex(SystemExit, rf'\[RED\] {bad} of {total} shaders did not build: no library written'): self.build(*self.rows(bad, total))
                for name in (partial.LIBRARY, partial.dmsh_chain.STAMP, partial.RECORD): self.assertFalse((self.lib / name).exists(), name)

    def test_try_anyway_writes_and_lists_any_number_but_all(self):
        for bad, total in ((5, 6), (6, 119), (3384, 8157)):
            with self.subTest(bad=bad, total=total):
                said = self.build(*self.rows(bad, total), anyway=True)
                self.assertIn(f'[RED] {bad} of {total} shaders did not build: the library is written without them', said)
                rows = (self.lib / partial.RECORD).read_text(encoding='utf-8').splitlines()
                self.assertEqual([r.split('\t')[0] for r in rows], [f'{i:016x}' for i in range(bad)])
                for name in (partial.LIBRARY, partial.dmsh_chain.STAMP): self.assertTrue((self.lib / name).is_file(), name)
        with self.assertRaisesRegex(SystemExit, r'\[RED\] none of 9 shaders did build'): self.build(*self.rows(9, 9), anyway=True)
        for name in (partial.LIBRARY, partial.dmsh_chain.STAMP, partial.RECORD): self.assertFalse((self.lib / name).exists(), name)

    def test_few_failed_shaders_keep_the_library(self):
        for bad, total in ((3, 6), (5, 10), (6, 120), (548, 36649), (2, 45863)):   # the last two: reports of 2.0.3
            with self.subTest(bad=bad, total=total):
                self.build(*self.rows(bad, total))
                self.assertEqual(len((self.lib / partial.RECORD).read_text(encoding='utf-8').splitlines()), bad)
                self.assertTrue((self.lib / partial.LIBRARY).is_file())

    def test_the_launcher_has_the_same_limit(self):
        java = (REPO / 'android/app/src/main/java/dev/nxnative/android/PrepareText.java').read_text(encoding='utf-8')
        self.assertIn(f'FEW_NOT_BUILT = {partial.FEW}, NOT_BUILT_SHARE = {partial.SHARE};', java)
        self.assertIn('return bad * 2 > total || bad > FEW_NOT_BUILT && bad * NOT_BUILT_SHARE > total;', java)
        self.assertIn('return bad * 2 > total or bad > FEW and bad * SHARE > total', Path(partial.__file__).read_text(encoding='utf-8'))

    def test_a_stopped_build_stays_stopped(self):
        with self.assertRaisesRegex(SystemExit, 'changed while'): self.build(stop='[RED] x changed while the library was written')


if __name__ == '__main__': unittest.main()
