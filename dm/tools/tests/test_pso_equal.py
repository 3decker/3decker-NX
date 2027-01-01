"""Which draws wait for their pipeline instead of being skipped (vka_psosync.h of both engines, dm/host/tests/t_android_psosync.c on this computer), and that the kind of 3decker-NX, a draw
again over its own depth (DM_VK_PSO_EQUAL), is asked for by an option alone: off for every game. Skipped without a C compiler."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)


class PsoEqual(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_rules(self):
        src = (REPO / 'dm/host/tests/t_android_psosync.c').read_text(encoding='utf-8')
        for engine in ('vk_android', 'vk_android_mali'):
            with self.subTest(engine), tempfile.TemporaryDirectory() as t:
                c, exe = Path(t) / 't.c', Path(t) / 't.exe'; c.write_text(src.replace('../../gfx/vk_android/', (REPO / 'dm/gfx' / engine).as_posix() + '/'), encoding='utf-8')
                subprocess.run([CC, '-std=gnu11', '-Wall', '-Werror', '-Wno-unused-function', '-o', str(exe), str(c)], check=True)
                r = subprocess.run([str(exe)], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stdout)

    def test_only_where_an_option_asks(self):
        for engine in ('vk_android', 'vk_android_mali'):
            s = (REPO / 'dm/gfx' / engine / 'vka_draw.c').read_text(encoding='utf-8')
            self.assertEqual(re.findall(r'q\.equal = ([^;]+);', s), ['VKA_ENV("DM_VK_PSO_EQUAL", 0) && vkps_redraw(R.df != VK_FORMAT_UNDEFINED, d->ds.dt, d->ds.dw, d->ds.df)'], engine)
        rows = {p.parent.name: p.read_text(encoding='utf-8') for p in (REPO / 'dm/games').glob('*/game.tsv') if 'DM_VK_PSO_EQUAL' in p.read_text(encoding='utf-8')}
        self.assertEqual(set(rows), {'01000A10041EA000', '010028D005A3C000'})   # Skyrim, and its Japanese release, which has the same profile
        self.assertNotIn('option.DM_VK_PSO_EQUAL=on', ''.join(rows.values()))


if __name__ == '__main__':
    unittest.main()
