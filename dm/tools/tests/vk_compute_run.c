// 3DECKER-NX: runs one compute shader on the machine's Vulkan driver (Mesa's lavapipe in the tests), so a shader of ours has run on a driver before a phone sees it.
// vk_compute_run <module.spv> <groups> <push constants: words with commas> <file>...: the files are its storage buffers, bindings 0.. of set 0, read and written back.
// Output: "ok" and the validation messages, or "skipped: ..." without a driver
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan.h>
#define OK(x) do { VkResult r_ = (x); if (r_) { printf("%s: %d\n", #x, r_); exit(1); } } while (0)
static int g_msgs;
static VKAPI_ATTR VkBool32 VKAPI_CALL said(VkDebugUtilsMessageSeverityFlagBitsEXT s, VkDebugUtilsMessageTypeFlagsEXT t, const VkDebugUtilsMessengerCallbackDataEXT *d, void *u) {
    (void)s; (void)t; (void)u; g_msgs++; printf("validation: %s\n", d->pMessage); return VK_FALSE; }
static void *slurp(const char *p, size_t *n) { FILE *f = fopen(p, "rb"); if (!f) exit(2); void *b = malloc(1 << 20); *n = fread(b, 1, 1 << 20, f); fclose(f); return b; }
int main(int argc, char **argv) {
    if (argc < 5) return 2;
    void *lib = dlopen("libvulkan.so.1", RTLD_NOW); if (!lib) { puts("skipped: no libvulkan"); return 0; }
    PFN_vkGetInstanceProcAddr gi = (PFN_vkGetInstanceProcAddr)dlsym(lib, "vkGetInstanceProcAddr");
#define G(i, f) PFN_##f f = (PFN_##f)gi(i, #f)
    G(NULL, vkCreateInstance); G(NULL, vkEnumerateInstanceLayerProperties);
    VkLayerProperties lp[64]; uint32_t n = 64, layer = 0; vkEnumerateInstanceLayerProperties(&n, lp);
    const char *ln = "VK_LAYER_KHRONOS_validation", *ie = VK_EXT_DEBUG_UTILS_EXTENSION_NAME; for (uint32_t i = 0; i < n; i++) layer |= !strcmp(lp[i].layerName, ln);
    VkApplicationInfo app = {VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = VK_API_VERSION_1_1};
    VkInstanceCreateInfo ii = {VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app, .enabledLayerCount = layer, .ppEnabledLayerNames = &ln, .enabledExtensionCount = layer, .ppEnabledExtensionNames = &ie};
    VkInstance in; if (vkCreateInstance(&ii, NULL, &in)) { puts("skipped: no instance"); return 0; }
    if (layer) { G(in, vkCreateDebugUtilsMessengerEXT); VkDebugUtilsMessengerEXT m; VkDebugUtilsMessengerCreateInfoEXT mi = {VK_STRUCTURE_TYPE_DEBUG_UTILS_MESSENGER_CREATE_INFO_EXT,
        .messageSeverity = VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT, .messageType = VK_DEBUG_UTILS_MESSAGE_TYPE_VALIDATION_BIT_EXT, .pfnUserCallback = said}; OK(vkCreateDebugUtilsMessengerEXT(in, &mi, NULL, &m)); }
    G(in, vkEnumeratePhysicalDevices); G(in, vkCreateDevice); G(in, vkGetPhysicalDeviceMemoryProperties); G(in, vkGetPhysicalDeviceProperties);
    VkPhysicalDevice pd; n = 1; vkEnumeratePhysicalDevices(in, &n, &pd); if (!n) { puts("skipped: no device"); return 0; }
    VkPhysicalDeviceProperties pp; vkGetPhysicalDeviceProperties(pd, &pp);
    float pr = 1; VkDeviceQueueCreateInfo qi = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, .queueCount = 1, .pQueuePriorities = &pr};
    VkDeviceCreateInfo di = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .queueCreateInfoCount = 1, .pQueueCreateInfos = &qi}; VkDevice dev; OK(vkCreateDevice(pd, &di, NULL, &dev));
    G(in, vkGetDeviceQueue); G(in, vkCreateBuffer); G(in, vkGetBufferMemoryRequirements); G(in, vkAllocateMemory); G(in, vkBindBufferMemory); G(in, vkMapMemory); G(in, vkCreateDescriptorSetLayout);
    G(in, vkCreatePipelineLayout); G(in, vkCreateShaderModule); G(in, vkCreateComputePipelines); G(in, vkCreateDescriptorPool); G(in, vkAllocateDescriptorSets); G(in, vkUpdateDescriptorSets);
    G(in, vkCreateCommandPool); G(in, vkAllocateCommandBuffers); G(in, vkBeginCommandBuffer); G(in, vkEndCommandBuffer); G(in, vkCmdBindPipeline); G(in, vkCmdBindDescriptorSets);
    G(in, vkCmdPushConstants); G(in, vkCmdDispatch); G(in, vkQueueSubmit); G(in, vkQueueWaitIdle);
    VkPhysicalDeviceMemoryProperties mp; vkGetPhysicalDeviceMemoryProperties(pd, &mp);
    uint32_t nb = (uint32_t)argc - 4; if (nb > 4) return 2;
    uint8_t *map[4]; size_t len[4]; VkDescriptorBufferInfo bi[4]; VkDescriptorSetLayoutBinding lb[4];
    for (uint32_t i = 0; i < nb; i++) {
        void *d = slurp(argv[4 + i], &len[i]); VkBuffer b; VkMemoryRequirements mr; VkDeviceMemory mem; uint32_t mt = 0;
        VkBufferCreateInfo ci = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = len[i], .usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT}; OK(vkCreateBuffer(dev, &ci, NULL, &b));
        vkGetBufferMemoryRequirements(dev, b, &mr); while (!((mr.memoryTypeBits >> mt & 1) && (mp.memoryTypes[mt].propertyFlags & 6) == 6)) mt++;
        VkMemoryAllocateInfo ma = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = mt}; OK(vkAllocateMemory(dev, &ma, NULL, &mem)); OK(vkBindBufferMemory(dev, b, mem, 0));
        OK(vkMapMemory(dev, mem, 0, VK_WHOLE_SIZE, 0, (void **)&map[i])); memcpy(map[i], d, len[i]); free(d);
        bi[i] = (VkDescriptorBufferInfo){b, 0, len[i]}; lb[i] = (VkDescriptorSetLayoutBinding){i, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, NULL};
    }
    uint32_t pc[32], np = 0; for (char *s = strtok(argv[3], ","); s && np < 32; s = strtok(NULL, ",")) pc[np++] = (uint32_t)strtoul(s, NULL, 0);
    VkDescriptorSetLayoutCreateInfo li = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO, .bindingCount = nb, .pBindings = lb}; VkDescriptorSetLayout sl; OK(vkCreateDescriptorSetLayout(dev, &li, NULL, &sl));
    VkPushConstantRange pr2 = {VK_SHADER_STAGE_COMPUTE_BIT, 0, 4 * np};
    VkPipelineLayoutCreateInfo pi = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO, .setLayoutCount = 1, .pSetLayouts = &sl, .pushConstantRangeCount = 1, .pPushConstantRanges = &pr2}; VkPipelineLayout pl; OK(vkCreatePipelineLayout(dev, &pi, NULL, &pl));
    size_t ns; void *w = slurp(argv[1], &ns); VkShaderModuleCreateInfo mi = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = ns, .pCode = w}; VkShaderModule m; OK(vkCreateShaderModule(dev, &mi, NULL, &m));
    VkComputePipelineCreateInfo ci = {VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO, .stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_COMPUTE_BIT, .module = m, .pName = "main"}, .layout = pl};
    VkPipeline pipe; OK(vkCreateComputePipelines(dev, VK_NULL_HANDLE, 1, &ci, NULL, &pipe));
    VkDescriptorPoolSize dz = {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 4}; VkDescriptorPoolCreateInfo dp = {VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO, .maxSets = 1, .poolSizeCount = 1, .pPoolSizes = &dz}; VkDescriptorPool dpl; OK(vkCreateDescriptorPool(dev, &dp, NULL, &dpl));
    VkDescriptorSetAllocateInfo da = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO, .descriptorPool = dpl, .descriptorSetCount = 1, .pSetLayouts = &sl}; VkDescriptorSet ds; OK(vkAllocateDescriptorSets(dev, &da, &ds));
    for (uint32_t i = 0; i < nb; i++) { VkWriteDescriptorSet wd = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstSet = ds, .dstBinding = i, .descriptorCount = 1, .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .pBufferInfo = &bi[i]}; vkUpdateDescriptorSets(dev, 1, &wd, 0, NULL); }
    VkCommandPoolCreateInfo cpi = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO}; VkCommandPool cp; OK(vkCreateCommandPool(dev, &cpi, NULL, &cp)); VkQueue q; vkGetDeviceQueue(dev, 0, 0, &q);
    VkCommandBufferAllocateInfo ca = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = cp, .commandBufferCount = 1}; VkCommandBuffer cb; OK(vkAllocateCommandBuffers(dev, &ca, &cb));
    VkCommandBufferBeginInfo cbi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; OK(vkBeginCommandBuffer(cb, &cbi)); vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_COMPUTE, pipe);
    vkCmdBindDescriptorSets(cb, VK_PIPELINE_BIND_POINT_COMPUTE, pl, 0, 1, &ds, 0, NULL); vkCmdPushConstants(cb, pl, VK_SHADER_STAGE_COMPUTE_BIT, 0, 4 * np, pc); vkCmdDispatch(cb, (uint32_t)atoi(argv[2]), 1, 1);
    OK(vkEndCommandBuffer(cb)); VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cb}; OK(vkQueueSubmit(q, 1, &si, VK_NULL_HANDLE)); OK(vkQueueWaitIdle(q));
    for (uint32_t i = 0; i < nb; i++) { FILE *f = fopen(argv[4 + i], "wb"); if (!f || fwrite(map[i], 1, len[i], f) != len[i]) return 2; fclose(f); }
    printf("ok on %s, validation %s, %d messages\n", pp.deviceName, layer ? "on" : "absent", g_msgs); return g_msgs != 0;
}
