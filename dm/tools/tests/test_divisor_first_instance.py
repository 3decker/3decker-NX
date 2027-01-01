"""The log says whether the driver lets a draw start past instance 0 with a stream that steps once per N instances (vka_divfirst.h): yes, no, or not said (the EXT form, which has no
such property). Run against a made-up driver; and every engine's vka_dev.c prints it where it prints its draw path. Skipped without a C compiler."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
ENGINES = ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali', 's2/dm/gfx/vk_android')
MAIN = r"""
#include <stdio.h>
#include "vka_divfirst.h"
static int answer, calls;
static VKAPI_ATTR void VKAPI_CALL props2(VkPhysicalDevice pd, VkPhysicalDeviceProperties2 *p) {
    (void)pd; calls++;
    for (VkBaseOutStructure *s = p->pNext; s; s = s->pNext) if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VERTEX_ATTRIBUTE_DIVISOR_PROPERTIES_KHR)
        ((VkPhysicalDeviceVertexAttributeDivisorPropertiesKHR *)s)->supportsNonZeroFirstInstance = answer;
}
int main(void) {
    const char *k = VK_KHR_VERTEX_ATTRIBUTE_DIVISOR_EXTENSION_NAME, *e = VK_EXT_VERTEX_ATTRIBUTE_DIVISOR_EXTENSION_NAME;
    printf("%s|", vka_div_first(k, props2, 0)); answer = 1; printf("%s|", vka_div_first(k, props2, 0)); printf("%s|%s|%d", vka_div_first(e, props2, 0), vka_div_first(0, props2, 0), calls);
    return 0;
}
"""


class DivisorFirst(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_answers(self):
        for root in ('dm', 's2/dm'):
            with self.subTest(root), tempfile.TemporaryDirectory() as t:
                c, exe = Path(t) / 't.c', Path(t) / 't.exe'; c.write_text(MAIN, encoding='utf-8')
                subprocess.run([CC, '-std=gnu11', '-Wall', '-Werror', '-I', str(REPO / root / 'gfx/vk_android'), '-I', str(REPO / 'dm/third_party/vulkan-headers/include'), '-o', str(exe), str(c)], check=True)
                self.assertEqual(subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout, 'no|yes|not said by the driver|not said by the driver|2')

    def test_every_engine_says_it(self):
        for e in ENGINES:
            s = (REPO / e / 'vka_dev.c').read_text(encoding='utf-8')
            self.assertEqual(s.count('instance divisors: a draw may start past instance 0: %s (%s)'), 1, e)
            self.assertLess(s.index('draw path: push descriptors'), s.index('vka_div_first(x_div'), e)


if __name__ == '__main__':
    unittest.main()
