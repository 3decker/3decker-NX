"""A GPU hang's report names the dispatch the GPU was in (vka_draw.c hd_*, vka_exec.c vka_crumb_last), over stand-ins for the engine around them."""
import os
import re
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
static int vka_guard_loops(uint64_t key) { return key == 0xd0d ? @LOOPS@ : -1; }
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

GUARD = r"""
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define DM_GAME_PROGRAM_ID 0x0400A58024718000ull
#define VLOG(...) ((void)0)
#define VRED(...) ((void)0)
#define VRED_ONCE(...) ((void)0)
#define VKA_ENV(n, d) (getenv(n) ? atoi(getenv(n)) : (d))
enum { VKA_GUARD_WORDS = 32, VKA_GUARD_WORD = 0, VKA_GUARD_SITES = 16, VKA_GUARD_KEYS = 992, VKA_POOL_FB_SET = 0, VKA_POOL_FB_BINDING = 0 };
static int vka_tex_pfb_flags(void) { return 1; }
static int have;   // the loops of the next module; -1: refused
static uint32_t *vka_spv_loop_guard(const uint32_t *w, size_t n, uint32_t l, uint32_t bl, uint32_t bt, uint32_t slot, uint32_t rw, uint32_t sw, uint32_t s, uint32_t b, size_t *on, int *loops, int *bloops, char *e, size_t en) {
    (void)w; (void)l; (void)bl; (void)bt; (void)slot; (void)rw; (void)sw; (void)s; (void)b; *loops = have > 0 ? have : 0; *bloops = 0; e[0] = 0;
    if (have < 0) snprintf(e, en, "refused");
    if (have <= 0) return NULL;
    *on = n; return malloc(4 * n);
}
"""
GUARD_MAIN = r"""
static void load(uint64_t key, int n) { uint32_t *w = malloc(20); size_t nb = 20; have = n; loop_guard(key, &w, &nb); free(w); }
int main(void) {
    printf("%d ", vka_guard_loops(0x0d9d7953d2910767ull));   // not loaded yet
    load(0x1234, 7); printf("%d ", vka_guard_loops(0x1234));   // not listed
    load(0x0d9d7953d2910767ull, 5); printf("%d ", vka_guard_loops(0x0d9d7953d2910767ull));
    load(0xf0fccfe78c982edaull, 0); printf("%d ", vka_guard_loops(0xf0fccfe78c982edaull));
    load(0xcc1baed32a8ed2e1ull, -1); printf("%d ", vka_guard_loops(0xcc1baed32a8ed2e1ull));
    printf("%d\n", vka_guard_loops(0x80d9e67517c9dc1full));
}
"""


