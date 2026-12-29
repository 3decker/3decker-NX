// 3DECKER-NX: GPU breadcrumbs of the Switch 1 engines: after a lost device the log names the last step the GPU finished, the first it did not and the last it began, each with
// its pipeline and shaders. The same file in vk_android and vk_android_mali (dm/tools/tests/test_vka_crumb_gpu.py).
//
// DM_VK_BREADCRUMB (restart; unset or 0 off). 1, only in vk_android_mali: the Vulkan calls a CRASH happened in, written by the CPU (vka_crumb.c). 2: a step for every render pass,
// dispatch and copy, written by the GPU. 3: for every draw too.
//
// As vka_crumb.c does, the entries of the vk table are wrapped at the start, and only when the switch asks: off, the driver's own entries stay in it. Under the command encoder
// (vka_enc.c), so the steps come in the order the driver gets the commands, on the thread that gives them.
//
// Every command buffer has two words of host memory. With VK_AMD_buffer_marker (Turnip has it) the GPU writes a step's number into the first as it begins the step (top of the
// pipe) and into the second when it is done (bottom), with no barrier. Commands overlap: the first word may be some steps ahead of the second, and what stopped the GPU is one of
// those between them, the oldest most likely. A GPU that draws by tiles runs a pass's draws once a tile, so within a pass the words go back; they still name the draw it was at.
// Without the extension a vkCmdFillBuffer between two full barriers writes the first word before each step: the step before it was then done. That needs to be outside a render
// pass, so level 3 is 2 there, and the barriers may hide a hazard as well as slow the game down.
//
// The cost on: some 6 MB, and on the thread that gives the commands about 25 ns a draw at level 2 and 50 at level 3 on a PC, without the driver's own part. On a phone, not measured.
//
// Without steps: a game that brings its own Vulkan (vka_guest.c), what the presenter and frame generation draw through their own tables, barriers and queries.
// The lines begin with "GPU steps: " and stay on the phone: Feedback.java's kind "steps" is not in logKinds.
#include "vka.h"
#include "vka_crumb_gpu.h"
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int g_vka_crumb_gpu;

enum { N_REC = 1 << 16, N_CB = 1 << 10, N_ENT = 512, N_PIPE = 1 << 14, SHOWN = 12 };
enum { K_PASS = 1, K_PASS_END, K_DRAW, K_DISPATCH, K_COPY, K_END };
enum { F_INDEXED = 1, F_INDIRECT = 2, F_DEPTH = 4, F_MESH = 8 };
typedef struct { uint32_t id, cb, pass, a, b, c; uint8_t kind, flags, ncolor; const char *name; VkPipeline pipe; } step;   // cb: the command buffer's serial. A pass: a x b, c its draws, pipe the first one's; its end: pipe the last one's
typedef struct { _Atomic int open; _Atomic uint32_t sub; uint32_t serial, first, last, pass; uint64_t signal; VkPipeline pipe[2]; int failed; } cbrec;   // open: being recorded; sub: its place in the order the queue got them, 0 not yet
typedef struct { _Atomic(VkCommandBuffer) cb; cbrec *_Atomic at; } ent;
typedef struct { _Atomic(VkPipeline) p; uint64_t key[8], hash; uint32_t cfmt0, dfmt, sfmt; uint8_t ncolor, samples, gfx; } pipeinfo;

static step *g_rec; static cbrec g_cbs[N_CB]; static ent g_ent[N_ENT]; static pipeinfo *g_pi;
static _Atomic uint32_t g_id, g_serial, g_sub;
static volatile uint32_t *g_word; static VkBuffer g_buf; static int g_marker;
static PFN_vkCmdWriteBufferMarkerAMD g_mark;

#define FNS(X) X(vkBeginCommandBuffer) X(vkEndCommandBuffer) X(vkQueueSubmit) X(vkCmdBindPipeline) X(vkCmdBeginRendering) X(vkCmdEndRendering) X(vkCmdBeginRenderPass) X(vkCmdEndRenderPass) \
    X(vkCmdDispatch) X(vkCmdDispatchIndirect) X(vkCmdDispatchBase) X(vkCmdCopyBuffer) X(vkCmdUpdateBuffer) X(vkCmdFillBuffer) X(vkCmdCopyImage) X(vkCmdBlitImage) X(vkCmdResolveImage) \
    X(vkCmdCopyBufferToImage) X(vkCmdCopyImageToBuffer) X(vkCmdClearColorImage) X(vkCmdClearDepthStencilImage)
