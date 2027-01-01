"""A virtual buffer has a GPU address even though Android cannot alias its pages for CPU reads."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import hostcc  # noqa: E402

GFX = Path(__file__).resolve().parents[2] / "gfx"


def function(source, start):
    i = source.index(start)
    return source[i:source.index("\n}", i) + 2] + "\n"


LATE = "static pthread_mutex_t g_late_mu = PTHREAD_MUTEX_INITIALIZER; static struct { uint64_t a, n; } g_late[64]; static _Atomic int g_nlate;\n"


class SparseBuffers(unittest.TestCase):
    @hostcc.posix_only('the thread pointer (__builtin_thread_pointer) and MAP_FIXED')
    def test_virtual_gpu_ranges(self):
        nvn = (GFX / "nvn/hle_nvn.c").read_text(encoding="utf-8")
        mem, draw, replay = [(GFX / f"vk_android/vka_{name}.c").read_text(encoding="utf-8") for name in ("mem", "draw", "exec")]
        code = r"""
#include <assert.h>
#include <stdint.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include "nvn_mapring.h"
#include "vka_vwin.h"
#define die(...) abort()
#define VRED(...) (errors++)
#define VRED_ONCE VRED
typedef void pool_t;
typedef uint64_t VkBuffer, VkDeviceSize;
typedef struct { uint64_t buffer, offset, range; } VkDescriptorBufferInfo;
typedef struct { uint64_t src, dst, size; } VkBufferCopy;
#define VK_NULL_HANDLE 0
#define VLOG(...) ((void)0)
static int copy_holes = 1;
#define VKA_ENV(name, d) (strcmp(name, "DM_VK_COPY_HOLES") ? (d) : copy_holes)
#define SPLS(x) ((void)0)
#define SPL_ASKED(x) ((void)(x))
#define SPL_WALKED(x) ((void)(x))
#define SPL_CNT(x) ((void)0)
enum { SPW_RUN, VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, VK_BUFFER_CREATE_SPARSE_BINDING_BIT = 1, VK_BUFFER_CREATE_SPARSE_RESIDENCY_BIT = 2, VK_BUFFER_USAGE_TRANSFER_SRC_BIT = 0,
       VK_BUFFER_USAGE_TRANSFER_DST_BIT = 0, VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT = 0, VK_BUFFER_USAGE_STORAGE_BUFFER_BIT = 0, VK_BUFFER_USAGE_INDEX_BUFFER_BIT = 0, VK_BUFFER_USAGE_VERTEX_BUFFER_BIT = 0,
       VK_BUFFER_USAGE_INDIRECT_BUFFER_BIT = 0, VK_BUFFER_USAGE_UNIFORM_TEXEL_BUFFER_BIT = 0, VK_BUFFER_USAGE_STORAGE_TEXEL_BUFFER_BIT = 0 };
