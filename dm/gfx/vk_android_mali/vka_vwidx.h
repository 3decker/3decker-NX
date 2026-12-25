// 3DECKER-NX: the sparse window of an index buffer that lies in several pieces of memory (vka_mem.c vka_vwin_index, DM_VK_IB_VWIN): which range the window takes, and whether
// its pieces hold what the draw reads. Independent of device state: dm/host/tests/t_android_vwidx.c builds it alone. The need was found by Polar (hidayat077/Polar, MIT) on
// Immortals Fenyx Rising, which copies such index buffers together (DM_VK_VPOOL_IB); no code of it is here
#pragma once
#include <stdint.h>

typedef struct { uint64_t v, n; } vwix_piece;   // [v, v + n) of the virtual range has memory
// At most this many bytes of a buffer go into one window (an indirect draw's index range is known to the GPU only: its buffer's rest is taken)
#define VWIX_MAX_SPAN (UINT64_C(64) << 20)
#define VWIX_BLOCK (UINT64_C(8) << 20)

// A sparse bind needs the window's offset and the memory's to be multiples of the granule. phase: addr's memory offset in its granule; the window then starts phase bytes before
// addr. [*lo, *hi): the smallest window over [addr, addr + len)
static inline void vwix_small(uint64_t addr, uint64_t len, uint64_t phase, uint64_t gran, uint64_t *lo, uint64_t *hi) {
    *lo = addr - phase; *hi = *lo + (phase + len + gran - 1) / gran * gran;
}
// The same window grown to a block of VWIX_BLOCK, so that the many small index buffers of one virtual pool share a window: there are few. It starts where any address of the
// block with the same phase would start it, and the small window's end stays inside
static inline void vwix_block(uint64_t gran, uint64_t *lo, uint64_t *hi) {
    uint64_t a = *lo - *lo % VWIX_BLOCK / gran * gran, b = a + VWIX_BLOCK;
    *lo = a; if (b > *hi) *hi = b;
}
// 1: the pieces (by address) hold all of [addr, addr + len). An index read from a hole is 0: triangles across the screen, worse than a draw left out
static inline int vwix_holds(const vwix_piece *p, int n, uint64_t addr, uint64_t len) {
    uint64_t pos = addr, end = addr + len;
    for (int i = 0; i < n && pos < end; i++) if (p[i].v <= pos && pos < p[i].v + p[i].n) pos = p[i].v + p[i].n;
    return len && pos >= end;
}