#define DRAW_FNS(X) X(vkCmdDraw) X(vkCmdDrawIndexed) X(vkCmdDrawIndirect) X(vkCmdDrawIndexedIndirect) X(vkCmdDrawIndirectCount) X(vkCmdDrawIndexedIndirectCount) X(vkCmdDrawMeshTasksEXT) X(vkCmdDrawMeshTasksIndirectEXT)
#define DECL(f) PFN_##f f;
static struct { FNS(DECL) DRAW_FNS(DECL) PFN_vkCmdPipelineBarrier vkCmdPipelineBarrier; } O;   // what the table held

// ---------- Recording ----------
static ent *ent_of(VkCommandBuffer cb, int make) {   // a command buffer's handle -> its entry (kept for good: the engine frees none)
    static _Thread_local ent *last;
    if (last && atomic_load_explicit(&last->cb, memory_order_relaxed) == cb) return last;
    uint32_t h = (uint32_t)(((uint64_t)(uintptr_t)cb >> 4) * UINT64_C(0x9e3779b97f4a7c15) >> 40);
    for (uint32_t i = 0; i < N_ENT; i++) {
        ent *e = &g_ent[(h + i) % N_ENT]; VkCommandBuffer c = atomic_load_explicit(&e->cb, memory_order_acquire);
        if (!c) { if (!make) return NULL; if (!atomic_compare_exchange_strong(&e->cb, &c, cb) && c != cb) continue; c = cb; }
        if (c == cb) return last = e;
    }
    return NULL;
}
static cbrec *rec_of(VkCommandBuffer cb) { ent *e = ent_of(cb, 0); return e ? atomic_load_explicit(&e->at, memory_order_acquire) : NULL; }
static uint32_t slot(const cbrec *c) { return (uint32_t)(c - g_cbs); }
static uint32_t begun(const cbrec *c) { return g_word[2 * slot(c)]; }
static int whole(const cbrec *c) { return g_word[2 * slot(c) + (g_marker ? 1 : 0)] == c->last; }   // every step of it done
static void put(VkCommandBuffer cb, cbrec *c, int done, uint32_t id) {
    VkDeviceSize o = (VkDeviceSize)slot(c) * 8 + (done ? 4 : 0);
    if (g_marker) { g_mark(cb, done ? VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT : VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, g_buf, o, id); return; }
    if (done) return;
    VkMemoryBarrier in = {VK_STRUCTURE_TYPE_MEMORY_BARRIER, NULL, VK_ACCESS_MEMORY_WRITE_BIT, VK_ACCESS_TRANSFER_WRITE_BIT}, out = {VK_STRUCTURE_TYPE_MEMORY_BARRIER, NULL, VK_ACCESS_TRANSFER_WRITE_BIT, VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT | VK_ACCESS_HOST_READ_BIT};
    O.vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 1, &in, 0, NULL, 0, NULL);
    O.vkCmdFillBuffer(cb, g_buf, o, 4, id);
    O.vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT | VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &out, 0, NULL, 0, NULL);
}
static step *step_add(cbrec *c, int kind, const char *name, uint32_t a, uint32_t b, uint32_t d, int flags) {
    uint32_t id = atomic_fetch_add_explicit(&g_id, 1, memory_order_relaxed) + 1; if (!id) id = atomic_fetch_add_explicit(&g_id, 1, memory_order_relaxed) + 1;
    step *s = &g_rec[id % N_REC];
    *s = (step){.id = id, .cb = c->serial, .pass = c->pass, .a = a, .b = b, .c = d, .kind = (uint8_t)kind, .flags = (uint8_t)flags, .name = name};
    if (!c->first) c->first = id;
    c->last = id; return s;
}
static uint32_t step_begin(VkCommandBuffer cb, cbrec *c, int kind, const char *name, uint32_t a, uint32_t b, uint32_t d, int flags) {
    step *s = step_add(c, kind, name, a, b, d, flags);
    if (kind == K_DISPATCH || kind == K_DRAW) s->pipe = c->pipe[kind == K_DISPATCH];
    put(cb, c, 0, s->id); return s->id;
}
static VkResult VKAPI_CALL w_begin(VkCommandBuffer cb, const VkCommandBufferBeginInfo *bi) {
    ent *e = ent_of(cb, 1);
    if (e) {   // two words no command buffer the GPU still has, or another thread records, uses
        cbrec *c = atomic_load_explicit(&e->at, memory_order_acquire); if (c) atomic_store_explicit(&c->open, 0, memory_order_release);   // (begun again without an end)
        c = NULL;
        for (int i = 0; i < N_CB && !c; i++) {
            uint32_t n = atomic_fetch_add_explicit(&g_serial, 1, memory_order_relaxed) + 1; int no = 0; if (!n) continue;
            c = &g_cbs[n % N_CB]; if (!atomic_compare_exchange_strong(&c->open, &no, 1)) { c = NULL; continue; }
            if (c->sub && c->last && !whole(c)) { atomic_store(&c->open, 0); c = NULL; continue; }
            c->sub = 0; c->serial = n; c->first = c->last = c->pass = 0; c->signal = 0; c->pipe[0] = c->pipe[1] = VK_NULL_HANDLE; c->failed = 0; g_word[2 * slot(c)] = g_word[2 * slot(c) + 1] = 0;
        }
        atomic_store_explicit(&e->at, c, memory_order_release);
    }
    return O.vkBeginCommandBuffer(cb, bi);
}
static VkResult VKAPI_CALL w_end(VkCommandBuffer cb) {
    cbrec *c = rec_of(cb);
    if (c && c->last && !g_marker) put(cb, c, 0, step_add(c, K_END, "the command buffer's end", 0, 0, 0, 0)->id);   // (without markers: the only word on the last step)
    if (c) atomic_store_explicit(&c->open, 0, memory_order_release);
    return O.vkEndCommandBuffer(cb);
}
static VkResult VKAPI_CALL w_submit(VkQueue q, uint32_t n, const VkSubmitInfo *si, VkFence f) {   // (the callers hold the queue's mutex)
    for (uint32_t i = 0; i < n; i++) {
        uint64_t sig = 0;
        for (const VkBaseInStructure *p = si[i].pNext; p; p = p->pNext) if (p->sType == VK_STRUCTURE_TYPE_TIMELINE_SEMAPHORE_SUBMIT_INFO) {
            const VkTimelineSemaphoreSubmitInfo *t = (const void *)p; for (uint32_t k = 0; k < t->signalSemaphoreValueCount; k++) if (t->pSignalSemaphoreValues[k] > sig) sig = t->pSignalSemaphoreValues[k]; }
        for (uint32_t k = 0; k < si[i].commandBufferCount; k++) { cbrec *c = rec_of(si[i].pCommandBuffers[k]); if (c) { c->signal = sig; c->failed = 0; c->sub = atomic_fetch_add(&g_sub, 1) + 1; } }
    }
    VkResult r = O.vkQueueSubmit(q, n, si, f);
    if (r) for (uint32_t i = 0; i < n; i++) for (uint32_t k = 0; k < si[i].commandBufferCount; k++) { cbrec *c = rec_of(si[i].pCommandBuffers[k]); if (c) c->failed = 1; }
    return r;
}
static void VKAPI_CALL w_bind(VkCommandBuffer cb, VkPipelineBindPoint bp, VkPipeline p) {
    cbrec *c = rec_of(cb); if (c && (unsigned)bp < 2) c->pipe[bp] = p;   // VK_PIPELINE_BIND_POINT_GRAPHICS 0, _COMPUTE 1
    O.vkCmdBindPipeline(cb, bp, p);
}
static void pass_begin(VkCommandBuffer cb, uint32_t w, uint32_t h, int ncolor, int depth) {
    cbrec *c = rec_of(cb); if (!c) return;
    uint32_t id = step_begin(cb, c, K_PASS, "render pass", w, h, 0, depth ? F_DEPTH : 0); g_rec[id % N_REC].ncolor = (uint8_t)ncolor; c->pass = id;
}
static void pass_end(VkCommandBuffer cb) {
    cbrec *c = rec_of(cb); if (!c || !c->pass) return;
    if (!g_marker) { c->pass = 0; return; }   // (its end is known from the next step)
    step *s = step_add(c, K_PASS_END, "the end of render pass", 0, 0, 0, 0); s->pipe = c->pipe[0]; c->pass = 0;
    put(cb, c, 0, s->id); put(cb, c, 1, s->id);
}
static void VKAPI_CALL w_br(VkCommandBuffer cb, const VkRenderingInfo *ri) {
    int n = 0; for (uint32_t i = 0; i < ri->colorAttachmentCount; i++) n += ri->pColorAttachments[i].imageView != VK_NULL_HANDLE;
    pass_begin(cb, ri->renderArea.extent.width, ri->renderArea.extent.height, n, (ri->pDepthAttachment && ri->pDepthAttachment->imageView) || (ri->pStencilAttachment && ri->pStencilAttachment->imageView));
    O.vkCmdBeginRendering(cb, ri);
}
static void VKAPI_CALL w_er(VkCommandBuffer cb) { O.vkCmdEndRendering(cb); pass_end(cb); }
static void VKAPI_CALL w_brp(VkCommandBuffer cb, const VkRenderPassBeginInfo *b, VkSubpassContents s) { pass_begin(cb, b->renderArea.extent.width, b->renderArea.extent.height, 255, 0); O.vkCmdBeginRenderPass(cb, b, s); }
static void VKAPI_CALL w_erp(VkCommandBuffer cb) { O.vkCmdEndRenderPass(cb); pass_end(cb); }

