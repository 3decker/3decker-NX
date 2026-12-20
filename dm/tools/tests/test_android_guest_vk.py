# PEANUTS: the Android loader advertises and consumes Android WSI, never Switch VI.
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'scripts'))
import pack_android   # noqa: E402


class GuestVulkan(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_extension_translation(self):
        root = Path(__file__).resolve().parents[3]
        code = r'''
#include <assert.h>
#include <stdarg.h>
#include "vka_guest_crop.h"
#include "vka_guest_ext.h"
#include "vka_guest_wsi.h"
static int submit_crop(struct ANativeWindow *win, int op, ...) {
    assert(win && op == 3);
    va_list ap; va_start(ap, op);
    const guest_crop_rect *r = va_arg(ap, const guest_crop_rect *);
    va_end(ap);
    if (!r) return 0;
    assert(r->left == 384 && r->top == 216 && r->right == 1536 && r->bottom == 864);
    return 1;
}
int main(void) {
    guest_window_prefix window = {.magic = 0x5f776e64, .version = sizeof window, .perform = submit_crop};
    struct ANativeWindow *win = (struct ANativeWindow *)&window;
    guest_crop_rect r = guest_buffer_crop((int[]){384,216,1152,648}, 1920, 1080);
    assert(guest_set_buffer_crop(win, &r) == 1);
    r = guest_buffer_crop((int[]){0,0,1920,1080}, 1920, 1080);
    assert(guest_set_buffer_crop(win, &r) == 0);  // reset after cropping
    r = guest_buffer_crop((int[]){480,270,960,540}, 1280, 720);
    assert(guest_set_buffer_crop(win, &r) == 0);  // outside this swapchain
    window.version = 8;
    assert(guest_set_buffer_crop(win, &r) < 0);  // no call through a truncated producer
    assert(guest_title_selected("010090C022978001", "010090C022978001"));
    assert(!guest_title_selected("010090C022978001", "010090C022978003"));
    assert(guest_title_selected("010090C022978003", "010090C022978003"));
    assert(!guest_title_selected("010090C022978003", "010090C022978000"));
    assert(!guest_title_selected("1", "010090C022978003"));
    assert(!guest_title_selected(NULL, "010090C022978003"));
    guest_window_state w = {0};
    guest_window_invalidate(&w); w.available = 1;
    uint64_t old_surface = w.epoch, old_swap = w.epoch;
    assert(guest_window_enter(&w, old_swap));  // one present is in the driver
    guest_window_invalidate(&w);
    assert(w.users == 1 && !guest_window_enter(&w, old_swap));  // teardown drains, no new present or acquire
    --w.users;
    assert(!guest_window_enter(&w, old_surface));
    guest_window_invalidate(&w); w.available = 1;  // Android supplies another window
    assert(!guest_window_enter(&w, old_surface) && !guest_window_enter(&w, old_swap));
    assert(guest_window_enter(&w, w.epoch));  // a newly bound guest surface/swapchain works
    VkExtensionProperties props[] = {{"VK_KHR_surface", 25}, {"VK_KHR_android_surface", 6}};
    guest_extension_names(props, 2);
    assert(!strcmp(props[0].extensionName, "VK_KHR_surface") && props[0].specVersion == 25);
    assert(!strcmp(props[1].extensionName, "VK_NN_vi_surface") && props[1].specVersion == 1);
    assert(!strcmp(android_extension_name(props[1].extensionName), "VK_KHR_android_surface"));
    assert(android_extension_name(props[0].extensionName) == props[0].extensionName);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / 'wsi.c', Path(tmp) / 'wsi'
            src.write_text(code)
            subprocess.run(['cc', '-std=c11', '-Wall', '-Werror', '-I', str(root / 'dm/gfx/vk_android'),
                            '-I', str(root / 'dm/third_party/vulkan-headers/include'), str(src), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

    def test_packer_bank(self):
        # pack_android.verified_guest_bank: a profile without guest_spirv keeps the NVN path; a wrong build, range or digest stops the pack.
        class G:
            def __init__(self, rows): self.rows = rows
            def values(self, key): return self.rows if key == 'guest_spirv' else []
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / 'main.patched.bin').write_bytes(b'head' + b'bank' + b'tail')
            want = hashlib.sha256(b'bank').hexdigest()
            self.assertFalse(pack_android.verified_guest_bank(G([]), out, 'aa'))
            self.assertTrue(pack_android.verified_guest_bank(G([['aa', '4', '4', want]]), out, 'aa'))
            for rows, main in (([['aa', '4', '4', want]], 'bb'), ([['aa', '5', '4', want]], 'aa'), ([['aa', '8', '8', want]], 'aa'),
                               ([['aa', 'x', '4', want]], 'aa'), ([['aa', '4', '4', want]] * 2, 'aa'), ([['aa', '4', '0', want]], 'aa')):
                with self.assertRaises(pack_android.Error):
                    pack_android.verified_guest_bank(G(rows), out, main)

    def test_packer_guest_vulkan_row(self):
        # PEANUTS (Hades): guest_vulkan <main build>: SPIR-V from RomFS files; only the main build is checked, one row with one value.
        class G:
            def __init__(self, rows): self.rows = rows
            def values(self, key): return self.rows if key == 'guest_vulkan' else []
            def builds(self): return {'v589824': {'display': '1.0.38233', 'main': 'aa'}, '0': {'display': '1.0.0', 'main': 'cc'}}
            def get(self, key, default=None): return 'Hades' if key == 'name' else default
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertTrue(pack_android.verified_guest_bank(G([['aa']]), out, 'aa'))
            for rows, main in (([['aa']], 'bb'), ([['aa'], ['aa']], 'aa'), ([['aa', 'bb']], 'aa'), ([['aa']], None), ([['']], '')):
                with self.assertRaises(pack_android.Error):
                    pack_android.verified_guest_bank(G(rows), out, main)
        # PEANUTS: another main build (#2184, Hades' base game) is refused with the version the row's build is, which the launcher's card shows
        self.assertIsNone(pack_android.guest_vulkan_main(G([]), 'bb'))
        self.assertEqual(pack_android.guest_vulkan_main(G([['aa']]), 'aa'), 'aa')
        with self.assertRaises(pack_android.Error) as e:
            pack_android.guest_vulkan_main(G([['aa']]), 'bb')
        self.assertTrue(str(e.exception).startswith(f'Hades {pack_android.GUEST_VULKAN_ONLY} version 1.0.38233 (v589824); the main build packed here is bb,'), str(e.exception))
        with self.assertRaises(pack_android.Error) as e:
            pack_android.guest_vulkan_main(G([['dd']]), 'bb')   # no build row has the row's main: the build is named instead
        self.assertIn(f'{pack_android.GUEST_VULKAN_ONLY} version of main build dd;', str(e.exception))
        # it runs before the rewrite (and before --keep-code's checks): the rewrite of Hades' base game took 13 minutes on a phone before the pack refused it
        src = (Path(__file__).resolve().parents[3] / 'scripts/pack_android.py').read_text(encoding='utf-8')
        body = src[src.index('def main():'):]
        early = body.index("guest_vulkan_main(g, ids.get('main'))")
        self.assertLess(body.index('ids = {m: nso_build_id(srcs[m]) for m in mods}'), early)
        self.assertLess(early, body.index('if a.keep_code:'))
        self.assertLess(early, body.index('rewrite(sys.executable, srcs | nros, out'))
        # the Hades profile's row names its v589824 main build
        root = Path(__file__).resolve().parents[3]
        rows = [l.split('\t') for l in (root / 'dm/games/0100535012974000/game.tsv').read_text().splitlines() if l.startswith('guest_vulkan\t')]
        builds = [l for l in (root / 'dm/games/0100535012974000/game.tsv').read_text().splitlines() if l.startswith('build\t')]
        self.assertEqual(len(rows), 1)
        self.assertTrue(any(f'main={rows[0][1]}' in b for b in builds))
        with self.assertRaises(pack_android.Error) as e:   # PEANUTS: the base game's main of #2184's build log, with the real profile
            pack_android.guest_vulkan_main(pack_android.game.load('0100535012974000'), 'c7c02b758c0e18407e87f68971d26c7f')
        self.assertIn(f'Hades {pack_android.GUEST_VULKAN_ONLY} version 1.0.38233 (v589824); ', str(e.exception))

    def test_present_frame_limit(self):
        # PEANUTS (Hades): the guest's present waits for the host's frame limit before it holds the window, and a guest Vulkan profile gets the limit rows.
        root = Path(__file__).resolve().parents[3]
        src = (root / 'dm/gfx/vk_android/vka_guest.c').read_text()
        body = src[src.index('static VkResult guest_vkQueuePresentKHR('):]
        body = body[:body.index('\n}\n')]
        self.assertIn('dm_fps_lock_tick();', body)
        self.assertLess(body.index('dm_fps_lock_tick();'), body.index('vka_guest_begin_wsi('))
        rows = dict(l.split('\t', 1) for l in (root / 'dm/games/0100535012974000/game.tsv').read_text().splitlines() if l and not l.startswith('#') and '\t' in l)
        self.assertEqual(rows.get('fps_limit'), '60')

    def test_swapchain_minimum_for_the_guest(self):
        # The guest is told a minimum of at most 3 images (Android 15 and later surfaces say 4), gets its images in turn, and each present
        # goes to the Android image its acquire took: an Android swapchain with more images never hands the guest an index past its own.
        src = (Path(__file__).resolve().parents[3] / 'dm/gfx/vk_android/vka_guest.c').read_text()
        def body(head):
            b = src[src.index(head):]
            return b[:b.index('\n}\n')]
        caps = body('static VkResult guest_vkGetPhysicalDeviceSurfaceCapabilitiesKHR(')
        self.assertIn('out->minImageCount > 3', caps)
        self.assertIn('out->minImageCount = 3;', caps)
        acquire = body('static VkResult guest_vkAcquireNextImageKHR(')
        self.assertIn('s->turn++ % s->n', acquire)
        self.assertIn('s->real_of[i] = j;', acquire)
        self.assertIn('j = s->real_of[i]', body('static VkResult guest_vkQueuePresentKHR('))


    def test_setup_calls_are_logged(self):
        # Nintendo 64 - Nintendo Switch Online: a null read 1 ms after "guest vkCreateInstance: 0" and nothing logged between. A VI surface is refused only for
        # a create info that is not one (a null window, flags or pNext were refused silently), a direct import of a setup call goes through a logging
        # wrapper first, a lookup that gives the game no function is red, and both copies of the file stay the same.
        root = Path(__file__).resolve().parents[3]
        src = (root / 'dm/gfx/vk_android/vka_guest.c').read_text(encoding='utf-8')
        surf = src[src.index('static VkResult surface('):]
        surf = surf[:surf.index('\n}\n')]
        self.assertNotIn('!in->window || in->flags || in->pNext) return', surf)
        self.assertIn('taken anyway', surf)
        imp = src[src.index('void *vka_guest_import('):]
        self.assertLess(imp.index('diag_import(name)'), imp.index('wrapped(name)'))
        self.assertIn('VRED("guest %s %s -> NULL', src)
        for f in ('vkEnumerateDeviceExtensionProperties', 'vkGetPhysicalDeviceProperties', 'vkGetPhysicalDeviceImageFormatProperties'):
            self.assertIn(f'X({f})', src[src.index('#define DIAG_FNS(X)'):src.index('#define DG_DECL')])
        mali = (root / 'dm/gfx/vk_android_mali/vka_guest.c').read_text(encoding='utf-8')
        self.assertIn(src[src.index('// The guest\'s Vulkan setup, logged.'):src.index('// Only these direct, platform-independent')], mali)


    def test_switch_queue_counts(self):
        # Nintendo 64 - Nintendo Switch Online stopped right after reading the queue families (Turnip: 1 queue, the Switch's driver: 16). The guest is told
        # DM_VK_GUEST_QUEUES (default 16) in a graphics or compute family; the device gets at most the driver's count; guest queue i is the driver's i mod it.
        root = Path(__file__).resolve().parents[3]
        src = (root / 'dm/gfx/vk_android/vka_guest.c').read_text(encoding='utf-8')
        self.assertIn('VKA_ENV("DM_VK_GUEST_QUEUES", 16)', src)
        dev = src[src.index('static VkResult fp_vkCreateDevice(VkPhysicalDevice p, const VkDeviceCreateInfo *ci, const VkAllocationCallbacks *a, VkDevice *out) {'):]
        dev = dev[:dev.index('\n}\n')]
        self.assertIn('qci[i].queueCount = fam[f].queueCount', dev)
        self.assertIn('oci.pQueueCreateInfos = qci', dev)   # the retry as the game asked keeps the driver's counts
        self.assertIn('real_vkGetDeviceQueue(d, family, qfam_index(family, index), q)', src)
        self.assertIn('index % qfam_real[family]', src)
        self.assertIn('DM_VK_GUEST_QUEUES\t', (root / 'peanuts-docs/reference/env_switches.tsv').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
