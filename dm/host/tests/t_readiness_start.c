// 3DECKER-NX: the start.* facts of the readiness check (vka_readiness.c of both engines) against a made-up Vulkan driver: each is 1 only when the driver has the function, by its
// version or by an extension whose feature is on, and is always written, so a 0 is an answer and not a question nobody asked. Built twice by test_readiness_start.py (-DREADINESS=)
#define __ANDROID__ 1
#include READINESS
static uint32_t k_api; static const char *k_ext[8]; static int k_next, k_tl, k_dr, k_e1, k_e2;
static VkResult ver(uint32_t *v) { *v = VK_API_VERSION_1_3; return 0; }
static VkResult mk(const VkInstanceCreateInfo *i, const VkAllocationCallbacks *a, VkInstance *o) { (void)i; (void)a; *o = (VkInstance)8; return 0; }
static void rm(VkInstance i, const VkAllocationCallbacks *a) { (void)i; (void)a; }
static VkResult pds(VkInstance i, uint32_t *n, VkPhysicalDevice *p) { (void)i; *n = 1; *p = (VkPhysicalDevice)8; return 0; }
static void props(VkPhysicalDevice d, VkPhysicalDeviceProperties *p) { (void)d; memset(p, 0, sizeof *p); p->apiVersion = k_api; p->vendorID = 0x1010; }
static void props2(VkPhysicalDevice d, VkPhysicalDeviceProperties2 *p) { (void)d; (void)p; }
static void mem(VkPhysicalDevice d, VkPhysicalDeviceMemoryProperties *p) { (void)d; memset(p, 0, sizeof *p); }
static void queues(VkPhysicalDevice d, uint32_t *n, VkQueueFamilyProperties *p) { (void)d; *n = 1; if (p) { memset(p, 0, sizeof *p); p->queueFlags = 3; } }
static void fmt(VkPhysicalDevice d, VkFormat f, VkFormatProperties *p) { (void)d; (void)f; memset(p, 0, sizeof *p); }
static VkResult exts(VkPhysicalDevice d, const char *l, uint32_t *n, VkExtensionProperties *p) {
    (void)d; (void)l; *n = k_next; if (p) for (int i = 0; i < k_next; i++) { memset(&p[i], 0, sizeof p[i]); snprintf(p[i].extensionName, sizeof p[i].extensionName, "%s", k_ext[i]); } return 0;
}
static void feats(VkPhysicalDevice d, VkPhysicalDeviceFeatures2 *f) {   // as a driver does: it fills the structures it is given
    (void)d;
    for (VkBaseOutStructure *s = f->pNext; s; s = s->pNext) switch ((int)s->sType) {
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES: ((VkPhysicalDeviceVulkan12Features *)s)->timelineSemaphore = k_tl; break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES: ((VkPhysicalDeviceVulkan13Features *)s)->dynamicRendering = k_dr; break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_TIMELINE_SEMAPHORE_FEATURES: ((VkPhysicalDeviceTimelineSemaphoreFeatures *)s)->timelineSemaphore = k_tl; break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DYNAMIC_RENDERING_FEATURES: ((VkPhysicalDeviceDynamicRenderingFeatures *)s)->dynamicRendering = k_dr; break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTENDED_DYNAMIC_STATE_FEATURES_EXT: ((VkPhysicalDeviceExtendedDynamicStateFeaturesEXT *)s)->extendedDynamicState = k_e1; break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTENDED_DYNAMIC_STATE_2_FEATURES_EXT: ((VkPhysicalDeviceExtendedDynamicState2FeaturesEXT *)s)->extendedDynamicState2 = k_e2; break;
    }
}
static int k_nofeat;
static PFN_vkVoidFunction gipa(VkInstance i, const char *n) {
    (void)i;
#define F(name, fn) if (!strcmp(n, #name)) return (PFN_vkVoidFunction)fn;
    F(vkEnumerateInstanceVersion, ver) F(vkCreateInstance, mk) F(vkDestroyInstance, rm) F(vkEnumeratePhysicalDevices, pds) F(vkGetPhysicalDeviceProperties, props)
    F(vkGetPhysicalDeviceProperties2, props2) F(vkGetPhysicalDeviceMemoryProperties, mem) F(vkGetPhysicalDeviceQueueFamilyProperties, queues) F(vkGetPhysicalDeviceFormatProperties, fmt)
    F(vkEnumerateDeviceExtensionProperties, exts) if (!k_nofeat) F(vkGetPhysicalDeviceFeatures2, feats)
    return NULL;   // no vkCreateDevice: the memory trial says so and ends
}
__attribute__((visibility("default"))) PFN_vkVoidFunction vkGetInstanceProcAddr(VkInstance i, const char *n) { return gipa(i, n); }
void *vka_driver_open(void) { return dlopen(NULL, RTLD_NOW); }
const char *vka_driver_tag(void) { return NULL; }
static int bad;
static void want(const char *what, int tl, int dr, int eds) {
    static char b[16384]; char w[160]; nxhost_vk_readiness(b, sizeof b);
    snprintf(w, sizeof w, "start.timelineSemaphore=%d\nstart.dynamicRendering=%d\nstart.extendedDynamicState=%d\n", tl, dr, eds);
    if (tl < 0 ? strstr(b, "start.") != NULL : !strstr(b, w)) { bad = 1; printf("%s: wanted\n%sin\n%s\n", what, w, b); }
}
static void drv(uint32_t api, int tl, int dr, int e1, int e2, const char *a, const char *b, const char *c, const char *d) {
    k_api = api; k_tl = tl; k_dr = dr; k_e1 = e1; k_e2 = e2; k_next = 0; const char *l[] = {a, b, c, d}; for (int i = 0; i < 4; i++) if (l[i]) k_ext[k_next++] = l[i];
}
int main(void) {
    const char *T = "VK_KHR_timeline_semaphore", *R = "VK_KHR_dynamic_rendering", *E = "VK_EXT_extended_dynamic_state", *S = "VK_EXT_extended_dynamic_state2";
    drv(VK_MAKE_API_VERSION(0, 1, 1, 131), 1, 1, 1, 1, NULL, NULL, NULL, NULL); want("1.1 without the extensions", 0, 0, 0);
    drv(VK_MAKE_API_VERSION(0, 1, 1, 177), 1, 1, 1, 1, T, NULL, NULL, NULL); want("1.1 with timeline semaphores", 1, 0, 0);
    drv(VK_MAKE_API_VERSION(0, 1, 1, 177), 1, 1, 1, 1, T, R, E, S); want("1.1 with all four", 1, 1, 1);
    drv(VK_MAKE_API_VERSION(0, 1, 1, 177), 0, 0, 1, 0, T, R, E, S); want("1.1 that lists them and has them off", 0, 0, 0);
    drv(VK_MAKE_API_VERSION(0, 1, 1, 177), 1, 1, 1, 1, T, NULL, E, NULL); want("1.1 with the first dynamic state alone", 1, 0, 0);
    drv(VK_MAKE_API_VERSION(0, 1, 1, 177), 1, 1, 1, 1, T, NULL, NULL, S); want("1.1 with the second dynamic state alone", 1, 0, 0);
    drv(VK_MAKE_API_VERSION(0, 1, 1, 177), 1, 1, 0, 1, T, NULL, E, S); want("1.1 with the first dynamic state off", 1, 0, 0);
    drv(VK_MAKE_API_VERSION(0, 1, 2, 198), 1, 1, 1, 1, NULL, NULL, E, S); want("1.2: timeline from the version", 1, 0, 1);
    drv(VK_MAKE_API_VERSION(0, 1, 3, 247), 1, 1, 0, 0, NULL, NULL, NULL, NULL); want("1.3: all from the version", 1, 1, 1);
    k_nofeat = 1; want("no way to ask", -1, 0, 0);
    if (!bad) puts("ok");
    return bad;
}
