"""A GPU hang's report names the dispatch the GPU was in (vka_draw.c hd_*, vka_exec.c vka_crumb_last), over stand-ins for the engine around them."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

VKA = Path(__file__).resolve().parents[2] / "gfx/vk_android"
HEAD = r"""
#include <assert.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define DM_GAME_PROGRAM_ID @PROGRAM@
enum { VKA_R_BUF = 1, VKA_R_GMEM_MAP = 2, DMSH_VK_BF_RW = 1 };
typedef struct { uint64_t addr, size; int binding, what, flags; } vka_res;
typedef struct { uint64_t ind; int x, y, z; } p_dispatch;
static char out[65536]; static size_t outn;
static void VRED(const char *f, ...) { va_list a; va_start(a, f); outn += (size_t)vsnprintf(out + outn, sizeof out - outn, f, a); va_end(a); outn += (size_t)snprintf(out + outn, sizeof out - outn, "\n"); }
#define VLOG(...) ((void)0)
#define VKA_ENV(n, d) (getenv(n) ? atoi(getenv(n)) : (d))
static uint64_t fence; uint64_t vka_rp_fence(void) { return fence; }
uint32_t vka_rp_part(void) { return 1; }
static int vka_vp_maybe(uint64_t a) { return a >= 0x6000000000ull; }
int nvn_sparse_in(uint64_t a) { return vka_vp_maybe(a); }
uint64_t nvn_sparse_buffer_run(uint64_t a, uint64_t n, uint64_t *p) { (void)a; (void)n; (void)p; return 0; }
static int vka_guard_on(uint64_t key) { return key == 0xcc; }
static uint32_t counts[3] = {4000000, 1, 1};
static int vka_vp_read(uint64_t a, void *o, uint64_t n) { if (a != 0x5000) return 0; memcpy(o, counts, n); return 1; }
enum { CRUMB_N = 4096 };
static uint32_t ring[CRUMB_N], g_crumb_id; static struct { void *ptr; } g_crumb_buf = {ring}; static int g_crumb_lv;
int vka_crumbs_level(void) { return g_crumb_lv; }
"""
MAIN = r"""
static void dispatch(uint64_t key, uint64_t ind, int miss) {
    if (g_crumb_lv >= 2) ++g_crumb_id;
    memset(&g_hdc, 0, sizeof g_hdc);
    vka_res r = {0x7000, 64, 3, VKA_R_BUF, 1}; hd_bind(&r, 1, 64);
    if (miss) { vka_res u = {0x6adde78000ull, 0, 16, VKA_R_BUF, 0}; hd_bind(&u, 0, 0); }
    hd_put(key, &(p_dispatch){ind, 1, 2, 3});
}
int main(int c, char **v) {
    g_crumb_lv = atoi(v[1]); int before = atoi(v[2]); (void)c;
    if (!hd_on()) { puts("off"); return 0; }
    fence = 4798; for (int i = 0; i < before; i++) dispatch(0xaa, 0, 0);
    fence = 4800; for (int i = 0; i < 60; i++) dispatch(0xcc, 0, 0);
    dispatch(0xb1, 0, 0); dispatch(0xb2, 0, 0); dispatch(0xb3, 0, 0); dispatch(0xd0d, 0x5000, 0);
    uint32_t at = g_crumb_id; dispatch(0xe1, 0x9000, 0); hd_draw(0xe2);
    fence = 4799; dispatch(0x4174, 0, 1);
    for (uint32_t i = at > CRUMB_N ? at - CRUMB_N + 1 : 1; i <= at && at; i++) ring[i % CRUMB_N] = i;
    assert(vka_crumb_last() == at);
    vka_hang_disp_dump(4799); fputs(out, stdout);
}
"""


@unittest.skipUnless(shutil.which("cc"), "no C compiler")
class HangDispatches(unittest.TestCase):
    def report(self, program, crumbs, before=0):
        draw = (VKA / "vka_draw.c").read_text(encoding="utf-8")
        execc = (VKA / "vka_exec.c").read_text(encoding="utf-8")
        crumb = execc[execc.index("uint32_t vka_crumb_id(void)"):execc.index("void vka_crumbs_dump(void) {")]
        hd = draw[draw.index("enum { HD_N = 4096"):draw.index("static int ssbo_desc(")]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "t.c"
            src.write_text(HEAD.replace("@PROGRAM@", program) + crumb + hd + MAIN, encoding="utf-8")
            subprocess.run(["cc", "-std=gnu11", "-Wall", "-Werror", "-Wno-unused-function", "-g", "-fsanitize=address,undefined", str(src), "-o", str(src.with_suffix(""))], check=True)
            return subprocess.run([str(src.with_suffix("")), str(crumbs), str(before)], check=True, capture_output=True, text=True, env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"}).stdout

    def test_the_dispatch_the_gpu_was_in(self):
        for before in (0, 5000):   # 5000: both rings have gone round
            o = self.report("0x0400A58024718000ull", 2, before)
            lines = o.splitlines()
            i = next(i for i, x in enumerate(lines) if "compute 0000000000000d0d" in x)
            self.assertIn("(indirect)", lines[i])
            self.assertIn("[3w 0x7000+0x40: 0x40]", lines[i], "its buffers")
            self.assertIn("the last the GPU began", lines[i + 1])
            self.assertIn("group counts are now 4000000,1,1", lines[i + 1])
            self.assertIn("compute 00000000000000b2", o)
            self.assertNotIn("compute 00000000000000b1", o, "only the two before it")
            self.assertNotIn("compute 00000000000000e1", o, "not reached, nothing missing")
            self.assertEqual(o.count("compute 00000000000000cc"), 40, "the list stays short")

    def test_without_breadcrumbs(self):
        o = self.report("0x0400A58024718000ull", 0)
        self.assertNotIn("breadcrumb", o)
        self.assertNotIn("0000000000000d0d", o)

    def test_games(self):
        self.assertIn("the last the GPU began", self.report("0x0400DD301A686001ull", 2))
        self.assertEqual(self.report("0x0100000000010000ull", 2), "off\n", "every other game: off, as before")

    def test_listed_after_the_queue_shaders(self):
        s = (VKA / "vka_shader.c").read_text(encoding="utf-8")
        t = s[s.index("g_guarded[] = {"):]; t = t[:t.index("}};")]
        self.assertGreater(t.index("0x0d9d7953d2910767ull"), t.index("0xbea118b662592711ull"), "at the end: the places of the others are bits their cached pipelines hold")


if __name__ == "__main__":
    unittest.main()
