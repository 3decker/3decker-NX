"""DM_VK_COMMIT_ASYNC: the end of a submission made by the encoder thread (vka_enc.c vka_enc_commit / vka_enc_open / vka_enc_settle, vka_exec.c commit_submit).

What uses the queue without going through the encoder must first wait for those ends. The three functions are taken from vka_enc.c and run against a ring made of one slow thread."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

GFX = Path(__file__).resolve().parents[2]
ENGINES = ("dm/gfx/vk_android", "dm/gfx/vk_android_mali", "s2/dm/gfx/vk_android")

PRELUDE = r'''
#define _GNU_SOURCE
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/syscall.h>
#define gettid() ((int)syscall(SYS_gettid))
typedef void *VkCommandBuffer;
#define VK_NULL_HANDLE NULL
#define VKA_ENV(n, d) (d)
int vka_gp_active;
static int vka_nan_on(void) { return 0; }
static int vka_texstats_on(void) { return 0; }
static _Atomic int g_enc_tid, g_rec_tid; int vka_rec_tid(void) { return g_rec_tid; }
static _Atomic(VkCommandBuffer) g_ecb;
static struct { void (*fn)(const void *); char a[16]; } q[64]; static _Atomic unsigned q_w, q_r;
static int vka_enc_call(void (*fn)(const void *), const void *a, size_t n) { if (!g_ecb) return 0; q[q_w % 64].fn = fn; memcpy(q[q_w % 64].a, a, n); q_w++; return 1; }
#define enc_push(fn, a, n, id) vka_enc_call(fn, a, n)
static void flush_pub(void) {}
void vka_enc_settle(void);
static _Atomic int in_enc;
static void *enc(void *u) { (void)u; g_enc_tid = gettid(); for (;;) { while (q_r == q_w) usleep(50); usleep(3000); q[q_r % 64].fn(q[q_r % 64].a); q_r++; } return NULL; }
static void wait_tail(uint64_t w) { while ((int)(q_r - (unsigned)w) < 0) usleep(50); }
#define g_ph q_w
void vka_enc_sync(void) { wait_tail(q_w); }
'''
MAIN = r'''
static _Atomic int made, calls; static void call(const void *a) { (void)a; calls++; }
static void end(const void *a) { int v; memcpy(&v, a, sizeof v); assert(made == v - 1); vka_enc_settle(); made = v; }   // on the encoder thread: at once, not a wait for itself
static void *other(void *u) { (void)u; vka_enc_settle(); assert(made == 3); return NULL; }   // a third thread
int main(void) {
    pthread_t t, o; g_rec_tid = gettid(); pthread_create(&t, NULL, enc, NULL);
    int cb; assert(!vka_enc_commit(end, &cb, sizeof cb));   // nothing deferred: the caller makes the end itself
    assert(!vka_enc_open(&cb)); vka_enc_settle();
    g_ecb = &cb; int v = 1; assert(vka_enc_commit(end, &v, sizeof v) && !g_ecb);
    assert(vka_enc_open(&cb) && g_ecb == &cb);             // the start of the next one follows it through the ring
    v = 2; assert(vka_enc_commit(end, &v, sizeof v)); g_ecb = &cb; for (int i = 0; i < 8; i++) vka_enc_call(call, "", 1);
    vka_enc_settle(); assert(made == 2 && calls < 8); g_ecb = NULL;   // (only the ends: the calls recorded since are not waited for)
    assert(!vka_enc_open(&cb) && !g_ecb);                  // all made: the start is the replay thread's own
    g_ecb = &cb; v = 3; assert(vka_enc_commit(end, &v, sizeof v)); pthread_create(&o, NULL, other, NULL); pthread_join(o, NULL);
    return 0;
}
'''

# What vcap_cb_run and the commit's fallback need besides (vka_capture.c, vka_exec.c): a queue that only takes a batch once every end handed over is made
QUEUE = r'''
#include <stdio.h>
#include <stdlib.h>
#define LOG(...) fprintf(stderr, __VA_ARGS__)
typedef void *VkFence; typedef int VkResult; typedef struct { int s; } VkFenceCreateInfo; typedef struct { int s, a, b; } VkMemoryBarrier; typedef struct { int s, commandBufferCount; VkCommandBuffer *pCommandBuffers; } VkSubmitInfo;
#define sType s
#define srcAccessMask a
#define dstAccessMask b
enum { VK_STRUCTURE_TYPE_MEMORY_BARRIER, VK_ACCESS_MEMORY_WRITE_BIT, VK_ACCESS_HOST_READ_BIT, VK_STRUCTURE_TYPE_FENCE_CREATE_INFO, VK_STRUCTURE_TYPE_SUBMIT_INFO, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_HOST_BIT, VK_TRUE, VK_ERROR_DEVICE_LOST = -4 };
static struct { pthread_mutex_t qmu; void *dev, *q; } V = {PTHREAD_MUTEX_INITIALIZER}; static pthread_mutex_t g_omu = PTHREAD_MUTEX_INITIALIZER;
static int want, made, taken; static int vka_hung(void) { return 0; } static void vka_barrier(VkCommandBuffer c) { (void)c; }
static void barrier_(VkCommandBuffer c, int a, int b, int d, int n, const VkMemoryBarrier *m, int e, void *f, int g, void *h) { (void)c; (void)a; (void)b; (void)d; (void)n; (void)m; (void)e; (void)f; (void)g; (void)h; }
static VkResult end_(VkCommandBuffer c) { (void)c; return 0; } static VkResult mkf(void *d, const VkFenceCreateInfo *i, void *a, VkFence *f) { (void)d; (void)i; (void)a; *f = f; return 0; }
static VkResult submit_(void *q_, int n, const VkSubmitInfo *s, VkFence f) { (void)q_; (void)n; (void)s; (void)f; if (made != want) { LOG("submitted before %d of the ends\n", want - made); exit(3); } taken++; return 0; }
static VkResult waitf(void *d, int n, const VkFence *f, int a, uint64_t t) { (void)d; (void)n; (void)f; (void)a; (void)t; return 0; } static void rmf(void *d, VkFence f, void *a) { (void)d; (void)f; (void)a; }
static struct { __typeof__(&barrier_) vkCmdPipelineBarrier; __typeof__(&end_) vkEndCommandBuffer; __typeof__(&mkf) vkCreateFence; __typeof__(&submit_) vkQueueSubmit; __typeof__(&waitf) vkWaitForFences; __typeof__(&rmf) vkDestroyFence; }
    vk = {barrier_, end_, mkf, submit_, waitf, rmf};
typedef struct { int v; } commit_arg;
static void commit_submit(const void *a) { commit_arg c; memcpy(&c, a, sizeof c); pthread_mutex_lock(&V.qmu); if (made != c.v - 1) { LOG("end %d made after end %d\n", c.v, made); exit(4); } made = c.v; pthread_mutex_unlock(&V.qmu); }
'''
QUEUE_MAIN = r'''
int main(void) {
    pthread_t t; g_rec_tid = gettid(); pthread_create(&t, NULL, enc, NULL); int cb;
    for (int i = 1; i <= 3; i++) { g_ecb = &cb; want = i; commit(i); assert(!g_ecb); }
    pthread_mutex_lock(&g_omu); assert(vcap_cb_run(&cb) && taken == 1);   // a capture's copy: behind the three ends the encoder still held
    g_ecb = &cb; want = 4; commit(4); g_ecb = NULL; want = 5; commit(5);  // the encoder off at the commit: the end is made all the same, at once and in its order
    if (made != 5) { LOG("the submission's end was lost\n"); return 5; }
    return 0;
}
'''
# Every direct vkQueueSubmit of the engines, by file, and why it needs no vka_enc_settle() of its own (DM_VK_COMMIT_ASYNC). A new one is a failure here until it is looked at
PRESENT = "present thread: the worker settled before vka_present_fill"
START = "a test or measurement of its own buffers, before the game's work or beside it"
IDLE = "after vka_queue_idle, which settles"
SPARSE = "under the queue's lock, and the switch is off with sparse images"
SETUP = "only gives the chain's own images their layout"
SETTLED = "settles itself"
AGAIN = "the ordered submit (vka_submit_again): on the encoder in its turn, or after vka_enc_stop / vka_enc_sync"
COMMON = {"lsfg/lsfg_chain.c": (1, SETUP), "vka_again.h": (1, AGAIN), "vka_capture.c": (1, SETTLED), "vka_dev.c": (1, START), "vka_mem.c": (1, START), "vka_present.c": (1, PRESENT), "vka_sparse.c": (1, SPARSE)}
SITES = {
    "dm/gfx/vk_android": {**COMMON, "vka_framegen.c": (3, PRESENT), "vka_tex.c": (2, IDLE)},
    "dm/gfx/vk_android_mali": {**COMMON, "vka_framegen.c": (3, PRESENT), "vka_tex.c": (2, IDLE), "vka_ahb_alias.h": (1, START), "vka_astc_gpu.c": (4, START), "vka_bc_gpu.c": (2, START), "vka_selftest.c": (2, START)},
    "s2/dm/gfx/vk_android": {**COMMON, "vka_framegen.c": (2, PRESENT), "lsfg_hexagon.inc": (1, PRESENT), "vka_fsr4_fg.c": (1, PRESENT), "vka_tex.c": (1, IDLE), "vka_memu.c": (1, START)},
}


def body(text: str, head: str) -> str:
    text = text[text.index(head):]
    return text[:text.index("\n}\n")]


class CommitAsync(unittest.TestCase):
    def read(self, engine: str, name: str) -> str:
        return (GFX / engine / name).read_text(encoding="utf-8")

    def test_handed_over_and_settled(self):
        cc = shutil.which("cc")
        if not cc or not Path("/proc/self").exists():
            self.skipTest("needs a C compiler on Linux")
        for engine in ENGINES:
            text = self.read(engine, "vka_enc.c")
            text = text.replace("static int enc_push(void (*fn)(const void *), const void *arg, size_t n, uint32_t id);\n", "")
            code = text[text.index("static _Atomic uint32_t g_cm_n, g_cm_done;"):text.index("// Before vkEndCommandBuffer, a submit, or any other use of the command buffer")]
            with self.subTest(engine=engine), tempfile.TemporaryDirectory() as tmp:
                src, exe = Path(tmp) / "t.c", Path(tmp) / "t"
                src.write_text(PRELUDE + code + MAIN, encoding="utf-8")
                build = subprocess.run([cc, "-std=gnu11", "-O1", "-pthread", str(src), "-o", str(exe)], capture_output=True, text=True)
                self.assertEqual(0, build.returncode, build.stderr)
                run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
                self.assertEqual(0, run.returncode, run.stderr)

    def test_a_capture_and_a_refused_end(self):
        # vcap_cb_run went to the queue ahead of submissions the encoder still held; an end the encoder does not take was lost, and its fence never signalled
        cc = shutil.which("cc")
        if not cc or not Path("/proc/self").exists():
            self.skipTest("needs a C compiler on Linux")
        for engine in ENGINES:
            text = self.read(engine, "vka_enc.c").replace("static int enc_push(void (*fn)(const void *), const void *arg, size_t n, uint32_t id);\n", "")
            code = text[text.index("static _Atomic uint32_t g_cm_n, g_cm_done;"):text.index("// Before vkEndCommandBuffer, a submit, or any other use of the command buffer")]
            line = re.search(r"\n( *(?:if \(!)?vka_enc_commit\(commit_submit, .*)\n", self.read(engine, "vka_exec.c"))[1]
            run_ = body(self.read(engine, "vka_capture.c"), "int vcap_cb_run(VkCommandBuffer cb) {") + "\n}\n"
            with self.subTest(engine=engine), tempfile.TemporaryDirectory() as tmp:
                src, exe = Path(tmp) / "t.c", Path(tmp) / "t"
                src.write_text(PRELUDE + QUEUE + code + run_ + "static void commit(int v) { commit_arg c = {v};\n" + line + "\n}\n" + QUEUE_MAIN, encoding="utf-8")
                build = subprocess.run([cc, "-std=gnu11", "-O1", "-pthread", str(src), "-o", str(exe)], capture_output=True, text=True)
                self.assertEqual(0, build.returncode, build.stderr)
                run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
                self.assertEqual(0, run.returncode, run.stderr)

    def test_a_refused_end_is_made_by_the_replay_thread(self):
        for engine in ENGINES:
            with self.subTest(engine=engine):
                self.assertIn("if (!vka_enc_commit(commit_submit, &c, sizeof c)) { vka_enc_sync(); commit_submit(&c); }", self.read(engine, "vka_exec.c"))

    def test_every_direct_submit_is_known(self):
        for engine in ENGINES:
            found = {}
            for f in sorted((GFX / engine).rglob("*")):
                if f.suffix in (".c", ".h", ".inc") and f.name != "vka_guest.c":   # (vka_guest.c: a guest Vulkan game's own device, without this replay)
                    n = len(re.findall(r"\bvk\.vkQueueSubmit2?(?:KHR)?\(", f.read_text(encoding="utf-8", errors="replace")))
                    if n:
                        found[f.relative_to(GFX / engine).as_posix()] = n
            with self.subTest(engine=engine):
                self.assertEqual({k: v[0] for k, v in SITES[engine].items()}, found, "a direct vkQueueSubmit was added or removed: does it need vka_enc_settle()?")
                for name in (k for k, v in SITES[engine].items() if v[1] == SETTLED):
                    b = body(self.read(engine, name), "int vcap_cb_run(VkCommandBuffer cb) {")
                    self.assertIn("vka_enc_settle();", b)
                    self.assertLess(b.index("vka_enc_settle();"), b.index("pthread_mutex_lock(&V.qmu)"))   # (never with the lock held: the ends take it)

    def test_the_queue_is_used_after_them(self):
        for engine in ENGINES:
            worker, dev, rec = (self.read(engine, f) for f in ("vka_worker.c", "vka_dev.c", "vka_exec.c"))
            with self.subTest(engine=engine):
                for call in ("vka_present_fill(j.ticket", "vka_rp_queue_forget(j.serial)", "vka_rp_prog_forget((const prog_t *)"):
                    before = worker[:worker.index(call)]
                    self.assertGreater(before.rindex("vka_enc_settle();"), before.rindex("qs_force_all("), call)
                for head, use in (("int vka_queue_idle(void) {", "vka_fence_queued()"), ("uint64_t vka_gate_add(", "pthread_mutex_lock(&g_gmu)"),
                                  ("void vka_up_flush(void) {", "pthread_mutex_lock(&V.qmu)")):   # an upload batch: not ahead of a submission whose draws read what it writes over
                    b = body(dev, head)
                    self.assertLess(b.index("vka_enc_settle();"), b.index(use), head)
                if engine.startswith("s2/"):
                    self.assertRegex(rec, r"cpu_effects:\n(?:.*\n){4}\s*vka_enc_settle\(\);.*\n\s*if \(signal\) vka_fence_cpu\(")
                else:
                    self.assertRegex(rec, r"if \(!g_cb\) \{ vka_enc_settle\(\);")

    def test_off_by_default_and_never_with_sparse_images(self):
        for engine in ENGINES:
            with self.subTest(engine=engine):
                cond = body(self.read(engine, "vka_exec.c"), "static int commit_async(uint64_t signal) {")
                self.assertRegex(cond, r'VKA_ENV\("DM_VK_COMMIT_ASYNC", 0\) && signal && ')
                for term in ("vka_enc_on()", "vka_worker_on()", "!vka_gp_active", "!vks_any()"):
                    self.assertIn(term, cond)

    def test_a_gpu_profile_starts_on_a_begun_buffer(self):
        # vka_gp_sub_begin writes its first query into the command buffer itself: its reset and begin must not still wait in the ring
        for engine in ENGINES:
            with self.subTest(engine=engine):
                self.assertIn('VKA_ENV("DM_VK_GPUPROF", 0) > 0', body(self.read(engine, "vka_enc.c"), "int vka_enc_open("))

    def test_the_ends_are_made_after_a_lost_device_too(self):
        # The Switch 2 encoder drops the calls waiting in its ring once the device is lost: not a submission's end (its effects would never run) nor its mark (vka_enc_settle would never return)
        enc, rec = (self.read("s2/dm/gfx/vk_android", f) for f in ("vka_enc.c", "vka_exec.c"))
        self.assertIn("if (r->id != E_WRAP && (!vka_hung() || r->id == E_END)) {", enc)
        commit = body(enc, "int vka_enc_commit(")
        self.assertIn("enc_push(fn, arg, n, E_END)", commit)
        self.assertIn('enc_push(commit_made, "", 1, E_END)', commit)
        self.assertNotIn("vka_hung()", body(enc, "static int enc_push(void (*fn)(const void *), const void *arg, size_t n, uint32_t id) {"))
        end = body(rec, "static void commit_submit(const void *a) {")
        self.assertRegex(end, r"if \(vka_hung\(\) \|\| .*\{ vka_fence_cpu\(c\.signal, c\.ops, c\.n, post_run\); return; \}")


if __name__ == "__main__":
    unittest.main()
