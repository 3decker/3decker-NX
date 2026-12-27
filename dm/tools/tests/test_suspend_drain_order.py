"""Leaving or pausing a game while the replay waits for a pipeline: mtl_drain (vka_exec.c) must end, and leave the pipeline threads paused.

mtl_drain and the pause (vka_pso.c) are the host's own code, for the three replays; the threads around them are small models of the ones named beside them.
3DECKER-NX: after Peanuts #3987 tests/test_suspend_drain_order.py (GPL-3.0), without the compile gate.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
ENGINES = {"dm": "dm/gfx/vk_android", "mali": "dm/gfx/vk_android_mali", "s2": "s2/dm/gfx/vk_android"}

HARNESS = r'''
#define _GNU_SOURCE
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
static void ms(int n) { usleep((unsigned)n * 1000); }
#define FAIL(why) do { fprintf(stderr, "%s\n", why); _exit(2); } while (0)
static void *hung(void *a) { (void)a; ms(5000); FAIL("mtl_drain did not return: the replay waits for a pipeline whose thread is paused"); return NULL; }

PAUSE

/* what mtl_drain calls, in the order it calls it */
static _Atomic int g_draining, g_saved, g_fence, g_done;
static void vka_pso_save(int force) { if (force && !atomic_load(&g_draining)) atomic_store(&g_saved, 1); }
static void mtl_present_flush(void) {}
static void mtl_finish(void) { atomic_store(&g_draining, 1); while (atomic_load(&g_done) < atomic_load(&g_fence)) usleep(1000); }
static int vka_ok(void) { return 1; }
static int vka_queue_idle(void) { return 1; }
static inline void vka_sup_report(void) {}

DRAIN

/* a pipeline another thread makes, and the replay's wait for it (vka_pso.c busy_wait) */
static _Atomic int g_built, g_replay_waits, g_lane_busy, g_lane_go, g_passed;
static void *replay_waits(void *a) { (void)a; vka_pso_pause(0); atomic_store(&g_replay_waits, 1); while (!atomic_load(&g_built)) usleep(1000); atomic_fetch_add(&g_done, 1); return NULL; }
static void *ui(void *a) { (void)a; mtl_drain(); return NULL; }
/* the job is still queued behind the one the lane is making */
static void *lane(void *a) {
    (void)a; pause_point(); atomic_store(&g_lane_busy, 1); while (!atomic_load(&g_lane_go)) usleep(1000);
    pause_point(); atomic_store(&g_built, 1); return NULL;
}
/* submissions the game made before it was left, which begin once the drain is under way */
static void *replay_queued(void *a) { (void)a; while (!atomic_load(&g_draining)) usleep(1000); for (int i = 0; i < 2; i++) { vka_pso_pause(0); ms(5); atomic_fetch_add(&g_done, 1); } return NULL; }
static void *paused_thread(void *a) { (void)a; pause_point(); atomic_store(&g_passed, 1); return NULL; }

int main(int argc, char **argv) {
    int is_lane = argc > 1 && !strcmp(argv[1], "lane");
    pthread_t w, job, replay, u, p; pthread_create(&w, NULL, hung, NULL);
    atomic_store(&g_fence, is_lane ? 1 : 2);
    if (is_lane) {
        pthread_create(&job, NULL, lane, NULL); while (!atomic_load(&g_lane_busy)) ms(1);
        pthread_create(&replay, NULL, replay_waits, NULL); while (!atomic_load(&g_replay_waits)) ms(1);
        pthread_create(&u, NULL, ui, NULL); while (!atomic_load(&g_draining)) ms(1);
        atomic_store(&g_lane_go, 1);
    } else { pthread_create(&replay, NULL, replay_queued, NULL); pthread_create(&u, NULL, ui, NULL); }
    pthread_join(u, NULL); pthread_join(replay, NULL); if (is_lane) pthread_join(job, NULL);
    if (!atomic_load(&g_saved)) FAIL("the pipeline cache was not saved before the drain");
    if (!atomic_load(&g_pso_paused)) FAIL("the pipeline threads are not paused after the drain");
    pthread_create(&p, NULL, paused_thread, NULL); ms(150);
    if (atomic_load(&g_passed)) FAIL("a pipeline thread went on while the app was in the background");
    vka_pso_pause(0); pthread_join(p, NULL);   /* the resume */
    return 0;
}
'''


def line(text, start):
    at = text.index("\n" + start) + 1
    return text[at:text.index("\n", at) + 1]


@unittest.skipUnless(shutil.which("cc"), "no C compiler")
class SuspendDrainOrder(unittest.TestCase):
    def run_all(self, which):
        for name, d in ENGINES.items():
            with self.subTest(engine=name), tempfile.TemporaryDirectory() as tmp:
                pso = (ROOT / d / "vka_pso.c").read_text(encoding="utf-8")
                exe_c = (ROOT / d / "vka_exec.c").read_text(encoding="utf-8")
                src = HARNESS.replace("PAUSE\n", "".join(line(pso, s) for s in (
                    "static _Atomic int g_pso_paused;", "void vka_pso_pause(", "static void pause_point("))).replace("DRAIN\n", line(exe_c, "void mtl_drain("))
                c, exe = Path(tmp) / "drain.c", Path(tmp) / "drain.exe"
                c.write_text(src, encoding="utf-8")
                r = subprocess.run(["cc", "-std=gnu11", "-O1", str(c), "-o", str(exe), "-pthread"], capture_output=True, text=True)
                self.assertEqual(0, r.returncode, r.stderr)
                r = subprocess.run([str(exe), which], capture_output=True, text=True, timeout=60)
                self.assertEqual(0, r.returncode, r.stderr)

    def test_a_job_still_queued_is_made_before_the_pause(self):
        self.run_all("lane")

    def test_submissions_still_queued_do_not_lift_the_pause(self):
        self.run_all("queued")


if __name__ == "__main__":
    unittest.main()
