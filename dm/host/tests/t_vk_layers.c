// The guest's instance layers less the Switch's own VK_LAYER_NN_* (dm/gfx/vk_android/vka_guest_layers.h): Super Mario 3D All-Stars' Super Mario Sunshine asks for
// VK_LAYER_NN_vi_swapchain, which Android's loader refuses with VK_ERROR_LAYER_NOT_PRESENT; any other layer is passed on in its order.
// And the guest instance's Vulkan version (guest_instance_api_for_loader, guest_instance_has_props2): Super Mario 64's instance asks for 1.0, and on Turnip
// Android's loader then jumped to 0 for vkGetPhysicalDeviceFeatures2 and vkGetPhysicalDeviceImageFormatProperties2.
// And the guest's descriptor pools (guest_pool_flags, vka_guest_pool.h): Super Mario 64's texture pool, made without FREE_DESCRIPTOR_SET, gets it.
#include "../../gfx/vk_android/vka_guest_layers.h"
#include "../../gfx/vk_android/vka_guest_pool.h"
#include <assert.h>
#include <stdio.h>

#define V(ma, mi) (((uint32_t)(ma) << 22) | ((uint32_t)(mi) << 12))

int main(void) {
    int checks = 0;
    const char *out[4];
    const char *sunshine[] = {"VK_LAYER_NN_vi_swapchain"};
    assert(guest_layers_keep(sunshine, 1, out) == 0); checks++;
    const char *mixed[] = {"VK_LAYER_KHRONOS_validation", "VK_LAYER_NN_vi_swapchain", "VK_LAYER_NN_other", "VK_LAYER_NNX"};
    assert(guest_layers_keep(mixed, 4, out) == 2); checks++;
    assert(!strcmp(out[0], "VK_LAYER_KHRONOS_validation") && !strcmp(out[1], "VK_LAYER_NNX")); checks++;
    assert(guest_layers_keep(NULL, 3, out) == 0); checks++;
    const char *none[] = {NULL};
    assert(guest_layers_keep(none, 1, out) == 1 && out[0] == NULL); checks++;   // a null name is the loader's to refuse

    // the layer in the instance's list, for a game that looks for it (vk_vi_layer): the count, an array that fits, one with room to spare, and ones too small
    static const struct { uint32_t have, room; int list, r; uint32_t n, at; } add[] = {
        {0, 0, 0, 1, 1, UINT32_MAX}, {2, 0, 0, 1, 3, UINT32_MAX}, {0, 1, 1, 1, 1, 0}, {2, 3, 1, 1, 3, 2}, {2, 9, 1, 1, 3, 2}, {2, 2, 1, 0, 2, UINT32_MAX}, {2, 0, 1, 0, 0, UINT32_MAX}};
    for (unsigned i = 0; i < sizeof add / sizeof *add; i++) {
        uint32_t n = add[i].room, at; assert(guest_layer_add(add[i].have, &n, add[i].list, &at) == add[i].r && n == add[i].n && at == add[i].at); checks++;
    }
    assert(guest_layer_ours("VK_LAYER_NN_vi_swapchain") && !guest_layer_ours("VK_LAYER_KHRONOS_validation") && !guest_layer_ours(NULL)); checks++;
    const char *listed[] = {GUEST_VI_LAYER};
    assert(guest_layers_keep(listed, 1, out) == 0); checks++;   // and a game that then asks for it does not get it refused

    const uint32_t loader = V(1, 4) | 359;   // the Fold6's loader
    assert(guest_instance_api_for_loader(V(1, 0), loader) == V(1, 1)); checks++;            // Super Mario 64, Kingdom Hearts
    assert(guest_instance_api_for_loader(0, loader) == V(1, 1)); checks++;                  // 0 is 1.0
    assert(guest_instance_api_for_loader(V(1, 0) | 359, loader) == V(1, 1)); checks++;      // 1.0 with a patch number
    assert(guest_instance_api_for_loader(V(1, 1), loader) == V(1, 1)); checks++;            // as asked from 1.1 on
    assert(guest_instance_api_for_loader(V(1, 3), loader) == V(1, 3)); checks++;            // Sunshine, Galaxy
    assert(guest_instance_api_for_loader(V(1, 0), V(1, 0)) == V(1, 0)); checks++;          // a 1.0 loader: as asked
    assert(guest_instance_api_for_loader(V(1, 0), 0) == V(1, 0)); checks++;                // no vkEnumerateInstanceVersion
    assert(guest_instance_api_for_loader((7u << 29) | V(1, 0), loader) == V(1, 1)); checks++;   // a variant does not make 1.0 newer

    const char *sm64[] = {"VK_EXT_debug_report", "VK_KHR_surface", "VK_KHR_android_surface"};   // VK_NN_vi_surface as the host renames it
    assert(!guest_instance_has_props2(V(1, 0), sm64, 3)); checks++;
    assert(!guest_instance_has_props2(0, sm64, 3)); checks++;
    assert(guest_instance_has_props2(V(1, 1), sm64, 3)); checks++;
    assert(guest_instance_has_props2(V(1, 3), NULL, 0)); checks++;
    const char *sdl[] = {"VK_KHR_surface", GUEST_PROPS2_EXTENSION, NULL};                        // SDL's GPU layer: 1.0 with the extension
    assert(guest_instance_has_props2(V(1, 0), sdl, 3)); checks++;
    assert(!guest_instance_has_props2(0, NULL, 5)); checks++;
    int added = -1;
    assert(guest_pool_flags(0, 1, &added) == GUEST_POOL_FREE_BIT && added == 1); checks++;          // Super Mario 64's texture pool (flags 0)
    assert(guest_pool_flags(GUEST_POOL_FREE_BIT, 1, &added) == GUEST_POOL_FREE_BIT && added == 0); checks++;   // already free-able: as asked
    assert(guest_pool_flags(0x2, 1, &added) == (0x2 | GUEST_POOL_FREE_BIT) && added == 1); checks++;   // UPDATE_AFTER_BIND kept
    assert(guest_pool_flags(0, 0, &added) == 0 && added == 0); checks++;                            // DM_VK_GUEST_POOL_FREE=0
    assert(guest_pool_flags(0x2, 1, NULL) == 0x3); checks++;
    printf("t_vk_layers: %d checks passed\n", checks);
    return 0;
}
