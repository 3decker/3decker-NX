// The replay's command buffers made anew (DM_VK_CB_RENEW, vka_cbrenew.h), for the leak of Xenoblade Chronicles 3 on Turnip: over a megabyte a minute, for an hour, that no
// counter of the replay had. The driver here keeps what Turnip keeps: a command buffer's largest recording, until its pool is destroyed.
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include "../../gfx/vk_android/vka_cbrenew.h"

typedef struct { size_t kept; } drv_pool;   // kept: the largest recording, in kB
static int g_pools, g_fail_create, g_fail_alloc, g_order_bad;
static size_t g_kept;
static drv_pool *P(VkCommandPool p) { return (drv_pool *)(uintptr_t)p; }

static VkResult f_create(VkDevice d, const VkCommandPoolCreateInfo *ci, const VkAllocationCallbacks *a, VkCommandPool *out) {
    (void)d; (void)a; assert(ci->flags & VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT); assert(ci->queueFamilyIndex == 3);
    if (g_fail_create) return VK_ERROR_OUT_OF_HOST_MEMORY;
    *out = (VkCommandPool)(uintptr_t)calloc(1, sizeof(drv_pool)); g_pools++;
    return VK_SUCCESS;
}
static VkResult f_alloc(VkDevice d, const VkCommandBufferAllocateInfo *ai, VkCommandBuffer *out) {
    (void)d; assert(ai->commandBufferCount == 1);
    if (g_fail_alloc) return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    *out = (VkCommandBuffer)(uintptr_t)ai->commandPool;
    return VK_SUCCESS;
}
static void f_destroy(VkDevice d, VkCommandPool p, const VkAllocationCallbacks *a) {
    (void)d; (void)a; assert(p);
    if (g_pools < 2 && g_order_bad >= 0) g_order_bad = 1;   // (test_order: the old pool went before there was a new one)
    g_kept -= P(p)->kept; g_pools--; free(P(p));
}
static const vka_cbr_fns F = {f_create, f_alloc, f_destroy};
static void record(vka_cbr *c, size_t kb) { drv_pool *p = P(c->pool); if (kb > p->kept) { g_kept += kb - p->kept; p->kept = kb; } }

enum { NSLOT = 8, NCB = 81 };
// 80,000 submissions, the last 30,000 without a long one: most have 6 parts of 256 kB; one in 997 goes on for 60 parts and one part in 499 is a 4 MB one
static size_t play(int every, size_t *base) {
    static vka_cbr s[NSLOT][NCB]; int made[NSLOT] = {0};
    for (int i = 0; i < 80000; i++) {
        int k = i % NSLOT, parts = i % 997 == 996 && i < 50000 ? 60 : 6;
        int t = vka_cbr_turn((uint32_t)(i / NSLOT + 1), every, (unsigned)k, NSLOT, made[k]);
        assert(t < made[k]);
        if (t >= 0) assert(vka_cbr_make(&F, NULL, 3, &s[k][t]));
        for (int j = 0; j < parts; j++) {
            if (j == made[k]) { assert(vka_cbr_make(&F, NULL, 3, &s[k][j])); made[k]++; }
            record(&s[k][j], (i * 7 + j) % 499 == 0 && i < 50000 ? 4096 : 256);
        }
    }
    size_t kept = g_kept; *base = (size_t)NSLOT * 6 * 256;
    for (int k = 0; k < NSLOT; k++) for (int j = 0; j < made[k]; j++) { f_destroy(NULL, s[k][j].pool, NULL); s[k][j] = (vka_cbr){0}; }
    assert(!g_pools && !g_kept);
    return kept;
}
static void test_memory_goes_back(void) {
    size_t base, on, off;
    g_order_bad = -1;
    off = play(0, &base); assert(off > 10 * base);   // the leak: each command buffer at its largest
    on = play(32, &base); assert(on == base);        // rare long submissions and large parts are forgotten, those of parts no late submission had among them
}
static void test_new_before_old(void) {
    vka_cbr c = {0};
    g_order_bad = 0;
    assert(vka_cbr_make(&F, NULL, 3, &c) && c.cb && g_pools == 1);
    vka_cbr was = c;
    g_fail_create = 1; assert(!vka_cbr_make(&F, NULL, 3, &c)); g_fail_create = 0;
    assert(c.pool == was.pool && c.cb == was.cb && g_pools == 1);
    g_order_bad = -1;   // (the half-made new pool goes: not the old one)
    g_fail_alloc = 1; assert(!vka_cbr_make(&F, NULL, 3, &c)); g_fail_alloc = 0;
    assert(c.pool == was.pool && c.cb == was.cb && g_pools == 1);
    g_order_bad = 0;
    assert(vka_cbr_make(&F, NULL, 3, &c) && g_pools == 1 && !g_order_bad);
    f_destroy(NULL, c.pool, NULL);
}
static void test_one_at_a_time(void) {   // a frame of up to 8 submissions renews at most 2 command buffers, not one of each slot
    for (int i = 0; i < 4096; i++) {
        int n = 0;
        for (int j = i; j < i + NSLOT; j++) n += vka_cbr_turn((uint32_t)(j / NSLOT + 1), 32, (unsigned)(j % NSLOT), NSLOT, 7) >= 0;
        assert(n <= 2);
    }
}
int main(void) {
    test_memory_goes_back(); test_new_before_old(); test_one_at_a_time();
    puts("t_android_cbrenew: ok");
    return 0;
}
