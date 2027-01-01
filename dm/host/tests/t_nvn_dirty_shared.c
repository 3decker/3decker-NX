// 3DECKER-NX: write tracking of memory that two pools hold (nvn_dirty.c), with a page table of the test's own in place of mprotect, so it runs anywhere and nothing faults for real:
// w() is a game write (through the fault handler when the page is read-only). What must hold for every pool over a page, whichever pool the lookup answered with:
// a write after the page was protected is seen through every handle kept to it, a page no pool holds as protected is writable, and one that is held so is read-only.
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
int t_mprotect(void *a, size_t n, int prot);
int t_pagesize(void);
#define mprotect t_mprotect
#define getpagesize t_pagesize
typedef struct { const char *name; const uint8_t *base; } module_t;
static module_t *module_of(const void *p) { (void)p; return NULL; }
typedef struct { uint32_t numer, denom; } plat_timebase_t;
#define plat_timebase(t) ((t)->numer = (t)->denom = 1)
#define plat_abs_time() t_clock()
#define LOG(...) (printf(__VA_ARGS__), printf("\n"))
#define LOGQ(q, ...) LOG(__VA_ARGS__)
#define die(...) (LOG(__VA_ARGS__), abort())
static uint64_t t_clock(void);
static int plat_mem_read(uint64_t a, void *out, size_t n);
static void dm_fault_hook_register(int (*f)(void *, int, void *)) { (void)f; }
static void dm_fault_explain_register(void (*f)(void *)) { (void)f; }
static void dm_guest_write_prep_register(void (*f)(void *, size_t)) { (void)f; }
#include "dirty_body.h"   // nvn_dirty.c without its line that includes dm.h (Makefile)
#undef mprotect
#undef getpagesize
#include <time.h>

enum { PG = 4096, NPG = 1024 };
static uint8_t *const M = (uint8_t *)0x10000000;   // an address only: never read or written
static _Atomic int g_ro[NPG];
#ifdef TEST_OLD   // built over the file as it was: no shared count, no epoch
#define SHARED_OF(r) 0
#define PROTECTING() 0
#else
#define SHARED_OF(r) atomic_load(&(r)->shared)
#define PROTECTING() (atomic_load(&g_shared_ep) & 1)
#endif
static int g_fail, g_checks;
#define CHECK(c, ...) do { g_checks++; if (!(c)) { g_fail++; printf("FAIL %s:%d ", __func__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static uint64_t t_clock(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static void nap(void) { struct timespec t = {0, 100000}; nanosleep(&t, NULL); }

int t_pagesize(void) { return PG; }
static _Atomic int g_race, g_released;
static void t_opened(size_t p, size_t n);
int t_mprotect(void *a, size_t n, int prot) {
    size_t p = (size_t)((uint8_t *)a - M) / PG;
    for (size_t i = 0; i < n / PG; i++) atomic_store(&g_ro[p + i], prot == PROT_READ);
    if (prot != PROT_READ) t_opened(p, n / PG);
    if (prot != PROT_READ && atomic_exchange(&g_race, 0)) { atomic_store(&g_released, 1); for (int i = 0; i < 300 && atomic_load(&g_released) != 2 && !PROTECTING(); i++) nap(); }
    return 0;
}
static _Atomic int g_hole[NPG];   // 2: the page cannot be read either
static int g_meanwhile;   // 1: a pool of two pages from page 1 on is registered at the next read, and its first page BUSY
static range_t *of(size_t first, size_t bytes);
static int plat_mem_read(uint64_t a, void *out, size_t n) { (void)out; (void)n;
    if (g_meanwhile) { g_meanwhile = 0; nvn_dirty_add_range(M + PG, 2 * PG); atomic_store(&of(PG, 2 * PG)->state[0], PG_BUSY); }
    return atomic_load(&g_hole[(a - (uint64_t)(uintptr_t)M) / PG]) ? -1 : 0; }