// A command outside a render pass: its step before it and after it
#define STEP(kind, a, b, c_, flags, call) do { cbrec *c = rec_of(cb); if (!c || c->pass) { call; break; } uint32_t id = step_begin(cb, c, kind, __func__ + 2, a, b, c_, flags); call; put(cb, c, 1, id); } while (0)
static void VKAPI_CALL w_dispatch(VkCommandBuffer cb, uint32_t x, uint32_t y, uint32_t z) { STEP(K_DISPATCH, x, y, z, 0, O.vkCmdDispatch(cb, x, y, z)); }
static void VKAPI_CALL w_dispatch_base(VkCommandBuffer cb, uint32_t bx, uint32_t by, uint32_t bz, uint32_t x, uint32_t y, uint32_t z) { STEP(K_DISPATCH, x, y, z, 0, O.vkCmdDispatchBase(cb, bx, by, bz, x, y, z)); }
static void VKAPI_CALL w_dispatch_indirect(VkCommandBuffer cb, VkBuffer b, VkDeviceSize o) { STEP(K_DISPATCH, 0, 0, 0, F_INDIRECT, O.vkCmdDispatchIndirect(cb, b, o)); }
static void VKAPI_CALL w_copy_buffer(VkCommandBuffer cb, VkBuffer s, VkBuffer d, uint32_t n, const VkBufferCopy *r) { STEP(K_COPY, n, 0, 0, 0, O.vkCmdCopyBuffer(cb, s, d, n, r)); }
static void VKAPI_CALL w_update_buffer(VkCommandBuffer cb, VkBuffer d, VkDeviceSize o, VkDeviceSize n, const void *p) { STEP(K_COPY, 1, 0, 0, 0, O.vkCmdUpdateBuffer(cb, d, o, n, p)); }
static void VKAPI_CALL w_fill_buffer(VkCommandBuffer cb, VkBuffer d, VkDeviceSize o, VkDeviceSize n, uint32_t v) { STEP(K_COPY, 1, 0, 0, 0, O.vkCmdFillBuffer(cb, d, o, n, v)); }
static void VKAPI_CALL w_copy_image(VkCommandBuffer cb, VkImage s, VkImageLayout sl, VkImage d, VkImageLayout dl, uint32_t n, const VkImageCopy *r) { STEP(K_COPY, n, r->extent.width, r->extent.height, 0, O.vkCmdCopyImage(cb, s, sl, d, dl, n, r)); }
static void VKAPI_CALL w_blit_image(VkCommandBuffer cb, VkImage s, VkImageLayout sl, VkImage d, VkImageLayout dl, uint32_t n, const VkImageBlit *r, VkFilter f) { STEP(K_COPY, n, 0, 0, 0, O.vkCmdBlitImage(cb, s, sl, d, dl, n, r, f)); }
static void VKAPI_CALL w_resolve_image(VkCommandBuffer cb, VkImage s, VkImageLayout sl, VkImage d, VkImageLayout dl, uint32_t n, const VkImageResolve *r) { STEP(K_COPY, n, r->extent.width, r->extent.height, 0, O.vkCmdResolveImage(cb, s, sl, d, dl, n, r)); }
static void VKAPI_CALL w_copy_buffer_to_image(VkCommandBuffer cb, VkBuffer b, VkImage im, VkImageLayout l, uint32_t n, const VkBufferImageCopy *r) { STEP(K_COPY, n, r->imageExtent.width, r->imageExtent.height, 0, O.vkCmdCopyBufferToImage(cb, b, im, l, n, r)); }
static void VKAPI_CALL w_copy_image_to_buffer(VkCommandBuffer cb, VkImage im, VkImageLayout l, VkBuffer b, uint32_t n, const VkBufferImageCopy *r) { STEP(K_COPY, n, r->imageExtent.width, r->imageExtent.height, 0, O.vkCmdCopyImageToBuffer(cb, im, l, b, n, r)); }
static void VKAPI_CALL w_clear_color_image(VkCommandBuffer cb, VkImage im, VkImageLayout l, const VkClearColorValue *v, uint32_t n, const VkImageSubresourceRange *r) { STEP(K_COPY, n, 0, 0, 0, O.vkCmdClearColorImage(cb, im, l, v, n, r)); }
static void VKAPI_CALL w_clear_depth_image(VkCommandBuffer cb, VkImage im, VkImageLayout l, const VkClearDepthStencilValue *v, uint32_t n, const VkImageSubresourceRange *r) { STEP(K_COPY, n, 0, 0, 0, O.vkCmdClearDepthStencilImage(cb, im, l, v, n, r)); }

