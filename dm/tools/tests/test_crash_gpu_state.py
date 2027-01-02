"""What the GPU was doing, in the report of a crash or an abort, on every GPU (vka_crashgpu.h, vka_exec.c gpu_state, crash.c crash_gpu_state). Reports #3492 and #4346: Android's own drawing aborted
after a GPU reset and the log had nothing of the GPU. The real crash.c and each engine's real gpu_state run for arm64 (qemu): the process aborts while other threads hold the engine's locks and the
allocator may not be entered; and the report still comes out whole when reading the state faults."""
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
ENGINES = {'adreno': ('dm', 'dm/gfx/vk_android'), 'mali': ('dm', 'dm/gfx/vk_android_mali'), 's2': ('s2/dm', 's2/dm/gfx/vk_android')}
ARM = platform.machine() == 'aarch64'
CC = 'cc' if ARM else 'aarch64-linux-gnu-gcc'


def text(p): return (ROOT / p).read_text(encoding='utf-8')


def cut(s, start, end='\n}\n'):
    i = s.index(start)
    return s[i:s.index(end, i) + len(end)]


# The engine's state as a run has it: 41 done, 45 queued, submission 46 being recorded. The functions that say how far the GPU got are the engine's own
FIX = r'''
#include "dm.h"
#include <signal.h>
#include <unistd.h>
#include <stdatomic.h>
#include <pthread.h>
#include <stdlib.h>
#include <sys/mman.h>
#include "vka_crashgpu.h"
void crash_install(void);
module_t *g_mod; int g_nmod; module_t *module_of(const void *p) { (void)p; return 0; }
typedef void *VkCommandBuffer;
static struct { uint64_t tl_queued; int replay_hot; } V;
static pthread_mutex_t g_fmu = PTHREAD_MUTEX_INITIALIZER;
__attribute__((unused)) static uint64_t g_fence, g_submitted, g_done, g_sent; int vka_hung(void) { return 0; }
@DEV@
uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
uint64_t plat_uc_esr(ucontext_t *uc) { (void)uc; return 0; }
int plat_mem_read(uint64_t a, void *o, size_t n) {   // through the kernel, as plat_android.c: a bad address fails and does not fault
    int p[2]; if (pipe(p)) return -1;
    int r = write(p[1], (const void *)(uintptr_t)a, n) == (ssize_t)n && read(p[0], o, n) == (ssize_t)n ? 0 : -1; close(p[0]); close(p[1]); return r;
}
enum { NHREC = 16, NSLOT = 24, NSLOT_DEF = 8, NCHUNK = @NCHUNK@ };
static unsigned g_ns, g_slot_i; static int g_nx; static VkCommandBuffer g_cb; static uint64_t g_frame, g_stat_ops;
static struct { VkCommandBuffer cb; uint64_t fence; } g_slot[NSLOT]; static uint8_t g_slot_ts[NSLOT]; static uint32_t g_slot_parts[NSLOT]; static vkcg_sub g_hrec[NHREC];
int vka_rp_area(uint32_t *w, uint32_t *h) { *w = 1280; *h = 720; return 1; }
__attribute__((unused)) static unsigned vka_slots(void) { return NSLOT_DEF; }
static int crumbs; __attribute__((unused)) static void vka_crumb_gpu_crash(void (*out)(const char *, size_t)) { (void)out; crumbs++; }
@EXEC@
static _Atomic int inside, taken;   // the allocator entered while the state is read
extern void *__libc_malloc(size_t); extern void *__libc_calloc(size_t, size_t); extern void __libc_free(void *);
void *malloc(size_t n) { if (inside) taken++; return __libc_malloc(n); }
void *calloc(size_t a, size_t b) { if (inside) taken++; return __libc_calloc(a, b); }
void free(void *p) { if (inside) taken++; __libc_free(p); }
static void counted(void) { inside = 1; gpu_state(); inside = 0; if (taken && write(2, "THE ALLOCATOR WAS ENTERED\n", 26) < 0) {} }
static int faulting; static void faults(void) { faulting = 1; static const char a[] = "[dm] GPU at crash: half\n"; if (write(2, a, sizeof a - 1) < 0) {} *(volatile int *)8 = 1; }
static int hook(void *a, int w, void *uc) { (void)a; (void)w; (void)uc; if (faulting) pthread_mutex_lock(&g_fmu); return 0; }   // as the dirty tracker's, which takes locks: the fault must not get here
static _Atomic int held; static int hold_err;
static void *holder(void *a) { (void)a; pthread_mutex_lock(&g_fmu); if (hold_err) flockfile(stderr); held = 1; for (;;) pause(); }
static void dumped(void) { fputs("THREADS\n", stderr); }
void crash_set_dump_hook(void (*fn)(void)); void dm_fault_hook_register(int (*fn)(void *, int, void *));
static int run(int n, char **v) {   // <state: ok, faults, none> <signal: abort, segv, top> [stderr: another thread holds it]
    crash_install(); crash_set_dump_hook(dumped); dm_fault_hook_register(hook); hold_err = n > 3;
    if (!strcmp(v[1], "ok")) { vka_gpu_state_setup(); crash_set_gpu_state(counted); } else if (!strcmp(v[1], "faults")) crash_set_gpu_state(faults);
    g_slot_i = 6; g_frame = 900; g_stat_ops = 7; g_done = 41; V.tl_queued = g_sent = 45; g_fence = 46; g_cb = (void *)1;
    uint64_t now = now_ns();
    for (uint64_t f = 41; f <= 45; f++) g_hrec[f % NHREC] = (vkcg_sub){f, 850 + f, 3, 10 * f, 2, 0, 1500000, f == 45 ? 0 : now - 2060000000ull};
    for (unsigned k = 0; k < 5; k++) { g_slot[k].fence = 41 + k; g_slot_ts[k] = 1; g_slot_parts[k] = 2; }
    g_slot[5].fence = 38; g_slot_ts[5] = 1; g_slot_parts[5] = 1;
    @WORK@
    pthread_t t; pthread_create(&t, 0, holder, 0); while (!held) usleep(1000);
    if (!strcmp(v[2], "abort")) abort();
    if (!strcmp(v[2], "top")) {   // a fault with 64 bytes of stack left above sp, and nothing readable above them
        char *m = mmap(0, 196608, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); if (m == MAP_FAILED || mprotect(m + 131072, 65536, PROT_NONE)) return 9;
        __asm__ volatile("mov x29, xzr\n mov sp, %0\n mov x1, xzr\n str xzr, [x1]" :: "r"(m + 131072 - 64) : "x1", "memory");
    }
    raise(SIGSEGV); return 9;
}
int main(int n, char **v) { volatile char deep[16384]; deep[0] = 0; return run(n, v) + deep[0]; }   // (the stack scan reads 4 KB up from sp)
'''
WORK = {   # the stuck submission's last part (slot 1, part 2): 3 draws, 1 dispatch; the one being recorded (slot 5, part 1): 1 draw
    'adreno': 'g_part_info[1][1] = (part_info){.draws = 3, .dispatches = 1, .copies = 4, .last_vs = 0xa1, .last_fs = 0xb1, .last_cs = 0xc1}; g_part_info[5][0] = (part_info){.ops0 = 5, .draws = 1, .last_vs = 0xa2, .last_fs = 0xb2};',
    'mali': 'g_part_info[1][1] = (m5b_part_t){.draws = 3, .dispatches = 1, .copies = 4, .last_vs = 0xa1, .last_fs = 0xb1, .last_cs = 0xc1}; g_cur_slot = 5; g_part_info[5][0] = (m5b_part_t){.draws = 1, .copies = 2, .last_vs = 0xa2, .last_fs = 0xb2};',
    's2': 'g_stat_ops = 0; g_slot_i = 2; vka_work_draw(1, 1, 0); g_stat_ops = 4; vka_work_draw(1, 1, 0); vka_work_draw(0xa1, 0xb1, 0); vka_work_dispatch(0xc1, 0); g_slot_i = 6; vka_work_draw(0xa2, 0xb2, 0); g_work[5].p.copies = 2;'}


