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
            src.write_text(code, encoding='utf-8', newline='')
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
        self.assertEqual([pack_android.guest_vulkan_main(G([['aa,ee']]), m) for m in ('aa', 'ee')], ['aa', 'ee'])   # 3DECKER-NX: several versions of a game
        with self.assertRaises(pack_android.Error): pack_android.guest_vulkan_main(G([['aa,ee']]), 'bb')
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
        rows = [l.split('\t') for l in (root / 'dm/games/0100535012974000/game.tsv').read_text(encoding='utf-8').splitlines() if l.startswith('guest_vulkan\t')]
        builds = [l for l in (root / 'dm/games/0100535012974000/game.tsv').read_text(encoding='utf-8').splitlines() if l.startswith('build\t')]
        self.assertEqual(len(rows), 1)
        self.assertTrue(any(f'main={rows[0][1]}' in b for b in builds))
        with self.assertRaises(pack_android.Error) as e:   # PEANUTS: the base game's main of #2184's build log, with the real profile
            pack_android.guest_vulkan_main(pack_android.game.load('0100535012974000'), 'c7c02b758c0e18407e87f68971d26c7f')
        self.assertIn(f'Hades {pack_android.GUEST_VULKAN_ONLY} version 1.0.38233 (v589824); ', str(e.exception))

    def test_present_frame_limit(self):
        # PEANUTS (Hades): the guest's present waits for the host's frame limit before it holds the window, and a guest Vulkan profile gets the limit rows.
        root = Path(__file__).resolve().parents[3]
        src = (root / 'dm/gfx/vk_android/vka_guest.c').read_text(encoding='utf-8')
        body = src[src.index('static VkResult guest_vkQueuePresentKHR('):]
        body = body[:body.index('\n}\n')]
        self.assertIn('dm_fps_lock_tick();', body)
        self.assertLess(body.index('dm_fps_lock_tick();'), body.index('vka_guest_begin_wsi('))
        rows = dict(l.split('\t', 1) for l in (root / 'dm/games/0100535012974000/game.tsv').read_text(encoding='utf-8').splitlines() if l and not l.startswith('#') and '\t' in l)
        self.assertEqual(rows.get('fps_limit'), '60')

    def test_swapchain_minimum_for_the_guest(self):
        # The guest is told a minimum of at most 3 images (Android 15 and later surfaces say 4), gets its images in turn, and each present
        # goes to the Android image its acquire took: an Android swapchain with more images never hands the guest an index past its own.
        src = (Path(__file__).resolve().parents[3] / 'dm/gfx/vk_android/vka_guest.c').read_text(encoding='utf-8')
        def body(head):
            b = src[src.index(head):]
            return b[:b.index('\n}\n')]
        caps = body('static VkResult guest_vkGetPhysicalDeviceSurfaceCapabilitiesKHR(')
        # (4841dee5c: the 3-image cap is DM_VK_GUEST_SURFACE_CAPS=0's, the old behaviour; the gate's default tells the guest 2)
        self.assertIn('enum { GUEST_MIN_IMAGES = 2, GUEST_MIN_IMAGES_OLD = 3 };', src)
        self.assertIn('out->minImageCount > GUEST_MIN_IMAGES_OLD', caps)
        self.assertIn('out->minImageCount = GUEST_MIN_IMAGES_OLD;', caps)
        self.assertIn('if (out->minImageCount > GUEST_MIN_IMAGES) out->minImageCount = GUEST_MIN_IMAGES;', caps)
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

    def test_bananananative_fixes_wired(self):
        # Super Mario 3D All-Stars (BananaNative's guest Vulkan fixes, vka_guest_fix.h): the wrappers are what the guest gets, each fix acts only on its
        # condition, the Mali engine has the same files, and every switch is documented
        root = Path(__file__).resolve().parents[3]
        vka, mali = root / 'dm/gfx/vk_android', root / 'dm/gfx/vk_android_mali'
        for f in ('vka_guest_fix.h', 'vka_guest_vin.c'):
            self.assertEqual((vka / f).read_bytes(), (mali / f).read_bytes(), f)
        src = (vka / 'vka_guest.c').read_text(encoding='utf-8')
        # (the Mali copy's 3-line header; headers kept only in vk_android are included from there: 792600ba5, 99ecf2345)
        shared = lambda l: l.replace('#include "../vk_android/', '#include "') if l.startswith('#include "../vk_android/') and not (mali / l.split('/')[-1].rstrip('"')).exists() else l
        self.assertEqual(src.splitlines()[2:], [shared(l) for l in (mali / 'vka_guest.c').read_text(encoding='utf-8').splitlines()[5:]])
        fix = (vka / 'vka_guest_fix.h').read_text(encoding='utf-8')
        wrapped = src[src.index('static void *wrapped(const char *name) {'):]
        self.assertLess(wrapped.index('gx_wrapped(name)'), wrapped.index('NA_W'))   # before the allocator-only wrappers
        for f in ('vkCreateImage', 'vkDestroyImage', 'vkFreeMemory', 'vkCreateQueryPool', 'vkDestroyQueryPool', 'vkDestroyShaderModule', 'vkCreateImageView',
                  'vkCreateRenderPass', 'vkDestroyRenderPass', 'vkCreateFramebuffer', 'vkDestroyFramebuffer', 'vkDestroyImageView'):
            self.assertNotIn(f'X({f})', src[src.index('#define NA_CREATE(X)'):src.index('#define NA_DESTROY_SELF')], f)
            self.assertIn(f'X({f})', fix[fix.index('#define GX_WRAPPED(X)'):], f)
        sub = src[src.index('static VkResult fp_vkQueueSubmit(VkQueue q'):]
        sub = sub[:sub.index('\n}\n')]
        self.assertLess(sub.index('gx_twin_sync()'), sub.index('fpreal_vkQueueSubmit'))
        self.assertLess(sub.index('gx_late_splice('), sub.index('fpreal_vkQueueSubmit'))
        self.assertIn('if (!ci || !n || !gx_scaled_needed()) return ci;', fix)   # a driver that fetches every scaled format: nothing copied
        self.assertIn('return v > 0 && VKA_ENV("DM_VK_GUEST_R4G4", 1);', fix)
        # 3DECKER-NX: transfers inside a render pass (Super Mario Galaxy's EFB copies): the pass and transfer commands are wrapped, the switch is a default gate
        for f in ('vkCmdBeginRenderPass', 'vkCmdEndRenderPass', 'vkCmdNextSubpass', 'vkCmdCopyImage', 'vkCmdBlitImage', 'vkCmdResolveImage', 'vkCmdCopyImageToBuffer', 'vkCmdCopyBufferToImage'):
            self.assertIn(f'X({f})', fix[fix.index('#define GX_WRAPPED(X)'):], f)
        self.assertEqual((vka / 'vka_guest_pass.h').read_bytes(), (mali / 'vka_guest_pass.h').read_bytes())
        self.assertIn('VKA_ENV("DM_VK_GUEST_PASS_COPY", 1)', fix)
        for d in (vka, mali):
            self.assertIn('X("DM_VK_GUEST_PASS_COPY", 5u, 0)', (d / 'vka_dgates.h').read_text(encoding='utf-8'))
        doc = (root / 'peanuts-docs/reference/env_switches.tsv').read_text(encoding='utf-8')
        for s in ('DM_VK_GUEST_R4G4', 'DM_VK_GUEST_SCALED', 'DM_VK_GUEST_LATE_CMDS'):
            self.assertIn(f'VKA_ENV("{s}", 1)', fix)
            self.assertIn(f'{s}\t', doc)

    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_scaled_vertex_rewrite(self):
        # vkg_spv_scaled: a vec2 float input at location 0 fed as R16G16_USCALED becomes a uvec2 input, and its load an integer load and OpConvertUToF
        root = Path(__file__).resolve().parents[3]
        code = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
