// 3DECKER-NX: whether the driver lets a draw start past instance 0 with a stream that steps once per N instances (VK_KHR_vertex_attribute_divisor's supportsNonZeroFirstInstance).
// A log line alone: nothing is drawn another way. Where the answer is no, such a draw may read the wrong instances' data: NVN counts from the base instance, and a Mali-G715 was seen
// counting from 0 (found by droidplay-core 5f13253f, enjoyerofslop, MIT). The EXT form of the extension has no such answer.
#pragma once
#include <string.h>
#include <vulkan/vulkan_core.h>
static const char *vka_div_first(const char *ext, PFN_vkGetPhysicalDeviceProperties2 props2, VkPhysicalDevice pd) {
    if (!ext || !props2 || strcmp(ext, VK_KHR_VERTEX_ATTRIBUTE_DIVISOR_EXTENSION_NAME)) return "not said by the driver";
    VkPhysicalDeviceVertexAttributeDivisorPropertiesKHR d = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VERTEX_ATTRIBUTE_DIVISOR_PROPERTIES_KHR};
    VkPhysicalDeviceProperties2 p = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2, &d};
    props2(pd, &p);
    return d.supportsNonZeroFirstInstance ? "yes" : "no";
}