def program(name):
    base, eng = ENGINES[name]
    dev, ex = text(eng + '/vka_dev.c'), text(eng + '/vka_exec.c')
    d = [re.search(r'^uint64_t %s\(void\) \{.*\}.*$' % f, dev, re.M).group(0) for f in ('vka_fence_queued', 'vka_done')]
    d.append(cut(dev, 'uint64_t vka_fence_reserved(void) {', '\n') if name == 's2' else re.search(r'^uint64_t vka_fence_last\(void\) \{.*\}.*$', dev, re.M).group(0))
    e = {'adreno': lambda: cut(ex, 'typedef struct { uint64_t ops0, draws', 'g_part_info[NSLOT][NCHUNK + 1];\n'),
         'mali': lambda: cut(ex, 'typedef struct {\n    uint64_t draws, dispatches, copies', 'g_cur_slot, g_cur_part;\n'),
         's2': lambda: cut(ex, 'static struct { uint64_t id, ops0; vkcg_part p; } g_work', 'if (ind) p->ind = ind; }\nvoid vka_work_dispatch') .rsplit('void vka_work_dispatch', 1)[0]
         + re.search(r'^void vka_work_dispatch.*$', ex, re.M).group(0) + '\n'}[name]()
    e += cut(ex, 'static void gpu_state_out(', 'crash_set_gpu_state(gpu_state); }\n')
    return (FIX.replace('@DEV@', '\n'.join(d)).replace('@EXEC@', e).replace('@WORK@', WORK[name])
            .replace('@NCHUNK@', re.search(r'NCHUNK = (\d+)', ex).group(1)))


