// Unreal Engine 3's FMallocAnsi on the host heap (hle_uemalloc.c, layout UE3_ANSI), with a made-up main: its GMalloc object is made at run time, the rewriter cut the store of its
// vtable, and the gate on the store of GMalloc hands the object to the host. Run with section garbage collection, as t_ue_heap_alignment.c
#include <stdbool.h>
#include "../hle_uemalloc.c"
#undef NDEBUG
#include <assert.h>

static void (*t_cb)(uint64_t *, int); static int t_id, t_gate = 1;
void gate_obs_set(int id, void (*fn)(uint64_t *regs, int param)) { t_id = id; t_cb = fn; }
int gate_obs_present(int id) { return t_gate && id == OBS_UE_MALLOC; }
module_t *g_mod; int g_nmod;

// The platform's heap as on Android (plat_android.c): the process's malloc. No save states
#include <malloc.h>
static char t_zone;
plat_zone_t *plat_zone_create(const char *name) { (void)name; return (plat_zone_t *)(void *)&t_zone; }
void *plat_zone_malloc(plat_zone_t *z, size_t n) { (void)z; return malloc(n); }
void *plat_zone_memalign(plat_zone_t *z, size_t a, size_t n) { (void)z; void *p = NULL; return posix_memalign(&p, a, n) ? NULL : p; }
void *plat_zone_realloc(plat_zone_t *z, void *p, size_t n) { (void)z; return realloc(p, n); }
void plat_zone_free(plat_zone_t *z, void *p) { (void)z; free(p); }
size_t plat_malloc_size(const void *p) { return malloc_usable_size((void *)(uintptr_t)p); }
size_t plat_malloc_good_size(size_t n) { return n; }
int ueh_owns(const void *p) { (void)p; return 0; }
int ueh_open(void) { return 0; }
void *ueh_alloc(size_t n, uint32_t a) { (void)n; (void)a; return NULL; }
void *ueh_realloc(void *p, size_t n) { (void)p; (void)n; return NULL; }
void ueh_free(void *p) { (void)p; }
size_t ueh_size(const void *p) { (void)p; return 0; }
size_t ueh_good(size_t n) { return n; }
int dm_map_source_overlap(uint64_t a, uint64_t n, uint64_t *s, uint64_t *m) { (void)a; (void)n; (void)s; (void)m; return 0; }
void *guest_sym(const char *name) { (void)name; return NULL; }

static uint32_t guest_exec(void *self) { (void)self; return 0; }   // mov w0, wzr; ret
static int t_lost; static void guest_other(void) { t_lost++; }

#define BUILD "0123456789abcdef0123456789abcdef"
enum { CUT = 0x80, VT = 0x1000, DATA = 0x2000, SIZE = 0x3000 };
static uint64_t t_img[SIZE / 8];
static void image(uint32_t word) {
    uint8_t *b = (uint8_t *)t_img; memset(b, 0, SIZE); memcpy(b + CUT, &word, 4);
    void **vt = (void **)(void *)(b + VT); for (int i = 0; i < 25; i++) vt[i] = (void *)guest_other;
    vt[0] = (void *)guest_exec; t_cb = NULL; t_id = 0;
}
int main(void) {
    static module_t m; g_mod = &m; g_nmod = 1;
    strcpy((char *)m.name, "main"); strcpy(m.build_id, BUILD); m.base = (uint8_t *)t_img; m.text_end = 0x1000; m.ro_off = 0x1000; m.data_off = DATA; m.size = SIZE;
    setenv("DM_UE_MALLOC", BUILD ",UE3_ANSI,0x0,0x1000,0x80,0xd503201f", 1);
    image(0xf9000008); dm_ue_malloc_install(); assert(!t_cb && g_layout < 0);          // main still has the game's own store: nothing installed
    image(0xd503201f); t_gate = 0; dm_ue_malloc_install(); assert(!t_cb && g_layout < 0);   // a main without the gate: nothing installed
    t_gate = 1; strcpy(m.build_id, "fedcba9876543210fedcba9876543210"); dm_ue_malloc_install(); assert(!t_cb);   // another build
    strcpy(m.build_id, BUILD); dm_ue_malloc_install(); assert(t_cb && t_id == OBS_UE_MALLOC && !atomic_load(&g_taken));

    // the made-up program: GCreateMalloc makes the 8-byte object, the gate fires with it in x0, then the engine calls through its vtable
    void *object = NULL; uint64_t regs[100] = {0}; regs[0] = (uint64_t)(uintptr_t)&object;
    t_cb(regs, 0); assert(object && atomic_load(&g_taken));
    void **v = object;
    assert(((uint32_t (*)(void *))v[0])(&object) == 0);   // Exec stays the game's: "not handled"
    for (int i = 5; i < 25; i++) assert(i == 14 || v[i] == (void *)guest_other);
    uint32_t (*quantize)(void *, uint32_t, uint32_t) = (uint32_t (*)(void *, uint32_t, uint32_t))v[1];
    void *(*mal)(void *, uint32_t, uint32_t) = (void *(*)(void *, uint32_t, uint32_t))v[2];
    void *(*rea)(void *, void *, uint32_t, uint32_t) = (void *(*)(void *, void *, uint32_t, uint32_t))v[3];
    void (*fre)(void *, void *) = (void (*)(void *, void *))v[4];
    bool (*size)(void *, void *, uint32_t *) = (bool (*)(void *, void *, uint32_t *))v[14];
    static void *p[2000]; static uint32_t n[2000];
    for (int i = 0; i < 2000; i++) {   // the first frame's sizes (0x208 came back null from the game's own allocator) and up to 1 MB
        n[i] = i ? (uint32_t)(i * 7919 % 5000 + (i % 97 ? 1 : 1 << 20)) : 0x208; assert(quantize(&object, n[i], 8) >= n[i]);
        p[i] = mal(&object, n[i], i % 5 ? 8 : 256); assert(p[i] && !((uintptr_t)p[i] % (i % 5 ? 16 : 256))); memset(p[i], i & 255, n[i]);
    }
    for (int i = 0; i < 2000; i += 2) { uint32_t w = n[i] * 2, got = 0; p[i] = rea(&object, p[i], w, 8); assert(p[i] && size(&object, p[i], &got) && got >= w); }
    for (int i = 0; i < 2000; i++) { for (uint32_t k = 0; k < n[i]; k += 61) assert(((uint8_t *)p[i])[k] == (uint8_t)i); fre(&object, p[i]); }
    fre(&object, NULL); assert(!rea(&object, mal(&object, 64, 8), 0, 8)); assert(!atomic_load(&g_used) && !t_lost);
    puts("ok"); return 0;
}
