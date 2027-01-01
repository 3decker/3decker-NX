"""A guest Vulkan game that makes two devices and destroys one: each swapchain asks its own device's physical device, and what has no device at hand the newest live one's
(vka_guest_devs.h, vka_guest.c of both engines)."""  # 3DECKER-NX
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
CODE = r'''
#include <assert.h>
#include <stdint.h>
#include "vka_guest_devs.h"
#define P(n) ((void *)(uintptr_t)(n))
int main(void) {
    assert(!guest_devs_phys(P(1)) && !guest_devs_drop(P(1)).dev);
    guest_devs_add(P(1), P(11)); guest_devs_add(P(2), P(22));
    assert(guest_devs_phys(P(1)) == P(11) && guest_devs_phys(P(2)) == P(22));
    guest_dev l = guest_devs_drop(P(2)); assert(l.dev == P(1) && l.phys == P(11) && !guest_devs_phys(P(2)));   // the newest goes: the first is left
    guest_devs_add(P(2), P(33)); l = guest_devs_drop(P(1)); assert(l.dev == P(2) && l.phys == P(33));           // the first goes
    guest_devs_add(P(2), P(44)); assert(guest_devs_phys(P(2)) == P(44));                                        // a handle given again: one entry
    l = guest_devs_drop(P(2)); assert(!l.dev && !l.phys && !guest_devs_n);
    for (uintptr_t i = 1; i <= GUEST_DEVS + 3; i++) guest_devs_add(P(i), P(100 + i));
    assert(guest_devs_n == GUEST_DEVS && !guest_devs_phys(P(3)) && guest_devs_phys(P(4)) == P(104) && guest_devs_phys(P(GUEST_DEVS + 3)) == P(103 + GUEST_DEVS));
    return 0;
}
'''


class GuestDevs(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp); (t / 't.c').write_text(CODE)
            subprocess.run(['cc', '-g', '-fsanitize=address,undefined', '-Wall', '-Wextra', '-Werror', '-I', str(ROOT / 'dm/gfx/vk_android'), str(t / 't.c'), '-pthread', '-o', str(t / 't')], check=True)
            subprocess.run([str(t / 't')], check=True)

    def test_used(self):
        for e in ('vk_android', 'vk_android_mali'):
            src = (ROOT / 'dm/gfx' / e / 'vka_guest.c').read_text(encoding='utf-8')
            body = lambda head: src[src.index(head):src.index('\n}\n', src.index(head))]
            for head in ('static int swap_window(GSwap *s) {', 'static VkResult guest_vkCreateSwapchainKHR(VkDevice d', 'static VkResult copy_submit(GSwap *s', 'static int fg_chain(GSwap *s'):
                self.assertIn('phys_of(', body(head), head); self.assertNotIn('last_physical', body(head), head)
            gone = body('static void gone_vkDestroyDevice(void *d, const void *a) {')   # the host's cache goes before its device, and another device takes it
            self.assertLess(gone.index('drop((VkDevice)d, GPC.pc, NULL)'), gone.index('gpc_open('))
            self.assertLess(gone.index('gpc_open('), gone.index('na_real_vkDestroyDevice(d, NULL)'))
            w = body('static void *wrapped(const char *name) {')
            self.assertLess(w.index('gone_vkDestroyDevice_bs'), w.index('NA_DESTROY_SELF(NA_W)'))
            # DM_VK_GUEST_DEVS off (every game but the two below): the one device of before, no lock, no list, the plain vkDestroyDevice
            self.assertIn('devs_on() ? (VkPhysicalDevice)guest_devs_phys(d) : last_physical;', src)
            self.assertEqual(src.count('guest_devs_phys('), 1, 'only through phys_of')
            self.assertIn('if (!devs_on()) { gpc_save(); continue; }', body('static void *gpc_main(void *arg) {'))
            self.assertIn('if (!(devs_on() && started) && !pthread_create(', src)
            self.assertRegex(src, r'if \(devs_on\(\)\) \{ guest_devs_add\(\*out, p\);[^\n]*\n\s*else gpc_open\(p, \*out\);')
            self.assertIn('if (devs_on() && !strcmp(name, "vkDestroyDevice"))', w)
            self.assertIn('v = e && atoi(e) > 0', src)

    def test_games(self):
        on = {p.parent.name for p in (ROOT / 'dm/games').glob('*/game.tsv') if 'option.DM_VK_GUEST_DEVS=on' in p.read_text(encoding='utf-8')}
        self.assertEqual(on, {'01001920156C2000', '0100FBE015910000'})


if __name__ == '__main__':
    unittest.main()