// A draw: counted in its pass, and at level 3 a step of its own
#define DRAW(a, b, flags, call) do { cbrec *c = rec_of(cb); if (!c || !c->pass) { call; break; } step *ps = &g_rec[c->pass % N_REC]; if (ps->id == c->pass && !ps->c++) ps->pipe = c->pipe[0]; \
    if (g_vka_crumb_gpu < 3) { call; break; } uint32_t id = step_begin(cb, c, K_DRAW, "draw", a, b, 0, flags); call; put(cb, c, 1, id); } while (0)
static void VKAPI_CALL w_draw(VkCommandBuffer cb, uint32_t n, uint32_t i, uint32_t f, uint32_t fi) { DRAW(n, i, 0, O.vkCmdDraw(cb, n, i, f, fi)); }
static void VKAPI_CALL w_draw_indexed(VkCommandBuffer cb, uint32_t n, uint32_t i, uint32_t f, int32_t vo, uint32_t fi) { DRAW(n, i, F_INDEXED, O.vkCmdDrawIndexed(cb, n, i, f, vo, fi)); }
static void VKAPI_CALL w_draw_ind(VkCommandBuffer cb, VkBuffer b, VkDeviceSize o, uint32_t n, uint32_t st) { DRAW(n, 0, F_INDIRECT, O.vkCmdDrawIndirect(cb, b, o, n, st)); }
static void VKAPI_CALL w_draw_indexed_ind(VkCommandBuffer cb, VkBuffer b, VkDeviceSize o, uint32_t n, uint32_t st) { DRAW(n, 0, F_INDIRECT | F_INDEXED, O.vkCmdDrawIndexedIndirect(cb, b, o, n, st)); }
static void VKAPI_CALL w_draw_ind_n(VkCommandBuffer cb, VkBuffer b, VkDeviceSize o, VkBuffer nb, VkDeviceSize no, uint32_t n, uint32_t st) { DRAW(n, 0, F_INDIRECT, O.vkCmdDrawIndirectCount(cb, b, o, nb, no, n, st)); }
static void VKAPI_CALL w_draw_indexed_ind_n(VkCommandBuffer cb, VkBuffer b, VkDeviceSize o, VkBuffer nb, VkDeviceSize no, uint32_t n, uint32_t st) { DRAW(n, 0, F_INDIRECT | F_INDEXED, O.vkCmdDrawIndexedIndirectCount(cb, b, o, nb, no, n, st)); }
static void VKAPI_CALL w_draw_mesh(VkCommandBuffer cb, uint32_t x, uint32_t y, uint32_t z) { DRAW(x * y * z, 1, F_MESH, O.vkCmdDrawMeshTasksEXT(cb, x, y, z)); }
static void VKAPI_CALL w_draw_mesh_ind(VkCommandBuffer cb, VkBuffer b, VkDeviceSize o, uint32_t n, uint32_t st) { DRAW(n, 0, F_MESH | F_INDIRECT, O.vkCmdDrawMeshTasksIndirectEXT(cb, b, o, n, st)); }