typedef int VkResult; typedef uint64_t VkDeviceMemory;
typedef struct { int sType, flags; uint64_t size; int usage; } VkBufferCreateInfo;
typedef struct { uint64_t size, alignment; uint32_t memoryTypeBits; } VkMemoryRequirements;
enum { VK_DRIVER_ID_QUALCOMM_PROPRIETARY = 8 };
static struct { uint64_t sb_range; int dev, sparse_buf; uint32_t guest_type; int driver_id; } V = {65536, 0, 1, 0, 18};
static int errors, copies, g_cb = 1;
static uint64_t ssbo_piece; static int g_crumb_lv;
static void ssbo_unplaced(uint64_t a, uint64_t n, int mapped) { errors++; }
static uint64_t g_late_left; static int nvn_pool_missed(uint64_t a, uint64_t *left) { return 0; }
static void prefix_dropped(uint64_t a, uint64_t n, const char *op, unsigned missing) {}
static void prefix_transfer_note(VkBuffer b, VkDeviceSize o, VkDeviceSize n, const char *op) {}
static void prefix_update_drop(uint64_t a, uint64_t n, uint64_t issued, const char *op) {}
typedef int VkCommandBuffer;
#define vka_update_inline(...) 0   // through staging here
static uint64_t vka_storage_view(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o) { return 0; }
#define vka_pool_need_virtual mtl_pool_need
static uint64_t need, recorded, copied; static uint8_t *bytes[3];   // bytes: when set, copies and fills act on the buffers' memory
static void mtl_pool_need(const void *p, uint64_t n, const char *why) {
    assert(!pthread_mutex_trylock(&g_vp_mu));
    pthread_mutex_unlock(&g_vp_mu);
    need = (uintptr_t)p;
    recorded += n;
}
typedef struct { uintptr_t lo, hi; VkBuffer buf; uint32_t head; VkDeviceMemory mem; uint64_t id; } seg_view;
typedef seg_view seg_t;
static seg_view sg[2], *g_sg = sg; static int g_nsg = 2;   // sorted by address, as sg_find needs
static pthread_rwlock_t g_rw = PTHREAD_RWLOCK_INITIALIZER;
static _Atomic uint64_t g_sg_gen = 1; static _Atomic uint32_t vka_seg_gen; static _Atomic(void *) g_rlc_tp;
_Atomic uintptr_t nvn_vp_lo = UINTPTR_MAX, nvn_vp_hi;
_Atomic int vka_vp_bits = 1;   // DM_VK_VPOOL's default
int vka_vp_bits_init(void) { return 1; }
uint64_t vka_mem_gen(void) { return g_sg_gen; }
int vka_map_ranges(void) { return 1; }
uint64_t nvn_sparse_gen(void); uint64_t vka_map_gen(void) { return g_sg_gen + nvn_sparse_gen(); }
void nvn_sparse_late(uint64_t a, uint64_t n);
uint64_t vka_frame(void) { return 1; }
static int vka_hung(void) { return 0; }
static uint64_t vka_rp_fence(void) { return 1; }
static void vka_after(uint64_t f, void (*fn)(void *), void *arg) { fn(arg); }
static int vks_timeline(void) { return 1; }
static void vks_buf_forget(VkBuffer b) {}
// What the GPU sees through the one window the test makes: a page's memory and offset, 0 where nothing is bound
enum { WINDOW = 77, WINDOW_PAGES = (128 << 20) >> 12 };
static struct { uint64_t mem, off; } seen[WINDOW_PAGES];
static int vks_buf_bind(VkBuffer b, uint64_t at, uint64_t n, VkDeviceMemory mem, uint64_t off) {
    assert(b == WINDOW && !((at | n | off) & 0xfff) && at + n <= 128 << 20);
    for (uint64_t i = 0; i < n; i += 0x1000) { seen[(at + i) >> 12].mem = mem; seen[(at + i) >> 12].off = mem ? off + i : 0; }
    return 1;
}
static VkResult create(int d, const VkBufferCreateInfo *i, void *a, VkBuffer *b) { assert(i->size == 128 << 20); *b = WINDOW; return 0; }
static void destroy(int d, VkBuffer b, void *a) {}
static void requirements(int d, VkBuffer b, VkMemoryRequirements *r) { *r = (VkMemoryRequirements){128 << 20, 4096, 1}; }
static const seg_view *lookup(uintptr_t a, seg_view *tmp) {
    for (int i = 0; i < 2; i++) if (sg[i].lo <= a && a < sg[i].hi) return sg + i;
    return NULL;
}
static void copy(int cb, VkBuffer a, VkBuffer b, int n, VkBufferCopy *c) {
    if (bytes[1]) { memcpy(bytes[b] + c->dst, bytes[a] + c->src, c->size); copies++; return; }
    assert(a == 1 && b == 2 && n == 1 && c->src == copied);
    copied += c->size; copies++;
}
static uint64_t filled;
static void fill(int cb, VkBuffer b, uint64_t o, uint64_t n, uint32_t v) {
    if (bytes[1]) { assert(!((o | n) & 3)); for (uint64_t i = 0; i < n; i += 4) memcpy(bytes[b] + o + i, &v, 4); filled += n; return; }
    assert(b == 2 && v == 42 && !(o & 3)); filled += n;
}
static struct {
    void (*vkCmdCopyBuffer)(int, VkBuffer, VkBuffer, int, VkBufferCopy *);
    void (*vkCmdFillBuffer)(int, VkBuffer, uint64_t, uint64_t, uint32_t);
    void (*vkCmdUpdateBuffer)(int, VkBuffer, uint64_t, uint64_t, const void *);
    VkResult (*vkCreateBuffer)(int, const VkBufferCreateInfo *, void *, VkBuffer *);
    void (*vkDestroyBuffer)(int, VkBuffer, void *);
    void (*vkGetBufferMemoryRequirements)(int, VkBuffer, VkMemoryRequirements *);
} vk = {copy, fill, NULL, create, destroy, requirements};
typedef struct { uint8_t *ptr; uint64_t off, buf; } vka_span;
static uint8_t scratch[64], *big;
static int vka_scratch(uint64_t n, int align, vka_span *s) {
    if (big) { *s = (vka_span){big, 0, 1}; return 1; }
    assert(n <= sizeof scratch); *s = (vka_span){scratch, 0, 1}; return 1;
}
#define vka_tex_gw_fill(d,n,v) (write_dst = (d))
#define vka_tex_gw_update(d,n,data) (write_dst = (d))
static uint64_t write_dst;
#define vka_tex_gw_copy(cb,s,d,n) (write_dst = (d))
"""
        structures = nvn[nvn.index("enum { NVRUN ="):nvn.index("static struct vpool *vpool_of(")]
        code = code.replace("typedef void pool_t;", "typedef void pool_t;\n" + structures)
        code += nvn[nvn.index("static const vpte *vpt_get("):nvn.index("static int vpool_map(")]
        code += function(nvn, "static struct vpool *vpool_at(")
        code += nvn[nvn.index("enum { BUF_REPLAY"):nvn.index("uint64_t nvn_sparse_buffer_run(")]
        code += function(nvn, "uint64_t nvn_sparse_buffer_run(")
        code += function(nvn, "static void sparse_buffer_place(uint64_t a, uint64_t n, int record) {")
        code += function(nvn, "static void sparse_buffer_need(uint64_t a,")
        code += function(mem, "uint64_t vka_addr_run(")
        code += function(nvn, "void nvn_sparse_late(").replace("void nvn_sparse_late(", LATE + "void nvn_sparse_late(")
        code += function(nvn, "int nvn_sparse_runs(")
        code += "uint64_t nvn_sparse_gen(void) { return g_vp_gen; }\n"
        head = (GFX / "vk_android/vka.h").read_text(encoding="utf-8")
        code += "\n".join(line for line in head.splitlines() if line.startswith(("enum { VKA_VP_VTX", "static inline int vka_vp_on(", "static inline int vka_vp_maybe("))) + "\n"
        code += function(mem, "static int sg_find(")
        code += mem[mem.index("static uint64_t vp_run("):mem.index("// The GPU writes [addr, addr + n) of a virtual pool: the textures")]
        code += function((GFX / "vk_android/vka.h").read_text(encoding="utf-8"), "static inline int vka_indirect_range(")
        code += function(draw, "static int mdi_ranges(")
        code += "static int short_fix(uint64_t addr, uint64_t want, uint64_t run, int writes, int whole_pool, const char *what, VkBuffer *b, VkDeviceSize *o) { return 0; }\n"   # no copy of a cut range here (test_short_ranges.py)
        code += function(draw, "static int ssbo_desc(")
        code += function(nvn, "int nvn_sparse_in(").split("\n")[0] + "\n"
        code += function(replay, "static uint64_t hole_run(") + "static void buf_fill(uint64_t dst, uint64_t n, uint32_t value);\n"
        code += function(replay, "static void fill_range(")
        code += function(replay, "static void buf_copy(")
        code += function(replay, "static void buf_fill(uint64_t dst, uint64_t n, uint32_t value) {")
        code += function(replay, "static void buf_update(")
        code += r"""
