"""The dispatches a game recorded and this host did not run ("dispatches not run up to frame N", vka_dispmiss.h): each engine's own vka_dispatch, vka_dispatch_op and census, and its case of
OP_DISPATCH, over a stand-in for the rest, with one dispatch stopped for each reason. What the line counts is what was recorded less what the census of those that ran counts."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

import hostcc

ROOT = Path(__file__).resolve().parents[3]
ENGINES = ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali', 's2/dm/gfx/vk_android')
STOPS = {   # the harness's name for what goes wrong: the reason the line gives
    'nocb': 'no command buffer open', 'off': 'drawing off or the device lost', 'cond': 'render condition', 'nolib': 'no shader library', 'missing': 'not in the shader library',
    'refused': 'shader refused', 'noshader': 'no compute shader bound', 'layout': 'no pipeline layout', 'pending': 'pipeline still being made', 'pipe': 'pipeline not made',
    'args': 'arguments not in placed memory', 'spill': 'no shared memory buffer', 'walk': 'a binding has no meaning here', 'bind': 'bindings not set',
    'upscaler': "replaced by the host's upscaler", 'ndve': 'left out on purpose (DM_VK_SKIP_NDVE)', 'switch': 'left out by a diagnostic switch'}
S1_ONLY, S2_ONLY = {'retype': 'pipeline still being made'}, {'hung': 'drawing off or the device lost'}

HEAD = r'''
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vka_dispmiss.h"
#include "vka_recsnap.h"
#define vka_list_damage(p) ((void)0)
enum { NOTHING, NOCB, OFF, COND, NOLIB, MISSING, REFUSED, NOSHADER, LAYOUT, PENDING, PIPE, ARGS, SPILL, WALK, BIND, UPSCALER, NDVE, SWITCH, RETYPE, HUNG };
static int T;   // what goes wrong with this dispatch
enum { VKA_NSTAGE = 8, VKA_BAD_MISSING = 1 << VKA_NSTAGE, VKS_SHADER = 0, VKS_PIPELINE, VKS_GUESTMEM, VKS_MISSING, UNP_INDIRECT = 0, DMSH_C0_DISPATCH = 0, DMSH_C0_DISPATCH_NVN2 = 4, OP_DISPATCH = 1, OP_DRAW_TEX,
       M6DF_FT_INDIRECT = 0, M6E_SRC_INDIRECT = 0 };
enum { VKA_BAD_PACK = VKA_BAD_MISSING << 1 };
#define SHADER_CAUSE(bad) ((bad) & VKA_BAD_PACK ? VKS_MISSING : VKS_SHADER)   // the engine's own
typedef struct { int nstage; } prog_t;
typedef struct { uint32_t local[3], shared, flags; } entry;
typedef struct { uint64_t key; entry *e; void *b; } vka_shader;
typedef struct { vka_shader *sh[VKA_NSTAGE]; unsigned bad; } vka_progsh;
typedef struct { int x; } vka_layout;
typedef struct { int32_t x, y, z; uint64_t caller, ind; } p_dispatch;
typedef struct { int inited; const prog_t *cprog; struct { uint32_t dispatch[3], nvn2; } b; } vka_dstate;
typedef void *VkPipeline, *VkBuffer, *VkCommandBuffer; typedef uint64_t VkDeviceSize; typedef struct { VkDeviceSize a, b, c; } VkBufferCopy;
typedef struct { VkBuffer buf; VkDeviceSize off; } c0_at;
typedef struct { int x; } env_keys;
#define VK_NULL_HANDLE NULL
#define VK_PIPELINE_BIND_POINT_COMPUTE 1
#define VLOG(...) (printf("[vk] " __VA_ARGS__), puts(""))
#define VLOGQ(q, ...) VLOG(__VA_ARGS__)
#define SKIP(...) do { g_skipped++; return; } while (0)
#define SKIPU(k, a, ...) SKIP()
#define SKIPD(k, ...) SKIP()
#define SKIP_COUNT(bad) ((void)(bad))
#define SKIP_WHY(why, ...) SKIP()   // the Switch 2 engine's, which count by cause too
#define COUNT_SKIP(why) ((void)g_skipped++)
#define GEO_SKIP(site, ...) SKIP()
#define VRED_ONCE(...) ((void)0)
#define VKA_ENV(n, d) (d)
#define VKA_ENV_STR(k) ((const char *)NULL)
static int vka_env_str(const char *k, char *b, size_t n) { (void)k; (void)b; (void)n; return 0; }
static uint64_t g_skipped, g_skip_dev[8], g_skip_warm, g_dispatches, g_disp_settled, g_disp_saved, vka_disp_cleared, g_spill_cap = 1 << 20, g_spill_range, g_oq_lost, g_oqs_skip;
static struct { int n[VKA_NSTAGE]; } g_wk; static VkCommandBuffer g_cb; static _Atomic uint32_t vka_env_gen; static int g_oq_count, vka_pso_wait, g_rs_cur_has_rt; static void *g_rs_cur_rt;
static struct { int rc_skip, rcg; vka_dstate d; } S;
static prog_t g_prog = {1}; static entry g_e; static vka_shader g_sh = {0x04297aa0af6238f5ull, &g_e, NULL};
static int draws_on(void) { return T != OFF; }
static int statics(void) { return 1; }
static int vka_hung(void) { return T == HUNG && vka_pso_wait; }   // (declared while the pipeline is made)
static void vka_dstate_reset(vka_dstate *d) { d->inited = 1; }
#define vka_rp_end() ((void)0)
#define vka_barrier(cb) ((void)0)
#define walk_all(d, sh) (g_wk.n[5] = T == WALK ? -1 : 0)
static int prog_ps(const prog_t *p, vka_progsh *ps) { (void)p; memset(ps, 0, sizeof *ps); ps->bad = T == MISSING ? VKA_BAD_MISSING : T == REFUSED ? 1u << 5 : 0; return T != NOLIB; }
static int resolve(const prog_t *p, int st, vka_shader **out, unsigned *bad) {   // as the engine's: Switch 1's folds the two causes into the stage's bit, Switch 2's keeps the missing one's
    vka_progsh ps; *out = NULL; if (!prog_ps(p, &ps)) return 0;
    if (ps.bad) { *bad |= 1u << st | (S2 ? ps.bad & VKA_BAD_MISSING : 0); return 1; }
    if (T != NOSHADER) *out = &g_sh;
    return 1; }
#define vka_is_ndve_key(k) (T == NDVE)
#define vka_nan_on() 0
#define vka_tex_watch_dispatch(k) ((void)0)
#define vka_layout_of(sh, c, l) ((l)->x = 0, T != LAYOUT)
#define vkps_single_buffer_writer(...) 0
#define vkps_small_image_writer(...) 0
#define vkps_volume_writer(...) 0
#define vkps_dispatch_kept(...) 0
#define vkck_single_writer(...) 0
#define vkck_keep(...) 0
static VkPipeline pipe_of(void) { vka_pso_wait = T == PENDING || T == HUNG; return T == PENDING || T == PIPE || T == HUNG ? NULL : &g_prog; }
#define vka_cs_pipeline_frame(...) pipe_of()
#define cs_pipe(...) pipe_of()
#define vka_pso_last_pending() vka_pso_wait
#define vks_pipeline_counts(w) (!(w))
#define img_retype(cs, l, p, m) (T == RETYPE ? NULL : (p))
#define vka_nvn2() 0
#define vka_m5b_note_dispatch(...) ((void)0)
#define vka_mali_ft_rec(...) ((void)0)
#define vka_tex_gw_sync_cpu_to_gpu_src(...) ((void)0)
#define vka_gpu_addr(a, n, b, o) (*(b) = &g_prog, *(o) = 0, T != ARGS)
#define vka_indirect_range vka_gpu_addr
#define single_indirect vka_gpu_addr
#define spill_bytes(s) (T == SPILL ? 16u : 0u)
#define spill_buf(n) (T != SPILL)
#define hd_on() 0
static int g_hdc;
#define bind_sets(...) (T != BIND && T != WALK)
#define vka_disp_settle(cb) ((void)0)
static struct { void (*vkCmdCopyBuffer)(VkCommandBuffer, VkBuffer, VkBuffer, uint32_t, const VkBufferCopy *); } vk;
#define bisect_drop(sh) (T == SWITCH)
#define vka_cap_dry() 0
#define env_keys_get(k, n) (k)
#define env_keys_has(k, key) ((void)(k), 0)
uint64_t vka_frame(void) { return 1; }
int vka_mod_off(uint64_t a, const char **n, uint64_t *o) { *n = "main"; *o = a - 0x1000; return 1; }
static uint64_t vka_shlib_key(const uint8_t md[8]) { uint64_t k = 0; for (int i = 0; i < 8; i++) k = k << 8 | md[i]; return k; }
static const uint8_t KEY[8] = {0x04, 0x29, 0x7a, 0xa0, 0xaf, 0x62, 0x38, 0xf5};
#define nvn_prog_is_program(p) 1
#define prog_key_ready(p, i) 1
static int prog_key(const prog_t *p, unsigned i, uint8_t k[8]) { (void)p; (void)i; memcpy(k, KEY, 8); return 1; }
#define nvn_prog_snap_key(p, i, k) 0
static unsigned nvn_prog_keys_ready(const prog_t *p, uint8_t k[6][8]) { (void)p; memcpy(k[0], KEY, 8); return 1; }
#define draw_skip() S.rc_skip
#define rc_out(s) (s)   // DM_VK_RC_UNWRITTEN off; on: test_render_cond_line.py
#define nvn_rcs_draw(...) ((void)0)
#define mdx_write() ((void)0)
#define qdx_write() ((void)0)
#define rcg_settle() ((void)0)
#define rcg_draw_begin() ((void)0)
#define rcg_draw_end() ((void)0)
#define draw_tex(a) ((void)(a))
#define grid_target_request(n) ((void)0)
#define compute_skipped() S.rc_skip
#define not_yet(op) ((void)0)
#define dtx_needed() 0
#define draw_tex_plain(a) ((void)(a))
static struct { int op, size; } h; static const uint8_t *p, *g_watch_next; static int g_crumb_lv;
static int vka_grid_enabled;
'''

TAIL = r'''
typedef p_dispatch p_draw_tex;
static int one(int op, const p_dispatch *a) { switch (op) {
%(case_disp)s
%(case_tex)s
} return 0; }
int main(int argc, char **argv) {
    static int cb; p_dispatch run = {8, 8, 1, 0x1000 + 0x100, 0}, lost = {8, 8, 1, 0x1000 + 0x1d4ea48, 0}; (void)argc;
    S.d.cprog = &g_prog; g_cb = &cb; int stop = atoi(argv[1]);
    if (stop == ARGS) lost.ind = 0x5000;
    for (int f = 0; f < 1800; f++) {
        for (int i = 0; i < 21; i++) { T = NOTHING; one(OP_DISPATCH, &run); }
        T = stop; if (T == COND) S.rc_skip = 1;
        if (T == NOCB) g_cb = NULL;
        if (T != NOTHING) for (int i = 0; i < 2; i++) { vka_pso_wait = 0; one(OP_DISPATCH, &lost); }
        if (T == COND) one(OP_DRAW_TEX, &lost);
        S.rc_skip = 0; g_cb = &cb;
    }
    vka_disp_census(1800); T = NOTHING; one(OP_DISPATCH, &run); vka_disp_census(3600);
    return 0;
}
'''


def cut(s, a, b, keep_a=True):
    """s without what lies from a to b; a stays when keep_a"""
    i = s.index(a); j = s.index(b, i + len(a))
    return s[:i + (len(a) if keep_a else 0)] + s[j:]


def program(engine):
    s = (ROOT / engine / 'vka_draw.c').read_text(encoding='utf-8'); x = (ROOT / engine / 'vka_exec.c').read_text(encoding='utf-8')
    census = s[s.index('int vka_mod_off(uint64_t addr, const char **name, uint64_t *off);   // vka_mem.c\nenum { DC_N'):]
    census = census[:census.index('\n}\n', census.index('void vka_disp_census(')) + 3]
    d = s[s.index('void vka_dispatch(vka_dstate *d, const p_dispatch *dp) {'):]
    d = d[:d.index('\nvoid vka_draw_cond(void)')] + d[d.index('\nvoid vka_draw_cond(void)'):].split('\n')[1] + '\n'
    # what is between the pipeline and the upscaler, the upscaler itself, the buffer textures' copies and the recording of the dispatch are not this test's
    why = '    g_vdm_why = VKDM_UPSCALER;\n'
    last = [m.end() for m in re.finditer(r'^    if \(!p\) \{ (?:g_skipped\+\+|COUNT_SKIP\([^\n]*?\));[^\n]*\n', d[:d.index(why)], re.M)][-1]
    d = d[:last] + d[d.index(why):]
    d = cut(d, why, '\n  ndsr_net:\n'); d = d.replace(why, why + '    if (T == UPSCALER) { g_dispatches++; return; }\n    goto ndsr_net;\n')
    walk = '    g_vdm_why = g_wk.n[5] < 0 ? VKDM_WALK : VKDM_BIND;\n'
    last = '    } else if (!bind_sets(d, sh'   # (the Switch 2 engine: past its joined dispatches and its breadcrumbs)
    i = d.index(walk) + len(walk); j = d.rindex('\n', 0, d.index(last) + 1 if last in d else d.index('bind_sets(d, sh')) + 1
    d = d.replace(last, last.replace('} else ', ''))
    d = d[:i] + ('    int g_tbuf_disp = 0, g_csa_n = 0; (void)g_tbuf_disp; (void)g_csa_n;\n    struct { int fb_loop; } V = {0};\n' if 'g_tbuf_disp' in d[j:] else '') + d[j:]
    d = d.replace('tbuf_gcopy_end();', '').replace('vka_tex_fb_loop_take();', ';')
    if '    if (lg > 1) {' in d: d = cut(d, '    if (lg > 1) {', '    if (skip) { vka_barrier', False)
    skip = '    if (skip) { vka_barrier(g_cb); g_dispatches++; return; }\n'
    d = cut(d, skip, '    disp_count(sh[5]->key, dp->caller'); k = d.index('\n', d.index('    disp_count(sh[5]->key, dp->caller')) + 1
    d = d[:k] + d[d.index('\n}\n', k) + 1:]
    line = lambda op: [ln for ln in x.split('\n') if ln.lstrip().startswith(f'case {op}: ') and 'break;' in ln and ('vka_dispatch' in ln or 'draw_tex(&r)' in ln)]
    if engine.startswith('s2'):   # its two cases stand on lines of their own
        line = lambda op: [' '.join(m.group(0).split('\n')) for m in re.finditer(rf'^        case {op}:\n(?:            .*\n)+?            break;$', x, re.M)]
    disp, tex = line('OP_DISPATCH'), line('OP_DRAW_TEX')
    assert len(disp) == len(tex) == 1, (disp, tex)
    return f'#define S2 {int(engine.startswith("s2"))}\n' + HEAD + census + d + TAIL % {'case_disp': disp[0], 'case_tex': tex[0]}


class Engines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.exe = {}
        for n, e in enumerate(ENGINES):
            c = Path(cls.tmp.name) / f'e{n}.c'; c.write_text(program(e), encoding='utf-8'); cls.exe[e] = c.with_suffix('.exe')
            r = hostcc.run(['clang', '-std=gnu11', '-O1', '-w', '-I', str(ROOT / e), '-o', str(cls.exe[e]), str(c)], capture_output=True, text=True)
            if r.returncode: raise AssertionError(e + '\n' + r.stderr[:4000])

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def lines(self, engine, stop):
        order = ['nothing', *STOPS, 'retype', 'hung']
        r = subprocess.run([str(self.exe[engine]), str(order.index(stop))], capture_output=True, encoding='utf-8', timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr); return r.stdout.splitlines()

    def test_all_run(self):
        for e in ENGINES:
            out = self.lines(e, 'nothing')
            self.assertEqual(len(out), 2, out); self.assertIn('dispatches up to frame 1800: 21.0 a frame;', out[0])

    def test_each_reason(self):
        for e in ENGINES:
            for stop, why in {**STOPS, **(S2_ONLY if e.startswith('s2') else S1_ONLY)}.items():
                with self.subTest(engine=e, stop=stop):
                    out = self.lines(e, stop)
                    self.assertEqual(len(out), 3, out)   # the next frames, with nothing lost, say nothing
                    self.assertIn('dispatches up to frame 1800: 21.0 a frame;', out[0])   # recorded 23.0, run 21.0
                    self.assertEqual(out[1], '[vk] dispatches not run up to frame 1800: 2.0 a frame of 23.0 recorded; 04297aa0af6238f5 from main+0x1d4ea48 2.0 a frame: ' + why +
                                     ('; draws left out by a render condition 1.0 a frame' if stop == 'cond' else ''))


class Source(unittest.TestCase):
    def test_same_file(self):
        one = (ROOT / ENGINES[0] / 'vka_dispmiss.h').read_bytes()
        for e in ENGINES: self.assertEqual((ROOT / e / 'vka_dispmiss.h').read_bytes(), one, e)

    def test_every_drop_is_counted(self):
        """every exit of vka_dispatch has the reason of the step it stands in, and the three kinds of draw a render condition leaves out are counted"""
        for e in ENGINES:
            x = (ROOT / e / 'vka_exec.c').read_text(encoding='utf-8')
            self.assertEqual((x.count('vka_dispatch_op(&S.d, a, '), x.count('vka_dispatch(&S.d'), x.count('vka_draw_cond();')), (1, 0, 3), e)
            for ln in x.split('\n'):
                if '"skipped by a render condition"' in ln: self.assertIn('vka_draw_cond();', ln)


if __name__ == '__main__':
    unittest.main()