static int w(size_t page) {   // a game write to the page: how many faults until it lands (over 3: it never does)
    int k = 0;
    while (atomic_load(&g_ro[page]) && k < 4) { k++; if (!on_fault(M + page * PG + 8, 1, NULL)) return 99; }
    return k;
}
static range_t *of(size_t first, size_t bytes) {   // the pool registered at that byte offset
    for (int i = 0; i < atomic_load(&g_nr); i++) if (live_at(i) && rg(i)->mem == (uintptr_t)M + first && rg(i)->end >= (uintptr_t)M + first + bytes) return rg(i);
    return NULL;
}
static void sane(const char *what) {
    for (size_t p = 0; p < NPG; p++) {
        int prot = 0;
        for (int i = 0; i < atomic_load(&g_nr); i++) {
            range_t *r = rg(i); uintptr_t a = (uintptr_t)M + p * PG;
            if (!live_at(i) || a < r->base || a >= r->end) continue;
            uint8_t st = atomic_load(&r->state[(a - r->base) / PG]);
            if (st == PG_PROT) { prot = 1; CHECK(atomic_load(&g_ro[p]), "%s: page %zu writable, pool %d holds it as protected", what, p, i); }
            else CHECK(st == PG_NONE, "%s: page %zu state %d", what, p, st);
        }
        if (!prot) CHECK(!atomic_load(&g_ro[p]), "%s: page %zu read-only and nobody's", what, p);
    }
}

