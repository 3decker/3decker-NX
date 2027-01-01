"""DM_VK_VS_FRAG (Mali engine): a vertex shader that writes memory is run in the fragment stage, once per vertex, over points: the two modules the rewrite makes (vka_vsfrag.h), what they
write on a real driver (Mesa's lavapipe; that part is skipped without one), which vertices and state the draw takes (vka_draw.c vsf_range, vsf_points), and the same shader without its
writes for the rasterized draw after (vka_vsnostore.h)."""  # 3DECKER-NX
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
MALI = ROOT / 'dm/gfx/vk_android_mali'
# As a skinning shader: fetched inputs, a result per vertex in a storage buffer, a counter of the runs, and outputs nobody reads
VERT = '''#version 450
layout(location = 0) in vec4 a; layout(location = 3) in uvec2 b; layout(location = 5) in int inst;
layout(set = 0, binding = 0, std430) buffer B { uint total; uint pad[3]; uvec4 out_[]; } o;
layout(location = 0) out vec4 v0; layout(location = 1) flat out uint v1;
void main() {
    uint k = uint(gl_InstanceIndex - 2) * 16u + uint(gl_VertexIndex);
    atomicAdd(o.total, 1u); atomicAdd(o.out_[k].w, 1u);
    o.out_[k].xyz = uvec3(uint(a.x), b.y, uint(inst));
    gl_Position = a * 2.0; gl_PointSize = 1.0; v0 = gl_Position; v1 = b.x;
}
'''
# The same work through a storage buffer and raw global memory, atomics whose results are read, in a function too
STORES = '''#version 450
#extension GL_EXT_buffer_reference : require
#extension GL_EXT_shader_explicit_arithmetic_types_int64 : require
#extension GL_EXT_shader_atomic_int64 : require
layout(buffer_reference, std430) buffer P { uint a; uint c; uint64_t l; };
layout(set = 0, binding = 0, std430) buffer B { uint total; uint n; uint64_t at; uint v[]; } o;
layout(location = 0) flat out uint r0;
void put(uint i) { o.v[i] = i; }
void main() {
    P p = P(o.at); uint t = atomicAdd(o.total, 1u); p.a = t; uint u = atomicCompSwap(p.c, 1u, 2u); uint64_t w = atomicAdd(p.l, 3ul);
    put(t); uint loc = t + u + uint(w); r0 = loc + o.n; gl_Position = vec4(float(o.v[t])); gl_PointSize = 1.0;
}
'''
NOSTORE = r'''
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vka_vsnostore.h"
static size_t run(const uint32_t *w, size_t n, uint32_t *o, size_t cap) {
    uint32_t *c = malloc(n * 4 + 4), *t = malloc(2 * (size_t)(n >= 5 ? w[3] : 0) * 4 + 4), *x = malloc(cap * 4 + 4); memcpy(c, w, n * 4);
    size_t r = vka_spv_nostore(c, n, t, x, cap); if (r) memcpy(o, x, r * 4);
    free(c); free(t); free(x); return r; }
int main(int argc, char **argv) {
    static uint32_t in[65536], o[65536]; FILE *f = fopen(argv[1], "rb"); size_t n = fread(in, 4, 65536, f), k; fclose(f); assert(argc == 3 && n > 20);
    k = run(in, n, o, n); if (!k) return 7;
    f = fopen(argv[2], "wb"); fwrite(o, 4, k, f); fclose(f); assert(!run(o, k, in + 32768, k));   // once: nothing left
    for (size_t cut = 0; cut < n; cut++) run(in, cut, in + 32768, cut);
    return 0;
}
'''
MODS = r'''
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vka_vsfrag.h"
static uint32_t in[65536];
static size_t run(const uint32_t *w, size_t n, uint32_t *o, size_t cap, spv_vsf_io *io) {   // every buffer exactly as large as it says
    uint32_t *c = malloc(n * 4 + 4), *t = malloc(2 * (size_t)(n >= 5 ? w[3] : 0) * 4 + 4), *x = malloc(cap * 4 + 4); memcpy(c, w, n * 4);
    size_t r = spv_vsf_fs(c, n, t, x, cap, io); if (r) memcpy(o, x, r * 4);
    free(c); free(t); free(x); return r;
}
int main(int argc, char **argv) {
    assert(argc == 4); FILE *f = fopen(argv[1], "rb"); size_t n = fread(in, 4, 65536, f); fclose(f); assert(n > 20);
    static uint32_t o[70000], v[1024]; spv_vsf_io io; size_t k = run(in, n, o, n + 256, &io); assert(k);
    f = fopen(argv[2], "wb"); fwrite(o, 4, k, f); fclose(f);
    assert(io.in == (1 << 0 | 1 << 3 | 1 << 5) && io.kind[0] == 'f' && io.ncomp[0] == 4 && io.kind[3] == 'u' && io.ncomp[3] == 2 && io.kind[5] == 's' && io.ncomp[5] == 1 && io.bi == 3);
    size_t m = spv_vsf_vs(&io, in[1], v, 1024); assert(m);
    f = fopen(argv[3], "wb"); fwrite(v, 4, m, f); fclose(f);
    assert(!run(o, k, o, k + 256, &io));   // a fragment shader: refused
    for (size_t cut = 0; cut < n; cut++) run(in, cut, o, cut + 256, &io);
    for (size_t cap = n; cap < n + 64; cap++) run(in, n, o, cap, &io);
    spv_vsf_io all = {.in = 0xffff, .bi = 31}; for (int l = 0; l < 16; l++) { all.kind[l] = "fus"[l % 3]; all.ncomp[l] = (uint8_t)(1 + l / 3 % 4); } for (int b = 0; b < 5; b++) all.bikind[b] = 's';
    assert(spv_vsf_vs(&all, in[1], v, 1024));   // every input there can be: it fits
    return 0;
}
'''
GPU = r'''
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan.h>
#define OK(x) do { VkResult r_ = (x); if (r_) { printf("%s: %d\n", #x, r_); exit(1); } } while (0)
static int g_msgs;
static VKAPI_ATTR VkBool32 VKAPI_CALL said(VkDebugUtilsMessageSeverityFlagBitsEXT s, VkDebugUtilsMessageTypeFlagsEXT t, const VkDebugUtilsMessengerCallbackDataEXT *d, void *u) {
    (void)s; (void)t; (void)u; g_msgs++; printf("validation: %s\n", d->pMessage); return VK_FALSE; }
static void *slurp(const char *p, size_t *n) { FILE *f = fopen(p, "rb"); void *b = malloc(1 << 20); *n = fread(b, 1, 1 << 20, f); fclose(f); return b; }
int main(int argc, char **argv) {
    void *lib = dlopen("libvulkan.so.1", RTLD_NOW); if (argc != 3 || !lib) { puts("skipped: no libvulkan"); return 0; }
    PFN_vkGetInstanceProcAddr gi = (PFN_vkGetInstanceProcAddr)dlsym(lib, "vkGetInstanceProcAddr");
#define G(i, f) PFN_##f f = (PFN_##f)gi(i, #f)
    G(NULL, vkCreateInstance); G(NULL, vkEnumerateInstanceLayerProperties);
    VkLayerProperties lp[64]; uint32_t n = 64; int layer = 0; vkEnumerateInstanceLayerProperties(&n, lp);
    const char *ln = "VK_LAYER_KHRONOS_validation", *ie = VK_EXT_DEBUG_UTILS_EXTENSION_NAME; for (uint32_t i = 0; i < n; i++) layer |= !strcmp(lp[i].layerName, ln);
    VkApplicationInfo app = {VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = VK_API_VERSION_1_3};
    VkInstanceCreateInfo ii = {VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app, .enabledLayerCount = (uint32_t)layer, .ppEnabledLayerNames = &ln, .enabledExtensionCount = (uint32_t)layer, .ppEnabledExtensionNames = &ie};
    VkInstance in; if (vkCreateInstance(&ii, NULL, &in)) { puts("skipped: no instance"); return 0; }
    if (layer) { G(in, vkCreateDebugUtilsMessengerEXT); VkDebugUtilsMessengerEXT m; VkDebugUtilsMessengerCreateInfoEXT mi = {VK_STRUCTURE_TYPE_DEBUG_UTILS_MESSENGER_CREATE_INFO_EXT,
        .messageSeverity = VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT, .messageType = VK_DEBUG_UTILS_MESSAGE_TYPE_VALIDATION_BIT_EXT, .pfnUserCallback = said}; OK(vkCreateDebugUtilsMessengerEXT(in, &mi, NULL, &m)); }
    G(in, vkEnumeratePhysicalDevices); G(in, vkCreateDevice); G(in, vkGetPhysicalDeviceFeatures2); G(in, vkGetPhysicalDeviceMemoryProperties);
    VkPhysicalDevice pd; n = 1; vkEnumeratePhysicalDevices(in, &n, &pd); if (!n) { puts("skipped: no device"); return 0; }
    VkPhysicalDeviceVulkan13Features have13 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES}; VkPhysicalDeviceFeatures2 have = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, &have13}; vkGetPhysicalDeviceFeatures2(pd, &have);
    if (!have13.dynamicRendering || !have.features.fragmentStoresAndAtomics) { puts("skipped: no dynamic rendering or fragment stores"); return 0; }
    VkPhysicalDeviceVulkan13Features f13 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES, .dynamicRendering = 1};
    VkPhysicalDeviceFeatures2 f2 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, &f13, {.fragmentStoresAndAtomics = 1}};   // and no vertexPipelineStoresAndAtomics, as Arm's
    float pr = 1; VkDeviceQueueCreateInfo qi = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, .queueCount = 1, .pQueuePriorities = &pr};
    VkDeviceCreateInfo di = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .pNext = &f2, .queueCreateInfoCount = 1, .pQueueCreateInfos = &qi}; VkDevice dev; OK(vkCreateDevice(pd, &di, NULL, &dev));
    G(in, vkGetDeviceQueue); G(in, vkCreateBuffer); G(in, vkGetBufferMemoryRequirements); G(in, vkAllocateMemory); G(in, vkBindBufferMemory); G(in, vkMapMemory); G(in, vkCreateDescriptorSetLayout);
    G(in, vkCreatePipelineLayout); G(in, vkCreateShaderModule); G(in, vkCreateGraphicsPipelines); G(in, vkCreateDescriptorPool); G(in, vkAllocateDescriptorSets); G(in, vkUpdateDescriptorSets);
    G(in, vkCreateCommandPool); G(in, vkAllocateCommandBuffers); G(in, vkBeginCommandBuffer); G(in, vkEndCommandBuffer); G(in, vkCmdBeginRendering); G(in, vkCmdEndRendering); G(in, vkCmdBindPipeline);
    G(in, vkCmdBindDescriptorSets); G(in, vkCmdPushConstants); G(in, vkCmdBindVertexBuffers); G(in, vkCmdBindIndexBuffer); G(in, vkCmdDraw); G(in, vkCmdDrawIndexed); G(in, vkQueueSubmit); G(in, vkQueueWaitIdle);
    // one buffer: the results at 0, the vertices at 4096 (a, b: 24 bytes), the instances at 8192, the indices at 12288
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = 16384, .usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_VERTEX_BUFFER_BIT | VK_BUFFER_USAGE_INDEX_BUFFER_BIT}; VkBuffer b; OK(vkCreateBuffer(dev, &bi, NULL, &b));
    VkMemoryRequirements mr; vkGetBufferMemoryRequirements(dev, b, &mr); VkPhysicalDeviceMemoryProperties mp; vkGetPhysicalDeviceMemoryProperties(pd, &mp); uint32_t mt = 0;
    while (!((mr.memoryTypeBits >> mt & 1) && (mp.memoryTypes[mt].propertyFlags & 6) == 6)) mt++;
    VkMemoryAllocateInfo ma = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = mt}; VkDeviceMemory mem; OK(vkAllocateMemory(dev, &ma, NULL, &mem)); OK(vkBindBufferMemory(dev, b, mem, 0));
    uint8_t *p; OK(vkMapMemory(dev, mem, 0, VK_WHOLE_SIZE, 0, (void **)&p)); memset(p, 0, 16384);
    for (uint32_t v = 0; v < 64; v++) { float a[4] = {100 + v, 0, 0, 1}; uint32_t c[2] = {v, 1000 + v}; memcpy(p + 4096 + 24 * v, a, 16); memcpy(p + 4096 + 24 * v + 16, c, 8); ((int32_t *)(p + 8192))[v] = 10 * (int32_t)v; }
    const uint16_t ix[7] = {3, 5, 0xffff, 4, 9, 5, 3}; memcpy(p + 12288, ix, sizeof ix);
    VkDescriptorSetLayoutBinding lb = {0, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_FRAGMENT_BIT, NULL}; VkDescriptorSetLayoutCreateInfo li = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO, .bindingCount = 1, .pBindings = &lb};
    VkDescriptorSetLayout sl; OK(vkCreateDescriptorSetLayout(dev, &li, NULL, &sl));
    const VkShaderStageFlags ps = VK_SHADER_STAGE_VERTEX_BIT | VK_SHADER_STAGE_FRAGMENT_BIT; VkPushConstantRange pc = {ps, 0, 20};
    VkPipelineLayoutCreateInfo pi = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO, .setLayoutCount = 1, .pSetLayouts = &sl, .pushConstantRangeCount = 1, .pPushConstantRanges = &pc}; VkPipelineLayout pl; OK(vkCreatePipelineLayout(dev, &pi, NULL, &pl));
    VkPipelineShaderStageCreateInfo ss[2]; for (int i = 0; i < 2; i++) { size_t nb; void *w = slurp(argv[2 - i], &nb); VkShaderModuleCreateInfo mi = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = nb, .pCode = w}; VkShaderModule m;
        OK(vkCreateShaderModule(dev, &mi, NULL, &m)); ss[i] = (VkPipelineShaderStageCreateInfo){VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = i ? VK_SHADER_STAGE_FRAGMENT_BIT : VK_SHADER_STAGE_VERTEX_BIT, .module = m, .pName = "main"}; }
    VkVertexInputBindingDescription vb[2] = {{0, 24, VK_VERTEX_INPUT_RATE_VERTEX}, {1, 4, VK_VERTEX_INPUT_RATE_INSTANCE}};
    VkVertexInputAttributeDescription va[3] = {{0, 0, VK_FORMAT_R32G32B32A32_SFLOAT, 0}, {3, 0, VK_FORMAT_R32G32_UINT, 16}, {5, 1, VK_FORMAT_R32_SINT, 0}};
    VkPipelineVertexInputStateCreateInfo vi = {VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO, .vertexBindingDescriptionCount = 2, .pVertexBindingDescriptions = vb, .vertexAttributeDescriptionCount = 3, .pVertexAttributeDescriptions = va};
    VkPipelineInputAssemblyStateCreateInfo ia = {VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO, .topology = VK_PRIMITIVE_TOPOLOGY_POINT_LIST};
    VkViewport vp = {0, 1024, 1024, -1024, 0, 1}; VkRect2D sc = {{0, 0}, {1024, 1024}}; VkPipelineViewportStateCreateInfo vs = {VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO, .viewportCount = 1, .pViewports = &vp, .scissorCount = 1, .pScissors = &sc};
    VkPipelineRasterizationStateCreateInfo rs = {VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO, .lineWidth = 1}; VkPipelineMultisampleStateCreateInfo ms = {VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO, .rasterizationSamples = 1};
    VkPipelineColorBlendStateCreateInfo cs = {VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO}; VkPipelineRenderingCreateInfo ri = {VK_STRUCTURE_TYPE_PIPELINE_RENDERING_CREATE_INFO};
    VkGraphicsPipelineCreateInfo gp = {VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO, .pNext = &ri, .stageCount = 2, .pStages = ss, .pVertexInputState = &vi, .pInputAssemblyState = &ia, .pViewportState = &vs, .pRasterizationState = &rs,
                                       .pMultisampleState = &ms, .pColorBlendState = &cs, .layout = pl}; VkPipeline pipe; OK(vkCreateGraphicsPipelines(dev, VK_NULL_HANDLE, 1, &gp, NULL, &pipe));
    VkDescriptorPoolSize dz = {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1}; VkDescriptorPoolCreateInfo dp = {VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO, .maxSets = 1, .poolSizeCount = 1, .pPoolSizes = &dz}; VkDescriptorPool dpl; OK(vkCreateDescriptorPool(dev, &dp, NULL, &dpl));
    VkDescriptorSetAllocateInfo da = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO, .descriptorPool = dpl, .descriptorSetCount = 1, .pSetLayouts = &sl}; VkDescriptorSet ds; OK(vkAllocateDescriptorSets(dev, &da, &ds));
    VkDescriptorBufferInfo dbi = {b, 0, 4096}; VkWriteDescriptorSet wd = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstSet = ds, .descriptorCount = 1, .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .pBufferInfo = &dbi}; vkUpdateDescriptorSets(dev, 1, &wd, 0, NULL);
    VkCommandPoolCreateInfo cpi = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO}; VkCommandPool cp; OK(vkCreateCommandPool(dev, &cpi, NULL, &cp)); VkQueue q; vkGetDeviceQueue(dev, 0, 0, &q);
    // what vsf_points records. 0: vertices 2 to 11 of instances 2 to 4; 1: the indices above with base vertex 1, instances 2 and 3 (3 and 5 named twice, a restart index between)
    for (int t = 0; t < 2; t++) {
        memset(p, 0, 4096); VkCommandBufferAllocateInfo ca = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = cp, .commandBufferCount = 1}; VkCommandBuffer cb; OK(vkAllocateCommandBuffers(dev, &ca, &cb));
        VkCommandBufferBeginInfo cbi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; OK(vkBeginCommandBuffer(cb, &cbi)); VkRenderingInfo rn = {VK_STRUCTURE_TYPE_RENDERING_INFO, .renderArea = sc, .layerCount = 1}; vkCmdBeginRendering(cb, &rn);
        vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, pipe); vkCmdBindDescriptorSets(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, pl, 0, 1, &ds, 0, NULL);
        VkBuffer two[2] = {b, b}; VkDeviceSize off[2] = {4096, 8192}; vkCmdBindVertexBuffers(cb, 0, 2, two, off);
        if (!t) { const uint32_t c[5] = {2, 10, 2, 30, 0}; vkCmdPushConstants(cb, pl, ps, 0, 20, c); vkCmdDraw(cb, 10, 3, 2, 2); }
        else { const uint32_t c[5] = {4, 7, 2, 14, 0}; vkCmdPushConstants(cb, pl, ps, 0, 20, c); vkCmdBindIndexBuffer(cb, b, 12288, VK_INDEX_TYPE_UINT16); vkCmdDrawIndexed(cb, 7, 2, 0, 1, 2); }
        vkCmdEndRendering(cb); OK(vkEndCommandBuffer(cb)); VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cb}; OK(vkQueueSubmit(q, 1, &si, VK_NULL_HANDLE)); OK(vkQueueWaitIdle(q));
        const uint32_t *o = (const uint32_t *)p; int bad = 0; printf("draw %d: %u runs;", t, o[0]);
        for (uint32_t k = 0; k < 250; k++) { const uint32_t *e = o + 4 + 4 * k; if (!(e[0] | e[1] | e[2] | e[3])) continue; uint32_t i = k / 16, v = k % 16; printf(" %u.%u:%u", i + 2, v, e[3]); bad |= e[0] != 100 + v || e[1] != 1000 + v || e[2] != 10 * (i + 2); }
        printf(" values %s\n", bad ? "wrong" : "right");
    }
    printf("validation %s, %d messages\n", layer ? "on" : "absent", g_msgs); return 0;
}
'''
DRAW = r'''
#include <assert.h>
#include <stdint.h>
#include "vka_draw_range.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define VKA_VSF_PUSH_BYTES 20
#define VKA_VSF_GRID 1024u
#define DMSH_VK_BF_RW 1
#define DMSH_VK_BF_ATOMIC 2
#define DMSH_VK_KIND_GMEM_LOG 21
#define NVN_PRIM_MESH 0x100
#define VRED_ONCE(...) (g_red++, (void)snprintf((char[256]){0}, 256, __VA_ARGS__))
enum { NVN_DRAW_PRIMITIVE_POINTS = 0, NVN_INDEX_TYPE_UNSIGNED_INT = 2, NVN_FACE_NONE = 0, NVN_POLYGON_MODE_FILL = 2, NVN_LOGIC_OP_COPY = 3 };
typedef struct { uint8_t flags, kind; } bind_t;
typedef struct vka_shader { uint64_t key; const bind_t *b; const struct { unsigned bind_count; } *e; } vka_shader;
typedef vka_shader prog_t; typedef struct { int x; } p_set_rt, p_scissor;
@TYPES@
typedef struct { poly_st poly; ds_st ds; ms_st ms; color_st color; float vp[16][4], dr[2]; uint8_t vp_sw[16][4]; int has_vp, depth_clamp, rast_discard, tf_on, inited; p_prim_restart restart; const prog_t *bst[8]; } vka_dstate;
static struct { int vstores, fstores; } V; static struct { int on, swrite; } R; static uint64_t vka_n_rp = 7; static int g_mode, g_red, g_cb = 1, g_ends, g_refuse;
static int VKA_ENV(const char *k, int d) { assert(!strcmp(k, "DM_VK_VS_FRAG") && !d); return g_mode; }
static int draws_on(void) { return 1; } static int statics(void) { return 1; } static void inst_close(void) { }
static void vka_rp_end(void) { R.on = R.swrite = 0; g_ends++; }
static int resolve(const prog_t *p, int st, vka_shader **o, unsigned *bad) { (void)st; (void)bad; *o = (vka_shader *)p; return 1; }
static vka_shader g_form, g_nost, *g_nsr = &g_nost; static vka_shader *vka_vsf_nostore(vka_shader *s) { (void)s; return g_nsr; }
static vka_shader *vka_vsf_form(vka_shader *s) { (void)s; return g_refuse ? NULL : &g_form; }
static int cpu_read(uint64_t a, void *o, size_t n) { if (!a || a == 16) return 0; memcpy(o, (void *)(uintptr_t)a, n); return 1; }
@READ@
static void draw_body(vka_dstate *d, const p_set_rt *rt, int has_rt, const p_scissor *sc, int has_sc, const p_draw *dw, const p_draw_idx *di);
@DRAW@
static struct { uint32_t pc[5]; p_draw w; p_draw_idx i; int idx; } g_d[32]; static int g_n;
static void draw_body(vka_dstate *d, const p_set_rt *rt, int has_rt, const p_scissor *sc, int has_sc, const p_draw *dw, const p_draw_idx *di) {
    assert(g_vsf.form && g_vsf.sub == &g_form && !rt && !has_rt && !sc && !has_sc && !d->rast_discard && !d->poly.cull && d->poly.mode == 2 && !d->poly.offset_en && !d->ds.dt && !d->ds.st && !d->ms.a2c && d->color.logic_op == 3);
    assert(d->has_vp && d->vp[0][0] == 0 && d->vp[0][2] == 1024 && d->vp[0][3] == 1024 && !d->vp_sw[0][1] && !d->depth_clamp && d->dr[1] == 1);
    if (!R.on) { R.on = 1; vka_n_rp++; }
    memcpy(g_d[g_n].pc, g_vsf.pc, 20); if (dw) g_d[g_n].w = *dw; else g_d[g_n].i = *di; g_d[g_n++].idx = di != NULL;
}
static int is(int k, uint32_t a, uint32_t b, uint32_t c, uint32_t e, uint32_t f) { const uint32_t *p = g_d[k].pc; return p[0] == a && p[1] == b && p[2] == c && p[3] == e && p[4] == f; }
int main(void) {
    static const bind_t wr[2] = {{0, 1}, {1, 2}}, rd[2] = {{0, 1}, {0, 2}}; typeof(*(vka_shader){0}.e) e = {2}; vka_shader vs = {1, wr, (void *)&e}, ro = {2, rd, (void *)&e}, gs = {3, rd, (void *)&e};
    vka_dstate d; memset(&d, 0, sizeof d); d.inited = 1; d.rast_discard = 1; d.bst[0] = &vs; d.poly.cull = 3; d.poly.mode = 1; d.poly.offset_en = 7; d.ds.dt = d.ds.st = 1; d.ms.a2c = 1; d.color.logic_op = 5; d.vp[0][0] = 9; d.vp[0][2] = 1920; d.vp_sw[0][1] = 1;
    d.depth_clamp = 1; d.dr[0] = .25f; d.dr[1] = .5f;
    // the modes: 0 never; 1 only without vertex stores; 2 with them too; never without fragment stores (the switch is read once a run)
    V.fstores = 1; V.vstores = 1; g_mode = 1; assert(!vsf_on()); V.vstores = 0; assert(vsf_on()); V.fstores = 0; assert(!vsf_on()); V.fstores = 1;
    vka_dstate was = d; p_draw w = {.prim = 4, .first = 5, .count = 30, .instances = 3, .base_instance = 2};
    R.on = 1; assert(vsf_pre(&d, &w, NULL) == 1 && g_n == 1 && is(0, 5, 30, 2, 90, 0) && g_d[0].w.prim == 0 && g_d[0].w.count == 30 && g_d[0].w.instances == 3); assert(!memcmp(&d, &was, sizeof d) && !g_vsf.sub && !g_vsf.form);
    assert(g_ends == 1 && R.swrite);   // the game's open pass ended first, the points' own stays open for more of them
    w.instances = 0; assert(vsf_pre(&d, &w, NULL) == 1 && is(1, 5, 30, 2, 30, 0) && g_ends == 1);
    w.count = 3 << 20; w.first = 0; w.instances = 1; g_n = 0; assert(vsf_pre(&d, &w, NULL) == 1 && g_n == 3 && is(2, 0, 3 << 20, 2, 3 << 20, 2 << 20));   // more than a grid: once for each
    w.instances = 9; g_n = 0; assert(!vsf_pre(&d, &w, NULL) && !g_n && g_red == 1); w.count = 30; w.instances = 1;
    uint32_t rec[4] = {12, 2, 7, 1}; w.ind = (uintptr_t)rec; assert(vsf_pre(&d, &w, NULL) == 1 && is(0, 7, 12, 1, 24, 0) && !g_d[0].w.ind); rec[0] = 0; assert(vsf_pre(&d, &w, NULL) == 1 && g_n == 1);
    rec[0] = 454696479; rec[1] = 454827292; assert(!vsf_pre(&d, &w, NULL) && g_n == 1 && g_red == 2); rec[0] = 0; rec[1] = 2; g_red = 1;   // stale bytes of a record the GPU has not written yet: not a count
    w.ind = 16; assert(!vsf_pre(&d, &w, NULL) && g_red == 2); w.ind = 0;
    uint16_t ix[6] = {3, 0xffff, 9, 4, 3, 5}; p_draw_idx i = {.prim = 6, .itype = 1, .count = 6, .base_vertex = -1, .base_instance = 4, .instances = 2, .ibuf = (uintptr_t)ix};
    d.restart.on = 1; d.restart.index = 0xffff; g_n = 0; assert(vsf_pre(&d, NULL, &i) == 1 && is(0, 2, 7, 4, 14, 0) && g_d[0].idx && g_d[0].i.prim == 0); d.restart.on = 0;
    uint32_t irec[5] = {3, 1, 2, 10, 0}; i.ind = (uintptr_t)irec; assert(vsf_pre(&d, NULL, &i) == 1 && is(1, 13, 7, 0, 7, 0) && g_d[1].i.ibuf == (uintptr_t)(ix + 2) && g_d[1].i.count == 3); i.ind = 0;
    i.ibuf = 16; assert(!vsf_pre(&d, NULL, &i) && g_red == 3); i.ibuf = (uintptr_t)ix; g_n = 0;
    // a rasterized draw: its points first, in a pass that has ended when the draw itself comes, without the writes
    d.rast_discard = 0; g_ends = 0; assert(!vsf_pre(&d, &w, NULL) && g_n == 1 && g_vsf.sub == &g_nost && !g_vsf.form && !R.on && g_ends >= 1 && !d.rast_discard); g_vsf.sub = NULL;
    g_nsr = NULL; assert(!vsf_pre(&d, &w, NULL) && g_n == 2 && !g_vsf.sub); V.vstores = 1; assert(!vsf_pre(&d, &w, NULL) && g_n == 2); V.vstores = 0; g_nsr = &g_nost;   // its writes cannot be taken out
    w.count = 0; w.ind = (uintptr_t)rec; assert(!vsf_pre(&d, &w, NULL) && g_n == 2 && !g_vsf.sub); w.ind = 0; w.count = 30; d.rast_discard = 1; g_n = 0;   // nothing to draw: draw_body's to find
    // left as they are
    d.bst[0] = &ro; assert(!vsf_pre(&d, &w, NULL)); d.bst[0] = &vs; d.bst[2] = &gs; assert(!vsf_pre(&d, &w, NULL)); d.bst[2] = NULL; d.tf_on = 1; assert(!vsf_pre(&d, &w, NULL)); d.tf_on = 0;
    w.mdi_cnt = 1; assert(!vsf_pre(&d, &w, NULL)); w.mdi_cnt = 0; g_refuse = 1; assert(!vsf_pre(&d, &w, NULL)); g_refuse = 0; w.prim = NVN_PRIM_MESH; assert(!vsf_pre(&d, &w, NULL)); assert(!g_n);
    return 0;
}
'''
CC = ['cc', '-g', '-fsanitize=address,undefined', '-Wall', '-Werror', '-Wno-unused-function', '-Wno-unused-variable']