// ---------- Pipelines ----------
static pipeinfo *pipe_find(VkPipeline p, int make) {
    uint32_t h = (uint32_t)(((uint64_t)p >> 4) * UINT64_C(0x9e3779b97f4a7c15) >> 40);
    for (uint32_t i = 0; i < 64; i++) {
        pipeinfo *e = &g_pi[(h + i) % N_PIPE]; VkPipeline c = atomic_load_explicit(&e->p, memory_order_acquire);
        if (c == p) return e;
        if (!c) return make ? e : NULL;
    }
    return NULL;
}
void vka_crumb_gpu_pipe(VkPipeline p, const uint64_t key[8], const vka_gkey *k) {   // the replay thread, at every game draw and dispatch
    if (!p) return;
    pipeinfo *e = pipe_find(p, 1); if (!e) return;
    if (atomic_load_explicit(&e->p, memory_order_relaxed) == p && !memcmp(e->key, key, sizeof e->key)) return;   // (a handle made again for other shaders is entered again)
    memcpy(e->key, key, sizeof e->key); e->gfx = k != NULL; e->ncolor = e->samples = 0; e->cfmt0 = e->dfmt = e->sfmt = 0;
    // The same in every run: the shaders' keys and the state, without the handles vka_pso.c's own hash has in it
    uint64_t h = 1469598103934665603ull; const uint8_t *b = (const uint8_t *)key;
    for (size_t i = 0; i < sizeof e->key; i++) h = (h ^ b[i]) * 1099511628211ull;
    if (k) {
        b = (const uint8_t *)k; size_t n = k->vin_static ? sizeof *k : offsetof(vka_gkey, va); for (size_t i = 0; i < n; i++) h = (h ^ b[i]) * 1099511628211ull;
        e->ncolor = k->ncolor; e->samples = k->samples; e->cfmt0 = k->cfmt[0]; e->dfmt = k->dfmt; e->sfmt = k->sfmt;
    }
    e->hash = h; atomic_store_explicit(&e->p, p, memory_order_release);
}