uint32_t *vkg_spv_scaled(const uint32_t *w, size_t n, const uint8_t conv[32], size_t *out_n, char *why, size_t wn);
int main(void) {
    const uint32_t m[] = {0x07230203, 0x10000, 0, 11, 0,
        2u << 16 | 17, 1,                 /* OpCapability Shader */
        3u << 16 | 14, 0, 1,              /* OpMemoryModel Logical GLSL450 */
        5u << 16 | 15, 0, 1, 0x6d, 3,     /* OpEntryPoint Vertex %1 "m" %3 */
        4u << 16 | 71, 3, 30, 0,          /* OpDecorate %3 Location 0 */
        3u << 16 | 22, 4, 32,             /* %4 = OpTypeFloat 32 */
        4u << 16 | 23, 5, 4, 2,           /* %5 = OpTypeVector %4 2 */
        4u << 16 | 32, 6, 1, 5,           /* %6 = OpTypePointer Input %5 */
        4u << 16 | 59, 6, 3, 1,           /* %3 = OpVariable %6 Input */
        2u << 16 | 19, 7,                 /* %7 = OpTypeVoid */
        3u << 16 | 33, 8, 7,              /* %8 = OpTypeFunction %7 */
        5u << 16 | 54, 7, 1, 0, 8,        /* %1 = OpFunction %7 None %8 */
        2u << 16 | 248, 9,                /* %9 = OpLabel */
        4u << 16 | 61, 5, 10, 3,          /* %10 = OpLoad %5 %3 */
        1u << 16 | 253, 1u << 16 | 56};   /* OpReturn, OpFunctionEnd */
    size_t n = sizeof m / 4, on = 0; char why[128]; uint8_t conv[32] = {0};
    assert(!vkg_spv_scaled(m, n, conv, &on, why, sizeof why) && !why[0]);   /* nothing to convert */
    conv[0] = 1;
    uint32_t *r = vkg_spv_scaled(m, n, conv, &on, why, sizeof why);
    assert(r && on == n + 16 && r[3] == 15);
    const uint32_t ty[] = {4u << 16 | 21, 11, 32, 0, 4u << 16 | 23, 12, 11, 2, 4u << 16 | 32, 13, 1, 12, 4u << 16 | 59, 13, 3, 1};
    int found = 0; for (size_t i = 0; i + 16 <= on; i++) found |= !memcmp(r + i, ty, sizeof ty);
    assert(found);   /* uint, uvec2, Input pointer before the variable, which takes it */
    const uint32_t ld[] = {4u << 16 | 61, 12, 14, 3, 4u << 16 | 112, 5, 10, 14};
    found = 0; for (size_t i = 0; i + 8 <= on; i++) found |= !memcmp(r + i, ld, sizeof ld);
    assert(found);   /* the load as uvec2, converted into the old id */
    free(r);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / 'vin.c', Path(tmp) / 'vin'
            src.write_text(code, encoding='utf-8', newline='')
            subprocess.run(['cc', '-std=c11', '-Wall', '-Werror', str(src), str(root / 'dm/gfx/vk_android/vka_guest_vin.c'), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == '__main__':
    unittest.main()
