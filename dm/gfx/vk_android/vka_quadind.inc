// 3DECKER-NX: indirect quads on the GPU, included by both engines' vka_exec.c before the indirect mesh draws' look-ahead (mdx_*), which finds the records.
// From igawa6/peanuts-native 8503a32025 (halasik3, GPL-3.0-or-later); the line for a refused record after its pull request 3781 (Gh107).
//
// Vulkan has no quads, so the replay draws them as indexed triangles. Drawn indirectly (nvnCommandBufferDrawArraysIndirect), it read the record on the CPU to make the
// indices (vka_draw.c), and a record the GPU writes in the same submission read stale: Fire Emblem Warriors' particles gave counts in the hundreds of millions, 7 GB of
// scratch memory and a lost device. Here the look-ahead (outside a render pass, after the records' writers) copies each non-indexed record into scratch memory, and a compute
// pass (quad_indirect.comp) makes it the arguments of an indexed indirect draw over a shared quad index buffer, which the draw reads (vka_qix_args). Nothing waits for
// the GPU. The records of an indirect-count multi-draw are converted one by one with its count beside them. Indexed quads and line loops still read their record on the
// CPU, with a bound (vka_draw_range.h vkdi_ind_sane): their indices would have to be rewritten in a number only the GPU knows.
// Nothing of this runs until a game's first such draw. Off (DM_VK_QUAD_IND, live: read on the CPU, as before) until a phone of ours has run it; on in the games it was made for, an option
#include "vka_draw_range.h"
#include "vka_quad_indirect_spv.h"
enum { QIX_MAX = 1024, QIX_QUADS = VKDI_IND_QUADS, QIX_CAP = QIX_QUADS * 6 };   // the shared index buffer: 6 MiB
typedef struct { uint64_t ind, cnt; uint32_t i; } qix_rec;   // a record; cnt: its multi-draw's count (0: a draw alone), i: its index there
static struct { uint64_t ind, cnt; VkBuffer buf; VkDeviceSize off; } g_qix[QIX_MAX];   // the records converted since the last write, in this submission's scratch memory
static int g_qix_n, g_qix_seen; static uint64_t g_qix_conv, g_qix_scans;
static struct { VkPipeline pipe; VkPipelineLayout lay; VkDescriptorSetLayout dsl; vka_span ib, note; uint32_t over; } QX;
static int qix_ready(void) {
    static int st; if (st) return st > 0;
    st = -1;
    if (!V.push_desc || !vk.vkCmdPushDescriptorSetKHR) { VRED("indirect quads: no push descriptors on this device: their records are read on the CPU"); return 0; }
    if (!vka_static(4 * (VkDeviceSize)QIX_CAP, 256, &QX.ib) || !vka_static(16, 256, &QX.note)) { VRED("indirect quads: no memory for the shared quad index buffer: their records are read on the CPU"); return 0; }
    uint32_t *o = (uint32_t *)QX.ib.ptr; static const uint8_t t[6] = {0, 1, 2, 0, 2, 3};
    for (uint32_t q = 0; q < QIX_QUADS; q++) for (uint32_t j = 0; j < 6; j++) o[6 * q + j] = 4 * q + t[j];
    memset(QX.note.ptr, 0, 16);
    VkDescriptorSetLayoutBinding b[2];
    for (uint32_t i = 0; i < 2; i++) b[i] = (VkDescriptorSetLayoutBinding){i, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, NULL};
    VkDescriptorSetLayoutCreateInfo dl = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO, .flags = VK_DESCRIPTOR_SET_LAYOUT_CREATE_PUSH_DESCRIPTOR_BIT_KHR, .bindingCount = 2, .pBindings = b};
    VkPushConstantRange pc = {VK_SHADER_STAGE_COMPUTE_BIT, 0, 20};
    VkPipelineLayoutCreateInfo li = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO, .setLayoutCount = 1, .pSetLayouts = &QX.dsl, .pushConstantRangeCount = 1, .pPushConstantRanges = &pc};
    VkShaderModuleCreateInfo mi = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = sizeof SPV_QUAD_INDIRECT, .pCode = SPV_QUAD_INDIRECT};
    VkShaderModule m = VK_NULL_HANDLE; VkResult r = vk.vkCreateDescriptorSetLayout(V.dev, &dl, NULL, &QX.dsl);
    if (!r) r = vk.vkCreatePipelineLayout(V.dev, &li, NULL, &QX.lay);
    if (!r) r = vk.vkCreateShaderModule(V.dev, &mi, NULL, &m);
    VkComputePipelineCreateInfo ci = {VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO, .stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_COMPUTE_BIT, .module = m, .pName = "main"}, .layout = QX.lay};
    if (!r) r = vk.vkCreateComputePipelines(V.dev, VK_NULL_HANDLE, 1, &ci, NULL, &QX.pipe);
    if (m) vk.vkDestroyShaderModule(V.dev, m, NULL);
    if (r) { VRED("indirect quads: the record pass was not made (%d): their records are read on the CPU", r); return 0; }
    st = 1; VLOG("indirect quads: the GPU makes indexed indirect draws of their records (shared index buffer of %d quads; DM_VK_QUAD_IND=0: read on the CPU)", QIX_QUADS);
    return 1;
}
static int qix_draw(const p_draw *d) { return d && d->prim == NVN_DRAW_PRIMITIVE_QUADS && d->ind; }
static qix_rec qix_of(const p_draw *d) { return (qix_rec){d->ind, d->mdi_cnt, d->mdi_cnt ? (uint32_t)d->mdi_i : 0}; }
static int qix_on(void) { return g_qix_seen && VKA_ENV("DM_VK_QUAD_IND", QIX_DEFAULT) && qix_ready(); }
static int qix_hit(uint64_t ind, uint64_t cnt, uint64_t d, uint64_t n) { return n && ((ind < d + n && d < ind + 16) || (cnt && cnt < d + n && d < cnt + 4)); }   // the record's 16 bytes, or its count's 4, meet [d, d + n)
static int qix_find(uint64_t ind, uint64_t cnt) { for (int i = 0; i < g_qix_n; i++) if (g_qix[i].ind == ind && g_qix[i].cnt == cnt) return i; return -1; }   // (one multi-draw has a record once)
// A write of [d, d + n): the conversions of the records it overwrites are made again. All of them: n ~0
static void qix_drop(uint64_t d, uint64_t n) {
    if (n == ~0ull) { g_qix_n = 0; return; }
    int j = 0; for (int i = 0; i < g_qix_n; i++) if (!qix_hit(g_qix[i].ind, g_qix[i].cnt, d, n)) g_qix[j++] = g_qix[i];
    g_qix_n = j;
}
static void qix_put(const qix_rec *r, VkBuffer b, VkDeviceSize o) { g_qix[g_qix_n].ind = r->ind; g_qix[g_qix_n].cnt = r->cnt; g_qix[g_qix_n].buf = b; g_qix[g_qix_n++].off = o; }
// The records at inds (n <= 256), no pass open. One the GPU cannot address (not in placed guest RAM, not 4-byte aligned), or for which there is no scratch memory, gets
// an entry without a buffer: its draw reads it on the CPU and does not end its pass for another look-ahead
static void qix_convert(const qix_rec *in, int n) {
    VkBuffer rb[256], cb[256]; VkDeviceSize ro[256], co[256]; qix_rec ci[256]; int m = 0; vka_span s = {0};
    if (g_qix_n + n > QIX_MAX) g_qix_n = 0;   // the table is full: a draw that meets a forgotten one again has it made again
    if (((volatile uint32_t *)QX.note.ptr)[0] != QX.over) {
        const volatile uint32_t *w = (const volatile uint32_t *)QX.note.ptr; QX.over = w[0];
        VRED_ONCE("indirect quads: a record the GPU read asks for %u vertices, %u instances: drawn as nothing", w[1], w[2]);
    }
    for (int k = 0; k < n; k++) {
        const qix_rec *r = &in[k]; VkBuffer b, c = VK_NULL_HANDLE; VkDeviceSize o, p = 0;
        QIX_SYNC(r->ind, 16); if (r->cnt) QIX_SYNC(r->cnt, 4);
        if (vka_gpu_addr(r->ind, 16, &b, &o) && !(o & 3) && (!r->cnt || (vka_gpu_addr(r->cnt, 4, &c, &p) && !(p & 3)))) { rb[m] = b; ro[m] = o; cb[m] = c; co[m] = p; ci[m++] = *r; }
        else qix_put(r, VK_NULL_HANDLE, 0);
    }
    if (!m) return;
    VkDeviceSize al = V.sb_align > 16 ? V.sb_align : 16, bytes = 44 * (VkDeviceSize)m;   // the records, their arguments, {index, count}
    if (!vka_scratch(bytes, al, &s)) {
        VRED_ONCE("indirect quads: no scratch memory for their conversion: read on the CPU");
        for (int k = 0; k < m; k++) qix_put(&ci[k], VK_NULL_HANDLE, 0);
        return;
    }
    uint32_t *lim = (uint32_t *)s.ptr + 9 * m;
    for (int k = 0; k < m; k++) { lim[2 * k] = ci[k].i; lim[2 * k + 1] = 1; }   // (a multi-draw's count is copied over the 1)
    vka_ub_flush();        // inline updates kept back while no pass is open: one may be a record
    vka_barrier(g_cb);     // after what wrote the records
    for (int k = 0; k < m; k++) { VkBufferCopy c = {ro[k], s.off + 16 * (VkDeviceSize)k, 16}; vk.vkCmdCopyBuffer(g_cb, rb[k], s.buf, 1, &c);
                                  if (cb[k]) { c = (VkBufferCopy){co[k], s.off + 36 * (VkDeviceSize)m + 8 * (VkDeviceSize)k + 4, 4}; vk.vkCmdCopyBuffer(g_cb, cb[k], s.buf, 1, &c); } }
    vka_barrier(g_cb);
    VkDescriptorBufferInfo bi[2] = {{s.buf, s.off, bytes}, {QX.note.buf, QX.note.off, 16}}; VkWriteDescriptorSet wr[2];
    for (uint32_t i = 0; i < 2; i++) wr[i] = (VkWriteDescriptorSet){VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstBinding = i, .descriptorCount = 1, .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .pBufferInfo = &bi[i]};
    uint32_t pc[5] = {(uint32_t)m, QIX_CAP, 4 * (uint32_t)m, VKDI_IND_WORK / 4, 9 * (uint32_t)m};
    vk.vkCmdBindPipeline(g_cb, VK_PIPELINE_BIND_POINT_COMPUTE, QX.pipe);
    vk.vkCmdPushDescriptorSetKHR(g_cb, VK_PIPELINE_BIND_POINT_COMPUTE, QX.lay, 0, 2, wr);
    vk.vkCmdPushConstants(g_cb, QX.lay, VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof pc, pc);
    vk.vkCmdDispatch(g_cb, ((uint32_t)m + 63) / 64, 1, 1);
    vka_dyn_invalidate();  // another layout's set and constants are bound: the next draw and dispatch push theirs again (vka_draw.c push_same)
    vka_barrier(g_cb);     // before the indirect reads
    for (int k = 0; k < m; k++) qix_put(&ci[k], s.buf, s.off + 16 * (VkDeviceSize)m + 20 * (VkDeviceSize)k);
    g_qix_conv += (uint64_t)m;
    if (++g_qix_scans == 1 || g_qix_scans % 20000 == 0) VLOG("indirect quads: %llu records converted on the GPU in %llu look-aheads", (unsigned long long)g_qix_conv, (unsigned long long)g_qix_scans);
}
// An indirect quad draw's indexed arguments, made before its pass; 0: none, its record is read on the CPU
int vka_qix_args(uint64_t ind, uint64_t cnt, VkBuffer *b, VkDeviceSize *o) {
    int i = qix_on() ? qix_find(ind, cnt) : -1; if (i < 0 || !g_qix[i].buf) return 0;
    *b = g_qix[i].buf; *o = g_qix[i].off; return 1;
}
void vka_qix_ib(VkBuffer *b, VkDeviceSize *o, VkDeviceSize *n) { *b = QX.ib.buf; *o = QX.ib.off; *n = 4 * (VkDeviceSize)QIX_CAP; }
