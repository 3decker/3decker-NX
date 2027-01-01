"""DM_GL_HALF_RATE (Yu-Gi-Oh! Legacy of the Duelist: Link Evolution): an OpenGL game that moves one step a frame and never sets a swap interval keeps each frame two display ticks.
The rule of vka_glwin.inc in C on this computer, that the window uses it, and that only that game asks for it."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

DM = Path(__file__).resolve().parents[2]
WIN = (DM / 'gfx/vk_android/vka_glwin.inc').read_text(encoding='utf-8')
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)


class HalfRate(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_interval(self):
        rule = re.search(r'^static int gw_interval\(.*$', WIN, re.M)[0]
        main = 'int main(void) { for (int n = 1; n < 5; n++) if (gw_interval(n, 0) != n || gw_interval(n, 1) != (n < 2 ? 2 : n)) return n; return 0; }'
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); (t / 't.c').write_text(f'{rule}\n{main}\n', encoding='utf-8')
            r = subprocess.run([CC, '-Wall', '-Werror', '-o', str(t / 't.exe'), str(t / 't.c')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(subprocess.run([str(t / 't.exe')]).returncode, 0)

    def test_every_frame_goes_through_it(self):
        self.assertEqual(re.findall(r'nvn_glwin_show\(i, (.*)\);', WIN), ['gw_interval(g_gw.interval, gw_half())'])

    def test_only_this_game(self):
        on = [p.parent.name for p in (DM / 'games').glob('*/game.tsv') if 'DM_GL_HALF_RATE' in p.read_text(encoding='utf-8')]
        self.assertEqual(on, ['010022400BE5A000'])


if __name__ == '__main__':
    unittest.main()