// ---------- The report ----------
// In a crash report (vka_crumb_gpu_crash) each line is one write() by g_out from the stack: snprintf with integers and texts only, which takes no memory and no lock
static void (*g_out)(const char *, size_t);
#define SAY(...) do { if (!g_out) { VRED(__VA_ARGS__); break; } char l_[640]; int n_ = snprintf(l_, sizeof l_ - 1, "[dm] " __VA_ARGS__); if (n_ < 0) break; \
    n_ = n_ > (int)sizeof l_ - 2 ? (int)sizeof l_ - 2 : n_; l_[n_] = '\n'; g_out(l_, (size_t)n_ + 1); } while (0)
#define ADD(...) do { if (n < size) { int w_ = snprintf(b + n, size - n, __VA_ARGS__); if (w_ > 0) n += (size_t)w_; } } while (0)
static size_t say_pipe(char *b, size_t size, VkPipeline p) {
    static const char *const st[8] = {"vs", "fs", "gs", "tcs", "tes", "cs", "ts", "ms"};   // by NVN stage
    size_t n = 0; const pipeinfo *e = p ? pipe_find(p, 0) : NULL;
    if (!p) { ADD(", no pipeline bound"); return n; }
    if (!e) { ADD(", a pipeline of the app's own (%#llx)", (unsigned long long)p); return n; }
    ADD(", pipeline %016llx", (unsigned long long)e->hash);
    for (int i = 0; i < 8; i++) if (e->key[i]) ADD(" %s %016llx", st[i], (unsigned long long)e->key[i]);
    if (e->gfx) ADD(" (%u colours, the first's format %u; depth format %u, stencil %u; %u samples)", e->ncolor, e->cfmt0, e->dfmt, e->sfmt, e->samples);
    return n < size ? n : size - 1;
}
static const step *step_at(const cbrec *c, uint32_t id) { const step *s = &g_rec[id % N_REC]; return id && s->id == id && s->cb == c->serial ? s : NULL; }
static const step *step_from(const cbrec *c, uint32_t id) {   // the command buffer's first step at id or after it
    if (!c->last) return NULL;
    if ((int32_t)(c->last - id) > N_REC) id = c->last - N_REC;   // (none before is kept)
    for (; id && (int32_t)(c->last - id) >= 0; id++) { const step *s = step_at(c, id); if (s) return s; }
    return NULL;
}
static void say(const cbrec *c, const char *what, uint32_t id) {
    char b[480]; size_t n = 0, size = sizeof b; const step *s = step_at(c, id); b[0] = 0;
    if (!s) { SAY("GPU steps: %s: step %u (no longer kept)", what, id); return; }
    const step *p = s->pass ? step_at(c, s->pass) : NULL;
    if (s->kind == K_PASS) {
        ADD("render pass %u x %u", s->a, s->b); if (s->ncolor != 255) ADD(", %u colours%s", s->ncolor, s->flags & F_DEPTH ? " and depth" : ", no depth");
        ADD(", %u draws", s->c); if (s->c && n < size) { ADD(", its first"); n += say_pipe(b + n, size - n, s->pipe); }
    } else if (s->kind == K_PASS_END) { ADD("the end of render pass %u", s->pass); if (p) ADD(" (%u x %u, %u draws)", p->a, p->b, p->c); if (s->pipe && n < size) { ADD(", its last"); n += say_pipe(b + n, size - n, s->pipe); } }
    else if (s->kind == K_DRAW) {
        ADD("draw%s%s", s->flags & F_INDEXED ? " indexed" : "", s->flags & F_MESH ? " mesh" : "");
        if (s->flags & F_INDIRECT) ADD(", indirect (at most %u)", s->a); else ADD(", %u x %u", s->a, s->b);
        if (p) ADD(", in render pass %u (%u x %u)", s->pass, p->a, p->b);
        if (n < size) n += say_pipe(b + n, size - n, s->pipe);
    } else if (s->kind == K_DISPATCH) { if (s->flags & F_INDIRECT) ADD("dispatch, indirect"); else ADD("dispatch of %u x %u x %u groups", s->a, s->b, s->c); if (n < size) n += say_pipe(b + n, size - n, s->pipe); }
    else if (s->kind == K_COPY) { ADD("%s, %u regions", s->name, s->a); if (s->b) ADD(", the first %u x %u", s->b, s->c); }
    else ADD("%s", s->name);
    SAY("GPU steps: %s: step %u, %s", what, id, b);
}
static uint32_t before(const cbrec *c, uint32_t id) { for (int n = 0; n < N_REC && id && id != c->first; n++) if (step_at(c, --id)) return id; return 0; }
// The steps from .. to, only a render pass's draws when pass is not 0: the first of them all is the likeliest one
static uint32_t not_done(const cbrec *c, uint32_t from, uint32_t to, uint32_t pass, uint32_t shown, uint32_t *left) {
    if ((int32_t)(to - from) > N_REC) from = to - N_REC;   // (none before is kept)
    for (uint32_t id = from; (int32_t)(to - id) >= 0; id++) {
        const step *s = step_at(c, id); if (!s || (pass && (s->pass != pass || s->kind != K_DRAW))) continue;
        if (shown < SHOWN) say(c, shown++ ? "begun, not done" : "NOT DONE, the first (the likeliest)", id); else ++*left;
    }
    return shown;
}
static int sent(const cbrec *c) { return c->sub && c->last && (!c->failed || begun(c)); }   // the queue got it, with steps (a submit may tell of the loss itself: refused, or begun and lost)
void vka_crumb_gpu_report(void) {
    if (!g_vka_crumb_gpu) return;
    // In the order the queue got them, the first command buffer that is not whole is the one the GPU was in; the one before it holds the last step done when none of its own is
    const cbrec *at = NULL, *prev = NULL; uint32_t later = 0, seen = 0;
    for (int i = 0; i < N_CB; i++) { const cbrec *c = &g_cbs[i]; if (!sent(c)) continue; seen++; if (!whole(c) && (!at || (int32_t)(c->sub - at->sub) < 0)) at = c; }
    for (int i = 0; i < N_CB; i++) { const cbrec *c = &g_cbs[i]; if (!sent(c)) continue; if (at && (int32_t)(c->sub - at->sub) > 0) later++; if (whole(c) && (!at || (int32_t)(c->sub - at->sub) < 0) && (!prev || (int32_t)(c->sub - prev->sub) > 0)) prev = c; }
    if (!at) {
        SAY("GPU steps: every step of the last %u command buffers was done: the GPU stopped in something without a step (the presenter, frame generation, a barrier), or not in this app's work", seen);
        if (prev) say(prev, "the last done", prev->last);
        return;
    }
    uint32_t top = begun(at), done = g_marker ? g_word[2 * slot(at) + 1] : before(at, top);
    SAY("GPU steps: the GPU stopped in command buffer %u (submitted %u%s%llu), steps %u to %u: done up to %u, begun up to %u%s; %u command buffers wait after it", at->serial, at->sub,
         at->signal ? ", timeline " : ", no timeline value ", (unsigned long long)at->signal, at->first, at->last, done, top, g_marker ? "" : " (no buffer markers: written between barriers)", later);
    if (done) say(at, "the last done", done); else if (prev) say(prev, "the last done, in the command buffer before", prev->last);
    if (!top) { say(at, "not one begun; the first of it", at->first); return; }
    if (done == top) {   // between two steps
        const step *s = step_from(at, done + 1);
        if (s) say(at, "the next, not begun (it stopped between the two)", s->id);
        return;
    }
    uint32_t shown = 0, left = 0;
    if ((int32_t)(done - top) > 0) {   // back at the pass's start for another tile: what the tile before still had to do, and the pass's draws up to the one begun
        const step *d = step_at(at, done), *t = step_at(at, top);
        if (!d || !t || !t->pass) { say(at, "the last begun (its done word is further on)", top); return; }
        SAY("GPU steps: the GPU was drawing render pass %u again, for another tile", t->pass);
        if (d->pass == t->pass) shown = not_done(at, done + 1, at->last, t->pass, shown, &left);
        not_done(at, t->pass + 1, top, t->pass, shown, &left);
    } else not_done(at, done ? done + 1 : at->first, top, 0, 0, &left);
    if (left) SAY("GPU steps: %u more begun and not done before the last begun", left);
    say(at, "the last begun", top);
}
void vka_crumb_gpu_crash(void (*out)(const char *, size_t)) {
    if (!g_vka_crumb_gpu) return;
    g_out = out; SAY("GPU steps: as the crash found them (the GPU may have been running as it should)"); vka_crumb_gpu_report(); g_out = NULL;
}

