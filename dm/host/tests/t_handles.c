// The numbers of closed kernel handles (handle_table.h). Without an argument DM_HANDLE_GENERATIONS is off: a slot used again has its old number, and every close succeeds, as before.
// With "generations" it is on: a closed handle names nothing, neither for a wait, a signal nor a close, whatever took its slot, and a slot runs out of numbers before one repeats.
#include "../dm.h"
#include <assert.h>
#include <unistd.h>
#include "../hle_thread.c"

static uint32_t call(int num, uint64_t a, uint64_t b, uint64_t c, uint64_t d) { uint64_t r[128] = {a, b, c, d}; assert(svc_thread(num, r)); return (uint32_t)r[0]; }
static int ready(uint32_t h) { uint32_t hs[1] = {h}; return !call(0x18, 0, (uint64_t)(uintptr_t)hs, 1, 0); }
static uint32_t session = 0xd0000, ended;   // the service sessions' side (hle_sf.c has its own test)
int dm_sf_close_handle(uint32_t h) { if (!handle_generations()) return 0; if (h == session && !ended) { ended++; return 1; } return h == session ? -1 : 0; }
static uint32_t w2, r2, w3, r3;
static void *swap(void *p) {   // once the main thread waits for r2: its handle is closed, and a new event takes the slot and is signalled
    (void)p; for (int seen = 0; !seen; usleep(1000)) { pthread_mutex_lock(&G); for (thr_t *t = g_wait; t; t = t->next) seen |= t->wkind == 4; pthread_mutex_unlock(&G); }
    call(0x16, r2, 0, 0, 0); r3 = hle_new_event(&w3); call(0x11, w3, 0, 0, 0); return NULL;
}
int main(int argc, char **argv) {
    int on = argc > 1; if (on) setenv("DM_HANDLE_GENERATIONS", "1", 1); else unsetenv("DM_HANDLE_GENERATIONS");
    alarm(60);
    assert(svc_thread_main_init() == 0x1001);
    uint32_t w0, r0 = hle_new_event(&w0), w1, r1;
    assert(r0 == 0x1002 && w0 == 0x1003);   // the first numbers are the same either way
    assert(!call(0x16, r0, 0, 0, 0) && !call(0x16, w0, 0, 0, 0));
    r1 = hle_new_event(&w1);
    assert((r1 == r0) == !on && (w1 == w0) == !on && (r1 & 0x7fff) == r0 && (w1 & 0x7fff) == w0);
    if (on) {
        assert(call(0x11, w0, 0, 0, 0) == R_BAD_HANDLE && call(0x12, r0, 0, 0, 0) == R_BAD_HANDLE);
        assert(!ready(r1));   // the stale signal did not reach it
        uint32_t hs[1] = {r0}; assert(call(0x18, 0, (uint64_t)(uintptr_t)hs, 1, 0) == R_BAD_HANDLE);
        assert(!hle_dup_readable_handle(r0));
        assert(call(0x16, r0, 0, 0, 0) == R_BAD_HANDLE && call(0x16, w0, 0, 0, 0) == R_BAD_HANDLE);   // a second close takes nothing away
        assert(!call(0x11, w1, 0, 0, 0) && ready(r1) && !call(0x12, r1, 0, 0, 0));
        assert(call(0x16, r1, 0, 0, 0) == 0 && call(0x16, r1, 0, 0, 0) == R_BAD_HANDLE && !call(0x16, w1, 0, 0, 0));
    } else {
        assert(!call(0x11, w0, 0, 0, 0) && ready(r1));   // the old number is the new event's
        assert(!call(0x16, r0, 0, 0, 0) && !call(0x16, r0, 0, 0, 0) && !call(0x16, w1, 0, 0, 0));
    }
    // What never was a handle here keeps its success: a placeholder SVC leaves the address it was asked about, and a pseudo handle
    assert(!call(0x16, 0x12345000, 0, 0, 0) && !call(0x16, 0, 0, 0, 0) && !call(0x16, H_CUR_THREAD, 0, 0, 0) && !call(0x16, r1 | WAITERS_BIT, 0, 0, 0));
    assert(!call(0x16, session, 0, 0, 0) && ended == (uint32_t)on);   // a service session ends through CloseHandle, once
    assert(call(0x16, session, 0, 0, 0) == (on ? R_BAD_HANDLE : 0));

    // A thread's handle, closed before it ran, and the event that takes its slot
    static uint8_t stk[4096] __attribute__((aligned(16)));
    uint64_t r[128] = {0, (uint64_t)(uintptr_t)stk, 0, (uint64_t)(uintptr_t)(stk + 4096), 44, 2}; assert(svc_thread(0x08, r) && !r[0]);
    uint32_t th = (uint32_t)r[1]; assert((th & 0x7fff) == 0x1002 && !call(0x16, th, 0, 0, 0));
    uint32_t e = hle_new_event(NULL); assert((e & 0x7fff) == 0x1002 && (e == th) == !on);
    assert(call(0x0D, th, 44, 0, 0) == R_BAD_HANDLE);   // never an event's
    assert(!call(0x16, e, 0, 0, 0));

    // A wait under way is not ended by the event that took its closed handle's slot
    r2 = hle_new_event(&w2); pthread_t pt; uint32_t hs[1] = {r2};
    assert(!pthread_create(&pt, NULL, swap, NULL));
    uint32_t res = call(0x18, 0, (uint64_t)(uintptr_t)hs, 1, 300000000); pthread_join(pt, NULL);
    assert((r3 & 0x7fff) == (r2 & 0x7fff) && (!on || res == R_TIMEOUT));
    call(0x16, w2, 0, 0, 0); call(0x16, r3, 0, 0, 0); call(0x16, w3, 0, 0, 0);

    // Every number of a slot is used once, bits 30 and 31 stay free, and then the next slot is taken
    if (on) {
        uint32_t last = r3, h = 0; int n = 0;
        for (;; n++) { h = hle_new_event(NULL); assert(h && !(h >> 30)); if ((h & 0x7fff) != 0x1002) break; assert(h > last); last = h; assert(!call(0x16, h, 0, 0, 0)); }
        assert(n > 32000 && (h & 0x7fff) == 0x1003 && last + H_GENERATION >= 1u << 30);
        assert(call(0x16, 0x1002, 0, 0, 0) == R_BAD_HANDLE && !call(0x16, h, 0, 0, 0));
    }
    printf("t_handles%s: ok\n", on ? " generations" : "");
    return 0;
}
