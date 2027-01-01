"""The texture pool's slots (DM_VK_POOL_SLOT_RETIRE) with the end of a submission on the encoder thread (DM_VK_COMMIT_ASYNC), in the two engines that have it. The slots of an image that goes are written while the
submissions before may not even be on the queue: no shader may find a destroyed view in a slot, nor zeros where its submission's own texture was. The engines' own code, cut out: the slots (as
test_pool_slot_retire.py cuts them), the fences and the completion thread (vka_dev.c), the hand-over to the encoder (vka_enc.c) and the end it makes (vka_exec.c commit_submit). The ring, the queue and the GPU are
the test's: one thread each, all of them late. The rest of a submission (uploads, parts, presents, gates) is not here, and no driver is."""
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
ENGINES = {'adreno': ('dm', 'vk_android'), 'mali': ('dm', 'vk_android_mali')}   # not the Switch 2 engine: its submissions end on the replay thread

THREADS = r'''
#include <time.h>
#include <unistd.h>
// The images' views and the set, seen from two threads. gen: how often a view's handle was destroyed (a slot may name one that was given again)
static pthread_mutex_t g_gpu = PTHREAD_MUTEX_INITIALIZER; static uint32_t gen[NV], GEN[3][N];
#define VRED(...) (fprintf(stderr, __VA_ARGS__), abort())
#define VK_TIMEOUT 2
#define VK_SUCCESS 0
#define VK_ERROR_DEVICE_LOST (-4)
#define VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT 1
#define pthread_setname_np(...) ((void)0)
typedef int VkResult; typedef struct { int k; } pop; static void post_run(void *ops, int n) { (void)n; free(ops); }
static int vka_hung(void) { return 0; } static uint64_t vka_hang_ns(void) { return UINT64_MAX; }
__attribute__((unused)) static void vka_device_lost(const char *w) { (void)w; abort(); } static void hang_declare(uint64_t a, uint64_t b, double c, const char *w) { (void)a; (void)b; (void)c; (void)w; abort(); }
static void vka_fp_host(const char *s) { (void)s; } void vka_perf_thread(int n) { (void)n; } __attribute__((unused)) static void vka_exec_stall_parts(void) {}
__attribute__((unused)) static void vka_mali_ft_dump(const char *w, int n) { (void)w; (void)n; }
static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static _Atomic uint64_t tl; static VkResult vka_tl_wait(uint64_t t, uint64_t want, uint64_t ns) { (void)t; uint64_t t0 = now_ns(); while (tl < want) { if (now_ns() - t0 > ns) return VK_TIMEOUT; usleep(20); } return 0; }
static int counter(int d, uint64_t t, uint64_t *v) { (void)d; (void)t; *v = tl; return 0; }
static uint64_t vka_fence_queued(void) { return tl; }
// The queue and the GPU
static struct { uint64_t signal; int run; } Q[1024]; static _Atomic unsigned qw, qr;
static void queue(uint64_t signal, int run) { while (qw - qr >= 1000) usleep(20); Q[qw % 1024].signal = signal; Q[qw % 1024].run = run; qw++; }
static int end_cb(uint64_t cb) { (void)cb; return 0; }
static VkResult vka_submit_fence(VkCommandBuffer cb, uint64_t signal, uint64_t fence, uint64_t gate) { (void)cb; (void)fence; (void)gate; if (signal % 50 == 0) return -1; queue(signal, 1); return 0; }   // now and then the driver refuses one
static int sub_failed(uint64_t serial, uint64_t fence, uint64_t signal, VkResult r) { (void)serial; (void)fence; (void)r; queue(signal, 0); return 0; }   // (an empty batch signals its value)
@FENCES@
#define g_last vka_fence_last()
// The encoder: a ring of calls made by one slow thread
int vka_gp_active; static int vka_nan_on(void) { return 0; } static int vka_texstats_on(void) { return 0; }
static _Atomic int tids; static _Thread_local int tid_; static int my_tid(void) { if (!tid_) tid_ = ++tids; return tid_; }
#define gettid() my_tid()
static _Atomic int g_enc_tid, g_rec_tid; int vka_rec_tid(void) { return g_rec_tid; }
static _Atomic(VkCommandBuffer) g_ecb;
static struct { void (*fn)(const void *); _Alignas(16) char a[128]; } R[64]; static _Atomic unsigned r_w, r_r;
static int vka_enc_call(void (*fn)(const void *), const void *a, size_t n) { if (!g_ecb) return 0; if (n > 128) abort(); while (r_w - r_r >= 60) usleep(20); R[r_w % 64].fn = fn; memcpy(R[r_w % 64].a, a, n); r_w++; return 1; }
#define enc_push(fn, a, n, id) vka_enc_call(fn, a, n)
static void flush_pub(void) {}
static void *encoder(void *u) { unsigned s = 5; (void)u; g_enc_tid = gettid(); for (;;) { while (r_r == r_w) usleep(20); s = s * 1103515245u + 12345u; usleep(s >> 16 & 255); R[r_r % 64].fn(R[r_r % 64].a); r_r++; } return NULL; }
static void wait_tail(uint64_t w) { while ((int)(r_r - (unsigned)w) < 0) usleep(20); }
#define g_ph r_w
void vka_enc_sync(void) { wait_tail(r_w); }
@ENC@
enum { NHREC = 16, NSLOT = 8 }; static struct { uint64_t sub_ns; } g_hrec[NHREC]; __attribute__((unused)) static uint64_t g_slot_started[NSLOT]; static uint64_t g_qp;
static void ts(uint64_t cb, int st, uint64_t qp, uint32_t q) { (void)cb; (void)st; (void)qp; (void)q; } static struct { void (*write)(uint64_t, int, uint64_t, uint32_t); } qf = {ts};
enum { QT_GATE_SUB = 1000 };
'''
VIEWS = r'''
static struct { uint64_t f; VkImageView v[3][N]; } EXP[64];   // what each submission recorded reads rightly
static long bad, early, ahead, runs;
static void scan(uint64_t f) {   // submission f runs: every slot holds a view that lives, and none of its own textures' slots holds zeros
    pthread_mutex_lock(&g_gpu);
    for (int b = 0; b < 3; b += 2) for (int i = 0; i < N; i++) { VkImageView v = GPU[b][i]; if (!v) continue;
        if (v != ZERO && (GEN[b][i] != gen[v] || idead[vimg[v]])) bad++;
        if (v == ZERO && EXP[f % 64].f == f && EXP[f % 64].v[b][i] > ZERO) early++; }
    pthread_mutex_unlock(&g_gpu);
}
static void *gpu(void *u) { unsigned s = 9; (void)u; for (;;) { while (qr == qw) usleep(20); uint64_t f = Q[qr % 1024].signal; if (Q[qr % 1024].run) { runs++; for (int k = 0; k < 3; k++) { scan(f); s = s * 1103515245u + 12345u; usleep(s >> 16 & 127); } } tl = f; qr++; } return NULL; }
'''
SUBMIT = r'''
static uint64_t g_open_f;   // the submission being recorded
static void sub_end(void) {
    if (!g_open_f) return;
    commit_arg c; memset(&c, 0, sizeof c); c.cb = g_open_f; c.q = UINT32_MAX; c.fence = c.signal = g_open_f; g_open_f = 0;
    if (ASYNC) { if (!vka_enc_commit(commit_submit, &c, sizeof c)) abort(); } else { vka_enc_stop(); commit_submit(&c); }
}
static void nothing(const void *a) { (void)a; }
static void sub_begin(void) {
    static int up; pthread_t t; if (!up) { up = 1; g_rec_tid = gettid(); pthread_create(&t, NULL, encoder, NULL); pthread_create(&t, NULL, gpu, NULL); pthread_create(&t, NULL, completion_main, NULL); }
    sub_end(); g_open_f = vka_fence_next();
    if (vka_enc_open(g_open_f)) ahead++; else g_ecb = g_open_f;   // ahead: the submission before is not on the queue yet
    for (int i = 0; i < 3; i++) vka_enc_call(nothing, "", 1);
}
static void complete(uint64_t f) { if (g_open_f && f >= g_open_f) sub_end(); while (vka_done() < f) usleep(20); }
static void gpu_reads(void) {}
'''