@unittest.skipUnless(shutil.which("cc"), "no C compiler")
class HangDispatches(unittest.TestCase):
    def report(self, program, crumbs, before=0, loops=3):
        draw = (VKA / "vka_draw.c").read_text(encoding="utf-8")
        execc = (VKA / "vka_exec.c").read_text(encoding="utf-8")
        crumb = execc[execc.index("uint32_t vka_crumb_id(void)"):execc.index("void vka_crumbs_dump(void) {")]
        hd = draw[draw.index("enum { HD_N = 4096"):draw.index("static int ssbo_desc(")]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "t.c"
            src.write_text(HEAD.replace("@PROGRAM@", program).replace("@LOOPS@", str(loops)) + crumb + hd + MAIN, encoding="utf-8")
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

    def test_whether_it_has_loops(self):
        for loops, text in ((3, "; its 3 loops have a limit"), (0, "; it has no loops"), (-2, "; its loops have no limit"), (-1, None)):
            o = self.report("0x0400A58024718000ull", 2, loops=loops)
            line = next(x for x in o.splitlines() if "the last the GPU began" in x)
            self.assertTrue(line.endswith(text or "are now 4000000,1,1"), line)
            self.assertEqual(o.count("loops"), 1 if text else 0, "the other dispatches: not known, not said")

    def test_what_the_limit_found(self):
        s = (VKA / "vka_shader.c").read_text(encoding="utf-8")
        g = s[s.index("enum { GUARD_LOOPS = "):s.index("// The first four of g_guarded share work")]
        g = re.sub(r"_Static_assert\(VKA_GUARD_SITES[^\n]*", "", g)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "g.c"
            src.write_text(GUARD + g + GUARD_MAIN, encoding="utf-8")
            subprocess.run(["cc", "-std=gnu11", "-Wall", "-Werror", "-Wno-unused-function", str(src), "-pthread", "-o", str(src.with_suffix(""))], check=True)
            for mode, want in (("1", "-1 -1 5 0 -2 -1"), ("0", "-1 -1 -1 -1 -1 -1")):
                o = subprocess.run([str(src.with_suffix(""))], check=True, capture_output=True, text=True, env={**os.environ, "DM_VK_LOOP_GUARD": mode}).stdout
                self.assertEqual(o.strip(), want)

    def test_without_breadcrumbs(self):
        o = self.report("0x0400A58024718000ull", 0)
        self.assertNotIn("breadcrumb", o)
        self.assertNotIn("0000000000000d0d", o)

    def test_games(self):
        self.assertIn("the last the GPU began", self.report("0x0400DD301A686001ull", 2))
        self.assertIn("the last the GPU began", self.report("0x0400341027E14000ull", 2))
        self.assertEqual(self.report("0x0100000000010000ull", 2), "off\n", "every other game: off, as before")

    def test_listed_after_the_queue_shaders(self):
        s = (VKA / "vka_shader.c").read_text(encoding="utf-8")
        t = s[s.index("g_guarded[] = {"):]; t = t[:t.index("}};")]
        self.assertGreater(t.index("0x0d9d7953d2910767ull"), t.index("0xbea118b662592711ull"), "at the end: the places of the others are bits their cached pipelines hold")
        self.assertGreater(t.index("0xf0fccfe78c982edaull"), t.index("0x0d9d7953d2910767ull"))
        self.assertGreater(t.index("0xedd5044bf86ad0a2ull"), t.index("0xf0fccfe78c982edaull"))
        self.assertLessEqual(len(re.findall(r"\{0x0400[0-9A-F]{12}ull, 0x[0-9a-f]{16}ull\}", t)), 15, "one word each from VKA_GUARD_SITES on; the last one is VKA_QUEUE_CTL")

    def test_which_shaders_share_a_queue(self):
        # A module that is not the queue's shape is refused by vka_spv_queue_exit itself (t_android_spvpatch); here: which ones are asked, in which game
        s = (VKA / "vka_shader.c").read_text(encoding="utf-8")
        g = re.sub(r"_Static_assert\(VKA_GUARD_SITES[^\n]*", "", s[s.index("enum { GUARD_LOOPS = "):s.index("static void queue_exit(")])
        keys = ["12a52b683eec95c1", "251426e9d44fd558", "8c48c7ffd257c63d", "a39d5e8748386dea", "33a2d21b25f43392",
                "cc1baed32a8ed2e1", "f0fccfe78c982eda", "0d9d7953d2910767", "6e9beab8951c1c7f", "80d9e67517c9dc1f", "edd5044bf86ad0a2"]
        main = "int main(void) { const uint64_t k[] = {%s}; for (int i = 0; i < %d; i++) putchar('0' + vka_guard_queue(k[i])); return 0; }" % (", ".join("0x%sull" % k for k in keys), len(keys))
        for program, want in (("0x0400C76024710000ull", "11110000000"), ("0x0400A58024718000ull", "00000111100"), ("0x0400DD301A686001ull", "00000000000")):
            with tempfile.TemporaryDirectory() as tmp:
                src = Path(tmp) / "q.c"
                src.write_text(GUARD.replace("0x0400A58024718000ull", program) + g + main, encoding="utf-8")
                subprocess.run(["cc", "-std=gnu11", "-Wall", "-Werror", "-Wno-unused-function", str(src), "-pthread", "-o", str(src.with_suffix(""))], check=True)
                self.assertEqual(subprocess.run([str(src.with_suffix(""))], check=True, capture_output=True, text=True).stdout, want, program)


if __name__ == "__main__":
    unittest.main()
