"""Portal 2 draws what its occlusion culling would leave out: NVIDIA's D3D9 layer puts meshes under conditions on counters no report of the host writes, which read 0 / 0 when the replay records
them, and cubes and buttons went (reports #7312, #5431). The profile's render_cond row was retired once as if only the Mac host needed it (2026-12-08)"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def cond(title):
    with tempfile.TemporaryDirectory() as d:
        h = Path(d) / 'game_profile.h'
        subprocess.run([sys.executable, str(ROOT / 'dm/games/game.py'), 'header', title, str(h)], check=True, capture_output=True)
        return [l.split()[2] for l in h.read_text(encoding='utf-8').splitlines() if l.startswith('#define DM_GAME_RENDER_COND ')]


class Portal2Conditions(unittest.TestCase):
    def test_everything_is_drawn(self):
        self.assertEqual(cond('0100ABD01785C000'), ['0'])
        self.assertEqual(cond('0100F2C0115B6000'), ['1'])   # Tears of the Kingdom needs its conditions: the default stays


if __name__ == '__main__': unittest.main()
