// DM_NVN_ACQ_SHARE (dm/gfx/nvn/nvn_acqshare.h): TMNT: Shredder's Revenge 1.0.9's frame begin and SetRenderTargets, as its code does them (main+0xfa970, 0xfaa70, 0xfd230), on two threads
// with a window that makes the acquire wait. Not shared, the loading thread reads the target the main thread cleared; shared, it reads its own
#include <stdio.h>
#include <time.h>
#include "../../gfx/nvn/nvn_acqshare.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static void ms(int n) { struct timespec t = {0, n * 1000000L}; nanosleep(&t, NULL); }

static nvn_acqshare g = NVN_ACQSHARE_INIT; static int g_win, g_share, g_next, g_waits;
static int g_frame = -1; static _Atomic int g_in; static const char *volatile g_bound;   // the game's frame index (GraphicsDevice+0x18) and its first binding
static pthread_mutex_t g_slot = PTHREAD_MUTEX_INITIALIZER;
static int acquire(void) {
    int i = g_share ? nvn_acqshare_take(&g, &g_win) : -1; if (i >= 0) return i;
    i = __atomic_fetch_add(&g_next, 1, __ATOMIC_RELAXED) % 2; int mine = g_share && nvn_acqshare_begin(&g, &g_win, i);
    g_in = 1; pthread_mutex_lock(&g_slot); ms(60); __atomic_fetch_add(&g_waits, 1, __ATOMIC_RELAXED); pthread_mutex_unlock(&g_slot);   // one slot a period
    if (mine) nvn_acqshare_end(&g);
    return i;
}
static void begin_frame(void) { if (__atomic_load_n(&g_frame, __ATOMIC_ACQUIRE) < 0) __atomic_store_n(&g_frame, acquire(), __ATOMIC_RELEASE); }
static int g_first;   // the loading thread comes first
static void *loader(void *a) {
    if (!g_first) { while (!g_in) ms(1); ms(10); }   // the main thread is inside its acquire
    g_bound = "movie"; begin_frame(); *(const char **)a = g_bound; return NULL;
}
static const char *run(int share) {
    const char *seen = "?"; pthread_t t; g_share = share; g_next = g_waits = 0; g_in = 0; g_frame = -1; g_bound = "screen";
    if (share) nvn_acqshare_present(&g, &g_win);
    pthread_create(&t, NULL, loader, &seen);
    if (g_first) { while (!g_in) ms(1); ms(10); }
    begin_frame(); g_bound = NULL;   // the main thread's present begins the next frame, then its draw binds the screen: SetRenderTarget(null)
    pthread_join(t, NULL); return seen;
}
int main(void) {
    CHECK(run(0) == NULL && g_waits == 2 && g_next == 2, "not shared: the loading thread should find its target cleared (the game's crash)");
    const char *s = run(1);
    CHECK(s && *s == 'm' && g_waits == 1 && g_next == 1 && g.hits == 1, "shared: seen %s, %d waits, %d turns, %u hits", s ? s : "null", g_waits, g_next, g.hits);
    g_first = 1;   // the other order works without sharing, and sharing must not break it
    for (int k = 0; k < 2; k++) { s = run(k); CHECK(s && *s == 'm' && g_waits == 2 && g.hits == 1, "loading thread first, share %d: seen %s, %d waits, %u hits", k, s ? s : "null", g_waits, g.hits); }
    g_first = 0;
    CHECK(!g.win, "the wait is still noted after it ended");
    int other; static nvn_acqshare n = NVN_ACQSHARE_INIT; CHECK(!nvn_acqshare_begin(&n, &g_win, 0), "shared before the first present");
    CHECK(nvn_acqshare_begin(&g, &g_win, 1) && nvn_acqshare_take(&g, &g_win) < 0, "a thread does not share its own wait");
    CHECK(!nvn_acqshare_begin(&g, &other, 0) && nvn_acqshare_take(&g, &other) < 0, "another window waits by itself");
    nvn_acqshare_end(&g);
    if (!fails) printf("PASS: a second acquire during the first's wait (nvn_acqshare.h)\n");
    return fails != 0;
}