def load(base):
    spec = importlib.util.spec_from_file_location('slots_' + base[:2], ROOT / base / 'tools/tests/test_pool_slot_retire.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def cut(s, a, b='\n}\n'):
    i = s.index(a)
    return s[i:s.index(b, i) + len(b)]


def once(s, a, b, regex=False):
    r, n = (re.subn(a, lambda m: b, s, flags=re.S) if regex else (s.replace(a, b), s.count(a)))
    assert n == 1, (a, n)
    return r


def program(name):
    base, eng = ENGINES[name]
    m = load(base); s = m.program() if name == 's2' else m.program(eng)
    d = ROOT / base / 'gfx' / eng
    dev, enc, ex = ((d / f).read_text(encoding='utf-8') for f in ('vka_dev.c', 'vka_enc.c', 'vka_exec.c'))
    fences = cut(dev, 'enum { POST_RING = 4096 };', 'uint64_t vka_done(void) { return __atomic_load_n(&g_done, __ATOMIC_ACQUIRE); }') + '\n' + cut(dev, 'void vka_after(uint64_t fence, ')
    e = enc[enc.index('static _Atomic uint32_t g_cm_n, g_cm_done;'):enc.index('uint64_t vka_enc_total(void)')]
    commit = re.search(r'^typedef struct \{[^\n]*\} commit_arg;[^\n]*\n', ex, re.M).group(0) + cut(ex, 'static void commit_submit(const void *a) {') + cut(dev, 'static void *completion_main(void *arg) {').replace('V.dev', '0')
    # the slots' test: its GPU and fences, one thread's, give way to these
    s = once(s, r'static uint64_t g_last, (g_recorded_fence, )?g_done; static struct \{ uint64_t f; vka_img \*im; \} A\[8192\]; static int nA;', 'static uint64_t g_recorded_fence;\n@THREADS@' if name != 's2' else '@THREADS@', True)
    for l in ('static uint64_t vka_fence_last(void) {', 'static uint64_t vka_done(void) {', 'static void vka_after(', 'static void complete(', 'static void gpu_reads(void) {'): s = once(s, re.escape(l) + '[^\n]*\n', '', True)
    s = once(s, 'static long bad;\n', '')
    s = once(s, '} V;', '; uint64_t tl; int replay_hot; } V;')
    s = once(s, '} vk = {vkUpdate};', ' int (*vkEndCommandBuffer)(uint64_t); int (*vkGetSemaphoreCounterValue)(int, uint64_t, uint64_t *); } vk = {vkUpdate, end_cb, counter};')
    s = once(s, r'static struct \{ uint64_t f; VkImageView v; \} USE\[3\]\[N\]; static long early;\n', VIEWS, True)
    s = once(s, r'    if \(v == ZERO && USE\[b\]\[k\][^\n]*early\+\+;\n    GPU\[b\]\[k\] = v; \} \}', '    pthread_mutex_lock(&g_gpu); GPU[b][k] = v; GEN[b][k] = gen[v]; pthread_mutex_unlock(&g_gpu); } }', True)
    s = once(s, r'(?<=static void img_destroy\(void \*a\) \{)[^\n]*\n', ' vka_img *im = a; if (im->zold) img_destroy(im->zold); pthread_mutex_lock(&g_gpu); if (!im->par) idead[im->img] = 1; if (vw(im)) { gen[vw(im)]++; freev[nfree++] = vw(im); } pthread_mutex_unlock(&g_gpu); free(im); }\n', True)
    s = once(s, 'VkImageView v = nfree ?', 'pthread_mutex_lock(&g_gpu); VkImageView v = nfree ?')
    s = once(s, 'dead[v] = 0; vimg[v] = im->par ? im->par->img : im->img;', 'vimg[v] = im->par ? im->par->img : im->img; pthread_mutex_unlock(&g_gpu);')
    s = s.replace('static uint8_t dead[NV], idead[NV]', 'static uint8_t idead[NV]')
    # a submission: begun before its slots are written, ended before the next one or, one time in two, once its own uses are known
    s = once(s, '// A submission\'s start (vka_tex_prepare)', commit + SUBMIT + '// A submission\'s start (vka_tex_prepare)')
    s = once(s, 'static void prepare(uint64_t cb) {\n', 'static void prepare(uint64_t cb) {\n    sub_begin();\n')
    s = once(s, '    pthread_mutex_lock(&g_tmu); ++g_last;', '    pthread_mutex_lock(&g_tmu);') if name == 's2' else once(s, 'vto_retire_fence(g_recorded_fence, ++g_last)', 'vto_retire_fence(g_recorded_fence, g_last)')
    u = re.search(r'static void uses\(void\) \{ (.*?) \}\n', s, re.S).group(1)
    n = u.replace('USE[b][i].f = g_last; USE[b][i].v = ', 'EXP[f % 64].v[b][i] = ')
    assert n != u and 'USE' not in n
    s = s.replace(u, 'uint64_t f = g_last; pthread_mutex_lock(&g_gpu); memset(&EXP[f % 64], 0, sizeof EXP[0]); EXP[f % 64].f = f; ' + n + ' pthread_mutex_unlock(&g_gpu); if (rand() % 2) sub_end();')
    s = once(s, 'step < 3000; step++', 'step < STEPS; step++')
    s = once(s, '    printf("%ld %ld\\n", bad, early); return 0;', '    complete(g_last); printf("%ld %ld %ld %ld\\n", bad, early, ahead, runs); return 0;')
    s = s.replace('@THREADS@', THREADS.replace('@FENCES@', '#include "vka_compwake.h"\n' * ('vka_compwake.h' in dev) + fences).replace('@ENC@', e))
    return s


