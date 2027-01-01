// 3DECKER-NX: freed small Unreal blocks kept for a while (hle_uemalloc.c, DM_UE_KEEP_FREED), after nxnative's t_ue_heap_span.c (#3265, #3761, MIT). Every block malloc gets back is seen here:
// a kept one is not among them.
// --off: without the switch each block goes back at once; --states: nor with it, on the heap of the save states. Run by peanuts/tests/test_brothership.py
#include <stdbool.h>
#define NX_SAVESTATES
#include "../hle_uemalloc.c"
#undef NDEBUG
#include <assert.h>
#include <malloc.h>

void gate_obs_set(int id, void (*fn)(uint64_t *regs, int param)) { (void)id; (void)fn; }
int gate_obs_present(int id) { (void)id; return 0; }
module_t *g_mod; int g_nmod;

// The platform's heap as on Android (plat_android.c): the process's malloc
static _Atomic int g_frees; static _Atomic uintptr_t g_last;
static int frees(void) { return atomic_exchange(&g_frees, 0); }
static char t_zone;
plat_zone_t *plat_zone_create(const char *name) { (void)name; return (plat_zone_t *)(void *)&t_zone; }
void *plat_zone_malloc(plat_zone_t *z, size_t n) { (void)z; return malloc(n); }
void *plat_zone_memalign(plat_zone_t *z, size_t a, size_t n) { (void)z; void *p = NULL; return posix_memalign(&p, a, n) ? NULL : p; }
void *plat_zone_realloc(plat_zone_t *z, void *p, size_t n) { (void)z; return realloc(p, n); }
void plat_zone_free(plat_zone_t *z, void *p) { (void)z; atomic_fetch_add(&g_frees, 1); atomic_store(&g_last, (uintptr_t)p); free(p); }
size_t plat_malloc_size(const void *p) { return malloc_usable_size((void *)(uintptr_t)p); }
size_t plat_malloc_good_size(size_t n) { return n; }
int ueh_open(void) { return 1; }
int ueh_owns(const void *p) { (void)p; return 0; }
void *ueh_alloc(size_t n, uint32_t a) { (void)n; (void)a; return NULL; }
void *ueh_realloc(void *p, size_t n) { (void)p; (void)n; return NULL; }
void ueh_free(void *p) { (void)p; }
size_t ueh_size(const void *p) { (void)p; return 0; }
size_t ueh_good(size_t n) { return n; }
int dm_map_source_overlap(uint64_t a, uint64_t n, uint64_t *s, uint64_t *m) { (void)a; (void)n; (void)s; (void)m; return 0; }
void *guest_sym(const char *name) { (void)name; return NULL; }

static uint8_t *get(size_t n, int v) { uint8_t *p = m_Malloc(NULL, n, 0); memset(p, v, n); return p; }
static void holds(const uint8_t *p, size_t n, int v) { for (size_t i = 0; i < n; i++) assert(p[i] == v); }

static void *other(void *arg) {   // another thread's frees leave this one's rings alone, and its own go with it
    (void)arg; for (int i = 0; i < 20000; i++) m_Free(NULL, get(16 + (size_t)i * 37 % 2048, 1));
    return NULL;
}
static void off(void) {
    uint8_t *p = get(64, 1); m_Free(NULL, p); assert(frees() == 1 && g_last == (uintptr_t)p);
    p = get(64, 2); uint8_t *q = m_Realloc(NULL, p, 4096, 0); holds(q, 64, 2); m_Free(NULL, q); assert(frees() == 1);
}
int main(int argc, char **argv) {
    const char *how = argc > 1 ? argv[1] : ""; bool states = !strcmp(how, "--states"), no = states || !strcmp(how, "--off");
    setenv("DM_SAVESTATES", states ? "1" : "0", 1);
    if (strcmp(how, "--off")) setenv("DM_UE_KEEP_FREED", "1", 1); else unsetenv("DM_UE_KEEP_FREED");
    void *guest[21] = {0}; fill((const uint8_t *)guest, UE4_27, "test");
    assert(g_keep == !no);
    if (no) { off(); assert(!atomic_load(&g_used)); puts("ok"); return 0; }
    // the rings cover every size up to the limit, one after the other
    int at = 0; for (int c = 0; c < KEPT_RINGS; c++) { assert(k_kept[c].off == at && k_kept[c].n); at += k_kept[c].n; }
    assert(at == KEPT_SLOTS && kept_ring(0) == 0 && kept_ring(16) == 0 && kept_ring(17) == 1 && kept_ring(32) == 1 && kept_ring(33) == 2 && kept_ring(KEPT_MAX / 2 + 1) == KEPT_RINGS - 1 && kept_ring(KEPT_MAX) == KEPT_RINGS - 1);
    // freed, or left by a Realloc that moves: not given back, and as it was
    uint8_t *a = get(208, 0xa5); m_Free(NULL, a); holds(a, 208, 0xa5);
    uint8_t *b = get(64, 0x3c), *c = m_Realloc(NULL, b, 4096, 0); assert(c != b); holds(b, 64, 0x3c); holds(c, 64, 0x3c);
    assert(m_Realloc(NULL, c, 4000, 0) == c);   // it fits: it stays
    uint8_t *d = m_Realloc(NULL, c, 64, 0); assert(d != c); holds(c, 64, 0x3c); holds(d, 64, 0x3c);
    assert(!m_Realloc(NULL, d, 0, 0)); holds(d, 64, 0x3c);
    uint8_t *e = m_Realloc(NULL, get(48, 7), 0x11000, 4096); assert(!((uintptr_t)e & 0xffff)); holds(e, 48, 7);
    assert(!frees());
    m_Free(NULL, e); assert(frees() == 1 && g_last == (uintptr_t)e);   // over the limit: at once
    // other sizes do not push it out, nor do other threads; its own do, oldest first, and no ring grows
    for (int i = 0; i < 400; i++) m_Free(NULL, get(i & 1 ? 32 : 4096, 1));
    pthread_t t[4]; for (int i = 0; i < 4; i++) assert(!pthread_create(&t[i], NULL, other, NULL));
    for (int i = 0; i < 4; i++) pthread_join(t[i], NULL);
    assert(frees() > 4 * 20000); holds(a, 208, 0xa5);   // the four threads gave back all of theirs
    int r = kept_ring(z_size(a)), n = k_kept[r].n;
    void *own[64]; for (int i = 0; i < n; i++) own[i] = get(208, 2);
    for (int i = 0; i < n - 1; i++) m_Free(NULL, own[i]);
    assert(!frees()); holds(a, 208, 0xa5);
    m_Free(NULL, own[n - 1]); assert(frees() == 1 && g_last == (uintptr_t)a);
    assert(!atomic_load(&g_used));
    puts("ok"); return 0;
}
