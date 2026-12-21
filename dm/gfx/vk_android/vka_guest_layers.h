// The instance layers a guest asks for, less the Switch's own system layers. Nintendo's Vulkan loader ships VK_LAYER_NN_* layers (VK_LAYER_NN_vi_swapchain:
// the swapchain over a VI layer, which the host's VI surface mapping stands in for); Android's loader has none of them and refuses the instance with
// VK_ERROR_LAYER_NOT_PRESENT (-6). Super Mario 3D All-Stars' Super Mario Sunshine (Hagi) asks for VK_LAYER_NN_vi_swapchain; Super Mario Galaxy, on the same
// layer, asks for none. Plain C, no Vulkan types: dm/host/tests/t_vk_layers.c checks it. Included by vk_android/vka_guest.c and vk_android_mali/vka_guest.c.
#pragma once
#include <stdint.h>
#include <string.h>

#define GUEST_SYSTEM_LAYER_PREFIX "VK_LAYER_NN_"

// Copies the layers to keep from in[0..n) to out (room for n); returns how many were kept
static inline uint32_t guest_layers_keep(const char *const *in, uint32_t n, const char **out) {
    uint32_t k = 0;
    for (uint32_t i = 0; in && i < n; ++i) {
        if (in[i] && !strncmp(in[i], GUEST_SYSTEM_LAYER_PREFIX, sizeof GUEST_SYSTEM_LAYER_PREFIX - 1)) continue;
        out[k++] = in[i];
    }
    return k;
}
