"""3DECKER-NX: on Android a frame of the game is counted once, however many images the screen gets for it.

DM_KEYS `f<frame>` steps, DM_REC and DM_DETCLOCK follow dm_guest_frame (hle_os.c). The game's present ticks it beside the log's `[nvn] frame` count (hle_nvn.c dump_frame);
the present thread (vka_present.c) ticked it again for every frame it showed, so a script pressed at half its frame number and the fixed clock ran at twice its step. The
Switch 1 engine had the same fault (GitHub issue #2462). The engine's own dump_frame, dm_guest_frame_tick and present_main run together here, with stand-ins for what is
around them."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import hostcc  # the POSIX calls a Windows C library lacks

DM = Path(__file__).resolve().parents[2]


def cut(name, first, function=None):
    """The engine's text from `first` through the end of `function` (the function that starts at `first` when none is given)"""
    s = (DM / name).read_text(encoding='utf-8').replace('\r\n', '\n')
    i = s.index('\n' + first) + 1
    return s[i:s.index('\n}\n', s.index(function or first, i)) + 3]


PRE = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#define assert(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define LOG(...) ((void)0)
#define LOGQ(...) ((void)0)
static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
// hle_os.c
static void crash_watch_frame(void) {}
static void dm_guest_clock_advanced(void) {}
static int dm_sdk_ounce(void) { return 1; }
'''

NVN = r'''
// hle_nvn.c: the per-call counts are off, as in a player's run
enum { NVN_NFUNC = 1, DM_MEM_CAP_DEFAULT_GB = 0 };
static struct { _Atomic uint64_t cnt; } nvn_slot[NVN_NFUNC]; static const char *nvn_names[NVN_NFUNC] = {"nvnQueuePresentTexture"};
static uint64_t g_frame, g_prev[NVN_NFUNC]; static FILE *g_tsv;
static int nvn_counting(void) { return 0; }
static void cs_dump(void) {}
static void calls_total(void) {}
static void dm_cheats_present(void) {}
static int64_t plat_footprint_bytes(void) { return -1; }
void mtl_mem_stat(unsigned long long a, unsigned long long b) {}
'''

PRESENT = r'''
// vka_present.c: a present queue the game's thread fills; generated: the images frame generation adds before each frame of the game
enum { PQ = 8, PRING = 512, VKA_FG_MAX = 3 };
typedef struct { int unused; } vka_img;
typedef struct { uint64_t serial; struct { int format, width, height; } d; } tex_t;
typedef struct { tex_t t; vka_img *window, *src; double period, hold; int has_crop, crop[4], fit_w, fit_h, first; uint64_t ticket, fence; } pq_item;
static pthread_mutex_t g_pmu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t g_pcv = PTHREAD_COND_INITIALIZER;
static uint64_t g_win_gen, g_win_ack, g_pq_read, g_pq_fill, g_pq_done; static pq_item g_pq[PQ];
static struct { uint64_t n, ns; } g_filled[PRING];
static struct { int display_timing; } V = {1};
static int g_surf = 1, g_gen_drop, g_detached, g_fg_on, generated, shown_images, shown_frames, audio_frames;
#define VKA_ENV(name, dflt) (dflt)
#define pthread_setname_np(...) ((void)0)
static void vka_fp_host(const char *n) {}
static void vka_perf_thread(int nice) {}
static void window_take(void) {}
static void order_watch(void) {}
static int present_order(uint64_t f) { return 0; }
static int vka_fg_frame(vka_img *w, uint64_t s, const int *c, double p, uint64_t f, int fmt, vka_img **gen, double *hold, double *out, double t, vka_img **snap) {
    static vka_img im; for (int i = 0; i < generated; i++) gen[i] = &im; return generated; }
static int present_one(pq_item *it, int gen) { shown_images++; if (!gen) shown_frames++; return 1; }
static void vka_tex_drop(vka_img *i) {}
static int nvn_game_fps(void) { return 60; }
static void audio_sync_frame(int fps) { audio_frames++; }
static void pres_note(uint64_t tk, double t) {}
'''

MAIN = r'''
static void play(int frames) {   // the game's thread: each present counts the frame (dump_frame), then hands it to the present thread, which shows it
    for (int i = 0; i < frames; i++) {
        dump_frame();
        pthread_mutex_lock(&g_pmu);
        uint64_t tk = ++g_pq_fill; g_pq[(tk - 1) % PQ] = (pq_item){.ticket = tk, .period = 1 / 60.0};
        pthread_cond_broadcast(&g_pcv);
        while (g_pq_done < tk) pthread_cond_wait(&g_pcv, &g_pmu);
        pthread_mutex_unlock(&g_pmu);
    }
}
int main(void) {
    enum { STEP = 16666667 };
    setenv("DM_DETCLOCK", "16666667", 1);
    pthread_t th; assert(!pthread_create(&th, NULL, present_main, NULL));
    play(1);   // the first present starts the fixed clock
    uint64_t t0 = guest_ns();
    play(120);
    assert(shown_frames == 121 && shown_images == 121 && audio_frames == 121);
    printf("%llu frames, %llu steps\n", (unsigned long long)dm_guest_frame(), (unsigned long long)((guest_ns() - t0) / STEP));
    generated = 1;   // frame generation: two images on the screen for each frame of the game
    play(120);
    assert(shown_frames == 241 && shown_images == 361 && audio_frames == 241);
    printf("%llu frames, %llu steps\n", (unsigned long long)dm_guest_frame(), (unsigned long long)((guest_ns() - t0) / STEP));
    return 0;
}
'''


class PresentFrameCount(unittest.TestCase):
    def test_a_shown_frame_counts_once(self):
        cc = shutil.which('cc') or shutil.which('clang')
        if not cc:
            self.skipTest('needs a C compiler')
        code = (PRE + cut('host/hle_os.c', 'static _Atomic uint64_t g_gfrozen', 'void dm_guest_frame_tick(void) {')
                + NVN + cut('gfx/nvn/hle_nvn.c', 'static void dump_frame(void) {')
                + PRESENT + cut('gfx/vk_android/vka_present.c', 'static void *present_main(void *arg) {') + MAIN)
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / 't.c', Path(tmp) / 't.exe'
            src.write_text(code, encoding='utf-8', newline='')
            build = hostcc.run([cc, '-std=gnu11', '-O1', '-Wall', '-Werror', '-Wno-format', '-Wno-unused-function', '-Wno-unused-variable',
                                '-Wno-unused-but-set-variable', '-pthread', str(src), '-o', str(exe)], capture_output=True, text=True, encoding='utf-8', errors='replace')
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(run.stdout.splitlines(), ['121 frames, 120 steps', '241 frames, 240 steps'])


if __name__ == '__main__':
    unittest.main()
