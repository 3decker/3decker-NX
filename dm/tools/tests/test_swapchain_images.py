"""The swapchain's images (vka_swapimgs.h; vka_present.c and vka_guest.c of every engine): a driver may make more than asked for.

On phones with a Mali-G57 it makes 10 or 12. The tables held 8 and the result of vkGetSwapchainImagesKHR was not looked at, so the first acquire of image 8 read past them and the
app closed inside the driver (reports #7266, #6358, #1458, #1915, #2867, #4036); a game that uses Vulkan itself had its swapchain refused and waited for a window for ever.
The code is cut from the sources and built with a stand-in driver."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import hostcc

REPO = Path(__file__).resolve().parents[3]
TREES = ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali', 's2/dm/gfx/vk_android')
CFLAGS = ['-std=gnu11', '-O1', '-Wall', '-Werror', '-Wno-unknown-warning-option', '-Wno-unused-function', '-Wno-unused-variable', '-Wno-unused-but-set-variable',
          '-fsanitize=address,undefined', '-fno-sanitize-recover=all']

PRE = r'''
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define CHECK(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static int reds;
#define VRED(...) (reds++)
typedef int VkResult; typedef uintptr_t VkImage, VkImageView, VkSemaphore, VkSwapchainKHR, VkDevice;
enum { VK_SUCCESS = 0, VK_INCOMPLETE = 5, VK_ERROR_INITIALIZATION_FAILED = -3 };
#define VK_NULL_HANDLE 0
static uint32_t have; static int fails, destroyed;   // the driver: the images it made, and whether it refuses to list them
static VkResult images(VkDevice d, VkSwapchainKHR s, uint32_t *n, VkImage *out) {
    if (fails) return -1;
    if (!out) { *n = have; return 0; }
    uint32_t k = *n < have ? *n : have;
    for (uint32_t i = 0; i < k; i++) out[i] = 100 + i;
    *n = k; return k < have ? VK_INCOMPLETE : VK_SUCCESS;
}
static void destroy(VkDevice d, VkSwapchainKHR s, void *a) { destroyed++; }
#include "vka_swapimgs.h"
'''

PRESENT = r'''
static struct { VkDevice dev; } V = {1};
static struct { VkResult (*vkGetSwapchainImagesKHR)(VkDevice, VkSwapchainKHR, uint32_t *, VkImage *); } vk = {images};
static int dropped; static void vka_tex_drop(void *im) { dropped++; }
@TABLES@
static struct { int stale_acq; } g_fr[NFRAME]; static int g_recreate;
@IMAGES@
static int acquired(unsigned k, uint32_t idx, void *im) {   // present_one after an acquire that worked
@GUARD@
    return g_simg[idx] == 100 + idx && !g_sdone[idx] && !g_sview[idx];
}
int main(void) {
    have = 3; CHECK(swap_images(5) && g_nimg == 3 && acquired(0, 2, NULL));
    for (have = 9; have <= 64; have++) {   // #7266: 10, #4036: 12
        CHECK(swap_images(5) && g_nimg == have);
        for (uint32_t i = 0; i < have; i++) CHECK(acquired(0, i, NULL));
    }
    CHECK(!reds && !g_recreate && !dropped);
    have = 12; CHECK(swap_images(5) && !acquired(1, 12, NULL));                          // an index that was not listed: the frame is dropped, as a rejected present's is
    CHECK(g_fr[1].stale_acq && g_recreate && dropped == 1 && reds == 1 && !g_fr[0].stale_acq);
    have = 65; CHECK(!swap_images(5) && !g_nimg && reds == 2);                           // VK_INCOMPLETE: one of them could be acquired and is not known
    have = 3; fails = 1; CHECK(!swap_images(5) && !g_nimg && reds == 3);
    fails = 0; have = 0; CHECK(!swap_images(5) && !g_nimg);
    CHECK(vka_swap_ask(1, 0, 0) == 3 && vka_swap_ask(3, 64, 0) == 3 && vka_swap_ask(2, 2, 0) == 2 && vka_swap_ask(4, 64, 0) == 4 && vka_swap_ask(10, 0, 0) == 10);
    CHECK(vka_swap_ask(3, 64, 12) == 12 && vka_swap_ask(3, 5, 12) == 5 && vka_swap_ask(10, 0, 4) == 10 && vka_swap_ask(3, 0, 500) == 64 && vka_swap_ask(99, 0, 0) == 64);
    return 0;
}
'''

GUEST = r'''
#define real_vkGetSwapchainImagesKHR images
#define real_vkDestroySwapchainKHR destroy
@TABLES@
static struct { VkDevice dev; VkSwapchainKHR real; uint32_t nreal; VkImage img[GREAL]; } sw, *s = &sw;
static VkResult made(uint32_t n) {   // swap_window after the swapchain was made with n images
    VkResult r = VK_SUCCESS; s->real = 7; s->nreal = 0;
@IMAGES@
    return r;
}
int main(void) {
    for (have = 1; have <= 64; have++) CHECK(made(have) == VK_SUCCESS && s->nreal == have && s->img[have - 1] == 99 + have);   // 9 and more were refused
    CHECK(!destroyed && !reds);
    have = 65; CHECK(made(have) && destroyed == 1 && !s->real && !s->nreal && reds == 1);   // gone once: not destroyed again by swap_drop_real
    have = 0; CHECK(made(have) && destroyed == 2);
    return 0;
}
'''


def line(src, start):
    i = src.index(start)
    return src[i:src.index('\n', i) + 1]


def cut(src, a, b):
    i = src.index(a)
    return src[i:src.index(b, i)]


class SwapchainImages(unittest.TestCase):
    def build_and_run(self, tree, code):
        cc = shutil.which('cc')
        if not cc: self.skipTest('needs a C compiler')
        with tempfile.TemporaryDirectory() as tmp:
            f, exe = Path(tmp) / 't.c', Path(tmp) / 't.exe'
            f.write_text(PRE + code, encoding='utf-8', newline='')
            b = hostcc.run([cc, *CFLAGS, '-I', str(REPO / tree), str(f), '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(b.returncode, 0, b.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_present(self):
        for tree in TREES:
            with self.subTest(tree=tree):
                src = (REPO / tree / 'vka_present.c').read_text(encoding='utf-8')
                tables = line(src, 'enum { NFRAME = ') + line(src, 'static VkImage g_simg[') + line(src, 'static VkImageView g_sview[')
                one = src[src.index('static int present_one('):]
                guard = cut(one, '    if (idx >= g_nimg) {', '    vk.vkResetFences(')
                for use in ('g_simg[idx]', 'g_sview[idx]', 'g_sdone[idx]'):
                    self.assertLess(one.index(guard), one.index(use), use)
                make = cut(src, 'static int swap_create(void) {', '\n}\n')
                self.assertLess(make.index('if (!swap_images(sw)) {'), make.index('g_swap = sw;'))
                self.assertIn('vka_swap_ask(caps.minImageCount, caps.maxImageCount, VKA_ENV("DM_VK_SWAP_IMAGES", 0))', make)
                self.build_and_run(tree, PRESENT.replace('@TABLES@', tables).replace('@GUARD@', guard).replace('@IMAGES@', cut(src, 'static int swap_images(', '\n}\n') + '\n}\n'))

    def test_guest_vulkan(self):   # a Switch 1 game that uses Vulkan itself (the Switch 2 engine gives such a game images of its own and presents them as above)
        for tree in TREES[:2]:
            with self.subTest(tree=tree):
                src = (REPO / tree / 'vka_guest.c').read_text(encoding='utf-8')
                make = src[src.index('static int swap_window('):]
                images = cut(make, '    if (r == VK_SUCCESS) {\n        uint32_t have = n;', '    VkSemaphoreCreateInfo sci')
                self.build_and_run(tree, GUEST.replace('@TABLES@', line(src, 'enum { GMAX = ')).replace('@IMAGES@', images))
                for acquire, check in (('static VkResult real_acquire(', 'real_index(*idx, nreal)'), ('static void fgw_frame(', 'real_index(j, s->nreal)'), ('static VkResult fg_present(', 'real_index(kg[g], s->nreal)')):
                    self.assertIn(check, cut(src, acquire, '\n}\n'))

    def test_one_header(self):
        one = (REPO / TREES[0] / 'vka_swapimgs.h').read_bytes()
        for tree in TREES[1:]: self.assertEqual(one, (REPO / tree / 'vka_swapimgs.h').read_bytes(), tree)


if __name__ == '__main__':
    unittest.main()
