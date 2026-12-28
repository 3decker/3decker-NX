// Command memory (hle_nvn.c, nvn_cmdmem.h): cmdmem_body.h is hle_nvn.c's own code from align8 to EndRecording, cut out by the Makefile. Two games' patterns:
// - Cars 3's memory callback fences the chunk it retires on the buffer it is asked to feed, before it adds memory: the host called the callback again until the stack ran out
// - Pokemon Mystery Dungeon: Rescue Team DX reads GetCommandMemoryUsed before EndRecording and adds its next memory there: on top of the list's END
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "nvn_obj.h"
#include "nvn_cmdmem.h"
#ifndef S2
#include "nvn_ctlmem.h"
#include "nvn_cmdlast.h"
#include "nvn_hostseg.h"
#include "nvn_cmdarena.h"
#endif
#define DM_GAME_CMD_RECLAIM_WRITE 0
#define LOG(...) ((void)0)
#define LOGQ(g, ...) ((void)0)
#define die(...) do { printf("die: "); printf(__VA_ARGS__); printf("\n"); exit(1); } while (0)
#define CB(c) ((cmd_t *)(c))
#define NVN(name, ret, ...) static ret h_##name(__VA_ARGS__)
#define OP_RESERVE 16
typedef struct { const char *name; uint8_t *base; } module_t;
static module_t *module_of(void *p) { (void)p; return NULL; }
static int cmd_cb_fault(void *a, int w, void *u) { (void)a; (void)w; (void)u; return 0; }
static void dm_fault_hook_register(int (*f)(void *, int, void *)) { (void)f; }
static int dm_ue_malloc_ue4_20(void) { return 0; }
static void dm_guest_write_prepare(void *p, size_t n) { (void)p; (void)n; }
static uint64_t g_f; uint64_t dm_nvn_frame_count(void) { return g_f; }
#ifndef S2   // save states off (hle_savestate.h): segments are malloc's
typedef struct { uintptr_t lo; size_t n; } ss_range;
enum { PROT_READ = 1, PROT_WRITE = 2 };
static int dm_ss_on(void) { return 0; }
static void *plat_map_at(uint64_t at, size_t n, int prot) { (void)at; (void)n; (void)prot; return NULL; }
#endif
#include "cmdmem_body.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static uint64_t g_mem[1 << 15]; static pool_t g_pool; static NVNcommandBuffer g_c, g_c2; static int g_depth, g_deepest, g_cross; static size_t g_next;
static void rec(NVNcommandBuffer *c, uint32_t op) { uint8_t *p = cmd_alloc(CB(c), 48); put_hdr(p, op, 48); }
static void add(NVNcommandBuffer *c, size_t off, size_t n) { h_nvnCommandBufferAddCommandMemory(c, (const NVNmemoryPool *)&g_pool, (ptrdiff_t)off, n); }
static void game_cb(NVNcommandBuffer *c, NVNcommandBufferMemoryEvent e, size_t need, void *d) {
    (void)e; (void)need; (void)d;
    if (++g_depth > g_deepest) g_deepest = g_depth;
    if (g_depth > 50) { printf("FAIL: the memory callback runs inside itself without end\n"); exit(1); }
    if (g_cross && c == &g_c) rec(&g_c2, OP_FENCE_SYNC);   // records on another buffer, whose callback records on this one
    rec(&g_c, OP_FENCE_SYNC);
    add(c, g_next, 512); g_next += 512; g_depth--;
}
static int walk(const uint8_t *p, int *fences) {   // the draws the replay finds from a handle to its END
    int n = 0; *fences = 0;
    for (int k = 0; k < 100000; k++) { op_hdr h; memcpy(&h, p, sizeof h); if (h.op == OP_END) return n; if (h.op == OP_JUMP) { memcpy(&p, p + 8, 8); continue; } n += h.op == OP_DRAW; *fences += h.op == OP_FENCE_SYNC; p += h.size; }
    return -1;
}

