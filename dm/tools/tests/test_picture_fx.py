"""3DECKER-NX: Picture touch-ups (DM_VK_FINISH) and Distant textures (DM_VK_ANISO, DM_VK_LOD_BIAS): the three engines carry the same files, the present changes nothing while
the pass is off, and the two launchers offer the same steps. The shader's header is compared with a fresh compile when an NDK's glslc is here. The numbers themselves:
dm/host/tests/t_android_finish.c and t_android_sampboost.c."""
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINES = [REPO / d for d in ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali', 's2/dm/gfx/vk_android')]
SPV = ENGINES[0] / 'finish/spv.py'


def glslc():
    for k in ('ANDROID_HOME', 'ANDROID_SDK_ROOT'):
        if os.environ.get(k): roots = [Path(os.environ[k])]; break
    else: roots = [Path.home() / 'AppData/Local/Android/Sdk', Path.home() / 'Library/Android/sdk', Path.home() / 'Android/Sdk']
    for r in roots:
        found = sorted(r.glob('ndk/*/shader-tools/*/glslc*'))
        if found: return str(found[-1])
    return None


class PictureFx(unittest.TestCase):
    def test_one_source_for_three_engines(self):
        for f in ('vka_finish.h', 'vka_present_finish.inc', 'vka_present_finish.h', 'vka_sampboost.h', 'finish/finish.frag'):
            texts = {(d / f).read_text(encoding='utf-8') for d in ENGINES}
            self.assertEqual(len(texts), 1, f'{f} differs: python {SPV.relative_to(REPO)} <glslc>')

    @unittest.skipUnless(glslc(), 'no NDK glslc')
    def test_header_is_the_shader(self):
        r = subprocess.run([sys.executable, str(SPV), glslc(), '--check'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_present_swaps_and_restores(self):
        for d in ENGINES:
            c = (d / 'vka_present.c').read_text(encoding='utf-8')
            self.assertEqual(c.count('int fin = fin_begin(k, idx);'), 1, d)
            self.assertEqual(c.count('if (fin) fin_end(cb, k, idx, cw, ch, dx, dy, dw, dh);'), 1, d)
            self.assertLess(c.index('int fin = fin_begin('), c.index('if (fin) fin_end('))
            self.assertLess(c.index('if (fin) fin_end('), c.index('ovl_draw(', c.index('int fin = fin_begin(')), f'{d}: the overlay is drawn after the touch-ups')
            self.assertEqual(c.count('static VkImageLayout g_out_lay = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;'), 1)
            # every scaling step (before the overlay's own code, and the blit after it) leaves its image in g_out_lay
            draw = c[c.index('static void ovl_draw('):c.index('static int swap_destroy(')]
            rest = c.replace(draw, '')
            self.assertNotIn('VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL, VK_IMAGE_LAYOUT_PRESENT_SRC_KHR)', rest, d)
            self.assertNotIn('VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, VK_IMAGE_LAYOUT_PRESENT_SRC_KHR)', rest, d)

    def test_both_launchers_offer_the_same(self):
        a = (REPO / 'android/app/src/main/java/dev/nxnative/android/PictureFx.java').read_text(encoding='utf-8')
        b = (REPO / 's2/android/app/src/main/java/dev/nxnative/android/PictureFx.java').read_text(encoding='utf-8')
        for name in ('SHARP', 'COLORS', 'DARK', 'SHARP_NAMES', 'COLOR_NAMES', 'DARK_NAMES', 'BLIND_NAMES', 'TEX_NAMES', 'ANISO'):
            get = lambda s: re.search(r'\b' + name + r' = \{([^}]*)\}', s).group(1)
            self.assertEqual(get(a), get(b), name)
        text = lambda s: set(re.findall(r'"([A-Z][^"]{15,})"', s))
        tables = [(REPO / f'android/app/src/main/assets/3decker-nx/i18n/{x}.tsv').read_text(encoding='utf-8') for x in ('es', 'pt')]
        for s in text(b):
            if s.startswith(('[RED]', 'DM_')): continue
            for t in tables: self.assertTrue('\n' + s + '\t' in t, s)


if __name__ == '__main__': unittest.main()
