// 3DECKER-NX: the game ends with its reason when Vulkan did not start (reports 756, 769, 771: the standard APK on Android 12, whose loader is Vulkan 1.1; the start
// check failed, the player chose Try anyway, init_once refused the instance and the game's first texture then called vkGetPhysicalDeviceFormatProperties through a null
// pointer). Included by vka_dev.c alone, once (vk, VRED, LOG and vka_init come from vka.h). The same file in vk_android, vk_android_mali and s2 (test_vka_need.py)
#ifndef VKA_NEED_H
#define VKA_NEED_H
// Why init_once gave up: written once, before g_state is published; empty when the device is up, or when none was asked for (a guest Vulkan game)
static char g_init_why[400];
// init_once's way out: the [RED] line, the reason kept, no device
#undef VSTOP
#define VSTOP(...) do { snprintf(g_init_why, sizeof g_init_why, __VA_ARGS__); VRED("%s", g_init_why); return 0; } while (0)

// Entry points every game goes through, core in the version init_once has already asked for, so a driver that starts has them all. Not the whole table: a missing
// optional one is NULL and its user asks first
#define VKA_NEED_GLOBAL(X) X(vkCreateInstance) X(vkEnumerateInstanceExtensionProperties)
#define VKA_NEED_INSTANCE(X) \
    X(vkEnumeratePhysicalDevices) X(vkGetPhysicalDeviceProperties) X(vkGetPhysicalDeviceProperties2) X(vkGetPhysicalDeviceFeatures) X(vkGetPhysicalDeviceFeatures2) \
    X(vkGetPhysicalDeviceMemoryProperties) X(vkGetPhysicalDeviceQueueFamilyProperties) X(vkGetPhysicalDeviceFormatProperties) X(vkGetPhysicalDeviceImageFormatProperties) \
    X(vkEnumerateDeviceExtensionProperties) X(vkCreateDevice) X(vkGetDeviceProcAddr)
#define VKA_NEED_DEVICE(X) \
    X(vkGetDeviceQueue) X(vkQueueSubmit) X(vkAllocateMemory) X(vkMapMemory) X(vkCreateBuffer) X(vkBindBufferMemory) X(vkCreateImage) X(vkBindImageMemory) X(vkCreateImageView) \
    X(vkCreateSampler) X(vkCreateCommandPool) X(vkAllocateCommandBuffers) X(vkBeginCommandBuffer) X(vkEndCommandBuffer) X(vkCreateSemaphore) X(vkCreateFence) X(vkWaitForFences) \
    X(vkCmdPipelineBarrier) X(vkCmdCopyBuffer) X(vkCmdCopyBufferToImage) X(vkCreateShaderModule) X(vkCreatePipelineLayout) X(vkCreateGraphicsPipelines) \
    X(vkCreateComputePipelines) X(vkCmdBindPipeline) X(vkCmdDraw) X(vkCmdDrawIndexed) X(vkCmdDispatch)
// Later versions' (or their extensions', after those are looked up): the timeline every submission is waited for with, and the passes of the engines that ask for dynamic
// rendering (the Mali engine has its classic render passes)
#define VKA_NEED_TIMELINE(X) X(vkWaitSemaphores)
#define VKA_NEED_RENDERING(X) X(vkCmdBeginRendering) X(vkCmdEndRendering) X(vkCmdSetCullMode)
// The first one of a list the driver did not give, else NULL
#define VKA_NEED_ONE(f) if (!vk.f) return #f;
static const char *need_global(void) { VKA_NEED_GLOBAL(VKA_NEED_ONE) return NULL; }
static const char *need_instance(void) { VKA_NEED_INSTANCE(VKA_NEED_ONE) return NULL; }
static const char *need_device(void) { VKA_NEED_DEVICE(VKA_NEED_ONE) return NULL; }
static const char *need_later(int rendering) { VKA_NEED_TIMELINE(VKA_NEED_ONE) if (rendering) { VKA_NEED_RENDERING(VKA_NEED_ONE) } return NULL; }

#define VKA_EXIT_NO_VULKAN 43   // the process's exit status (hle_svc.c's svcBreak: 42)
// For the calls only a game that draws through NVN makes (its first memory pool, its first submission): the device, or the end of the run. The FATAL line is what the
// launcher's notice reads (dm/tools/log_rules.tsv vulkan-start). A run that records shaders (DM_GLSLC_CAPTURE) goes on as before
void vka_need_up(void) {
    if (vka_init() || !g_init_why[0] || getenv("DM_GLSLC_CAPTURE")) return;
    LOG("FATAL Vulkan did not start on this phone: %s", g_init_why);
    _exit(VKA_EXIT_NO_VULKAN);
}
#endif
