// nvnBufferGetAddress / nvnBufferMap on a buffer without a memory pool, and unchanged with one; and the buffer getters on a pointer that is no buffer: the host's own functions, cut out of hle_nvn.c (bufpool_body.h, by test_nvn_bufpool.py or the Makefile)
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define CHECK(c) do { if (!(c)) { printf("FAIL %d: %s\n", __LINE__, #c); return 1; } } while (0)
typedef struct { uint8_t *mem; uint32_t flags; uint64_t size; } pool_t;
typedef struct { uint32_t magic; const pool_t *pool; uint8_t reserved[8]; int64_t off; uint64_t size; } buf_t;   // as hle_nvn.c's
typedef struct { uint8_t b[48]; } NVNbuffer; typedef uint64_t NVNbufferAddress;
typedef struct { uint8_t b[256]; } NVNmemoryPool; typedef uint32_t NVNmemoryPoolFlags;
#define BF(b) ((const buf_t *)(b))
#define NVN(name, ret, ...) static ret h_##name(__VA_ARGS__)
#define NVN_MEMORY_POOL_FLAGS_CPU_NO_ACCESS 1
enum { SHK_BUFOBJ, SHK_ADDR };
static char logged[512]; static int nlog, nneed, nreg, skip; static uint64_t last_at, last_n;
#define LOG(...) (nlog++, (void)snprintf(logged, sizeof logged, __VA_ARGS__))
static int shp_skip(int k, uint64_t a, uint64_t n) { (void)k; (void)a; (void)n; return skip; }
static void mtl_pool_need(const void *p, uint64_t n, const char *what) { (void)what; nneed++; last_at = (uint64_t)(uintptr_t)p; last_n = n; }
static void bufreg_put(const void *obj, uint64_t a, uint64_t n) { (void)obj; nreg++; last_at = a; last_n = n; }
static void pc_use(const void *p, char k, int64_t off, uint64_t n) { (void)p; (void)k; (void)off; (void)n; }
static uint64_t program; static const void *live, *unreadable; static int nread;
#define DM_GAME_PROGRAM_ID program
static int plat_mem_read(uint64_t a, void *out, size_t n) { nread++; if (a < 0x1000 || a == (uint64_t)(uintptr_t)unreadable) return -1; memcpy(out, (const void *)(uintptr_t)a, n); return 0; }
static uint64_t nvn_pool_live(const void *p, unsigned *f, int *s) { (void)f; (void)s; return p == live; }   // (never looks into the pool)
#include "bufpool_body.h"
static int nothing(const NVNbuffer *o) { return !h_nvnBufferGetAddress(o) && !h_nvnBufferMap(o) && !h_nvnBufferGetSize(o) && !h_nvnBufferGetMemoryPool(o) && !h_nvnBufferGetMemoryOffset(o); }
int main(void) {
    static uint8_t mem[256]; pool_t p = {mem, 2, sizeof mem}; NVNbuffer o; buf_t b = {.magic = 1, .pool = &p, .off = 64, .size = 32};
    memcpy(&o, &b, sizeof b);
    CHECK(h_nvnBufferGetAddress(&o) == (uint64_t)(uintptr_t)(mem + 64) && nneed == 1 && nreg == 1 && last_at == (uint64_t)(uintptr_t)(mem + 64) && last_n == 32);
    skip = 1; CHECK(h_nvnBufferGetAddress(&o) == (uint64_t)(uintptr_t)(mem + 64) && nneed == 1 && nreg == 2); skip = 0;
    CHECK(h_nvnBufferMap(&o) == mem + 64);
    p.flags = NVN_MEMORY_POOL_FLAGS_CPU_NO_ACCESS; CHECK(!h_nvnBufferMap(&o) && !nlog);   // no CPU access: NULL as before, nothing said
    b.pool = NULL; memcpy(&o, &b, sizeof b);
    CHECK(!h_nvnBufferGetAddress(&o) && nneed == 1 && nreg == 2 && nlog == 1);   // nothing asked of the GPU's side, nothing registered
    CHECK(strstr(logged, "[RED] BufferGetAddress: a buffer without a memory pool"));
    CHECK(!h_nvnBufferMap(&o) && !h_nvnBufferGetAddress(&o) && nlog == 1);       // said once
    nlog = 0; p.flags = 2; const NVNmemoryPool *q = (const NVNmemoryPool *)&p;
    CHECK(h_nvnMemoryPoolMap(q) == mem && h_nvnMemoryPoolGetFlags(q) == 2 && h_nvnMemoryPoolGetSize(q) == sizeof mem && h_nvnMemoryPoolGetBufferAddress(q) == (uint64_t)(uintptr_t)mem && !nlog);
    p.flags = NVN_MEMORY_POOL_FLAGS_CPU_NO_ACCESS; CHECK(!h_nvnMemoryPoolMap(q) && !nlog);
    CHECK(!h_nvnMemoryPoolMap(NULL) && nlog == 1 && strstr(logged, "[RED] MemoryPoolMap: no memory pool given"));   // report #3841: read address 4
    CHECK(!h_nvnMemoryPoolGetFlags(NULL) && !h_nvnMemoryPoolGetSize(NULL) && !h_nvnMemoryPoolGetBufferAddress(NULL) && nlog == 1);
    // A pointer that is no buffer
    nlog = 0; nneed = nreg = 0; p.flags = 2; b.pool = &p; memcpy(&o, &b, sizeof b); program = UINT64_C(0x0100000000010000);
    CHECK(h_nvnBufferGetAddress(&o) && h_nvnBufferMap(&o) == mem + 64 && h_nvnBufferGetSize(&o) == 32 && h_nvnBufferGetMemoryPool(&o) == (void *)&p && h_nvnBufferGetMemoryOffset(&o) == 64);
    CHECK(!nread && !nlog && nneed == 1 && nreg == 1);                           // another game: no system call, its pool not looked up
    CHECK(nothing((const NVNbuffer *)(uintptr_t)0x10) && !nread && nlog == 1);   // report #8252: NULL+0x10, refused in every game, said once
    CHECK(strstr(logged, "[RED] BufferGetAddress: ") && strstr(logged, "is no buffer"));
    static const uint64_t outlast[] = {UINT64_C(0x0100DE70085E8000), UINT64_C(0x01008D4007A1E000)};
    for (int i = 0; i < 2; i++) {
        program = outlast[i]; live = &p; b.pool = &p; memcpy(&o, &b, sizeof b); nneed = nreg = nread = 0;
        CHECK(h_nvnBufferGetAddress(&o) == (uint64_t)(uintptr_t)(mem + 64) && h_nvnBufferMap(&o) == mem + 64 && h_nvnBufferGetSize(&o) == 32);
        CHECK(h_nvnBufferGetMemoryPool(&o) == (void *)&p && h_nvnBufferGetMemoryOffset(&o) == 64 && nread == 5 && nneed == 1 && nreg == 1);   // a real buffer: as before
        b.pool = (const pool_t *)(uintptr_t)0x6100000057; memcpy(&o, &b, sizeof b);
        CHECK(nothing(&o) && nneed == 1 && nreg == 1);                           // report #8274: readable, what it has for a memory pool is none
        live = NULL; b.pool = &p; memcpy(&o, &b, sizeof b); CHECK(nothing(&o));   // a pool finalized since
        live = &p; unreadable = &o; CHECK(nothing(&o)); unreadable = NULL;        // memory that is not there
        CHECK(nothing(NULL) && nneed == 1 && nreg == 1 && nlog == 1);
        b.pool = NULL; memcpy(&o, &b, sizeof b); CHECK(!h_nvnBufferGetAddress(&o) && h_nvnBufferGetSize(&o) == 32 && nlog == 1);   // no pool: as in the other games
    }
    printf("t_nvn_bufpool: ok\n"); return 0;
}
