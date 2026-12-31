"""The 1/60 s steps a frame owes (dm/host/fpw_owed.h) on a simulated phone, and that the same test fails with the cap's steps alone, as they were before."""
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
TEST = ROOT / 'dm/host/tests/t_fpw_owed.c'
CC = shutil.which('clang') or shutil.which('cc')


def rows(game):
    return [l.split('\t') for l in (ROOT / 'dm/games' / game / 'game.tsv').read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')]


@unittest.skipUnless(CC, 'needs a C compiler')
class OwedSteps(unittest.TestCase):
    def build(self, tmp, *flags):
        exe = pathlib.Path(tmp, 'owed.exe')
        subprocess.run([CC, '-std=gnu11', '-O1', '-Wall', '-Wno-format-security', *flags, str(TEST), '-lm', '-o', str(exe)], check=True)
        return subprocess.run([str(exe)], capture_output=True, text=True)

    def test_speed(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.build(tmp)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_fails_with_the_caps_steps_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.build(tmp, '-DFIXED')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('speed 0.7500, want 1.0000', r.stdout)   # a 60 cap at 45 fps


class Profiles(unittest.TestCase):
    def kinds(self, game):
        return [(r[2], r[3], r[5]) for r in rows(game) if r[0] == 'fpslocker']

    def test_step_row_alone_is_owed(self):
        """the step's row follows real time; the engine's limiter and the present interval beside it stay at the cap"""
        self.assertEqual(self.kinds('0100183010F12000'), [('target_f32', '0x6a41cf0', '0'), ('vsync_owed_u32', '%0x0', '3')])
        self.assertEqual(self.kinds('010035F022078000'), [('rate_owed_f32', '0x8dbfb40/0x0/0x9c8', '2'), ('vsync_u32', '0x99ab2e8', '0')])

    def test_legends_za_two_ticks_at_most(self):
        self.assertEqual(self.kinds('0100F43008C44000'), [('step_ticks_least_u32', '%0x30', '1000000000:30')])

    def test_mua3_thirty_is_the_shipped_mode(self):
        k = self.kinds('010060700AC50000')
        self.assertEqual([x[0] for x in k], ['target_f32', 'vsync_u32', 'vsync_u32', 'vsync_u32'])
        self.assertIn(['fps_modes', '30,60'], rows('010060700AC50000'))


if __name__ == '__main__':
    unittest.main()
