"""DM_VK_PSO_FRAME_WAIT_MS: the frame path's own gfx_obtain, fw_wait and vka_gfx_pipeline over a worker thread that makes each pipeline in a given time."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import hostcc  # noqa: E402

VK = Path(__file__).resolve().parents[2] / 'gfx/vk_android'


def source():
    pso = (VK / 'vka_pso.c').read_text()

    def cut(a, b, last=False):
        i = pso.rindex(a) if last else pso.index(a)
        return pso[i:pso.index(b, i)]
    return (TYPES + cut('typedef struct gval {', 'static kmap g_gfx')
            + MOCK + cut('static vkfw g_fw;', 'static void kept_time(') + '#define KEPT_LINES ' + ' '.join(
                x.strip() for x in cut('static void kept_time(', '    kept_target(d);').split('\n') if 'g_fw' in x) + '\n' + WORKER
            + cut('static _Atomic uint64_t g_fw_waits', '// The graphics pipelines still being made')
            + cut('static gval *gfx_obtain(', '// A new entry g (busy) made and published', True)
            + cut('_Thread_local int vka_pso_wait;', '// Successful calls to the Vulkan driver') + RUN)


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class FrameWait(unittest.TestCase):
    def test_frame_wait(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'w.c').write_text(source())
            hostcc.run(['cc', '-std=gnu11', '-pthread', '-O2', '-Wall', '-Wno-unused', '-Werror', '-I', VK, 'w.c', '-o', 'w'], cwd=tmp, check=True)
            for mode in ('off', 'quick', 'budget', 'once', 'kept', 'memory', 'mesh', 'feedback', 'blend', 'prewarm', 'threads'):
                with self.subTest(mode=mode):
                    subprocess.run([Path(tmp) / 'w', mode], cwd=tmp, check=True, timeout=30)


TYPES = r"""
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>
#define VKA_NSTAGE 8
#define VK_NULL_HANDLE 0
typedef uintptr_t VkPipeline, VkPipelineLayout;
typedef struct { int tf, ms; } vka_shader;
#include "vka_lateblend.h"
#include "vka_framewait.h"
typedef struct { VkPipelineLayout layout; } vka_layout;
typedef int VkResult;
enum { VK_SUCCESS, VK_PIPELINE_CREATE_FAIL_ON_PIPELINE_COMPILE_REQUIRED_BIT, VK_DRIVER_ID_MESA_TURNIP, VKA_PW_GFX, PART_CACHED, LATE_PROBE };
"""

MOCK = r"""
static _Atomic uint64_t g_as_skips, g_as_kept, g_hy_draws, g_lb_linked, g_late[4];
static uint64_t g_ngfx, g_made, g_frame_made, g_probe_hit, g_probe_miss, g_probe_miss_ns, g_create_ns; static double g_create_ms;
static _Atomic int g_lb_n; static _Atomic pid_t g_as_tid;
static int vka_pso_redrawn = 1, vka_pso_defer, as_n, late, limit, nmap, g_gfx, g_pw_build_hash, g_pc; static uint64_t frame = 1, kept_ns;
static struct { int driver_id; } V;
static vklb_draw vka_pso_late;
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t g_busy_cv = PTHREAD_COND_INITIALIZER;
static struct { gkey_full k; gval *g; } map[16];
typedef struct { struct { int flags, renderPass; } ci; int mesh; } pstate; typedef struct { int x; } gpl_parts;
uint64_t vka_frame(void) { return frame; }
static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000000ull + t.tv_nsec; }
static int VKA_ENV(const char *name, int d) { return !strcmp(name, "DM_VK_PSO_FRAME_WAIT_MS") ? limit : d; }
static int as_threads(void) { return as_n; }
static int lb_threads(void) { return g_lb_n = 1; }
static int vka_pso_late_on(void) { return !as_n; }
static int vka_tf_shader(vka_shader *vs) { return vs && vs->tf; }
static int late_draw(vka_shader *const *sh, const vka_gkey *k) { return late; }
static uint64_t fnv(const void *p, size_t n, uint64_t h) { return h; }
static gval *km_getn(int *m, const void *key, size_t n, uint64_t h) { for (int i = 0; i < nmap; i++) if (!memcmp(&map[i].k, key, n)) return map[i].g; return NULL; }
static void km_put(int *m, const void *key, uint64_t h, gval *g) { map[nmap].k = *(const gkey_full *)key; map[nmap++].g = g; }
static void pw_used(gval *g) {} static void pc_open(void) {} static void pstate_free(pstate *P) { free(P); }
static int gpl_on(void) { return 0; } static int parts_on(void) { return 0; } static int parts_known(vka_shader *const *s, const vka_layout *l, const vka_gkey *k) { return 0; }
static int crash_skip_sh(vka_shader *const *s, uint64_t *id) { return 0; } static int pstate_fill(pstate *P, vka_shader *const *s, const vka_layout *l, const vka_gkey *k) { return 0; }
static int build_begin(const char *n, int a, int b, uint64_t *id) { return 0; } static void build_end(int b) {} static int pc_graphics(int c, void *ci, VkPipeline *p) { return 1; }
static void vka_rp_refused(int a, int b) {} static void gpl_keys(pstate *P, const vka_gkey *k, gpl_parts *G) {} static int gpl_ready(gpl_parts *G) { return 0; }
static int gpl_shader_parts(pstate *P, gpl_parts *G, VkPipeline *p, uint32_t *n, int f) { return 0; } static int parts_load(pstate *P, const vka_gkey *k, gpl_parts *G, int c) { return 0; }
#define pw_note(...) ((void)0)
#define pw_explain(...) ((void)0)
"""

WORKER = r"""
static int on_frame;   // pipelines made on the frame path
static void kept_time(uint64_t t0) { uint64_t d = now_ns() - t0; kept_ns += d; KEPT_LINES }
static void build(gval *g, int ms) { usleep(ms * 1000); pthread_mutex_lock(&g_mu); g->p = 81; g->busy = 0; pthread_cond_broadcast(&g_busy_cv); pthread_mutex_unlock(&g_mu); }
static void gfx_build(gval *g, size_t len, vka_shader *const *sh, const vka_layout *lay, const vka_gkey *k, int pw, int async, uint64_t t) { on_frame++; build(g, sh[1]->ms); }
static void busy_wait(gval *g) { while (g->busy) pthread_cond_wait(&g_busy_cv, &g_mu); }
typedef struct { gval *g; int ms; } job;
static void *work(void *a) { job j = *(job *)a; free(a); build(j.g, j.ms); return NULL; }
static void as_queue(gval *g, size_t len, vka_shader *const *sh, const vka_layout *lay, const vka_gkey *k, uint64_t t0) {
    job *j = malloc(sizeof *j); *j = (job){g, sh[1]->ms}; pthread_t t; assert(!pthread_create(&t, NULL, work, j)); pthread_detach(t);
}
"""

RUN = r"""
static vka_layout layout = {1};
static vka_gkey key;
static int took;   // ms of the last call
static VkPipeline draw(vka_shader *fs) {
    static vka_shader vs, tf = {.tf = 1}; extern int feedback, meshy; int feedback_ = feedback;
    vka_shader *sh[VKA_NSTAGE] = {feedback_ ? &tf : &vs, fs}; if (meshy) sh[7] = &vs;
    uint64_t t = now_ns(); VkPipeline p = vka_gfx_pipeline(sh, &layout, &key); took = (int)((now_ns() - t) / 1000000); return p;
}
int feedback, meshy;
int main(int argc, char **argv) {
    assert(argc == 2); const char *m = argv[1];
    vka_shader slow = {0, 400}, slow2 = {0, 400}, quick = {0, 5}, quick2 = {0, 5};
    limit = 100;
    if (!strcmp(m, "off")) { limit = 0; assert(draw(&slow) == 81 && took >= 390 && on_frame == 1 && !g_lb_n && !g_fw_waits); return 0; }
    if (!strcmp(m, "quick")) { assert(draw(&quick) == 81 && took < 90 && !on_frame && !g_as_skips && g_fw_waits == 1 && !g_fw_late); assert(draw(&quick) == 81 && g_fw_waits == 1); return 0; }
    if (!strcmp(m, "budget")) {
        assert(!draw(&slow) && vka_pso_wait && took >= 95 && took < 350);
        assert(!draw(&slow2) && vka_pso_wait && took < 50);          // the frame has nothing left
        frame++; assert(!draw(&slow2) && took >= 95 && took < 350);  // the next one has
        usleep(450000); assert(draw(&slow) == 81 && draw(&slow2) == 81 && took < 50 && !vka_pso_wait && g_fw_waits == 2 && g_fw_late == 3 && g_as_skips == 3);
        return 0;
    }
    if (!strcmp(m, "once")) {   // the same one is not waited for again in the frames after
        assert(!draw(&slow) && took >= 95); for (int i = 0; i < 3; i++) { frame++; assert(!draw(&slow) && took < 50); }
        assert(draw(&quick) == 81 && g_fw_waits == 2); return 0;     // another one is
    }
    if (!strcmp(m, "kept")) {
        vka_pso_redrawn = 0; assert(draw(&slow) == 81 && took >= 390 && on_frame == 1 && g_as_kept == 1);
        vka_pso_redrawn = 1; assert(!draw(&quick) && took < 5 + 50 && !g_fw_waits);   // that wait was the frame's
        frame++; assert(draw(&quick2) == 81); return 0;
    }
    if (!strcmp(m, "memory")) { vka_pso_late.mem_writes = 1; assert(draw(&slow) == 81 && on_frame == 1); return 0; }
    if (!strcmp(m, "mesh")) { meshy = 1; assert(draw(&slow) == 81 && on_frame == 1); return 0; }
    if (!strcmp(m, "feedback")) { feedback = 1; assert(draw(&slow) == 81 && on_frame == 1); return 0; }
    if (!strcmp(m, "blend")) { late = 1; assert(!draw(&slow) && took < 50 && !g_fw_waits); return 0; }        // these never wait, as before
    if (!strcmp(m, "threads")) { as_n = 1; assert(!draw(&slow) && took < 50 && !g_fw_waits); return 0; }
    if (!strcmp(m, "prewarm")) {   // a prewarm thread is making it
        static vka_shader vs; gkey_full k; memset(&k, 0, sizeof k); k.sh[0] = &vs; k.sh[1] = &slow; (void)k;
        vka_shader *sh[VKA_NSTAGE] = {NULL, &slow}; gkey_full fk; memset(&fk, 0, sizeof fk); memcpy(fk.sh, sh, sizeof sh); fk.layout = 1; fk.k = key;
        gval *g = calloc(1, sizeof *g); g->busy = g->pw = 1; km_put(&g_gfx, &fk, 0, g);
        assert(!vka_gfx_pipeline(sh, &layout, &key) && vka_pso_wait && g_fw_waits == 1); g->p = 81; g->busy = 0;
        assert(vka_gfx_pipeline(sh, &layout, &key) == 81); return 0;
    }
    return 2;
}
"""

if __name__ == '__main__':
    unittest.main()