@unittest.skipUnless(sys.platform.startswith('linux') and shutil.which(CC) and (ARM or shutil.which('qemu-aarch64')), 'Linux with an arm64 C compiler and qemu-aarch64')
class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        (d / 'game_profile.h').write_text('#define DM_GAME_PROGRAM_ID 1ull\n', encoding='utf-8')   # dm.h's dm_sdk_module reads it
        names = ('Elf64_Sym', 'Elf64_Dyn', 'Elf64_Rela')   # dm.h has its own; Android's sys/auxv.h does not bring the system's in
        (d / 'elf.h').write_text(''.join(f'#define {n} sys_{n}\n' for n in names) + '#include_next <elf.h>\n' + ''.join(f'#undef {n}\n' for n in names), encoding='utf-8')
        for name, (base, eng) in ENGINES.items():
            (d / (name + '.c')).write_text(program(name), encoding='utf-8')
            r = subprocess.run([CC, '-std=gnu11', '-O1', '-g', '-D_GNU_SOURCE', '-D__ANDROID__', '-w', '-I' + str(ROOT / base / 'host'), '-I' + str(ROOT / eng), '-I' + str(d),
                                str(d / (name + '.c')), str(ROOT / base / 'host/crash.c'), '-o', str(d / name), '-lpthread', '-ldl'], capture_output=True, text=True)
            assert not r.returncode, r.stderr[-6000:]

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def run_it(self, name, *a):
        exe = str(Path(self.tmp.name) / name)
        r = subprocess.run([exe, *a] if ARM else ['qemu-aarch64', '-L', '/usr/aarch64-linux-gnu', exe, *a], capture_output=True, text=True, errors='replace', timeout=60)
        self.assertNotEqual(r.returncode, 0)
        return r.stderr

    def whole(self, o):
        for s in ('[dm] crash first sig=', '[dm] CRASH sig=', '[dm] stack scan sp='):
            self.assertIn(s, o)
        self.assertEqual(o.count('THREADS\n'), 1, o)

    def test_an_abort_with_the_locks_held(self):
        for name in ENGINES:
            for sig in ('abort', 'segv'):
                with self.subTest(name, sig=sig):
                    o = self.run_it(name, 'ok', sig)
                    self.whole(o)
                    self.assertNotIn('ALLOCATOR', o)
                    g = [l for l in o.splitlines() if l.startswith('[dm] GPU at crash: ')]
                    self.assertEqual(len(g), 7, o)
                    self.assertIn('timeline done 41, queued 45, reserved 46; 4 handed over and not done; no GPU hang declared', g[0])
                    self.assertRegex(g[1], r'first not done, submission 42 \(frame 892, queue serial 3\): 420 draws, 2 clears / copies, 0 skipped, recorded in 1 ms, handed to the queue 2\d\d\d ms before$')
                    self.assertTrue(g[2].endswith('its last part of 2: 3 draws, 1 dispatches, 4 clears / copies; last draw vs 00000000000000a1 fs 00000000000000b1; last dispatch cs 00000000000000c1'), g[2])
                    self.assertIn('waiting submission 43 ', g[3])
                    self.assertRegex(g[5], r'last submission 45 .*, its submit had not returned$')
                    self.assertTrue(g[6].endswith('being recorded: frame 900 part 1, in a render pass of 1280 x 720; 1 draws, 0 dispatches, 2 clears / copies; last draw vs 00000000000000a2 fs 00000000000000b2'), g[6])
                    self.assertLess(o.index('[dm] bt:'), o.index('GPU at crash'))
                    self.assertLess(o.index('GPU at crash'), o.index('THREADS'))

    def test_the_report_when_reading_the_state_faults(self):
        for name in ('adreno', 's2'):
            for sig in ('abort', 'segv'):
                with self.subTest(name, sig=sig):
                    o = self.run_it(name, 'faults', sig)
                    self.whole(o)
                    self.assertIn('GPU at crash: half\n[dm] GPU at crash: reading it failed, the report goes on\n', o)
                    kinds = lambda s: [m.group(0) for l in s.splitlines() if 'GPU at crash' not in l and (m := re.match(r'\[dm\] [A-Za-z][a-z ]*[a-z]|THREADS', l))]
                    self.assertEqual(kinds(o), kinds(self.run_it(name, 'none', sig)), 'the same report')

    def test_a_stack_pointer_near_the_stacks_top(self):
        # the stack scan reads 4 KB up from sp: the Switch 2 one read it directly, and a second fault there ended the process without the threads' state
        for name in ENGINES:
            with self.subTest(name):
                o = self.run_it(name, 'ok', 'top')
                self.whole(o)
                self.assertRegex(o, r'0x100 bytes below sp:\n(\[dm\]   ( ?[0-9a-f]+){4}\n){8}\[dm\] stack scan sp=0x[0-9a-f]+:.*\n')
                self.assertEqual(o.count('[dm] CRASH sig='), 1)

    def test_stderr_held(self):
        o = self.run_it('adreno', 'ok', 'abort', 'stderr')
        self.assertIn('stderr held for 1 s, no dump', o)
        self.assertIn('GPU at crash: timeline done 41', o)