static void kept_handle(void) {   // the handle kept is the second pool's; protection goes through the first
    nvn_dirty_add_range(M, 2 * PG); nvn_dirty_add_range(M + PG, 2 * PG);
    range_t *b = of(PG, 2 * PG);
    CHECK(nvn_dirty_span(M + PG, 64) != b, "the lookup answers with the first pool");
    nvn_dirty_protect(M + PG, 64); uint64_t s = nvn_dirty_now();
    CHECK(w(1) == 1, "one fault");
    CHECK(nvn_dirty_since(M + PG, 64, s), "written, by the lookup");
    CHECK(nvn_dirty_since_span(b, M + PG, 64, s), "written, by the kept handle");
    nvn_dirty_protect(M + PG, 64); s = nvn_dirty_now();
    CHECK(!nvn_dirty_since_span(b, M + PG, 64, s), "clean after protecting again");
    prep_write(M + PG, 16);
    CHECK(nvn_dirty_since_span(b, M + PG, 64, s), "a host write, by the kept handle");
    nvn_dirty_protect(M + PG, 64); s = nvn_dirty_now();
    nvn_dirty_remove_range(M);   // the page is writable now and later writes do not fault: the pool left must not call it clean
    CHECK(w(1) == 0, "writable once the pool is gone");
    CHECK(nvn_dirty_since(M + PG, 64, s), "written, by the pool left");
    sane("kept"); nvn_dirty_remove_range(M + PG); sane("kept, empty");
}
static void run_over_small(void) {   // a small pool inside a large one: the run a fault releases in the large one goes over the small one's pages
    nvn_dirty_add_range(M + 8 * PG, PG); nvn_dirty_add_range(M, 32 * PG);
    range_t *big = of(0, 32 * PG);
    nvn_dirty_protect(M, 32 * PG);   // only the large pool holds it whole
    nvn_dirty_protect(M + 8 * PG, 64); uint64_t s = nvn_dirty_now();
    CHECK(w(5) == 1, "one fault"); sane("run");
    CHECK(nvn_dirty_since(M + 8 * PG, 64, s) || w(8), "a write in the small pool is seen or faults");
    nvn_dirty_protect(M + 8 * PG, 64); s = nvn_dirty_now();
    CHECK(w(8) == 1, "protected again");
    CHECK(nvn_dirty_since(M + 8 * PG, 64, s) && nvn_dirty_since_span(big, M + 8 * PG, 64, s), "seen in both");
#ifndef S2
    nvn_dirty_protect(M + 4 * PG, 8 * PG); nvn_dirty_protect(M + 8 * PG, 64); s = nvn_dirty_now();
    nvn_dirty_unprotect_unused(M + 4 * PG, 8 * PG); sane("unused");
    CHECK(nvn_dirty_since(M + 8 * PG, 64, s) || w(8), "seen or faults after a texture over it is gone");
#endif
    nvn_dirty_remove_range(M + 8 * PG); nvn_dirty_remove_range(M);
    CHECK(!SHARED_OF(big), "nothing shared is left");
}
// The moment mprotect has opened the pages and nothing after it has run: another thread can write to them without a fault, and an upload that read the write asks whether they changed
static struct { range_t *r; uint64_t s; int opened, clean; } g_open;
static void t_opened(size_t p, size_t n) {
    for (size_t i = p; g_open.r && i < p + n; i++) { g_open.opened++; g_open.clean += !nvn_dirty_since_span(g_open.r, M + i * PG, PG, g_open.s); }
}
static void written_before_open(void) {
    nvn_dirty_add_range(M, 200 * PG);
    for (int how = 0; how < 3; how++) {   // a fault with its run (over more than one group of 64 pages), a host write over many pages, one page alone
        nvn_dirty_protect(M, 200 * PG);
        g_open.s = nvn_dirty_now(); g_open.opened = g_open.clean = 0; g_open.r = of(0, 200 * PG);
        CHECK(!nvn_dirty_since(M, 200 * PG, g_open.s), "how %d: clean before", how);
        if (how == 0) CHECK(w(100) == 1, "one fault"); else if (how == 1) prep_write(M + 10 * PG, 150 * PG); else release_page(g_open.r, 7, NULL);
        g_open.r = NULL;
        CHECK(how == 2 ? g_open.opened == 1 : g_open.opened > 64, "how %d: %d pages opened", how, g_open.opened);
        CHECK(!g_open.clean, "how %d: %d of %d pages could be written and looked clean", how, g_open.clean, g_open.opened);
        sane("open");
    }
    nvn_dirty_remove_range(M);
}
static void *protector(void *arg) {
    while (atomic_load(&g_released) != 1) nap();
    nvn_dirty_protect(arg, 16); atomic_store(&g_released, 2); return NULL;
}
static void race(int host) {   // a protection lands while a write is releasing the page through the pool later in the table
    nvn_dirty_add_range(M + 40 * PG, PG); nvn_dirty_add_range(M + PG / 2, PG); nvn_dirty_remove_range(M + 40 * PG);
    nvn_dirty_protect(M + PG / 2, 16); nvn_dirty_add_range(M, PG / 2);
    uint64_t s = nvn_dirty_now(); pthread_t t;
    atomic_store(&g_released, 0); atomic_store(&g_race, 1);
    if (pthread_create(&t, NULL, protector, M)) { CHECK(0, "thread"); return; }
    if (host) prep_write(M + PG / 2, 16); else CHECK(on_fault(M + PG / 2, 1, NULL), "claimed");
    pthread_join(t, NULL);
    sane(host ? "race, host write" : "race, fault");
    CHECK(!atomic_load(&g_ro[0]), "the write lands");
    CHECK(nvn_dirty_since(M, 16, s), "and the pool passed first counts it");
    nvn_dirty_remove_range(M); nvn_dirty_remove_range(M + PG / 2);
}
static unsigned g_seed = 1;
static unsigned rnd(unsigned n) { g_seed = g_seed * 1103515245u + 12345u; return (g_seed >> 16) % n; }
static void model(void) {   // four pools over one another, random protections, writes, host writes and pools coming and going
    static const struct { size_t at, len; } P[4] = {{0, 40 * PG}, {10 * PG + 512, 8 * PG}, {16 * PG, 30 * PG}, {12 * PG, 2 * PG}};
    enum { T = 24 }; struct { size_t at, len; int pool; range_t *h; uint64_t s; int dirty; } tx[T];
    int on[4] = {0};
    for (int k = 0; k < 4; k++) { nvn_dirty_add_range(M + P[k].at, P[k].len); on[k] = 1; }
    for (int i = 0; i < T; i++) { int k = i & 3; tx[i].pool = k; tx[i].len = 64 + rnd(3) * PG; if (tx[i].len > P[k].len) tx[i].len = P[k].len; tx[i].at = P[k].at + rnd((unsigned)(P[k].len - tx[i].len + 1)); tx[i].h = NULL; }
    for (int step = 0; step < 20000 && !g_fail; step++) {
        unsigned op = rnd(100), i = rnd(T);
        if (op < 50) {
            if (!on[tx[i].pool]) continue;
            tx[i].h = of(P[tx[i].pool].at, P[tx[i].pool].len);
            nvn_dirty_protect(M + tx[i].at, tx[i].len); tx[i].s = nvn_dirty_now(); tx[i].dirty = 0;
        } else if (op < 97) {
            size_t p = rnd(50), n = op < 75 ? 1 : 1 + rnd(4);
            if (op < 75) CHECK(w(p) <= 1, "one fault at most"); else prep_write(M + p * PG, n * PG);
            for (size_t q = p; q < p + n; q++) CHECK(!atomic_load(&g_ro[q]), "written page %zu is writable", q);
            for (int t = 0; t < T; t++) if (tx[t].at < (p + n) * PG && tx[t].at + tx[t].len > p * PG) tx[t].dirty = 1;
        } else {
            unsigned k = rnd(4);
            if (on[k]) nvn_dirty_remove_range(M + P[k].at); else nvn_dirty_add_range(M + P[k].at, P[k].len);
            on[k] ^= 1; for (int t = 0; t < T; t++) if (tx[t].pool == (int)k) tx[t].h = NULL;
        }
        for (int t = 0; t < T; t++) if (tx[t].h && tx[t].dirty) CHECK(nvn_dirty_since_span(tx[t].h, M + tx[t].at, tx[t].len, tx[t].s), "step %d: texture %d of pool %d was written and looks clean", step, t, tx[t].pool);
        sane("model");
    }
    for (int k = 0; k < 4; k++) if (on[k]) nvn_dirty_remove_range(M + P[k].at);
    for (int i = 0; i < atomic_load(&g_nr); i++) CHECK(!SHARED_OF(rg(i)), "slot %d: shared count left", i);
}
// A page read-only that no pool holds as protected (something other than the tracker made it so), written by a thread: its write runs again at every fault, so without an end
// the thread stays there for ever (the note at nvn_dirty_hold). Returns 1 the write landed, 0 not ours (the crash report), -1 still there after two seconds
static int stay(size_t page, uint64_t gap) {
    for (uint64_t t0 = t_clock(); atomic_load(&g_ro[page]); ) {
        if (t_clock() - t0 > 2000000000ull) return -1;
        if (!on_fault(M + page * PG + 8, 1, NULL)) return 0;
        if (gap) { struct timespec t = {0, (long)gap}; nanosleep(&t, NULL); }
    }
    return 1;
}
static void never_ending(void) {
    nvn_dirty_add_range(M, 4 * PG); nvn_dirty_add_range(M + 2 * PG, 4 * PG);
    nvn_dirty_protect(M, 4 * PG); CHECK(w(0) == 1, "the first write lands"); prep_write(M, 6 * PG);
    void *a = of(0, 4 * PG), *b = of(2 * PG, 4 * PG);
    for (size_t p = 0; p < 4; p += 3) {   // page 0 is of one pool, page 3 of both
        uint64_t s = nvn_dirty_now();
        CHECK(!nvn_dirty_since_span(a, M, 4 * PG, s), "clean before");
        atomic_store(&g_ro[p], 1);
        int r = stay(p, 0); CHECK(r == 1, "page %zu: the write lands (%d)", p, r);
        CHECK(nvn_dirty_since_span(a, M, 4 * PG, s), "page %zu: seen as written", p);
        if (p == 3) CHECK(nvn_dirty_since_span(b, M + 2 * PG, 4 * PG, s), "page 3: seen through the other pool");
        atomic_store(&g_ro[p], 0); sane("freed");
    }
    // One that cannot be read is not made writable: the crash report has it
    atomic_store(&g_hole[1], 1); atomic_store(&g_ro[1], 1);
    int r = stay(1, 0); CHECK(r == 0, "a hole is not ours (%d)", r); CHECK(atomic_load(&g_ro[1]), "and is left as it was");
    atomic_store(&g_hole[1], 0); atomic_store(&g_ro[1], 0); sane("hole");
    // Faults far apart are other threads' that came late, not one that never ends: nothing is changed
    for (int i = 0; i < 3; i++) { CHECK(on_fault(M + 8, 1, NULL), "ours"); struct timespec t = {0, 60000000}; nanosleep(&t, NULL); }
    // and a page protected and written over and over is the tracker's own work
    for (int i = 0; i < 5000; i++) { nvn_dirty_protect(M, 4 * PG); CHECK(w(0) == 1, "one fault"); }
    sane("after");
    nvn_dirty_remove_range(M); nvn_dirty_remove_range(M + 2 * PG);
}
#ifndef TEST_OLD
// DM_DIRTY_FAULT_WHOLE_KB: a game that writes a whole picture every frame (Dying Light's movies: three planes of 507, 127 and 127 pages, read-only again after each upload)
static void whole_on(uintptr_t run, uintptr_t whole) { g_frun = run; g_fwhole = whole; }   // pages each way, as read from the environment
static int picture(const size_t (*pl)[2], int n) {   // one frame, bytes {at, len} of each plane: written front to back, and uploaded; how many faults
    uint64_t s = nvn_dirty_now(); int k = 0;
    for (int i = 0; i < n; i++) CHECK(!nvn_dirty_since(M + pl[i][0], pl[i][1], s), "plane %d clean before", i);
    for (int i = 0; i < n; i++) for (size_t p = pl[i][0] / PG; p <= (pl[i][0] + pl[i][1] - 1) / PG; p++) k += w(p);
    for (int i = 0; i < n; i++) CHECK(nvn_dirty_since(M + pl[i][0], pl[i][1], s), "plane %d seen as written", i);
    sane("picture");
    for (int i = 0; i < n; i++) nvn_dirty_protect(M + pl[i][0], pl[i][1]);
    return k;
}
static int frames(uintptr_t run, uintptr_t whole, const size_t (*pl)[2], int n) {
    whole_on(run, whole); nvn_dirty_add_range(M, NPG * PG);
    for (int i = 0; i < n; i++) nvn_dirty_protect(M + pl[i][0], pl[i][1]);
    int k = 0; for (int f = 0; f < 3; f++) k = picture(pl, n);
    nvn_dirty_remove_range(M); sane("frames"); return k;
}
static void whole_picture(void) {
    static const size_t apart[3][2] = {{0, 507 * PG}, {512 * PG, 127 * PG}, {640 * PG, 127 * PG}}, packed[3][2] = {{0, 2073600}, {2073600, 518400}, {2592000, 518400}};
    static const uintptr_t run[2] = {32, 256};   // 128 KiB (Switch 1 on Android), 1024 KiB (Switch 2)
    for (int i = 0; i < 2; i++) {
        int off = frames(run[i], 0, apart, 3), on = frames(run[i], 1024, apart, 3), poff = frames(run[i], 0, packed, 3), pon = frames(run[i], 1024, packed, 3);
        printf("movie picture, cap %zu KiB: %d faults a frame, %d with the switch; planes sharing pages: %d, %d\n", (size_t)run[i] * 4, off, on, poff, pon);
        CHECK(on == 3, "one fault a plane (%d)", on); CHECK(pon <= poff && on <= off, "never more"); if (!i) CHECK(off == 24 && pon <= 6, "%d, %d", off, pon);
    }
    // What must not widen: the texture next to the picture, and one past the limit of the switch
    whole_on(4, 1024); nvn_dirty_add_range(M, NPG * PG);
    nvn_dirty_protect(M, 100 * PG); nvn_dirty_protect(M + 100 * PG, 100 * PG); nvn_dirty_protect(M + 200 * PG, 100 * PG); uint64_t s = nvn_dirty_now();
    CHECK(w(150) == 1, "one fault"); sane("neighbours");
    CHECK(!nvn_dirty_since(M, 100 * PG, s) && !nvn_dirty_since(M + 200 * PG, 100 * PG, s), "the textures on both sides stay clean");
    CHECK(!atomic_load(&g_ro[100]) && !atomic_load(&g_ro[199]) && atomic_load(&g_ro[99]) && atomic_load(&g_ro[200]), "all of it and nothing else");
    CHECK(w(99) == 1 && w(200) == 1, "and a write in them faults"); CHECK(nvn_dirty_since(M, 100 * PG, s) && nvn_dirty_since(M + 200 * PG, 100 * PG, s), "and is seen");
    // small textures side by side: the same pages as without the switch
    int left[2]; for (int on = 0; on < 2; on++) {
        whole_on(4, on ? 1024 : 0); prep_write(M, 300 * PG); for (int i = 0; i < 100; i++) nvn_dirty_protect(M + i * PG, PG);
        CHECK(w(50) == 1, "one fault"); left[on] = 0; for (int i = 0; i < 100; i++) left[on] += atomic_load(&g_ro[i]); }
    CHECK(left[0] == left[1] && left[0] == 91, "small textures: %d, %d still protected", left[0], left[1]);
    whole_on(4, 16); prep_write(M, 300 * PG); nvn_dirty_protect(M, 300 * PG); CHECK(w(150) == 1, "one fault");
    CHECK(!atomic_load(&g_ro[134]) && !atomic_load(&g_ro[166]) && atomic_load(&g_ro[133]) && atomic_load(&g_ro[167]), "no further than the limit");
    // the marks of small textures that were here before are gone once a larger one is protected over the pages the game wrote
    whole_on(4, 1024); prep_write(M, 300 * PG); nvn_dirty_protect(M, 300 * PG); CHECK(w(0) == 1 && !atomic_load(&g_ro[299]), "old ends do not stop it");
    nvn_dirty_remove_range(M);
    // a buffer's pool and the picture's share a page, and a texture of the other pool lies on it
    nvn_dirty_add_range(M, 200 * PG + 512); nvn_dirty_add_range(M + 200 * PG + 512, 50 * PG);
    range_t *b = of(200 * PG + 512, 50 * PG); nvn_dirty_protect(M, 200 * PG + 512); nvn_dirty_protect(M + 200 * PG + 512, 8 * PG); s = nvn_dirty_now();
    CHECK(w(100) == 1, "one fault"); sane("shared page");
    CHECK(nvn_dirty_since(M, 200 * PG + 512, s), "the picture uploads"); w(200); w(204);
    CHECK(nvn_dirty_since_span(b, M + 200 * PG + 512, 8 * PG, s), "and so does the texture on the shared page, once written");
    nvn_dirty_protect(M + 200 * PG + 512, 8 * PG); s = nvn_dirty_now(); prep_write(M + 200 * PG, 64);
    CHECK(nvn_dirty_since_span(b, M + 200 * PG + 512, 8 * PG, s), "a buffer write by the host on that page is seen");
    nvn_dirty_remove_range(M); nvn_dirty_remove_range(M + 200 * PG + 512); sane("empty");
}
#endif
// A swap of pages under the tracker (vka_mem.c place): its thread holds the tracker, makes the pages read-only, copies them and puts new ones in their place. A write meanwhile must
// wait for the new page, however long the copy takes: let through before, it lands in the old one and is lost
static _Atomic int g_old_byte, g_new_byte, g_swapped;
static void *swap_writer(void *arg) {
    size_t p = (size_t)(uintptr_t)arg;
    while (atomic_load(&g_ro[p])) if (!on_fault(M + p * PG + 8, 1, NULL)) return (void *)1;   // to the crash report
    if (atomic_load(&g_swapped)) atomic_store(&g_new_byte, 7); else atomic_store(&g_old_byte, 7);
    return NULL;
}
static void swap_copy(int how) {   // 0 under nvn_dirty_hold, 1 (Switch 2) under nvn_dirty_swap alone
    nvn_dirty_add_range(M, 8 * PG); nvn_dirty_protect(M, 8 * PG); prep_write(M, 8 * PG);   // protected once: a fault on it is the tracker's
    unsigned healed = nvn_dirty_stuck_healed(); void *lost; pthread_t t;
    atomic_store(&g_old_byte, 1); atomic_store(&g_new_byte, 0); atomic_store(&g_swapped, 0);
#ifdef S2
    if (how) nvn_dirty_swap((uintptr_t)M, (uintptr_t)M + 8 * PG); else
#endif
    nvn_dirty_hold(M, 8 * PG);
    for (int p = 0; p < 8; p++) atomic_store(&g_ro[p], 1);
    if (pthread_create(&t, NULL, swap_writer, (void *)3)) { CHECK(0, "thread"); return; }
    int copied = atomic_load(&g_old_byte);
    for (int i = 0; i < 60; i++) { struct timespec z = {0, 10000000}; nanosleep(&z, NULL); }   // the copy: 0.6 s
    int kept = atomic_load(&g_ro[3]);
    atomic_store(&g_new_byte, copied); atomic_store(&g_swapped, 1);
    for (int p = 0; p < 8; p++) atomic_store(&g_ro[p], 0);
#ifdef S2
    if (how) nvn_dirty_swap(0, 0); else
#endif
    nvn_dirty_unhold();
    pthread_join(t, &lost);
    CHECK(kept, "how %d: the page was opened in the middle of the copy", how); CHECK(!lost, "how %d: the write went to the crash report", how);
    CHECK(atomic_load(&g_new_byte) == 7, "how %d: the write is lost", how); CHECK(nvn_dirty_stuck_healed() == healed, "how %d: nothing to heal", how);
    // the swap's own thread is not held back: a write of its own that never lands is a crash report, and the page stays as it is
#ifdef S2
    if (how) nvn_dirty_swap((uintptr_t)M, (uintptr_t)M + 8 * PG); else
#endif
    nvn_dirty_hold(M, 8 * PG);
    atomic_store(&g_ro[3], 1); int r = stay(3, 0); CHECK(r == 0 && atomic_load(&g_ro[3]), "how %d: its own fault (%d)", how, r); atomic_store(&g_ro[3], 0);
#ifdef S2
    if (how) nvn_dirty_swap(0, 0); else
#endif
    nvn_dirty_unhold();
    atomic_store(&g_ro[3], 1); r = stay(3, 0); CHECK(r == 1, "how %d: after it a write that never ends ends again (%d)", how, r); sane("swap");
    nvn_dirty_remove_range(M);
}
static void late_faults(void) {   // the page is released by something else each time (a neighbour's run, a host write) and one fault on it comes after: each is right, however many
    nvn_dirty_add_range(M, 8 * PG); unsigned healed = nvn_dirty_stuck_healed(); int refused = 0;
    atomic_store(&g_hole[2], 1);
    for (int i = 0; i < 3000; i++) {
        nvn_dirty_protect(M, 8 * PG);
        if (i & 1) prep_write(M + 2 * PG, 16); else CHECK(w(1) == 1, "the neighbour");
        if (!on_fault(M + 2 * PG + 8, 1, NULL)) refused++;
        nap();
    }
    atomic_store(&g_hole[2], 0);
    CHECK(!refused, "%d good writes went to the crash report", refused); CHECK(nvn_dirty_stuck_healed() == healed, "nothing to heal"); sane("late");
    nvn_dirty_remove_range(M);
}
static void never_works(void) {   // made writable and at once read-only again: after a few times it is the crash report's
    nvn_dirty_add_range(M, 4 * PG); nvn_dirty_protect(M, 4 * PG); w(0); int again = 0, r = 1;
    atomic_store(&g_ro[1], 1);
    for (; again < 8 && (r = stay(1, 0)) == 1; again++) atomic_store(&g_ro[1], 1);
    CHECK(r == 0 && again == 3, "given up after 3 (%d, %d)", again, r);
    atomic_store(&g_ro[1], 0);
    for (int i = 0; i < 5; i++) { struct timespec z = {0, 60000000}; nanosleep(&z, NULL); atomic_store(&g_ro[1], 1); r = stay(1, 0); CHECK(r == 1, "a write that went on in between is helped each time (%d, %d)", i, r); }
    sane("never works"); nvn_dirty_remove_range(M);
}
static void own_ranges_only(void) {   // a pool registered over the page while it is made writable, in a slot of the table before, with a protection of its own under way
    nvn_dirty_add_range(M + 20 * PG, PG); nvn_dirty_add_range(M, 4 * PG); nvn_dirty_protect(M, 4 * PG); w(1); nvn_dirty_remove_range(M + 20 * PG);
    atomic_store(&g_ro[1], 1); g_meanwhile = 1;
    int r = stay(1, 0); CHECK(r == 1, "lands (%d)", r); range_t *o = of(PG, 2 * PG); CHECK(o != NULL, "registered");
    if (o) { CHECK(atomic_load(&o->state[0]) == PG_BUSY, "the other pool's page is still its own (%d)", atomic_load(&o->state[0])); atomic_store(&o->state[0], PG_NONE); }
    nvn_dirty_remove_range(M + PG); nvn_dirty_remove_range(M); sane("own ranges");
}
#if !defined S2 && !defined TEST_OLD
// DM_DIRTY_MAX: a range nobody wrote to since the stamp is answered without a look at its pages, and no answer is another one than the pages give
static int same(const range_t *r, size_t at, size_t n, uint64_t s) {   // the answer, or -1: the two ways differ
    size_t lo[2], hi[2]; int a[2], b[2];
    for (int on = 0; on < 2; on++) { g_max_on = on; a[on] = nvn_dirty_since_span(r, M + at, n, s); b[on] = nvn_dirty_bounds_since(r, M + at, n, s, &lo[on], &hi[on]); }
    return a[0] == a[1] && b[0] == b[1] && lo[0] == lo[1] && hi[0] == hi[1] && a[0] == b[0] ? a[0] : -1;
}
static void clean_at_once(void) {
    nvn_dirty_add_range(M, 200 * PG); range_t *r = of(0, 200 * PG);
    nvn_dirty_protect(M, 200 * PG); uint64_t s = nvn_dirty_now();
    CHECK(same(r, 0, 200 * PG, s) == 0, "clean");
    atomic_store(&r->gen[3], s + 1);   // a generation the maximum does not know of: only a look at the page finds it
#ifdef NX_VK_MALI
    atomic_store(&r->cgen[0], s + 1);
#endif
    size_t lo, hi;
    g_max_on = 1; CHECK(!nvn_dirty_since_span(r, M, 200 * PG, s) && !nvn_dirty_bounds_since(r, M, 200 * PG, s, &lo, &hi), "on: no page looked at");
    g_max_on = 0; CHECK(nvn_dirty_since_span(r, M, 200 * PG, s) && nvn_dirty_bounds_since(r, M, 200 * PG, s, &lo, &hi), "off: every page looked at");
    g_max_on = 1; nvn_dirty_remove_range(M);
    // random writes and protections, old and new stamps
    nvn_dirty_add_range(M, 200 * PG); uint64_t st[32]; for (int i = 0; i < 32; i++) st[i] = nvn_dirty_now();
    int clean = 0, dirty = 0;
    for (int k = 0; k < 20000 && !g_fail; k++) {
        size_t p = rnd(200), n = 1 + rnd((unsigned)(200 - p));
        unsigned op = rnd(8); if (op == 0) w(p); else if (op == 1) prep_write(M + p * PG, 1 + rnd(3)); else if (op < 4) { nvn_dirty_protect(M + p * PG, n * PG); st[rnd(32)] = nvn_dirty_now(); }
        r = of(0, 200 * PG); int a = same(r, p * PG, n * PG, st[rnd(32)]);
        CHECK(a >= 0, "step %d: the two ways differ", k); if (a) dirty++; else clean++;
        if (op == 7 && !rnd(200)) { nvn_dirty_remove_range(M); nvn_dirty_add_range(M, 200 * PG); }   // the same memory again: older stamps count as written
    }
    CHECK(clean > 100 && dirty > 100, "both answers seen: %d, %d", clean, dirty);
    // a page whose protection failed is written at every question, whatever the stamp, and so is the range's maximum
    gen_unprot(of(0, 200 * PG), 5); s = nvn_dirty_now();
    CHECK(same(of(0, 200 * PG), 5 * PG, PG, s) == 1, "unprotected page"); CHECK(same(of(0, 200 * PG), 9 * PG, PG, s) == 0, "its neighbour");
    g_max_on = 1; nvn_dirty_remove_range(M); sane("max");
}
#endif
int main(void) {
#if !defined S2 && !defined TEST_OLD
    clean_at_once();
#endif
    never_ending(); own_ranges_only(); swap_copy(0);
#ifdef S2
    swap_copy(1);
#endif
    late_faults(); never_works(); written_before_open();
    kept_handle(); run_over_small(); race(0); race(1); model();
#ifndef TEST_OLD
    whole_picture();
    whole_on(2, 1024); kept_handle(); run_over_small(); race(0); race(1); model();   // and everything again with the switch on
    whole_on(0, 1024); model();
#endif
    printf("t_nvn_dirty_shared: %d checks, %d failed\n", g_checks, g_fail); return g_fail != 0;
}
