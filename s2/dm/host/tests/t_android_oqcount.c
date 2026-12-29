// The samples-passed count (s2/dm/gfx/vk_android/vka_exec.c "Occlusion queries"): oq_body.h is that code, cut out of the source by the Makefile, over a pretend Vulkan whose
// queries hold what the draws passed. Unreal Engine 3 never resets the counter and takes End - Start over pairs of reports: a constant 1 in both hid every object it asked about
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef void *VkQueryPool; typedef void *VkCommandBuffer; typedef int VkResult; typedef void *VkDevice; typedef uint64_t VkDeviceSize; typedef uint32_t VkQueryResultFlags;
typedef void (*PFN_vkResetQueryPool)(VkDevice, VkQueryPool, uint32_t, uint32_t);
typedef VkResult (*PFN_vkGetQueryPoolResults)(VkDevice, VkQueryPool, uint32_t, uint32_t, size_t, void *, VkDeviceSize, VkQueryResultFlags);
enum { VK_QUERY_CONTROL_PRECISE_BIT = 1, VK_QUERY_RESULT_64_BIT = 1, VK_QUERY_RESULT_WITH_AVAILABILITY_BIT = 4, VK_DRIVER_ID_QUALCOMM_PROPRIETARY = 8 };
#define DM_GAME_OCCLUSION_SPLIT_PASS 0
#define VKA_ENV(k, d) (d)
typedef struct { int kind; uint32_t mode, v, type; uint64_t addr, q0, q1; } pop;
static struct { VkDevice dev; int driver_id; } V;
static VkCommandBuffer g_cb;
static pop g_ops[4096]; static int g_nops;
static void post(pop o) { g_ops[g_nops++] = o; }
static uint64_t g_res[16384]; static int64_t g_qopen = -1;
static void begin_q(VkCommandBuffer c, VkQueryPool p, uint32_t q, uint32_t f) { (void)c; (void)p; (void)f; g_qopen = q; g_res[q] = 0; }
static void end_q(VkCommandBuffer c, VkQueryPool p, uint32_t q) { (void)c; (void)p; (void)q; g_qopen = -1; }
static struct { void (*vkCmdBeginQuery)(VkCommandBuffer, VkQueryPool, uint32_t, uint32_t); void (*vkCmdEndQuery)(VkCommandBuffer, VkQueryPool, uint32_t); } vk = {begin_q, end_q};
static void vka_draw_run_break(void) {}
static int vka_rp_depth(void *a, void *b) { (void)a; (void)b; return 0; }
static void vka_draw_stats(void *a, uint64_t *s, void *b, void *c) { (void)a; (void)b; (void)c; if (s) *s = 0; }
static int vka_hung(void) { return 0; }
static VkResult replay_query(PFN_vkGetQueryPoolResults get, VkQueryPool pool, uint32_t first, uint32_t n, size_t size, void *out, VkDeviceSize st, VkQueryResultFlags f) { return get(V.dev, pool, first, n, size, out, st, f); }
static int g_oq;
static int oq_on(void) { return g_oq > 0; }
void vka_oq_pass_end(void); void vka_oq_draw(void);
static void vka_rp_end(void) { vka_oq_pass_end(); }
#include "oq_body.h"
static void ps_close(void) {}   // the pipeline statistics have their own part of the file
static void ps_draw(void) {}

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static void hreset(VkDevice d, VkQueryPool p, uint32_t f, uint32_t n) { (void)d; (void)p; (void)f; (void)n; }
static VkResult get(VkDevice d, VkQueryPool p, uint32_t f, uint32_t n, size_t s, void *out, VkDeviceSize st, VkQueryResultFlags fl) {
    (void)d; (void)p; (void)s; (void)st; (void)fl; uint64_t *r = out; for (uint32_t i = 0; i < n; i++) { r[2 * i] = g_res[f + i]; r[2 * i + 1] = 1; } return 0;
}
static void draw(uint64_t passed) { vka_oq_draw(); if (g_qopen >= 0) g_res[g_qopen] += passed; oq_lost(0); }
static oq_seg report(uint64_t *at) {   // OP_REPORT_COUNTER: a report that is not counted writes the constant 1
    oq_seg s = {0, 0, 0, 0}; if (!oq_report((uint64_t)(uintptr_t)at, 0, &s)) post((pop){2, 0, 0, 0, (uint64_t)(uintptr_t)at, 0, 0}); return s;
}
static void submit(void) {   // vka_exec.c sub_commit: the pass ends, a count without resets is flushed; then the completion thread runs the effects
    vka_rp_end(); oq_flush();
    for (int i = 0; i < g_nops; i++) { if (g_ops[i].kind == 2) { uint64_t r[2] = {1, 7}; memcpy((void *)(uintptr_t)g_ops[i].addr, r, 16); } else oq_done(&g_ops[i], 7); }
    g_nops = 0;
}

int main(void) {
    static uint64_t a[4][2]; g_cb = &fails; g_oq = 1; OQ.hreset = hreset; OQ.get = get; atomic_store(&g_oq_ready, OQ_N);
    // no reset ever: End - Start of a visible object, then of a hidden one
    draw(500); report(a[0]); draw(120); report(a[1]); vka_rp_end(); draw(0); report(a[2]); submit();
    CHECK(a[0][0] >= 1, "a first report read alone reads hidden");
    CHECK(a[1][0] - a[0][0] == 120, "visible object: End - Start is %llu, want 120", (unsigned long long)(a[1][0] - a[0][0]));
    CHECK(a[2][0] == a[1][0], "hidden object: End - Start is %llu, want 0", (unsigned long long)(a[2][0] - a[1][0]));
    // Start and End in two submissions
    report(a[0]); draw(30); submit(); draw(12); report(a[1]); submit();
    CHECK(a[1][0] - a[0][0] == 42, "over two submissions: %llu, want 42", (unsigned long long)(a[1][0] - a[0][0]));
    // many passes with no report: the ring does not fill, so a later pair still counts exactly
    for (int s = 0; s < 60; s++) { for (int p = 0; p < 1000; p++) { draw(1); vka_rp_end(); } submit(); }
    report(a[0]); draw(9); report(a[1]); submit();
    CHECK(a[1][0] - a[0][0] == 9 && !g_oqs_full, "after 60,000 passes with no report: %llu, want 9 (%llu draws found the ring full)", (unsigned long long)(a[1][0] - a[0][0]), (unsigned long long)g_oqs_full);
    // a game that resets: from 0, and its segment stays whole over a submission (the render conditions on the GPU read it)
    oq_reset(); draw(5); submit(); draw(6); vka_rp_end(); oq_seg s = report(a[3]); submit();
    CHECK(a[3][0] == 11 && s.fresh && s.q1 - s.q0 == 2, "with a reset: %llu, fresh %u, %llu queries", (unsigned long long)a[3][0], s.fresh, (unsigned long long)(s.q1 - s.q0));
    if (!fails) printf("t_android_oqcount: ok\n");
    return fails != 0;
}
