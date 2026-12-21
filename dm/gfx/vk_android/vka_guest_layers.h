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

// The Vulkan version of a guest's instance. Turnip (Mesa) answers vkGetInstanceProcAddr for a Vulkan 1.1 core function only on an instance made for 1.1
// or later; with VK_KHR_get_physical_device_properties2 it answers the KHR names, not the core ones. Android's loader keeps what the driver answers and
// calls some of them itself without a check: on the Fold6 its surface format query calls vkGetPhysicalDeviceImageFormatProperties2 (the core slot) when
// the driver lists VK_EXT_rgba10x6_formats, and the host's vkCreateDevice asks for the driver's features with vkGetPhysicalDeviceFeatures2. On an
// instance made for 1.0 both jump to 0 (SIGSEGV at pc 0 from libvulkan.so): Super Mario 3D All-Stars' Super Mario 64 and Kingdom Hearts ask for 1.0,
// and a game on SDL's GPU layer asks for 1.0 with the extension. So the host makes the instance for at least Vulkan 1.1 where the loader has it.
#define GUEST_API_1_0 (1u << 22)
#define GUEST_API_1_1 ((1u << 22) | (1u << 12))
static inline uint32_t guest_api_number(uint32_t api) { return (api ? api : GUEST_API_1_0) & 0x1fffffffu; }   // 0 is 1.0; the variant bits left out

// The apiVersion to hand the loader for a guest that asked for api (a VkApplicationInfo apiVersion, 0 as 1.0); loader_api: vkEnumerateInstanceVersion's
static inline uint32_t guest_instance_api_for_loader(uint32_t api, uint32_t loader_api) {
    if (guest_api_number(api) >= GUEST_API_1_1 || guest_api_number(loader_api) < GUEST_API_1_1) return api;
    return GUEST_API_1_1;
}

// 1: an instance made for api answers vkGetPhysicalDeviceFeatures2 through Android's loader (its core slot, or the KHR one with
// VK_KHR_get_physical_device_properties2 among names[0..n))
#define GUEST_PROPS2_EXTENSION "VK_KHR_get_physical_device_properties2"
static inline int guest_instance_has_props2(uint32_t api, const char *const *names, uint32_t n) {
    if (guest_api_number(api) >= GUEST_API_1_1) return 1;
    for (uint32_t i = 0; names && i < n; ++i)
        if (names[i] && !strcmp(names[i], GUEST_PROPS2_EXTENSION)) return 1;
    return 0;
}