// ---------- The start ----------
static int level(void) { const char *e = getenv("DM_VK_BREADCRUMB"); int v = e ? atoi(e) : 0; return v < 2 ? 0 : v > 3 ? 3 : v; }
int vka_crumb_gpu_want(void) { return level() != 0; }
void vka_crumb_gpu_init(int marker) {
    int lv = level(); if (!lv || g_vka_crumb_gpu) return;
    g_mark = marker ? (PFN_vkCmdWriteBufferMarkerAMD)vk.vkGetDeviceProcAddr(V.dev, "vkCmdWriteBufferMarkerAMD") : NULL; g_marker = g_mark != NULL;
    VkDeviceMemory mem = VK_NULL_HANDLE; void *p = NULL; VkMemoryRequirements rq; uint32_t t = 0; const VkMemoryPropertyFlags want = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = N_CB * 8, .usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT};
    VkResult r = vk.vkCreateBuffer(V.dev, &bi, NULL, &g_buf);
    if (!r) {
        vk.vkGetBufferMemoryRequirements(V.dev, g_buf, &rq);
        while (t < V.memp.memoryTypeCount && !((rq.memoryTypeBits >> t & 1) && (V.memp.memoryTypes[t].propertyFlags & want) == want)) t++;
        VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = rq.size, .memoryTypeIndex = t};
        r = t == V.memp.memoryTypeCount ? VK_ERROR_OUT_OF_DEVICE_MEMORY : vk.vkAllocateMemory(V.dev, &ai, NULL, &mem);
        if (!r) r = vk.vkBindBufferMemory(V.dev, g_buf, mem, 0);
        if (!r) r = vk.vkMapMemory(V.dev, mem, 0, VK_WHOLE_SIZE, 0, &p);
    }
    g_rec = calloc(N_REC, sizeof *g_rec); g_pi = calloc(N_PIPE, sizeof *g_pi);
    if (r || !g_rec || !g_pi) {
        VRED("GPU steps: off: no memory for them (%d)", r); free(g_rec); free(g_pi); g_rec = NULL; g_pi = NULL;
        if (g_buf) vk.vkDestroyBuffer(V.dev, g_buf, NULL);
        if (mem) vk.vkFreeMemory(V.dev, mem, NULL);
        g_buf = VK_NULL_HANDLE; return;
    }
    g_word = p; memset(p, 0, N_CB * 8); g_vka_crumb_gpu = g_marker ? lv : 2;
    O.vkCmdPipelineBarrier = vk.vkCmdPipelineBarrier;
