// A game's largest sead heap in a free range outside the heap region (DM_A32_POOL_OUT, New Super Mario Bros. U Deluxe): heap_cap, heap_outside and heap_create_hook as they
// are in dm/host/a32/a32_host_app.c (the Makefile cuts them out), on a made-up game whose two creates answer an address
#include <stdio.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdatomic.h>
#include <sys/mman.h>
#define MB (1u << 20)
typedef struct { uint32_t r[16], next_pc; } a32_ctx;
typedef struct { int x; } a32_rt;
typedef struct { const char *name; uint32_t base; } a32_module;
enum { A32_STOP_RETURN = 1 };
static a32_rt g_rt; static struct { uint32_t far_lo, far_size; } g_os;
static char g_log[4096];
static void LOG(const char *f, ...) { va_list a; va_start(a, f); size_t n = strlen(g_log); vsnprintf(g_log + n, sizeof g_log - n, f, a); va_end(a); }
static const char *a32_stop_name(int s) { (void)s; return "?"; }
static a32_module *a32_module_of(a32_rt *r, uint32_t a) { (void)r; (void)a; return NULL; }
static uint32_t g_last_fn, g_last[6]; static int g_argc, g_make = 1;
static uint32_t a32_call(a32_rt *rt, a32_ctx *c, uint32_t fn, int argc, const uint32_t *v, int *stop) {
    (void)rt; g_last_fn = fn; g_argc = argc; memcpy(g_last, v, (size_t)argc * 4); for (int i = 0; i < 4; i++) c->r[i] = 0xDEAD0000u + (uint32_t)i;
    c->r[14] = 0xDEAD; *stop = A32_STOP_RETURN; return argc == 4 ? (g_make ? v[0] : 0) : 0x12340000u;
}
#include "a32_outside_body.h"
static int g_fail;
static void ck(int ok, const char *what) { printf("%s %s\n", ok ? "ok" : "FAIL", what); g_fail += !ok; }
#ifndef MAP_FIXED_NOREPLACE
#define MAP_FIXED_NOREPLACE 0x100000
#endif
static uint32_t low(size_t n) {   // below 4 GB (MAP_32BIT is only in x86)
    for (uintptr_t a = 0x10000000; a + n < 0xF0000000; a += 16 * MB) {
        void *p = mmap((void *)a, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_FIXED_NOREPLACE, -1, 0);
        if (p == (void *)a) return (uint32_t)a;
        if (p != MAP_FAILED) munmap(p, n);
    }
    exit(2);
}
static uint32_t *at(uint32_t a) { return (uint32_t *)(uintptr_t)a; }
int main(void) {
    static heap_create_site site; site = k_heap_create[0];
    uint32_t page = low(0x10000), base = page; site.alone = 0x100; site.at_create = 0x40; site.body = 0x80;
    uint32_t *list = at(base + 0x100), name = base + 0x200, sp = base + 0x300;
    strcpy((char *)at(base + 0x220), "SoundHeap"); at(name)[1] = base + 0x220; at(sp)[0] = 1; at(sp)[1] = 0;
    g_heap_site = &site; g_heap_body = base + site.body; g_heap_fit = 1;
    a32_ctx c; uint32_t block;
#define GO(size) do { g_log[0] = 0; memset(&c, 0, sizeof c); c.r[0] = (size); c.r[1] = name; c.r[2] = 0x777; c.r[3] = 4; c.r[13] = sp; c.r[14] = 0x5000; heap_create_hook(&c); } while (0)
#define LIST(n, room) do { list[0] = (n); list[1] = (room); list[2] = base + 0x10C; } while (0)
    /* as before: nothing outside, a region of 1,574 MB */
    g_heap_region = 1574 * MB; LIST(0, 4); GO(site.out_size);
    ck(g_argc == 6 && g_last[0] == 224 * MB && g_last[2] == 0x777 && !list[0] && c.next_pc == 0x5000, "off: 224 MB in the region, from its parent");
    strcpy((char *)at(base + 0x220), "CourseCacheMgr"); GO(70 * MB); ck(g_last[0] < 70 * MB, "off: the course cache is cut too");
    g_fit_size[0] = g_fit_size[1] = 0;
    /* outside */
    strcpy((char *)at(base + 0x220), "SoundHeap"); block = low(site.out_size); g_out_at = block; g_out_size = site.out_size; GO(site.out_size);
    ck(g_argc == 4 && g_last_fn == base + 0x40 && g_last[0] == block && g_last[1] == site.out_size && g_last[2] == name && g_last[3] == 0, "outside: made whole at the block");
    ck(list[0] == 1 && at(base + 0x10C)[0] == block && c.r[0] == block && c.next_pc == 0x5000 && c.r[13] == sp, "outside: on the game's list, and the caller gets it");
    ck(g_os.far_lo == block && g_os.far_size == site.out_size && !g_out_at, "outside: known to QueryMemory, the block used once");
    strcpy((char *)at(base + 0x220), "CourseCacheMgr"); GO(70 * MB); ck(g_argc == 6 && g_last[0] == 70 * MB, "outside: the course cache keeps its 70 MB");
    strcpy((char *)at(base + 0x220), "TaskHeap"); GO(0); ck(g_argc == 6 && !g_last[0], "another heap: as before");
    /* the ways it cannot be made: as if it were off */
    for (int k = 0; k < 3; k++) {
        static const char *const w[] = {"the create gives none: cut, in the region", "the list is full: cut, in the region", "the list is not made yet: cut, in the region"};
        strcpy((char *)at(base + 0x220), "SoundHeap"); g_fit_size[0] = g_fit_size[1] = 0; g_os.far_size = 0;
        g_out_at = low(site.out_size); g_out_size = site.out_size; LIST(k == 1 ? 4 : 0, 4); if (k == 2) list[1] = list[2] = 0;
        g_make = k != 0; GO(site.out_size); g_make = 1;
        ck(g_argc == 6 && g_last[0] == 224 * MB && g_last[1] == name && g_last[2] == 0x777 && g_last[3] == 4 && g_last[4] == 1 && c.next_pc == 0x5000 && !g_out_size && !g_os.far_size
           && list[0] == (k == 1 ? 4u : 0u) && strstr(g_log, "[RED]"), w[k]);
    }
    g_out_at = low(MB); g_out_size = site.out_size; LIST(0, 4); GO(300 * MB); ck(g_argc == 6 && g_out_at, "another size under that name: not taken"); g_out_at = g_out_size = 0;
    g_heap_region = 2048 * MB; GO(site.out_size); ck(g_last[0] == site.out_size, "a full region: whole, in it");
    return g_fail != 0;
}