static void t_end(void) {
    int nf;
    // memory added at Used, read before EndRecording
    NVNcommandBuffer o; memset(&o, 0, sizeof o); memset(g_mem, 0xff, sizeof g_mem);
    add(&o, 0, 1024); h_nvnCommandBufferBeginRecording(&o); rec(&o, OP_DRAW); size_t used = CB(&o)->used; const uint8_t *a = (const uint8_t *)(uintptr_t)h_nvnCommandBufferEndRecording(&o);
    add(&o, used, 512); CHECK(CB(&o)->used == 8 && CB(&o)->cur == g_pool.mem + used + 8, "the next memory starts at +%td, used %llu", CB(&o)->cur - g_pool.mem, (unsigned long long)CB(&o)->used);
    CHECK(CB(&o)->end == g_pool.mem + used + 512, "its end moved");
    h_nvnCommandBufferBeginRecording(&o); rec(&o, OP_DRAW); rec(&o, OP_DRAW); const uint8_t *b = (const uint8_t *)(uintptr_t)h_nvnCommandBufferEndRecording(&o);
    CHECK(walk(a, &nf) == 1, "the first list runs on into the second: %d draws, want 1", walk(a, &nf)); CHECK(walk(b, &nf) == 2, "the second list");
    // past the END, elsewhere, and over an empty list (its END is its handle): as before
    used = CB(&o)->used; size_t at = (size_t)(CB(&o)->cur - g_pool.mem); add(&o, at, 512); CHECK(CB(&o)->used == 0 && CB(&o)->cur == g_pool.mem + at, "memory after the END"); (void)used;
    add(&o, 4096, 512); CHECK(CB(&o)->used == 0, "memory elsewhere");
    h_nvnCommandBufferBeginRecording(&o); h_nvnCommandBufferEndRecording(&o); add(&o, 4096, 512); CHECK(CB(&o)->used == 0 && CB(&o)->cur == g_pool.mem + 4096, "memory over an empty list");
}
#ifndef S2
// Sniper Elite 4: a list recorded once in a 1 KB slot, submitted every frame; its callback hands out memory of a ring that is recorded over later. With DM_NVN_CMD_OVERFLOW_HOST the
// list stays whole, and its segments go back when the slot is given out again
static int g_ring; static void ring_cb(NVNcommandBuffer *c, NVNcommandBufferMemoryEvent e, size_t need, void *d) { (void)e; (void)need; (void)d; g_ring++; add(c, 65536, 4096); }
static void t_overflow(void) {
    int nf; uint64_t lent = 0;
    for (int on = 0; on < 2; on++) {
        g_cmd_ovh = on; g_ring = 0; NVNcommandBuffer o; const uint8_t *a = NULL;
        for (int again = 0; again < 20; again++) {   // the slot recorded anew
            memset(&o, 0, sizeof o); CB(&o)->cb = ring_cb; add(&o, 0, 1024); h_nvnCommandBufferBeginRecording(&o); for (int i = 0; i < 40; i++) rec(&o, OP_DRAW);
            a = (const uint8_t *)(uintptr_t)h_nvnCommandBufferEndRecording(&o); if (!again) lent = g_hostseg_bytes;
        }
        CHECK(walk(a, &nf) == 40, "switch %d: the list has %d draws, want 40", on, walk(a, &nf)); CHECK((g_ring == 0) == on, "switch %d: the callback ran %d times", on, g_ring);
        CHECK(g_hostseg_bytes == lent, "switch %d: segments of a slot recorded anew are not given back", on);
        NVNcommandBuffer f; memset(&f, 0, sizeof f); add(&f, 65536, 4096); h_nvnCommandBufferBeginRecording(&f); rec(&f, OP_FENCE_SYNC); h_nvnCommandBufferEndRecording(&f);   // the ring's next frame
        int n = walk(a, &nf); CHECK((n == 40 && !nf) == on, "switch %d: after the ring went round the list has %d draws, %d fences", on, n, nf);
    }
    g_cmd_ovh = 0;
}
// SnowRunner: an empty list in a buffer with 64 KB of command memory and no control memory, as its crash reports show it. With DM_NVN_CTL_MEM the game's callback is asked for control
// memory and the list counts nothing; a list with commands stays the same in both
static int g_ask_cmd, g_ask_ctl, g_give; static uint64_t g_ctl[64];
static void ask_cb(NVNcommandBuffer *c, NVNcommandBufferMemoryEvent e, size_t need, void *d) {
    (void)d; if (e != NVN_COMMAND_BUFFER_MEMORY_EVENT_OUT_OF_CONTROL_MEMORY) { g_ask_cmd++; return; }
    CHECK(need == 8, "asked for %zu bytes of control memory", need); g_ask_ctl++; if (g_give) h_nvnCommandBufferAddControlMemory(c, g_ctl, 16);
}
static void t_control(void) {
    int nf;
    for (int on = 0; on < 2; on++) for (g_give = 0; g_give < 2; g_give++) {
        g_ctl_mem = on; g_ask_cmd = g_ask_ctl = 0; NVNcommandBuffer o; memset(&o, 0, sizeof o); CB(&o)->cb = ask_cb; add(&o, 0, 65536);
        h_nvnCommandBufferBeginRecording(&o); const uint8_t *a = (const uint8_t *)(uintptr_t)h_nvnCommandBufferEndRecording(&o);
        CHECK(a && walk(a, &nf) == 0, "switch %d: an empty list does not end", on); CHECK(!CB(&o)->recording && CB(&o)->used == (on ? 0 : 8), "switch %d: an empty list uses %llu", on, (unsigned long long)CB(&o)->used);
        CHECK(g_ask_ctl == (on ? g_give ? 1 : 2 : 0) && !g_ask_cmd, "switch %d: asked %d times for control memory, %d for command memory", on, g_ask_ctl, g_ask_cmd);
        CHECK(CB(&o)->ctl_ent == (on && g_give ? 8u : 0u), "switch %d: %u bytes of control memory taken", on, CB(&o)->ctl_ent);
        h_nvnCommandBufferBeginRecording(&o); rec(&o, OP_DRAW); const uint8_t *b = (const uint8_t *)(uintptr_t)h_nvnCommandBufferEndRecording(&o);
        CHECK(walk(b, &nf) == 1 && walk(a, &nf) == 0, "switch %d: a list after an empty one", on);
        if (on && g_give) { h_nvnCommandBufferBeginRecording(&o); h_nvnCommandBufferEndRecording(&o); CHECK(g_ask_ctl == 2 && CB(&o)->ctl_ent == 8, "a full block is not asked for again"); }
    }
    g_ctl_mem = 0;
}
#endif
int main(void) {
    int nf; g_pool.mem = (uint8_t *)g_mem; g_pool.size = sizeof g_mem; t_end();
#ifndef S2
    t_overflow(); t_control();
#endif
    memset(g_mem, 0xff, sizeof g_mem);
    // the callback records on its own buffer
    CB(&g_c)->cb = game_cb; CB(&g_c2)->cb = game_cb;
    for (g_f = 1; g_f < 2000; g_f++) {
        g_next = 0; add(&g_c, g_next, 512); g_next += 512;
        h_nvnCommandBufferBeginRecording(&g_c); for (int i = 0; i < 40; i++) rec(&g_c, OP_DRAW);
        const uint8_t *h = (const uint8_t *)(uintptr_t)h_nvnCommandBufferEndRecording(&g_c); int n = walk(h, &nf);
        if (n != 40 || !nf) { CHECK(0, "frame %d: the replay finds %d draws and %d fences, want 40 and some", (int)g_f, n, nf); break; }
    }
    CHECK(g_deepest == 1, "the callback ran %d deep", g_deepest);
    CHECK(g_hostseg_bytes <= 8u << 20, "the segments lent inside the callback are not given back: %llu KB", (unsigned long long)(g_hostseg_bytes >> 10));
    // two buffers whose callbacks record on each other
    g_cross = 1; g_deepest = 0; g_next = 0; h_nvnCommandBufferBeginRecording(&g_c2); h_nvnCommandBufferBeginRecording(&g_c); for (int i = 0; i < 40; i++) rec(&g_c, OP_DRAW);
    CHECK(walk((h_nvnCommandBufferEndRecording(&g_c2), (const uint8_t *)(uintptr_t)h_nvnCommandBufferEndRecording(&g_c)), &nf) == 40 && g_deepest <= 3, "across two buffers: %d deep", g_deepest);
    CHECK(!CB(&g_c)->in_cb && !CB(&g_c2)->in_cb, "a buffer is left marked as inside its callback");
    if (!fails) printf("t_nvn_cmdmem: ok\n");
    return fails != 0;
}