class VsFrag(unittest.TestCase):
    def test_wired(self):
        draw, pso, ctl = ((MALI / f).read_text(encoding='utf-8') for f in ('vka_draw.c', 'vka_pso.c', 'vka_ctl.c'))
        self.assertIn('if (vsf_pre(d, dw, di)) return;', draw)
        self.assertIn('if (g_vsf.sub && sh[0]) sh[0] = g_vsf.sub;', draw)
        self.assertIn('int icand = !lay.lbase && !g_vsf.sub && ', draw)
        self.assertLess(draw.index('vk.vkCmdPushConstants(g_cb, lay.layout, VKA_VSF_PUSH_STAGES, 0, sizeof g_vsf.pc, g_vsf.pc);'), draw.index('    // The draw\n'))
        self.assertIn('if (!g_vsf.form) vka_oq_draw();', draw)   # the points are not counted as the game's samples
        self.assertIn('s->vsf ? VK_SHADER_STAGE_FRAGMENT_BIT : stage_bit(s->e->stage)', pso)
        self.assertIn('"DM_VK_VS_FRAG"', ctl)

    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_draws(self):
        cut = lambda p, rx: re.search(rx, (ROOT / p).read_text(encoding='utf-8'), re.M | re.S)[0]
        obj, mali = 'dm/gfx/nvn/nvn_obj.h', 'dm/gfx/vk_android_mali/vka_draw.c'
        types = [cut(obj, r'^typedef struct \{[^{}]*\} %s;' % t) for t in ('color_st', 'ms_st', 'poly_st', 'ds_st', 'p_prim_restart', 'p_draw', 'p_draw_idx')]
        c = DRAW.replace('@TYPES@', '\n'.join(types)).replace('@READ@', cut(mali, r'^static uint32_t \*read_indices\(.*?^}$'))
        c = c.replace('@DRAW@', cut(mali, r'^static struct \{ vka_shader \*sub;.*?(?=^// 3DECKER-NX: a draw whose vertex shader writes the layer)'))
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp); (t / 't.c').write_text(c, encoding='utf-8')
            subprocess.run([*CC, '-I', str(MALI), str(t / 't.c'), '-o', str(t / 't')], check=True); subprocess.run([str(t / 't')], check=True)

    @unittest.skipUnless(shutil.which('cc') and shutil.which('glslangValidator') and shutil.which('spirv-val'), 'C compiler and SPIR-V tools required')
    def test_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp); (t / 'm.c').write_text(MODS, encoding='utf-8'); (t / 'g.c').write_text(GPU, encoding='utf-8'); (t / 'i.vert').write_text(VERT)
            subprocess.run([*CC, '-I', str(MALI), str(t / 'm.c'), '-o', str(t / 'm')], check=True)
            subprocess.run(['cc', '-Wall', '-Werror', '-I', str(ROOT / 'dm/third_party/vulkan-headers/include'), str(t / 'g.c'), '-ldl', '-o', str(t / 'g')], check=True)
            for env in ('vulkan1.1', 'vulkan1.2'):   # SPIR-V 1.3, and 1.5 with every global in the interface
                with self.subTest(env=env):
                    subprocess.run(['glslangValidator', '-V', '--target-env', env, str(t / 'i.vert'), '-o', str(t / 'i.spv')], check=True, stdout=subprocess.DEVNULL)
                    subprocess.run([str(t / 'm'), str(t / 'i.spv'), str(t / 'f.spv'), str(t / 'v.spv')], check=True)
                    for o in ('f.spv', 'v.spv'): subprocess.run(['spirv-val', '--target-env', env, str(t / o)], check=True)
                    r = subprocess.run([str(t / 'g'), str(t / 'f.spv'), str(t / 'v.spv')], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); print(r.stdout)
                    if 'skipped' in r.stdout: continue
                    want = ' '.join(f'{i}.{v}:1' for i in (2, 3, 4) for v in range(2, 12))
                    self.assertIn(f'draw 0: 30 runs; {want} values right\n', r.stdout)   # each vertex of each instance once
                    self.assertIn('draw 1: 12 runs; 2.4:2 2.5:1 2.6:2 2.10:1 3.4:2 3.5:1 3.6:2 3.10:1 values right\n', r.stdout)   # once per index, none for the restart index
                    self.assertRegex(r.stdout, r'validation \w+, 0 messages')

    @unittest.skipUnless(shutil.which('cc') and shutil.which('glslangValidator') and shutil.which('spirv-val'), 'C compiler and SPIR-V tools required')
    def test_without_writes(self):
        def ops(b):
            w = struct.unpack('<%dI' % (len(b) // 4), b); i = 5
            while i < len(w): yield w[i] & 0xffff, w[i + 1:i + (w[i] >> 16)]; i += w[i] >> 16
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp); (t / 'n.c').write_text(NOSTORE, encoding='utf-8'); subprocess.run([*CC, '-I', str(MALI), str(t / 'n.c'), '-o', str(t / 'n')], check=True)
            def go(src, env):
                (t / 'i.vert').write_text(src); subprocess.run(['glslangValidator', '-V', '--target-env', env, str(t / 'i.vert'), '-o', str(t / 'i.spv')], check=True, stdout=subprocess.DEVNULL)
                return subprocess.run([str(t / 'n'), str(t / 'i.spv'), str(t / 'o.spv')]).returncode
            for env in ('vulkan1.1', 'vulkan1.2'):
                for src, atomics in ((VERT, 2), (STORES, 3)):
                    with self.subTest(env=env, atomics=atomics):
                        self.assertEqual(go(src, env), 0); subprocess.run(['spirv-val', '--target-env', env, str(t / 'o.spv')], check=True)
                        was, now = list(ops((t / 'i.spv').read_bytes())), list(ops((t / 'o.spv').read_bytes()))
                        at = [a[1] for o, a in was if 227 <= o <= 242]; self.assertEqual(len(at), atomics)
                        loads = {a[1]: a for o, a in now if o == 61}; self.assertFalse([o for o, a in now if 227 <= o <= 242]); self.assertTrue(all(x in loads for x in at))   # each atomic's result is a load now
                        cls = {a[0]: a[1] for o, a in now if o == 32}; typ = {a[1]: a[0] for o, a in now if o in (59, 65, 66, 61, 124)}
                        self.assertEqual({cls[typ[a[0]]] for o, a in now if o == 62} & {2, 12, 5349}, set())
                        self.assertEqual(sum(o == 62 and cls[typ[a[0]]] in (3, 7) for o, a in was), sum(o == 62 and cls[typ[a[0]]] in (3, 7) for o, a in now))   # outputs and locals as they were
            image = '#version 450\nlayout(set = 0, binding = 0, rgba8) uniform image2D i;\nvoid main() { imageStore(i, ivec2(0), vec4(1)); gl_Position = vec4(0); }\n'
            self.assertEqual(go(image, 'vulkan1.1'), 7); self.assertEqual(go('#version 450\nvoid main() { gl_Position = vec4(0); }\n', 'vulkan1.1'), 7)


if __name__ == '__main__':
    unittest.main()