class Source(unittest.TestCase):
    def test_one_header(self):
        a = text(ENGINES['adreno'][1] + '/vka_crashgpu.h')
        for _, e in ENGINES.values(): self.assertEqual(text(e + '/vka_crashgpu.h'), a)

    def test_nothing_that_locks_or_takes_memory(self):
        head = text(ENGINES['adreno'][1] + '/vka_crashgpu.h')
        for name, (_, e) in ENGINES.items():
            code = cut(text(e + '/vka_exec.c'), 'static void gpu_state_out(', 'crash_set_gpu_state(gpu_state); }\n') + head[head.index('static inline'):]
            code = re.sub(r'"(?:\\.|[^"\\])*"', '""', re.sub(r'//[^\n]*', '', code))
            calls = set(re.findall(r'\b([a-z_]\w*)\s*\(', code)) - {'if', 'for', 'while', 'sizeof', 'void', 'out', 'do'}
            calls = {c for c in calls if not c.startswith('vkcg_')} - {'gpu_state', 'gpu_state_out', 'vka_gpu_state_setup', 'crash_set_gpu_state', 'write', 'now_ns', 'vka_rp_area', 'vka_done', 'vka_hung', 'vka_fence_queued'}
            self.assertEqual(calls, {'vka_fence_reserved'} if name == 's2' else {'vka_fence_last', 'vka_crumb_gpu_crash'}, name)
            dev = text(e + '/vka_dev.c')
            for f in ('vka_fence_reserved',) if name == 's2' else ('vka_fence_last', 'vka_hung'): self.assertNotIn('lock', re.search(r'^\w+ %s\(void\) \{.*\}' % f, dev, re.M).group(0))

    def test_every_engine_registers(self):
        for n in ENGINES: self.assertIn('vka_gpu_state_setup();', text(ENGINES[n][1] + '/vka_dev.c'))


if __name__ == '__main__': unittest.main()
