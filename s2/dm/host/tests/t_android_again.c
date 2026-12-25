// 3DECKER-NX: vka_again.h with a driver that fails and a clock of the test's own: calls without memory, waits without memory, Arm r40p0's -4 at a wait's timeout
#include <stdint.h>
#include <stdio.h>
static uint64_t g_t = 1000000000ull;
#define VKAG_NOW() g_t
#define VKAG_NAP(ns) (g_t += (ns))
#include "../../gfx/vk_android/vka_again.h"
static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define MS VKAG_MS
static int g_stop; static int stop(void) { return g_stop; }
typedef struct { int bad, n, code, then; } drv;   // the first `bad` calls answer code, the next ones `then`
static int call(void *a) { drv *d = a; return d->n++ < d->bad ? d->code : d->then; }
// Waits: the work ends at `end`; nomem calls fail at once; at a timeout the driver answers `tmo` (`early` ns before it); lost: -4 at that time
typedef struct { uint64_t end, lost, early; int nomem, n, tmo, reads; } wdrv;
static int wcall(void *a, uint64_t ns) {
    wdrv *d = a; if (d->n++ < d->nomem) return -1;
    uint64_t to = ns > UINT64_MAX - g_t ? UINT64_MAX : g_t + ns;
    if (d->lost && d->lost <= to && d->lost < d->end) { if (d->lost > g_t) g_t = d->lost; return -4; }
    if (d->end <= to) { if (d->end > g_t) g_t = d->end; return 0; }
    g_t = to - d->early; return d->tmo;
}
static int alive(void *a) { return ((wdrv *)a)->reads; }
int main(void) {
    int k, odd; _Atomic uint64_t f = 0; uint64_t t0;
    drv a = {0, 0, -2, 0}; CHECK(vkag_again(call, &a, &f, stop, &k) == 0 && a.n == 1 && !k, "a call that works is made once");
    drv b = {3, 0, -2, 0}; t0 = g_t; CHECK(vkag_again(call, &b, &f, stop, &k) == 0 && k == 3 && g_t - t0 == 14 * MS && !f, "memory after three tries");
    drv c = {1, 0, -4, 0}; CHECK(vkag_again(call, &c, &f, stop, &k) == -4 && c.n == 1, "another error is final");
    drv d = {99, 0, -1, 0}; t0 = g_t; CHECK(vkag_again(call, &d, &f, stop, &k) == -1 && d.n == 6 && g_t - t0 == 62 * MS && f, "five more tries in 62 ms");
    drv e = {99, 0, -1, 0}; t0 = g_t; CHECK(vkag_again(call, &e, &f, stop, &k) == -1 && e.n == 1 && g_t == t0, "then one try");
    g_t += 1000 * MS; drv h = {1, 0, -1, 0}; CHECK(vkag_again(call, &h, &f, stop, &k) == 0 && !f, "tries again a second later");
    drv l = {2, 0, -1, -4}; CHECK(vkag_again(call, &l, &f, stop, &k) == -4, "lost at a later try");
    g_stop = 1; drv s = {99, 0, -1, 0}; CHECK(vkag_again(call, &s, &f, stop, &k) == -1 && s.n == 1, "no call on a device declared lost"); g_stop = 0; f = 0;

    wdrv w = {.end = g_t + 700 * MS, .tmo = -4, .reads = 1};   // r40p0: a frame of 700 ms, waited for in steps of 500
    CHECK(vkag_wait(wcall, alive, &w, 500 * MS, stop, &k, &odd) == VKAG_TIMEOUT && odd, "-4 at the timeout's end, the counter reads: a timeout");
    CHECK(vkag_wait(wcall, alive, &w, 500 * MS, stop, &k, &odd) == 0 && !odd, "and the next wait ends with the frame");
    wdrv q = {.end = g_t + 700 * MS, .tmo = -4, .reads = 1, .early = 3 * MS}; CHECK(vkag_wait(wcall, alive, &q, 500 * MS, stop, &k, &odd) == VKAG_TIMEOUT, "3 ms early");
    wdrv g = {.end = g_t + 700 * MS, .tmo = -4}; CHECK(vkag_wait(wcall, alive, &g, 500 * MS, stop, &k, &odd) == -4, "the counter does not read: lost");
    wdrv m = {.end = g_t + 700 * MS, .tmo = 2, .lost = g_t + 100 * MS, .reads = 1}; CHECK(vkag_wait(wcall, alive, &m, 500 * MS, stop, &k, &odd) == -4, "lost before the timeout");
    CHECK(vkag_wait(wcall, alive, &m, 500 * MS, stop, &k, &odd) == -4, "and at once after it");
    wdrv n = {.end = g_t + 700 * MS, .tmo = 2, .reads = 1}; CHECK(vkag_wait(wcall, alive, &n, 500 * MS, stop, &k, &odd) == 2 && !odd && n.n == 1, "a driver that says timeout");
    wdrv z = {.end = g_t + 700 * MS, .tmo = -4, .reads = 1}; CHECK(vkag_wait(wcall, alive, &z, 0, stop, &k, &odd) == -4, "a look without waiting is left as it is");
    wdrv x = {.end = g_t + 700 * MS, .tmo = -4}; CHECK(vkag_wait(wcall, NULL, &x, 500 * MS, stop, &k, &odd) == -4, "a fence wait's -4 stays");

    wdrv o = {.end = g_t + 100 * MS, .tmo = 2, .nomem = 4, .reads = 1}; t0 = g_t;
    CHECK(vkag_wait(wcall, alive, &o, 500 * MS, stop, &k, &odd) == 0 && k == 4 && g_t - t0 == 100 * MS, "a wait without memory goes on");
    wdrv p = {.end = UINT64_MAX, .tmo = 2, .nomem = 1 << 30, .reads = 1}; t0 = g_t;
    CHECK(vkag_wait(wcall, alive, &p, 500 * MS, stop, &k, &odd) == 2 && g_t - t0 == 500 * MS, "never memory: a timeout at the wait's end (%.1f ms)", (double)(g_t - t0) / 1e6);
    p.n = 0; t0 = g_t; CHECK(vkag_wait(wcall, alive, &p, UINT64_MAX, stop, &k, &odd) == -1 && g_t - t0 <= 1005 * MS, "without an end: a second");
    p.n = 0; CHECK(vkag_wait(wcall, alive, &p, 0, stop, &k, &odd) == 2 && p.n == 1, "a look without memory: not yet");
    wdrv r = {.end = g_t + 700 * MS, .tmo = -4, .nomem = 2, .reads = 1}; CHECK(vkag_wait(wcall, alive, &r, 500 * MS, stop, &k, &odd) == 2 && odd, "both in one wait");
    printf("t_android_again: %s\n", fails ? "FAILED" : "ok"); return fails != 0;
}
