"""The Mali renderer, two differences with the standard one (dm/gfx/vk_android_mali).

A render pass that binds one image in two slots: under DM_VK_MALI_PASS_DUP_NULL=2 the slot nobody writes is left empty and the clears waiting for it are made on the slot kept
(at 1 they go outside the pass, and only the staging path does it at all). The block of rp_begin itself is compiled here.
An event the game waits for is stored after the reports written before it, on both renderers."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

GFX = Path(__file__).resolve().parents[2] / 'gfx'
HEAD = r'''
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define VLOG(...) ((void)0)
#define VK_NULL_HANDLE 0
#define VK_FORMAT_UNDEFINED 0
typedef int VkFormat;
typedef struct { uint64_t serial; struct { uint32_t format; } d; } tex_t; typedef struct { uint64_t serial; uint32_t levels; } vka_img;
static int sw; static int VKA_ENV(const char *n, int d) { return strstr(n, "PASS_DUP_NULL") ? sw : d; }
static struct { int mali_staging; } V;
static struct { uint32_t ncolor, dup_null; VkFormat cf[8]; uint8_t ckind[8]; } R;
static struct { int n; struct { int ci, v; } c[8]; } PC;
static uint64_t vka_n_rp; static int vka_classic_rp(void) { return 0; }
static _Atomic uint64_t g_m11c_dup_passes, g_m11c_dup_slots, g_m11c_dup_dropped, g_m11c_dup_both_active, g_m11c_dup_neither_active;
struct rt { tex_t *color[8]; }; struct ds { struct { uint32_t mask; } chmask; };
'''
MAIN = r'''
int main(void) {   // for each switch value and memory path: three slots, 0 and 1 (then 0 and 2) one image, written in the kept one only; clears waiting for both
    for (sw = 0; sw < 3; sw++) for (V.mali_staging = 0; V.mali_staging < 2; V.mali_staging++) for (int dup = 1; dup < 3; dup++) for (int keep = 0; keep < 2; keep++) {
        struct { long imageView; } ca[8] = {{7}, {8}, {9}}; ca[dup].imageView = 7; memset(&R, 0, sizeof R); R.cf[0] = R.cf[1] = R.cf[2] = 5;
        int k = keep ? dup : 0, o = keep ? 0 : dup; struct ds ds = {{0xfu << 4 * k}}; PC.n = 3; PC.c[0].ci = o; PC.c[1].ci = k; PC.c[2].ci = o;
        pass(3, ca, &ds, 0xff);
        printf("%d%d%d%d:%d%d%d:%d%d ", sw, V.mali_staging, dup, keep, PC.c[0].ci, PC.c[1].ci, PC.c[2].ci, ca[o].imageView != 0, ca[k].imageView != 0);
    }
    return 0;
}
'''


class MaliPassDup(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'no C compiler')
    def test_the_clears_of_the_empty_slot_go_to_the_one_kept(self):
        s = (GFX / 'vk_android_mali/vka_draw.c').read_text(encoding='utf-8')
        on = next(l for l in s.splitlines() if l.startswith('static int mali_pass_dup_null_on('))
        i = s.index('    // M11C: Detect duplicate VkImageView'); block = s[i:s.index('    VkRenderingAttachmentInfo *dp = NULL', i)]
        c = (HEAD + on + '\nstatic void pass(int n, void *att, struct ds *d, uint32_t fout_mask) { struct { long imageView; } *ca = att; struct rt *rt = 0; int has_rt = 0; vka_img *s_im[8] = {0}; '
             'uint32_t s_lv[8] = {0}, s_nl[8] = {0}, lv = 0; (void)lv;\n' + block + '}\n' + MAIN)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, 'dup.c'); p.write_text(c, encoding='utf-8')
            r = subprocess.run(['cc', '-std=gnu11', '-w', '-o', str(Path(d, 'dup')), str(p)], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            got = subprocess.run([str(Path(d, 'dup'))], capture_output=True, text=True).stdout.split()
        want = []
        for sw in range(3):
            for staging in range(2):
                for dup in (1, 2):
                    for keep in range(2):
                        k, o = (dup, 0) if keep else (0, dup); on = sw == 2 or (sw and staging); to = k if sw == 2 else o
                        want.append(f'{sw}{staging}{dup}{keep}:{to}{k}{to}:{int(not on)}1')
        self.assertEqual(got, want)

    def test_an_event_is_stored_after_the_reports_before_it(self):
        for tree in ('vk_android', 'vk_android_mali'):
            with self.subTest(tree):
                s = (GFX / tree / 'vka_exec.c').read_text(encoding='utf-8')
                self.assertRegex(s, r'if \(ops\[i\]\.kind == 1\) \{ atomic_thread_fence\(memory_order_release\);[^\n]*\n\s*volatile uint32_t \*v')


if __name__ == '__main__':
    unittest.main()