#define TAKE(f) O.f = vk.f;
    FNS(TAKE) DRAW_FNS(TAKE)
#define WRAP(f, w) if (O.f) vk.f = w;
    WRAP(vkBeginCommandBuffer, w_begin) WRAP(vkEndCommandBuffer, w_end) WRAP(vkQueueSubmit, w_submit) WRAP(vkCmdBindPipeline, w_bind) WRAP(vkCmdBeginRendering, w_br) WRAP(vkCmdEndRendering, w_er)
    WRAP(vkCmdBeginRenderPass, w_brp) WRAP(vkCmdEndRenderPass, w_erp) WRAP(vkCmdDispatch, w_dispatch) WRAP(vkCmdDispatchIndirect, w_dispatch_indirect) WRAP(vkCmdDispatchBase, w_dispatch_base)
    WRAP(vkCmdCopyBuffer, w_copy_buffer) WRAP(vkCmdUpdateBuffer, w_update_buffer) WRAP(vkCmdFillBuffer, w_fill_buffer) WRAP(vkCmdCopyImage, w_copy_image) WRAP(vkCmdBlitImage, w_blit_image)
    WRAP(vkCmdResolveImage, w_resolve_image) WRAP(vkCmdCopyBufferToImage, w_copy_buffer_to_image) WRAP(vkCmdCopyImageToBuffer, w_copy_image_to_buffer) WRAP(vkCmdClearColorImage, w_clear_color_image)
    WRAP(vkCmdClearDepthStencilImage, w_clear_depth_image)
    WRAP(vkCmdDraw, w_draw) WRAP(vkCmdDrawIndexed, w_draw_indexed) WRAP(vkCmdDrawIndirect, w_draw_ind) WRAP(vkCmdDrawIndexedIndirect, w_draw_indexed_ind) WRAP(vkCmdDrawIndirectCount, w_draw_ind_n)
    WRAP(vkCmdDrawIndexedIndirectCount, w_draw_indexed_ind_n) WRAP(vkCmdDrawMeshTasksEXT, w_draw_mesh) WRAP(vkCmdDrawMeshTasksIndirectEXT, w_draw_mesh_ind)
    VLOG("GPU steps: on (DM_VK_BREADCRUMB=%d): the GPU notes each %srender pass, dispatch and copy, with %s; what it stopped in is told after a lost device", lv, g_vka_crumb_gpu > 2 ? "draw, " : "",
         g_marker ? "buffer markers" : "a write between barriers (the driver has no VK_AMD_buffer_marker)");
}
