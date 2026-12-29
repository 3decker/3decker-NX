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

    def test_a_refused_end_is_made_by_the_replay_thread(self):
        for engine in ENGINES:
            with self.subTest(engine=engine):
                self.assertIn("if (!vka_enc_commit(commit_submit, &c, sizeof c)) { vka_enc_sync(); commit_submit(&c); }", self.read(engine, "vka_exec.c"))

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