class SlotsAsync(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cc = shutil.which('cc') or shutil.which('gcc')
        if not cls.cc: raise unittest.SkipTest('needs a C compiler')

    def run_it(self, name, retire=1, isasync=1, change=lambda s: s, modes=None, lags=(1, 4), until=None):   # per mode of the slots' test: views destroyed, zeros too early, submissions begun before the last was on the queue, run
        base, eng = ENGINES[name]
        with tempfile.TemporaryDirectory() as tmp:
            c, x = Path(tmp) / 't.c', Path(tmp) / 't'
            c.write_text(change(program(name)), encoding='utf-8', newline='')
            b = subprocess.run([self.cc, '-std=gnu11', '-O1', '-g', '-w', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-pthread', f'-DRETIRE={retire}', f'-DASYNC={isasync}', '-DSTEPS=700',
                                '-DVKA_GROW_RED(w,n,s)=abort()', '-include', 'vka_grow.h', '-I', str(ROOT / base / 'gfx' / eng), str(c), '-o', str(x)], capture_output=True, text=True)
            self.assertEqual(b.returncode, 0, b.stderr[:6000])
            out = []
            for mode in modes or ('01234567' if name == 's2' else '012345'):
                for lag in lags if until is None else lags * 40:   # until: a fault only threads that meet show, so the program runs again till it does (the last run counts)
                    r = subprocess.run([str(x), mode, str(lag)], capture_output=True, text=True, timeout=120, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
                    self.assertEqual(r.returncode, 0, f'{name} mode {mode}: ' + r.stdout + r.stderr[:4000])
                    out.append(tuple(int(v) for v in r.stdout.split()))
                    if until and until(out[-1]): return out[-1:]
            return out

    def test_no_slot_is_wrong_while_the_encoder_ends_submissions(self):
        for name in ENGINES:
            with self.subTest(name):
                o = self.run_it(name)
                self.assertTrue(all(bad == early == 0 for bad, early, _, _ in o), o)
                self.assertTrue(all(ahead > 50 and runs > 600 for _, _, ahead, runs in o), o)   # the case was met: slots written with the submission before still in the ring

    def test_the_same_with_the_switch_off(self):
        for name in ENGINES:
            with self.subTest(name):
                o = self.run_it(name, isasync=0, modes='05', lags=(3,))
                self.assertTrue(all(bad == early == ahead == 0 for bad, early, ahead, _ in o), o)

    def test_it_would_show(self):
        # the slots left alone; and written once the submissions before are only reserved, which with this switch may not even be on the queue
        for name in ENGINES:
            with self.subTest(name):
                self.assertTrue(all(o[0] > 0 for o in self.run_it(name, retire=0, modes='0', lags=(4,), until=lambda o: o[0] > 0)[-1:]))
                o = self.run_it(name, change=lambda s: once(s, 'uint64_t done = vka_done();\n    for (vka_img **pp = &g_held', 'uint64_t done = vka_fence_last();\n    for (vka_img **pp = &g_held'), modes='0', lags=(4,), until=lambda o: o[1] > 0)
                self.assertGreater(o[-1][1], 0, o)


if __name__ == '__main__':
    unittest.main()
