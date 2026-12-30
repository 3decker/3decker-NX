"""3DECKER-NX: cheats in a 32-bit game. main.c's path for such a game used to return before it started the cheat engine, so the app showed "Next start" for every
cheat for ever. The engine itself is run by dm/host/tests t_cheats_low.c (make cheats-low), here too where clang and make are."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
I18N = ROOT / 'android/app/src/main/assets/3decker-nx/i18n'


def read(p): return (ROOT / p).read_text(encoding='utf-8')


def preload(p):
    t = read(p)
    a = t.index('host_preload(int argc')
    return re.sub(r'//[^\n]*', '', t[a:t.index('\n}', a)])


class Wiring(unittest.TestCase):
    def test_no_path_skips_the_cheats(self):
        """Every way out of host_preload, in either engine, has started the cheat engine after its modules were loaded"""
        for p, load in (('dm/host/main.c', ('a32_app_preload(argv', 'load_modules(argv')), ('s2/dm/host/main.c', ('load_modules(argv',))):
            t = preload(p)
            with self.subTest(p):
                for l in load: self.assertIn(l, t)
                ends = [m.start() for m in re.finditer(r'\breturn\b', t)] + [len(t)]
                last = 0
                for e in ends:
                    part = t[last:e]; last = e
                    loads = [part.rindex(l) for l in load if l in part]
                    self.assertTrue(loads, 'a way out without the modules')
                    self.assertGreater(part.rfind('dm_cheats_init();'), max(loads))

    def test_regions_registered(self):
        """a32_host_app.c gives the engine the game's memory once its regions exist"""
        t = read('dm/host/a32/a32_host_app.c')
        self.assertLess(t.index('if (!a32_os_init(&g_os'), t.index('            cheats_regions();'))
        f = t[t.index('static void cheats_regions(void)'):]
        f = f[:f.index('\n}')]
        for x in ('&g_os.heap_lo', '&g_os.heap_size', 'g_os.alias_lo', 'g_os.stack_lo', 'm->build_id', 'm->code_lo + 4 * m->table_n'): self.assertIn(x, f)

    def test_the_reason_in_every_language(self):
        java = read('android/app/src/main/java/dev/peanuts/mods/CheatStatus.java')
        text = re.search(r'case "code32": return "([^"]+)"', java).group(1)
        self.assertIn('"code32"', read('dm/peanuts/peanuts_cheats.inc'))
        for lang in 'es pt fr id ko th ar'.split():
            rows = dict(l.split('\t', 1) for l in (I18N / f'{lang}.tsv').read_text(encoding='utf-8').splitlines() if '\t' in l and not l.startswith('#'))
            self.assertTrue(rows.get(text), lang)


@unittest.skipUnless(sys.platform.startswith('linux') and shutil.which('clang') and shutil.which('make'), 'clang and make on Linux required')
class Engine(unittest.TestCase):
    def test_engine(self):
        with tempfile.TemporaryDirectory(prefix='cheats-low-') as td:
            r = subprocess.run(['make', '-s', '-C', str(ROOT / 'dm/host/tests'), 'GAME=010048701995E000', f'B={td}', 'cheats-low'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
        self.assertNotIn('✗', r.stdout)


if __name__ == '__main__':
    unittest.main()
