// The guest's descriptor pools, made so that vkFreeDescriptorSets gives the sets back. Nintendo's Vulkan driver takes a set back from any pool; the
// Vulkan spec (and Turnip) only from a pool made with VK_DESCRIPTOR_POOL_CREATE_FREE_DESCRIPTOR_SET_BIT. Super Mario 3D All-Stars' Super Mario 64 makes
// its texture pool (maxSets 4096, combined image samplers) without the flag, allocates one set per texture and frees it with the texture: on Turnip
// the freed sets never come back, the pool runs out after 4096 textures, vkAllocateDescriptorSets fails (the game does not check: the set is 0) and its
// vkUpdateDescriptorSets on set 0 reads 0x50 inside the driver (SIGSEGV in vulkan.freedreno.so, about 30 s into the castle). DM_VK_GUEST_POOL_FREE=0:
// the pools as the game asks. Plain C: dm/host/tests/t_vk_layers.c checks it. Included by vk_android/vka_guest.c and vk_android_mali/vka_guest.c.
#pragma once
#include <stdint.h>

#define GUEST_POOL_FREE_BIT 0x1u   // VK_DESCRIPTOR_POOL_CREATE_FREE_DESCRIPTOR_SET_BIT

// The flags to make a guest's pool with (on: DM_VK_GUEST_POOL_FREE); *added: 1 where the host added the bit
static inline uint32_t guest_pool_flags(uint32_t flags, int on, int *added) {
    int add = on && !(flags & GUEST_POOL_FREE_BIT);
    if (added) *added = add;
    return add ? flags | GUEST_POOL_FREE_BIT : flags;
}