int main(void) {
    static _Alignas(4096) uint8_t phys[0x5000], reservation[0x6000];   // (the pool is the first POOL bytes: what follows it is nobody's)
    enum { POOL = 0x4000 };
    const uint64_t va = (uintptr_t)reservation, pa = (uintptr_t)phys, src = 0x40000000ull;
    vpte *pt[] = {NULL};
    struct vpool v = {.base=reservation, .len=POOL, .size=POOL, .pt=pt};
    struct vpool *pool = &v; g_vp = &pool; g_nvp = 1;
    // (the copies' source is a made-up address below the program's own memory)
    sg[0] = (seg_view){src, src + 0x4000, 1, 0, 11, 1}; sg[1] = (seg_view){pa, pa + sizeof phys, 2, 0, 22, 2};
    nvn_vp_lo = va; nvn_vp_hi = va + POOL;
    vpt_set(&v, 0, 0x2000, phys + 0x1000);
    vpt_set(&v, 0x2000, 0x1000, phys);
    uint64_t p, b, o, cb, co;
    assert(!vka_addr_run(va, 4, &b, &o));  // no CPU alias
    assert(!nvn_sparse_buffer_run(va, 0, &p));
    assert(nvn_sparse_buffer_run(va + 0xff0, 0x3000, &p) == 0x1010 && p == pa + 0x1ff0);
    assert(!nvn_sparse_buffer_run(va + 0x3000, 4, &p));
    sparse_buffer_need(va + 0x180, 48);
    assert(need == pa + 0x1180 && recorded == 48);
    buf_copy(src, va + 0x180, 48);
    assert(copied == 48 && copies == 1 && write_dst == pa + 0x1180);
    copied = copies = 0;
    buf_copy(src, va + 0x1ff0, 48);
    assert(copied == 48 && copies == 2 && write_dst == pa);
    VkDescriptorBufferInfo bi;
    assert(ssbo_desc(va + 0xff0, 48, 0, 0, &bi, &p) && bi.buffer == 2 && bi.offset == 0x1ff0 && bi.range == 48);
    assert(mdi_ranges(va + 0xff0, va, 3, 20, 20, &b, &o, &cb, &co) && o == 0x1ff0 && co == 0x1000);
    assert(!mdi_ranges(va + 0x1ff0, va, 3, 20, 20, &b, &o, &cb, &co));
    assert(!mdi_ranges(va + 1, va, 1, 16, 16, &b, &o, &cb, &co));
    assert(!mdi_ranges(va, va + 1, 1, 16, 16, &b, &o, &cb, &co));
    buf_copy(pa + 0x1000, va, 48);  // identical physical range
    assert(copies == 2 && !errors);
    buf_copy(pa + 0x1008, va, 48);  // overlapping aliases
    assert(copies == 2 && errors == 1);
    buf_fill(va + 0x1ff0, 48, 42);
    assert(filled == 48 && write_dst == pa);
    copied = copies = 0;
    buf_update(phys, va + 0x1ff0, 48);
    assert(copied == 48 && copies == 2 && write_dst == pa);
    assert(!ssbo_desc(va + 0x1ff0, 48, 0, 0, &bi, &p));
    assert(errors == 2);
    sparse_buffer_need(va + 0x1ff0, 48);
    assert(recorded == 96 && need == pa);
    vpt_set(&v, 0, 0x1000, phys + 0x4000);
    assert(ssbo_desc(va, 64, 0, 0, &bi, &p) && bi.offset == 0x4000);
    sg[1].head = 0x100;
    assert(ssbo_desc(va, 64, 0, 0, &bi, &p) && bi.offset == 0x4100 && p == pa + 0x4000);
    sg[1].head = 0;
    vpt_set(&v, 0, 0x1000, NULL);
    assert(!ssbo_desc(va, 64, 0, 0, &bi, &p));
    assert(ssbo_desc(pa, 64, 0, 0, &bi, &p) && bi.offset == 0);
    assert(p == pa);
    sparse_buffer_need(va + 0x3000, 64);  // recorded before mapping
    assert(recorded == 96);
    vpt_set(&v, 0x3000, 0x1000, phys + 0x3000);
    sparse_buffer_place(va + 0x3000, 0x1000, 0);
    assert(need == pa + 0x3000 && recorded == 96 + 0x1000);
    vpt_set(&v, 0, 0x1000, phys + 0x4000);
    sparse_buffer_place(va, 0x1000, 0);
    assert(need == pa + 0x4000 && recorded == 96 + 0x2000);
    v.len = 0x1800;
    assert(nvn_sparse_buffer_run(va + 0x1000, 0x1000, &p) == 0x800);
    assert(!nvn_sparse_buffer_run(va + 0x1800, 1, &p));
    // An untouched page of the same virtual pool never triggers placement on a new mapping.
    v.len = POOL;
    v.buffer_pages[0] = 1u << 1;
    vpt_set(&v, 0, 0x4000, phys);
    sparse_buffer_place(va, 0x4000, 0);
    assert(need == pa + 0x1000 && recorded == 96 + 0x3000);
    // Unmapped pages in copies, fills and inline updates: read as zeros, writes dropped, and the rest of the command is made. va: page 0 mapped, 1 and 2 not, 3 mapped
    static uint8_t plain[0x4000], inl[0x4000]; bytes[1] = plain; bytes[2] = phys; errors = 0;
    vpt_set(&v, 0, 0x4000, NULL); vpt_set(&v, 0, 0x1000, phys); vpt_set(&v, 0x3000, 0x1000, phys + 0x1000);
    memset(phys, 0x11, sizeof phys); memset(plain, 0x22, sizeof plain); copies = 0; filled = 0;
    buf_copy(va + 0x800, src, 0x3000);   // from it
    for (int i = 0; i < 0x4000; i++) assert(plain[i] == (i < 0x800 || (i >= 0x2800 && i < 0x3000) ? 0x11 : i < 0x2800 ? 0 : 0x22));
    assert(copies == 2 && filled == 0x2000 && !errors);
    memset(plain, 0x33, sizeof plain); buf_copy(src, va + 0x800, 0x3000);   // into it
    for (int i = 0; i < 0x3000; i++) assert(phys[i] == ((i >= 0x800 && i < 0x1800) ? 0x33 : 0x11));
    buf_fill(va, 0x4000, 0x44444444);
    for (int i = 0; i < 0x3000; i++) assert(phys[i] == (i < 0x2000 ? 0x44 : 0x11));
    memset(inl, 0x55, sizeof inl); big = plain; buf_update(inl, va + 0x800, 0x3000); big = NULL;
    for (int i = 0; i < 0x3000; i++) assert(phys[i] == ((i >= 0x800 && i < 0x1800) ? 0x55 : i < 0x2000 ? 0x44 : 0x11));
    buf_copy(va + 0x1000, va + 0x2000, 0x2000);   // a hole into a hole, then a hole into a mapped page
    for (int i = 0; i < 0x3000; i++) assert(phys[i] == (i < 0x800 ? 0x44 : i < 0x1000 ? 0x55 : i < 0x2000 ? 0 : 0x11));
    assert(!errors);
    buf_fill(va + 0x3000, 0x2000, 0); assert(errors == 1);   // past the pool there is no hole: it ends there, as ever
    vpt_set(&v, 0x1000, 0x1000, (const uint8_t *)0x1000); buf_fill(va, 0x4000, 0x66666666);   // a mapped page the GPU has no memory for ends it too
    assert(errors == 2 && phys[0] == 0x66 && !phys[0x1000]);
    copy_holes = 0; vpt_set(&v, 0x1000, 0x1000, NULL); buf_fill(va, 0x4000, 0x77777777);   // the switch: as before
    assert(errors == 3 && phys[0] == 0x77 && !phys[0x1000]);
    bytes[1] = NULL;
    // Every operand resolved (DM_VK_VPOOL=511, the RE Engine games), with the replay thread's memo: a range over a hole is one buffer, the hole unbound (it reads 0)
    vka_vp_bits = 511; g_rlc_tp = __builtin_thread_pointer(); errors = 0;
    vpt_set(&v, 0, 0x4000, NULL); vpt_set(&v, 0, 0x1000, phys + 0x4000); vpt_set(&v, 0x2000, 0x1000, phys + 0x1000);
    for (int again = 0; again < 2; again++) {
        assert(ssbo_desc(va, 0x3000, 1, 0, &bi, &p) && bi.buffer == WINDOW && bi.range == 0x3000 && !errors);
        uint64_t at = bi.offset >> 12;
        assert(seen[at].mem == 22 && seen[at].off == 0x4000 && !seen[at + 1].mem && seen[at + 2].mem == 22 && seen[at + 2].off == 0x1000);
    }
    assert(ssbo_desc(va, 0, 1, 0, &bi, &p) && bi.buffer == WINDOW && bi.range == V.sb_range);   // a list bound with no size
    vpt_set(&v, 0x2000, 0x1000, NULL); vpt_set(&v, 0x1000, 0x1000, phys);   // the window follows the mappings
    assert(ssbo_desc(va, 0x3000, 1, 0, &bi, &p) && bi.buffer == WINDOW);
    assert(seen[(bi.offset >> 12) + 1].mem == 22 && !seen[(bi.offset >> 12) + 1].off && !seen[(bi.offset >> 12) + 2].mem);
    vpt_set(&v, 0, 0x4000, NULL);
    assert(!ssbo_desc(va, 0x3000, 1, 0, &bi, &p) && errors == 1);   // nothing mapped: no buffer (a null descriptor)
    g_nvp = 0; free(v.buffer_pages); v.buffer_pages = NULL;
    assert(!nvn_sparse_buffer_run(va + 0x1000, 4, &p));
    for (int i = 0; i < g_nvw; i++) free(g_vw[i].p);
    free(pt[0]);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "sparse.c"
            source.write_text(code, encoding="utf-8")
            exe = source.with_suffix("")
            hostcc.run(["cc", "-std=gnu11", "-Werror", "-fsanitize=address,undefined",
                            "-pthread", "-I", GFX / "nvn", "-I", GFX / "vk_android", source, "-o", exe], check=True)
            subprocess.run([exe], check=True)


if __name__ == "__main__":
    unittest.main()
