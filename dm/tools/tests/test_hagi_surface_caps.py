"""Every game of the Hagi engine that draws with its own Vulkan is told the Switch's surface caps (DM_VK_GUEST_SURFACE_CAPS): it asks for 2 images and stops on a trap
word when the phone's minimum is 3 (Super Mario Galaxy; report #1136, Pikmin 1 at baseline 3)"""
from pathlib import Path
import re
import unittest

REPO = Path(__file__).resolve().parents[3]


class HagiSurfaceCaps(unittest.TestCase):
    def test_baseline_takes_the_gate(self):
        gates = (REPO / 'dm/gfx/vk_android/vka_dgates.h').read_text(encoding='utf-8')
        epoch = int(re.search(r'X\("DM_VK_GUEST_SURFACE_CAPS", (\d+)u', gates).group(1))
        seen = []
        for f in sorted((REPO / 'dm/games').glob('*/game.tsv')):
            rows = [l.split('\t') for l in f.read_text(encoding='utf-8').splitlines() if '\t' in l and not l.startswith('#')]
            if not any(r[0] == 'guest_vulkan' for r in rows) or not any(r[0] == 'romfs_marker' and 'hagi' in r[1].lower() for r in rows): continue
            base = [int(r[1]) for r in rows if r[0] == 'baseline']
            seen.append(f.parent.name)
            self.assertTrue(base and base[0] >= epoch, f'{f.parent.name}: baseline {base} is below epoch {epoch}')
        self.assertLessEqual({'0100AA80194B0000', '0100D680194B2000'}, set(seen))


if __name__ == '__main__':
    unittest.main()
