// nvnBufferGetAddress / nvnBufferMap on a buffer without a memory pool, and unchanged with one: the host's own functions, cut out of hle_nvn.c (bufpool_body.h, by test_nvn_bufpool.py or the Makefile)
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define CHECK(c) do { if (!(c)) { printf("FAIL %d: %s\n", __LINE__, #c); return 1; } } while (0)
typedef struct { uint8_t *mem; uint32_t flags; uint64_t size; } pool_t;
typedef struct { uint32_t magic; const pool_t *pool; uint8_t reserved[8]; int64_t off; uint64_t size; } buf_t;   // as hle_nvn.c's
typedef struct { uint8_t b[48]; } NVNbuffer; typedef uint64_t NVNbufferAddress;
#define BF(b) ((const buf_t *)(b))
#define NVN(name, ret, ...) static ret h_##name(__VA_ARGS__)
#define NVN_MEMORY_POOL_FLAGS_CPU_NO_ACCESS 1
enum { SHK_BUFOBJ };
static char logged[512]; static int nlog, nneed, nreg, skip; static uint64_t last_at, last_n;
#define LOG(...) (nlog++, (void)snprintf(logged, sizeof logged, __VA_ARGS__))
static int shp_skip(int k, uint64_t a, uint64_t n) { (void)k; (void)a; (void)n; return skip; }
static void mtl_pool_need(const void *p, uint64_t n, const char *what) { (void)what; nneed++; last_at = (uint64_t)(uintptr_t)p; last_n = n; }
static void bufreg_put(const void *obj, uint64_t a, uint64_t n) { (void)obj; nreg++; last_at = a; last_n = n; }
#include "bufpool_body.h"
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
    printf("t_nvn_bufpool: ok\n"); return 0;
}
