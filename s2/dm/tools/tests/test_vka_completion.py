"""Android replay: a fence ends with its own commit, after that commit's effects, whatever other queues wait for."""
from pathlib import Path
import subprocess
import tempfile
import unittest


VK = Path(__file__).resolve().parents[2] / "gfx/vk_android"


class CompletionOrder(unittest.TestCase):
    def test_overlapping_fence_waits(self):
        worker = (VK / "vka_worker.c").read_text()
        dev = (VK / "vka_dev.c").read_text()

        def part(src, first, end):
            a = src.index(first)
            return src[a:src.index(end, a)]

        code = r"""
#define _GNU_SOURCE
#include <assert.h>
#include <sched.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>
#define vka_qtrace(...) ((void)0)
#define vka_gate_cpu_wait(f) ((void)0)
#define vka_hung() 0
#define vka_tick_done() 1
#define VKA_ENVF(name, def) (def)
#define VKA_ENV(name, def) set_live
static int set_live = 1;
#define VLOGQ(...) ((void)0)
#define VRED(...) ((void)0)
typedef struct { const char *dli_fname, *dli_sname; void *dli_fbase; } Dl_info;   // (dlfcn.h: not on Windows)
#define dladdr(p,i) ((void)(p), (void)(i))
typedef int VkEvent;
enum { NGATE = 1, VKA_WAIT_ALL = 1, VKA_WAIT_SYNC, VKA_WAIT_ACQ };
static int g_qs_on = 1;
static _Atomic int g_gate_hold;
static uint64_t now = 1;
static uint64_t now_ns(void) { return now; }
"""
        code += r"""
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t g_cv = PTHREAD_COND_INITIALIZER;
static _Thread_local int t_worker; static _Atomic uint64_t g_cpu_want; static _Atomic int g_cpu_nwait __attribute__((unused)); static int g_kick;
"""
        code += worker[worker.index('uint64_t vka_worker_cpu_blocked('):worker.index('static void qs_step(')]
        code += part(dev, "typedef struct { volatile uint32_t *w; uint32_t mode, value; uint64_t g,", "static VkSemaphore g_gate_sem") + "\n" + part(dev, "static int gate_pred(", "\n") + "\n"
        code += 'static int opened, kept;\nstatic void gate_open_locked(int why) { opened = why; kept = g_gate[g_gate_out % NGATE].kept; g_gate_out++; }\n'
        code += part(dev, "static void gate_poll_locked(void) {", "\n}\n") + "\n}\n"
        code += r"""
static void *brief_wait(void *which) {
    int how = *(int *)which;
    int was = vka_worker_cpu_wait(17, how);
    assert(vka_worker_cpu_blocked() == (how == VKA_WAIT_ALL ? 17 : 0));
    assert(vka_worker_cpu_blocked_gate() == (how == VKA_WAIT_SYNC ? 16 : 17));
    vka_worker_cpu_wait_end(was);
    return NULL;
}
static void *acquire(void *p) {
    _Atomic int *stage = p;
    int was = vka_worker_cpu_wait(12, VKA_WAIT_ACQ);
    atomic_store(stage, 1);
    while (atomic_load(stage) != 2) sched_yield();
    assert(vka_worker_cpu_blocked_gate() == 12 && !vka_worker_cpu_blocked());
    vka_worker_cpu_wait_end(was);
    return NULL;
}
int main(void) {
    for (int how = VKA_WAIT_ALL; how <= VKA_WAIT_ACQ; how++) {
        uint32_t word = 0;
        g_gate[0] = (gate_t){.fence = 10, .w = &word, .value = 1};
        g_gate_in = 1; g_gate_out = 0;
        int was = vka_worker_cpu_wait(10, VKA_WAIT_SYNC);
        pthread_t t;
        assert(!pthread_create(&t, NULL, brief_wait, &how));
        assert(!pthread_join(t, NULL));
        // The larger wait ended. SyncWait(10) alone must not open its own gate.
        gate_poll_locked(); now += 3000000; gate_poll_locked();
        assert(!g_gate_out && !vka_worker_cpu_blocked() && vka_worker_cpu_blocked_gate() == 9);
        assert(g_gate[0].kept);   // counted: the rule before would have opened it
        word = 1; gate_poll_locked(); assert(g_gate_out == 1 && !opened && kept);
        vka_worker_cpu_wait_end(was);
        assert(!vka_worker_cpu_blocked_gate() && !vka_worker_cpu_blocked());
    }
    // DM_VK_CPU_WAIT_LIVE=0: the ended wait goes on counting until the last one leaves, as before
    for (set_live = 0; set_live < 2; set_live++) {
        uint32_t word = 0; int how = VKA_WAIT_ALL;
        g_gate[0] = (gate_t){.fence = 10, .w = &word, .value = 1, .park = 200000000};
        g_gate_in = 1; g_gate_out = 0;
        int was = vka_worker_cpu_wait(10, VKA_WAIT_SYNC);
        int a = vka_worker_cpu_blocked_gate(); assert(a == 9);
        pthread_t t;
        if (set_live) { assert(!pthread_create(&t, NULL, brief_wait, &how)); assert(!pthread_join(t, NULL)); }
        else { cpu_wait w = {.fence = 17, .all = 17, .gate = 17}; pthread_mutex_lock(&g_mu); w.next = g_waits; g_waits = &w; cpu_wait_max_locked(); g_waits = w.next; cpu_wait_max_locked(); pthread_mutex_unlock(&g_mu); }
        gate_poll_locked(); now += 3000000; gate_poll_locked();
        assert(set_live ? !g_gate_out : g_gate_out == 1 && opened == 1 && !kept);
        if (set_live) { now += 250000000; gate_poll_locked(); assert(g_gate_out == 1 && opened == 2 && kept); }   // its time still ends it
        vka_worker_cpu_wait_end(was);
        assert(!vka_worker_cpu_blocked_gate() && !vka_worker_cpu_blocked_gate_old());
    }
    set_live = 1;
    // The oldest waiter can leave first. Its park release must disappear
    // while the acquire still holds the larger gate threshold.
    _Atomic int stage = 0; pthread_t t;
    int was = vka_worker_cpu_wait(7, VKA_WAIT_ALL);
    assert(!pthread_create(&t, NULL, acquire, &stage));
    while (!atomic_load(&stage)) sched_yield();
    assert(vka_worker_cpu_blocked() == 7 && vka_worker_cpu_blocked_gate() == 12);
    vka_worker_cpu_wait_end(was);
    atomic_store(&stage, 2);
    assert(!pthread_join(t, NULL));
    assert(!vka_worker_cpu_blocked_gate() && !vka_worker_cpu_blocked());
}
"""
        self.run_fixture(code)

    def test_each_commit(self):
        dev = (VK / "vka_dev.c").read_text()

        def part(first, end):
            a = dev.index(first)
            return dev[a:dev.index(end, a)]

        code = r"""
#define LATE_MAX_NS 1000000000ull
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
enum { VKA_WAIT_ALL = 1, VKA_WAIT_SYNC, VKA_WAIT_ACQ };
static int last, hung;
static struct { uint64_t tl_queued; pthread_mutex_t qmu; } V = {.qmu = PTHREAD_MUTEX_INITIALIZER};
#define VKA_ENV(key, def) last
#define vka_late_check(v) ((void)0)
#define vka_hung() hung
static int vka_worker_cpu_wait(uint64_t f, int how) { return 0; }
enum { QT_CPU_WAIT = 12 };
#define vka_qtrace(...) ((void)0)
static void vka_worker_cpu_wait_end(int was) {}
#define VLOG(...) logged++
static int logged;
// Measure the deadlines requested by wait_done. A descheduled test process can
// take arbitrarily long to return from even a single 100 ms timed wait.
static uint64_t now;
static uint64_t ns(void) { return now; }
static int test_clock(clockid_t clock, struct timespec *t) {
    assert(clock == CLOCK_REALTIME);
    t->tv_sec = now / 1000000000; t->tv_nsec = now % 1000000000; return 0;
}
static int test_wait(pthread_cond_t *, pthread_mutex_t *, const struct timespec *);
"""
        code += part("enum { POST_RING =", "uint64_t vka_fence_last(")
        code += "#define clock_gettime test_clock\n#define pthread_cond_timedwait test_wait\n"
        code += part("void vka_tick_post(", "extern _Thread_local void *vka_cw_site;")
        code += "#undef pthread_cond_timedwait\n#undef clock_gettime\n"
        code += part("void vka_after(", "// ---------- Gates")
        # Complete exactly the requested value, as on a successful timeline wait.
        code += "static void step(void) { pthread_mutex_lock(&g_fmu);\n    assert(g_post[(g_tick + 1) % POST_RING].tick == g_tick + 1);\n"
        code += part("uint64_t done = g_tick, sub = done + 1;", "uint64_t v = 0;")
        code += "uint64_t v = want;\n"
        code += part("if (vka_hung()) v = sub;", "\n    }\n    return NULL;")
        code += r"""
}
static int writes, seen;
static void effect(void *data, int n) { assert(!data); writes += n; }
static void observe(void *data) { seen = writes; }
static pthread_t th;
static struct replay { uint64_t fence, record, submit, complete; } replay;
static void *finish(void *data) { vka_fence_cpu(*(uint64_t *)data, NULL, 1, effect); return NULL; }
static int test_wait(pthread_cond_t *cv, pthread_mutex_t *mu, const struct timespec *dl) {
    assert(cv == &g_fcv && mu == &g_fmu);
    uint64_t until = (uint64_t)dl->tv_sec * 1000000000 + dl->tv_nsec;
    assert(until > now); now = until;
    if (!replay.complete) return ETIMEDOUT;
    if (now >= replay.record) vka_recording_fence = replay.fence;
    if (now >= replay.submit) vka_recording_fence = 0;
    if (now < replay.complete) return ETIMEDOUT;
    // Complete on a separate thread. It needs g_fmu and must wake this waiter.
    now = replay.complete; replay.complete = 0;
    assert(!pthread_create(&th, NULL, finish, &replay.fence));
    while (!vka_fence_ended(replay.fence)) assert(!pthread_cond_wait(cv, mu));
    return 0;
}
int main(void) {
    for (int mode = 0; mode <= 1; mode++) for (int at = 0; at <= 1; at++) {
        uint64_t t = V.tl_queued = g_submitted = g_tick = at ? POST_RING - 2 : 0, f = g_done = g_sent = at ? POST_RING - 3 : 0;
        memset(g_ended, 0, sizeof g_ended); memset(g_handed, 0, sizeof g_handed); writes = seen = 0; last = mode;
        // Queue A's submission (fence 1) is cut at a wait; B's (fence 2) runs meanwhile; then A's rest, and fence 3
        vka_tick_post(t + 1, 0, NULL, 1, effect); vka_tick_post(t + 2, f + 2, NULL, 10, effect);
        vka_after(f + 1, observe, NULL);
        assert(vka_fence_queued() == f);
        if (!mode) { step(); assert(writes == 1 && vka_tick_done() == t + 1 && !vka_fence_ended(f + 1)); }   // the part's effects land before its fence ends
        step(); assert(writes == 11 && vka_tick_done() == t + 2);
        assert(vka_fence_ended(f + 2) && !vka_fence_ended(f + 1) && vka_done() == f && !seen);           // B is done, A is not, nothing A holds is let go
        assert(wait_done(f + 2, 1000, VKA_WAIT_SYNC) && !wait_done(f + 2, 1000, VKA_WAIT_ALL) && !wait_done(f + 1, 1000, VKA_WAIT_ACQ));
        vka_tick_post(t + 3, f + 1, NULL, 100, effect); assert(vka_fence_queued() == f + 2);
        step(); assert(vka_done() == f + 2 && seen == 111 && wait_done(f + 2, 0, VKA_WAIT_ALL));
        vka_fence_cpu(f + 3, NULL, 1000, effect); assert(vka_done() == f + 3 && writes == 1111);              // without the GPU
        // After a hang every post is drained in order
        V.tl_queued = t + 3; vka_tick_post(++V.tl_queued, f + 5, NULL, 1, effect); hung = 1;
        vka_fence_cpu(f + 4, NULL, 1, effect); assert(V.tl_queued == t + 5 && writes == 1111);
        step(); assert(vka_done() == f + 5 && writes == 1113 && vka_tick_done() == t + 5); hung = 0;
        for (int i = 0; i < POST_RING; i++) assert(!g_post[i].tick);
    }
    // A game's limit of 0.3 s counts from when the GPU has the work: recorded for 0.7 s, ended 0.2 s after that
    uint64_t f = vka_done() + 1, t = ns();
    vka_recording_fence = f - 1; replay = (struct replay){f, t + 300000000, t + 700000000, t + 900000000};
    assert(wait_done(f, 300000000, VKA_WAIT_SYNC) && logged == 1); t = ns() - t; assert(t > 850000000 && t < 1500000000); pthread_join(th, NULL);
    // Parked, or behind the one being recorded: the limit stands. So do a poll's, and a wait of ours for everything
    for (int k = 0; k < 4; k++) {
        vka_recording_fence = k == 1 ? f + 2 : k ? f + 1 : 0; t = ns();
        uint64_t limit = k == 2 ? 200000000 : 300000000;
        assert(!wait_done(f + 1, limit, k == 3 ? VKA_WAIT_ALL : VKA_WAIT_SYNC)); t = ns() - t; assert(t == limit);
    }
    assert(logged == 1);
    // The driver has fence b whole while the older a, parked before, is recorded: b is timed by the GPU alone
    uint64_t a = vka_done() + 1, b = a + 1;
    vka_tick_post(++V.tl_queued, b, NULL, 1, effect); vka_recording_fence = a; t = ns();
    assert(vka_fence_queued() < b && !wait_done(b, 300000000, VKA_WAIT_SYNC)); t = ns() - t; assert(t == 300000000);
    vka_recording_fence = 0; step(); assert(vka_fence_ended(b) && !vka_fence_ended(a) && logged == 1);
    // A replay that never gets done with one submission: the wait ends with the game's own answer (after a minute; here a second)
    vka_recording_fence = b + 1; t = ns(); assert(!wait_done(b + 1, 300000000, VKA_WAIT_SYNC) && logged == 2); t = ns() - t; assert(t > 1000000000 && t < 2000000000);
    // One that gets on, slowly: waited for, however long it takes in all
    f = b + 3; vka_recording_fence = f - 1; t = ns();
    replay = (struct replay){f, t + 800000000, t + 1600000000, t + 1600000000};
    assert(wait_done(f, 300000000, VKA_WAIT_SYNC)); t = ns() - t; assert(t > 1500000000 && t < 2500000000); pthread_join(th, NULL);
}
"""
        self.run_fixture(code)

    def test_replayed_sync_and_loss_after_submit(self):
        exe = (VK / "vka_exec.c").read_text()
        a = exe.index("case OP_FENCE_SYNC: {"); sync = exe[a:exe.index("case OP_RENDER_COND:", a)]
        a = exe.index("cpu_effects:"); lost = exe[a:exe.index("\n}", a)]
        self.run_fixture(r"""
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef struct { uint32_t magic, fenced; uint64_t fence; } sync_t;
enum { OP_FENCE_SYNC = 1 };
#define nvn_sync_replayed(s, reserved, f) do { if (!(reserved)) { (s)->fence = (f); (s)->fenced = 1; } } while (0)   // (nvn_syncrec.h)
static uint64_t g_cur_fence, g_last_tick, posted; static int g_cb, cpu;
static uint64_t vka_fence_last(void) { return 20; }
static void abandon_recording(void) {}
static void post_run(void *p, int n) {}
static void vka_tick_post(uint64_t t, uint64_t f, void *p, int n, void (*fn)(void *, int)) { assert(f == 11 && fn == post_run); posted = t; }
static void vka_fence_cpu(uint64_t f, void *p, int n, void (*fn)(void *, int)) { cpu++; }
static void replay(sync_t *s) { const void *a = &s; switch (OP_FENCE_SYNC) { """ + sync + r""" } }
static uint64_t loss(void) { uint64_t fence = 11, ends = 11; void *ops = 0; int n = 0; goto cpu_effects;
""" + lost + r"""
}
int main(void) {
    sync_t s = {0, 1, 11}; g_cur_fence = 10; replay(&s); assert(s.fence == 11);    // submission 11 fenced it while 10 was still to be replayed
    s.fenced = 0; replay(&s); assert(!s.fenced);                                   // made anew by the game meanwhile
    g_cur_fence = 0; replay(&s); assert(s.fenced && s.fence == 21);                // inline: the fence to come
    g_last_tick = 7; assert(loss() == 11 && posted == 7 && !cpu);                  // submitted, then the device was lost: tick 7 is posted
    g_last_tick = 0; assert(loss() == 11 && cpu == 1);
}
""")

    def test_failed_replay_stops_before_later_parts(self):
        dev = (VK / "vka_dev.c").read_text()
        exe = (VK / "vka_exec.c").read_text()
        present = (VK / "vka_present.c").read_text()

        def part(first, end):
            start = exe.index(first)
            return exe[start:exe.index(end, start)]

        code = r"""
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef int VkResult, VkCommandBuffer, VkSemaphore, VkPipelineStageFlags;
enum { VK_NULL_HANDLE, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_ERROR_DEVICE_LOST = -4 };
static int hung, end_error, submit_error, ended, submitted, cpu, posted, recovered, retired, g_cb;
static _Atomic int g_device_lost;
static uint64_t g_last_tick;
#define vka_hung() hung
#define vka_done() 6
#define VRED(...) ((void)0)
#define vka_qtrace(...) ((void)0)
static void hang_declare(uint64_t want, uint64_t at, double s, const char *why) {
    assert(at == 6 && want == 7 && !hung);
    hung = 1;
}
static VkResult end(int cb) { assert(cb && !hung); ended++; return end_error; }
static struct { VkResult (*vkEndCommandBuffer)(int); } vk = {end};
static struct { void (*write)(int, int, int, uint32_t); } qf;
enum { VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, g_qp };
#define cal_submit(...) ((void)0)
#define vka_gate_sem() 1
static VkResult submit(int cb, uint64_t *tick, uint64_t gate) {
    assert(cb && !hung && gate == 9);
    submitted++;
    if (!submit_error && tick) *tick = 12;
    return submit_error;
}
#define vka_submit(cb, tick, n, sem, val, stage, bin) submit(cb, tick, *(val))
#define vka_submit_gate submit
#define vka_gate_unsignalled(g) 0
"""
        code += dev[dev.index("void vka_device_lost("):dev.index("static _Atomic int g_fault_reported;")]
        code += part("static int g_part_moves;", "typedef struct { int kind; uint32_t mode,")
        code += part("typedef struct { VkCommandBuffer cb; uint32_t q;", "static void part_begin(")
        # Stop at the first access to the swapchain.
        start = present.index("static int present_one(")
        code += "typedef int pq_item; static int g_surf = 1, g_detached;\n"
        code += present[start:present.index("    { static int rw =", start)] + "    return 1;\n}\n"
        code += r"""
#define NSLOT 1
#define NHREC 1
static struct { uint64_t sub_ns; } g_hrec[1];
static struct { uint64_t fence, tick; int sent; } g_slot[1];
static int g_slot_i = 1, g_slot_ts[1], g_slot_started[1], g_cal_on[1], g_cal_sig[1], g_t_cm_sub, g_sub_t0;
#define now_ns() 1
static int grid, g_mlfg_recorded, mlfg;
#define VKA_MLFG 1
#define vka_mlfg_commit(t) (assert(mlfg == -1), mlfg = (t))
#define vka_grid_enabled 1
#define vka_grid_commit(f) (grid = (f))
#define vka_nan_on() 0
#define vka_texstats_on() 0
#define vka_nan_commit(f) ((void)0)
#define vka_scratch_retire(f) (retired++)
#define vka_memu_retire(f) ((void)0)
#define vka_fence_recover(f, g, ...) (assert(!hung && (f) == ends && (g) == 9), recovered++, 13)
#define abandon_recording() (g_cb = 0)
#define vka_tick_post(t,f,...) (assert((t) == 12 && (f) == ends), posted++)
#define vka_fence_cpu(f,...) (assert(hung && (f) == ends), cpu++)
static uint64_t commit(uint64_t ends) {
    uint64_t fence = 7, tc1 = 0; unsigned ks = 0;
    g_gate_next = 9; g_last_tick = 0; g_cb = 1; g_mlfg_recorded = 1; mlfg = -1;
""" + part("    if (vka_hung()) goto cpu_effects;", "    unsigned k = (g_slot_i") + part(
            "    int moves = part_moves_take();", "    g_rec_ns +=") + part(
            "    uint64_t gt = gate_take();", "    if (atomic_load_explicit(&g_synclog") + r"""
    return fence;
""" + part("cpu_effects:", "uint64_t mtl_last_fence(") + r"""
static part_arg split_part(void) {
    unsigned k = 0, part = 1, ts = 0, next = 2;
    enum { QPS = 8 };
    g_cb = 1; g_gate_next = 9;
""" + part("    part_arg pe =", "    if (ts) { g_part_draws") + r"""
    assert(!pb.moves && !g_part_moves);
    return pe;
}
int main(void) {
    const int errors[] = {0, -1, -2, VK_ERROR_DEVICE_LOST};
    for (int move = 0; move <= 1; move++) for (int final = 0; final <= 1; final++)
    for (int split = 1; split >= 0; split--) for (int submit = 0; submit <= 1; submit++)
    for (unsigned i = 0; i < sizeof errors / sizeof *errors; i++) {
        int error = errors[i], stop = error && (move || error == VK_ERROR_DEVICE_LOST);
        hung = g_device_lost = ended = submitted = cpu = posted = recovered = retired = 0;
        grid = -1; g_slot_ts[0] = g_sub_t0 = 1;
        g_slot_started[0] = g_hrec[0].sub_ns = g_slot[0].sent = 0;
        end_error = submit ? 0 : error;
        submit_error = submit ? error : 0;
        if (move) { vka_rp_image_move(); vka_rp_image_move(); }
        part_arg later = {0};
        if (split) {
            part_arg pa = split_part();
            later = split_part();   // already recorded before the encoder sees pa
            assert(pa.moves == move && !later.moves);
            part_submit(&pa);
        } else assert(commit(final ? 7 : 0) == 7);
        assert(!g_part_moves && ended == 1 && submitted == !end_error);
        assert(hung == stop && g_device_lost == (error == VK_ERROR_DEVICE_LOST));
        assert(cpu == (!split && stop) && posted == (!split && !error));
        assert(recovered == (!split && error && !stop) && retired == posted + recovered);
        assert(g_slot_started[0] == posted && g_hrec[0].sub_ns == posted);
        assert(g_slot[0].sent == retired && grid == (retired ? (error ? 0 : 7) : -1));
        if (retired) assert(g_slot[0].tick == (error ? 13 : 12));
        if (!split) assert(!g_mlfg_recorded && mlfg == (error ? 0 : 12));
        assert(present_one(NULL, 0) == !stop);
        if (stop) {
            part_submit(&later);
            if (split) assert(commit(7) == 7 && cpu == 1 && !posted && !retired);
            assert(ended == 1 && submitted == !end_error);
        } else if (split) {
            end_error = submit ? 0 : -1; submit_error = -1;
            part_submit(&later);
            assert(ended == 2 && !hung);
            assert(commit(7) == 7 && !hung && recovered == 1 && !posted && retired == 1);
        }
    }
}
"""
        self.run_fixture(code)

    def test_recover(self):
        dev = (VK / "vka_dev.c").read_text()
        start = dev.index("uint64_t vka_fence_recover(")
        code = r"""
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define VK_NULL_HANDLE 0
typedef int VkResult;
static int lost, error, submits, posts, stops, effects;
static uint64_t next = 6, dependency;
static int vka_hung(void) { return lost; }
static uint64_t vka_done(void) { return 1; }
static uint64_t tick_lost(void) { assert(lost); return ++next; }
static VkResult vka_submit_gate(int cb, uint64_t *tick, uint64_t gate) {
    assert(!cb && !lost);
    submits++;
    dependency=gate;
    if (error == -4) lost=1;
    *tick = error ? 0 : ++next;
    return error;
}
static void hang_declare(uint64_t want, uint64_t at, double s, const char *why) {
    assert(want==3 && at==1 && error && !lost);
    stops++;
    lost=1;
}
static void effect(void *p, int n) { effects++; }
static void vka_tick_post(uint64_t tick, uint64_t fence, void *ops, int n, void (*run)(void *, int)) {
    assert(tick==next && ops==&effects && n==2 && run==effect);
    posts++;
}
"""
        code += dev[start:dev.index("\n}", start)+2]
        code += r"""
int main(void) {
    assert(vka_fence_recover(2,9,&effects,2,effect)==7 && submits==1 && posts==1 && dependency==9);
    assert(vka_fence_recover(0,0,&effects,2,effect)==8 && submits==2 && posts==2);   // the part before a wait: a tick, no fence
    error=-1;
    assert(vka_fence_recover(3,0,&effects,2,effect)==9 && submits==3 && posts==3 && lost && stops==1);
    assert(vka_fence_recover(4,0,&effects,2,effect)==10 && submits==3 && posts==4 && stops==1);
    lost=0; error=-4;
    assert(vka_fence_recover(5,0,&effects,2,effect)==11 && submits==4 && posts==5 && lost && stops==1 && !effects);
}
"""
        self.run_fixture(code)

    def test_objects_freed_after_their_fence(self):
        """vka_retire, with the frees on the completion thread and on their own: never before the object's fence, in the order let go, and none lost when the
        switch changes; on their own thread a slow free holds neither the next fence nor the caller."""
        dev = (VK / "vka_dev.c").read_text()

        def part(first, end):
            a = dev.index(first)
            return dev[a:dev.index(end, a)]

        code = r"""
#include <assert.h>
#include <stddef.h>
#include <string.h>
#include <unistd.h>
#include <stdio.h>
static _Atomic int on, slow_us, logs;
#define VKRP_ON() on
#define VKRP_LOG(own, n, ms, big, slow, most) (assert((n) && (most) <= (n) && (big) <= (ms) + 0.001), logs++)
#include "vka_reap.h"
static uint64_t g_done; static pthread_mutex_t g_fmu = PTHREAD_MUTEX_INITIALIZER; static after_rec *g_after;
"""
        code += part("void vka_after(", "// ---------- Gates")
        code += "static void complete(uint64_t f) { pthread_mutex_lock(&g_fmu); __atomic_store_n(&g_done, f, __ATOMIC_RELEASE);\n"
        code += part("after_rec *run = NULL, **pp = &g_after;", "pthread_cond_broadcast(&g_fcv);") + "pthread_mutex_unlock(&g_fmu);\n    vkrp_run(run); }\n"
        code += r"""
enum { N = 4000 };
static struct obj { uint64_t fence; int at, freed; pthread_t by; } o[N];
static _Atomic int nfreed; static int works;
static void drop(void *p) {
    struct obj *b = p; assert(__atomic_load_n(&g_done, __ATOMIC_ACQUIRE) >= b->fence);   // the GPU is through with it
    if (slow_us) usleep((useconds_t)slow_us);
    static _Atomic int order; assert(!b->freed); b->freed = 1; b->by = pthread_self(); b->at = atomic_fetch_add(&order, 1) % N; nfreed++;
}
static void work(void *p) { assert(pthread_equal(pthread_self(), *(pthread_t *)p)); works++; }
static void settle(int n) { for (int i = 0; nfreed < n; i++) { assert(i < 5000); usleep(1000); } }
int main(void) {
    pthread_t me = pthread_self();
    for (int mode = 0; mode <= 2; mode++) {   // 2: the switch flips while objects are queued
        memset(o, 0, sizeof o); nfreed = works = 0; g_done = 0; on = mode > 0; uint64_t f = 0;
        for (int i = 0; i < N; i++) {
            if (i % 10 == 0) f++;
            if (mode == 2 && i % 97 == 0) on = !on;
            o[i].fence = f + (i % 10 == 9); vka_retire(o[i].fence, drop, &o[i]);   // the last of ten: still used by the next submission
            if (i % 10 == 9) { vka_after(f, work, &me); assert(!o[i].freed && !o[i - 1].freed); complete(f); assert(works == i / 10 + 1 && !o[i].freed); }
        }
        assert(!o[N - 1].freed); complete(f + 1); settle(N);
        for (int i = 0; i < N; i++) { assert(o[i].freed); if (mode < 2) assert(!!pthread_equal(o[i].by, me) == !mode); }
        // one submission's objects go in the order they were let go
        for (int i = 1; i < N; i++) if (o[i].fence == o[i - 1].fence) assert(o[i].at > o[i - 1].at);
    }
    // a slow free on its own thread: the next fence and an object already done do not wait for it, and keep their order
    memset(o, 0, sizeof o); nfreed = 0; g_done = 0; on = 1; slow_us = 100000;
    o[0].fence = 1; o[1].fence = 1; vka_retire(1, drop, &o[0]);
    uint64_t t0 = vkrp_ns(); complete(1); vka_retire(1, drop, &o[1]); on = 0; o[2].fence = 1; vka_retire(1, drop, &o[2]); complete(2);
    assert(vkrp_ns() - t0 < 80000000ull && g_done == 2);
    settle(3); assert(o[0].at == 0 && o[1].at == 1 && o[2].at == 2);
    // the line comes once a minute has passed
    vkrp_stat s = {0}; vkrp_note(&s, 0, 3, 1, 5000001); assert(!logs && s.slow == 1); vkrp_note(&s, 0, 1, 60000000001ull, 60000000002ull); assert(logs == 1 && !s.n);
}
"""
        self.run_fixture(code)

    def run_fixture(self, code):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "completion"
            subprocess.run(["cc", "-std=gnu11", "-Werror", "-pthread",
                            "-fsanitize=address,undefined", "-I", VK, "-x", "c", "-", "-o", exe],
                           input=code, text=True, check=True)
            subprocess.run([exe], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
