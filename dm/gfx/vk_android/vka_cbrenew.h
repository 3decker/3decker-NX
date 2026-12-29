// The replay's command buffers, each in a pool of its own and made anew now and then (DM_VK_CB_RENEW; vka_exec.c). A driver may keep a command buffer's memory at its
// largest recording: Turnip's reset frees every block of a stream but the last, which is the largest, and never makes the next one smaller; vkFreeCommandBuffers only puts
// the command buffer on its pool's list. Only destroying the pool gives the memory back. With 8 slots of up to 81 command buffers, each met its own largest recording
// sooner or later and kept it, so the driver's memory rose for hours while everything the replay counts stayed level.
#ifndef VKA_CBRENEW_H
#define VKA_CBRENEW_H
#include <stdint.h>
#include <vulkan/vulkan_core.h>

typedef struct { VkCommandPool pool; VkCommandBuffer cb; } vka_cbr;
typedef struct { PFN_vkCreateCommandPool create; PFN_vkAllocateCommandBuffers alloc; PFN_vkDestroyCommandPool destroy; } vka_cbr_fns;

// A new pool with its command buffer in *c. The old pair goes only once the new one is there; without it the old one stays. 1: made
static inline int vka_cbr_make(const vka_cbr_fns *f, VkDevice dev, uint32_t qf, vka_cbr *c) {
    vka_cbr n = {VK_NULL_HANDLE, VK_NULL_HANDLE};
    VkCommandPoolCreateInfo pi = {.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, .queueFamilyIndex = qf};
    if (f->create(dev, &pi, NULL, &n.pool)) return 0;
    VkCommandBufferAllocateInfo ai = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = n.pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1};
    if (f->alloc(dev, &ai, &n.cb)) { f->destroy(dev, n.pool, NULL); return 0; }
    if (c->pool) f->destroy(dev, c->pool, NULL);
    *c = n;
    return 1;
}
// Which of a slot's n command buffers is made anew at its use number `use` (from 1), or -1: one each `every` uses, in turn, whether or not the recordings of late
// reached it (a part only a rare long submission has keeps its memory all the same). The slots, used one after the other, take their turns at different uses
static inline int vka_cbr_turn(uint32_t use, int every, unsigned slot, unsigned nslot, int n) {
    if (every <= 0 || n <= 0) return -1;
    uint64_t t = (uint64_t)use + (uint64_t)slot * (unsigned)every / nslot;
    return t % (unsigned)every ? -1 : (int)(t / (unsigned)every % (unsigned)n);
}
#endif
