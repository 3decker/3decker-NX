"""GPU breadcrumbs of the Switch 1 engines (vka_crumb_gpu.c, DM_VK_BREADCRUMB=2 and 3) over a stand-in driver that loses the device at a command the test picks: the log names the last
step done, the first not done and the last begun, with pipeline and shaders. Off, the vk table keeps the driver's own entries."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
ENGINES = ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali')

# In the place of the engine's vka.h: the table's entries the breadcrumbs use, and a driver that keeps the commands and runs them at the submit
VKA_H = r'''
#pragma once
#include <vulkan/vulkan_core.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#define VLOG(...) (printf("[vk] " __VA_ARGS__), puts(""))
#define VRED(...) (printf("[RED] vk: " __VA_ARGS__), puts(""))
#define T(X) X(vkGetDeviceProcAddr) X(vkCreateBuffer) X(vkDestroyBuffer) X(vkGetBufferMemoryRequirements) X(vkAllocateMemory) X(vkFreeMemory) X(vkBindBufferMemory) X(vkMapMemory) X(vkCmdPipelineBarrier) \
  X(vkBeginCommandBuffer) X(vkEndCommandBuffer) X(vkQueueSubmit) X(vkCmdBindPipeline) X(vkCmdBeginRendering) X(vkCmdEndRendering) X(vkCmdBeginRenderPass) X(vkCmdEndRenderPass) X(vkCmdDispatch) \
  X(vkCmdDispatchIndirect) X(vkCmdDispatchBase) X(vkCmdCopyBuffer) X(vkCmdUpdateBuffer) X(vkCmdFillBuffer) X(vkCmdCopyImage) X(vkCmdBlitImage) X(vkCmdResolveImage) X(vkCmdCopyBufferToImage) \
  X(vkCmdCopyImageToBuffer) X(vkCmdClearColorImage) X(vkCmdClearDepthStencilImage) X(vkCmdDraw) X(vkCmdDrawIndexed) X(vkCmdDrawIndirect) X(vkCmdDrawIndexedIndirect) X(vkCmdDrawIndirectCount) \
  X(vkCmdDrawIndexedIndirectCount) X(vkCmdDrawMeshTasksEXT) X(vkCmdDrawMeshTasksIndirectEXT)
#define D(f) PFN_##f f;
typedef struct { T(D) } vka_fns; extern vka_fns vk;
extern struct { VkDevice dev; VkPhysicalDeviceMemoryProperties memp; } V;
'''

MAIN = r'''
#include "vka.h"
#include "vka_crumb_gpu.h"
#include <assert.h>
#include <pthread.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>
vka_fns vk; __typeof__(V) V;
enum { WORK, TOP, BOTTOM, FILL, BAR, PASS, PASS_END };
typedef struct { int k; uint32_t off, v; } op;
typedef struct { op *o; int n, cap; } cbuf;
static uint32_t *g_mem; static int g_made, g_lost, g_worked, g_lose = -1, g_ahead = 0, g_tiles = 1, g_quick, g_tile_lose = 0;   // g_lose: the work command (from 0) the device is lost in
static void add(VkCommandBuffer cb, int k, uint32_t off, uint32_t v) { if (g_quick) return; cbuf *c = (cbuf *)cb; if (c->n == c->cap) c->o = realloc(c->o, sizeof(op) * (size_t)(c->cap = c->cap ? 2 * c->cap : 64)); c->o[c->n++] = (op){k, off, v}; }
static void VKAPI_CALL d_mark(VkCommandBuffer cb, VkPipelineStageFlagBits s, VkBuffer b, VkDeviceSize o, uint32_t v) { (void)b; add(cb, s == VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT ? TOP : BOTTOM, (uint32_t)o, v); }
static PFN_vkVoidFunction VKAPI_CALL d_gpa(VkDevice d, const char *n) { (void)d; return strcmp(n, "vkCmdWriteBufferMarkerAMD") ? NULL : (PFN_vkVoidFunction)d_mark; }
static VkResult VKAPI_CALL d_cb(VkDevice d, const VkBufferCreateInfo *i, const VkAllocationCallbacks *a, VkBuffer *b) { (void)d; (void)a; g_mem = calloc(1, i->size); g_made++; *b = (VkBuffer)(uintptr_t)0x77; return 0; }
static void VKAPI_CALL d_rq(VkDevice d, VkBuffer b, VkMemoryRequirements *r) { (void)d; (void)b; *r = (VkMemoryRequirements){65536, 16, 2}; }
static VkResult VKAPI_CALL d_am(VkDevice d, const VkMemoryAllocateInfo *i, const VkAllocationCallbacks *a, VkDeviceMemory *m) { (void)d; (void)a; assert(i->memoryTypeIndex == 1); *m = (VkDeviceMemory)(uintptr_t)1; return 0; }
static VkResult VKAPI_CALL d_bm(VkDevice d, VkBuffer b, VkDeviceMemory m, VkDeviceSize o) { (void)d; (void)b; (void)m; (void)o; return 0; }
static VkResult VKAPI_CALL d_map(VkDevice d, VkDeviceMemory m, VkDeviceSize o, VkDeviceSize n, VkMemoryMapFlags f, void **p) { (void)d; (void)m; (void)o; (void)n; (void)f; *p = g_mem; return 0; }
static VkResult VKAPI_CALL d_begin(VkCommandBuffer cb, const VkCommandBufferBeginInfo *b) { (void)b; ((cbuf *)cb)->n = 0; return 0; }
static VkResult VKAPI_CALL d_end(VkCommandBuffer cb) { (void)cb; return 0; }
static void VKAPI_CALL d_bind(VkCommandBuffer cb, VkPipelineBindPoint b, VkPipeline p) { (void)cb; (void)b; (void)p; }
static void VKAPI_CALL d_bar(VkCommandBuffer cb, VkPipelineStageFlags s, VkPipelineStageFlags t, VkDependencyFlags f, uint32_t n, const VkMemoryBarrier *m, uint32_t nb, const VkBufferMemoryBarrier *b, uint32_t ni, const VkImageMemoryBarrier *i) { (void)s; (void)t; (void)f; (void)n; (void)m; (void)nb; (void)b; (void)ni; (void)i; add(cb, BAR, 0, 0); }
static void VKAPI_CALL d_fill(VkCommandBuffer cb, VkBuffer b, VkDeviceSize o, VkDeviceSize n, uint32_t v) { (void)n; add(cb, b == (VkBuffer)(uintptr_t)0x77 ? FILL : WORK, (uint32_t)o, v); }
static void VKAPI_CALL d_br(VkCommandBuffer cb, const VkRenderingInfo *r) { (void)r; add(cb, PASS, 0, 0); }
static void VKAPI_CALL d_er(VkCommandBuffer cb) { add(cb, PASS_END, 0, 0); }
static void VKAPI_CALL d_disp(VkCommandBuffer cb, uint32_t x, uint32_t y, uint32_t z) { (void)x; (void)y; (void)z; add(cb, WORK, 0, 0); }
static void VKAPI_CALL d_draw(VkCommandBuffer cb, uint32_t a, uint32_t b, uint32_t c, uint32_t d) { (void)a; (void)b; (void)c; (void)d; add(cb, WORK, 0, 0); }
static void VKAPI_CALL d_drawi(VkCommandBuffer cb, uint32_t a, uint32_t b, uint32_t c, int32_t v, uint32_t d) { (void)a; (void)b; (void)c; (void)d; (void)v; add(cb, WORK, 0, 0); }
static void VKAPI_CALL d_cpi(VkCommandBuffer cb, VkImage s, VkImageLayout sl, VkImage d, VkImageLayout dl, uint32_t n, const VkImageCopy *r) { (void)s; (void)sl; (void)d; (void)dl; (void)n; (void)r; add(cb, WORK, 0, 0); }
// The GPU: in order; in the command it is lost in nothing more is done, but the front end has gone g_ahead markers further. A fill in a pass, or one no barrier frames, is a misuse
static void run(cbuf *c) {
    int pass = -1, tile = 0;
    for (int i = 0; i < c->n && !g_lost; i++) {
        op *o = &c->o[i];
        if (o->k == TOP || o->k == BOTTOM) g_mem[o->off / 4] = o->v;
        else if (o->k == FILL) { assert(pass < 0 && c->o[i - 1].k == BAR && c->o[i + 1].k == BAR); g_mem[o->off / 4] = o->v; }
        else if (o->k == PASS) { pass = i; tile = 0; }
        else if (o->k == PASS_END) { if (++tile < g_tiles) i = pass; else { pass = -1; tile = 0; } }
        else if (o->k == WORK) {
            if (g_worked == g_lose && tile == g_tile_lose) { g_lost = 1; for (int k = i + 1, a = g_ahead; k < c->n && a; k++) if (c->o[k].k == TOP) { g_mem[c->o[k].off / 4] = c->o[k].v; a--; } return; }
            if (!tile || pass < 0) g_worked++;
        }
    }
}
static int g_tell;   // 1: the submit that is lost says so itself; 2: no submit does, nor those after it
static VkResult VKAPI_CALL d_submit(VkQueue q, uint32_t n, const VkSubmitInfo *s, VkFence f) {
    (void)q; (void)f; if (g_lost) return g_tell == 2 ? 0 : VK_ERROR_DEVICE_LOST;
    if (!g_quick) for (uint32_t i = 0; i < n; i++) for (uint32_t k = 0; k < s[i].commandBufferCount; k++) run((cbuf *)s[i].pCommandBuffers[k]);
    return g_lost && g_tell == 1 ? VK_ERROR_DEVICE_LOST : 0;
}
static void table(void) {
    V.memp.memoryTypeCount = 2; V.memp.memoryTypes[1].propertyFlags = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    vk = (vka_fns){.vkGetDeviceProcAddr = d_gpa, .vkCreateBuffer = d_cb, .vkGetBufferMemoryRequirements = d_rq, .vkAllocateMemory = d_am, .vkBindBufferMemory = d_bm, .vkMapMemory = d_map, .vkBeginCommandBuffer = d_begin,
        .vkEndCommandBuffer = d_end, .vkQueueSubmit = d_submit, .vkCmdBindPipeline = d_bind, .vkCmdPipelineBarrier = d_bar, .vkCmdFillBuffer = d_fill, .vkCmdBeginRendering = d_br, .vkCmdEndRendering = d_er,
        .vkCmdDispatch = d_disp, .vkCmdDraw = d_draw, .vkCmdDrawIndexed = d_drawi, .vkCmdCopyImage = d_cpi};
}
#define PIPE(n) ((VkPipeline)(uintptr_t)(0x1000 * (n)))
static void known(void) {   // the game's pipelines: 1 and 2 draw, 3 and 4 compute; 9 is nobody's
    vka_gkey k = {.cfmt = {37}, .dfmt = 130, .sfmt = 130, .ncolor = 1, .samples = 1};
    vka_crumb_gpu_pipe(PIPE(1), (uint64_t[8]){0xa1, 0xb1}, &k); vka_crumb_gpu_pipe(PIPE(2), (uint64_t[8]){0xa2, 0xb2}, &k);
    vka_crumb_gpu_pipe(PIPE(3), (uint64_t[8]){[5] = 0xc3}, NULL); vka_crumb_gpu_pipe(PIPE(4), (uint64_t[8]){[5] = 0xc4}, NULL);
}
static void pass(VkCommandBuffer cb) {   // three draws: pipelines 1, 2, 2
    VkRenderingAttachmentInfo c = {.imageView = (VkImageView)(uintptr_t)1}, z = {.imageView = (VkImageView)(uintptr_t)2};
    VkRenderingInfo ri = {.renderArea = {{0, 0}, {1280, 720}}, .colorAttachmentCount = 1, .pColorAttachments = &c, .pDepthAttachment = &z};
    vk.vkCmdBeginRendering(cb, &ri);
    vk.vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, PIPE(1)); vk.vkCmdDraw(cb, 3, 1, 0, 0);
    vk.vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, PIPE(2)); vk.vkCmdDrawIndexed(cb, 600, 2, 0, 0, 0); vk.vkCmdDrawIndexed(cb, 900, 1, 0, 0, 0);
    vk.vkCmdEndRendering(cb);
}
static void compute(VkCommandBuffer cb) { vk.vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_COMPUTE, PIPE(3)); vk.vkCmdDispatch(cb, 8, 8, 1); vk.vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_COMPUTE, PIPE(4)); vk.vkCmdDispatch(cb, 6420, 1, 1); }
static VkResult submit(VkCommandBuffer cb, uint64_t v) {
    VkTimelineSemaphoreSubmitInfo t = {VK_STRUCTURE_TYPE_TIMELINE_SEMAPHORE_SUBMIT_INFO, .signalSemaphoreValueCount = 1, .pSignalSemaphoreValues = &v};
    VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .pNext = &t, .commandBufferCount = 1, .pCommandBuffers = &cb}; return vk.vkQueueSubmit(NULL, 1, &si, NULL);
}
static void *recorder(void *a) { VkCommandBuffer cb = a; for (int i = 0; i < 400; i++) { vk.vkBeginCommandBuffer(cb, NULL); pass(cb); compute(cb); vk.vkEndCommandBuffer(cb); } return NULL; }
static double secs(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec / 1e9; }
static int g_took; static void crash_out(const char *s, size_t n) { if (!n || s[n - 1] != '\n' || memchr(s, '\n', n - 1)) g_took = 1; if (write(1, s, n) < 0) {} }   // whole lines, one write each
int main(int n, char **v) {   // <case> <has marker> <lose> <ahead> <tiles> <tell>; the case cost: what the CPU pays, over a driver that does nothing (level 0: without the breadcrumbs)
    (void)n; static cbuf B[8]; VkCommandBuffer cb[8]; for (int i = 0; i < 8; i++) cb[i] = (VkCommandBuffer)&B[i];
    const char *what = v[1]; g_lose = atoi(v[3]); g_ahead = atoi(v[4]); g_tiles = atoi(v[5]); g_tell = atoi(v[6]);
    table(); vka_fns was = vk; vka_crumb_gpu_init(atoi(v[2]));
    if (!strcmp(what, "off")) { assert(!g_vka_crumb_gpu && !vka_crumb_gpu_want() && !memcmp(&was, &vk, sizeof vk) && !g_made); vka_crumb_gpu_report(); puts("untouched"); return 0; }
    if (g_vka_crumb_gpu) known();
    if (!strcmp(what, "cost")) {
        g_quick = 1; double best = 1e9; for (int k = 0; k < 30; k++) { double t = secs(); for (int i = 0; i < 1000; i++) { vk.vkBeginCommandBuffer(cb[0], NULL); for (int j = 0; j < 10; j++) { if (g_vka_crumb_gpu) known(); pass(cb[0]); } vk.vkEndCommandBuffer(cb[0]); submit(cb[0], 1); } t = secs() - t; if (t < best) best = t; }
        printf("ns a draw %.1f\n", best * 1e9 / 30000); return 0;
    }
    if (!strcmp(what, "threads")) { pthread_t th[4]; for (int i = 0; i < 4; i++) pthread_create(&th[i], NULL, recorder, cb[4 + i]); for (int i = 0; i < 4; i++) pthread_join(th[i], NULL); }
    if (!strcmp(what, "long")) { int l = g_lose; g_lose = -1; for (int i = 0; i < 20000; i++) { vk.vkBeginCommandBuffer(cb[i % 4], NULL); pass(cb[i % 4]); vk.vkEndCommandBuffer(cb[i % 4]); assert(!submit(cb[i % 4], (uint64_t)i)); } g_lose = g_worked + l; }
    if (!strcmp(what, "held")) {   // a command buffer open while others begin more often than there are words
        vk.vkBeginCommandBuffer(cb[7], NULL); vk.vkCmdBindPipeline(cb[7], VK_PIPELINE_BIND_POINT_COMPUTE, PIPE(3)); vk.vkCmdDispatch(cb[7], 7, 7, 7);
        for (int i = 0; i < 3000; i++) { vk.vkBeginCommandBuffer(cb[i % 4], NULL); compute(cb[i % 4]); vk.vkEndCommandBuffer(cb[i % 4]); }
        vk.vkCmdDispatch(cb[7], 9, 9, 9); vk.vkEndCommandBuffer(cb[7]); submit(cb[7], 499); vka_crumb_gpu_report(); return 0;
    }
    for (int i = 0; i < 3; i++) {   // command buffer 0: a copy, 1: the pass and compute, 2: only compute
        vk.vkBeginCommandBuffer(cb[i], NULL);
        if (i == 0) { VkImageCopy r = {.extent = {64, 32, 1}}; vk.vkCmdCopyImage(cb[i], NULL, 0, NULL, 0, 1, &r); }
        if (i == 1) { pass(cb[i]); compute(cb[i]); }
        if (i == 2) { compute(cb[i]); vk.vkCmdBindPipeline(cb[i], VK_PIPELINE_BIND_POINT_COMPUTE, PIPE(9)); vk.vkCmdDispatch(cb[i], 1, 1, 1); }
        vk.vkEndCommandBuffer(cb[i]);
    }
    if (g_tiles > 1) g_tile_lose = 1;
    for (int i = 0; i < 3; i++) submit(cb[i], 500 + (uint64_t)i);
    if (!strcmp(what, "crash")) { fflush(stdout); vka_crumb_gpu_crash(crash_out); if (g_took) puts("TOOK MEMORY"); return 0; }
    vka_crumb_gpu_report(); return 0;
}
'''


@unittest.skipUnless(shutil.which('cc') and not sys.platform.startswith('win'), 'a Unix C compiler (with pthreads)')
class Report(unittest.TestCase):
    """The work commands, in order: 0 the copy; 1 to 3 the pass's draws, 4 and 5 its command buffer's dispatches; 6, 7 and 8 the dispatches of the command buffer that only computes"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        (d / 'vka.h').write_text(VKA_H, encoding='utf-8')
        (d / 'main.c').write_text(MAIN, encoding='utf-8')
        for f in ('vka_crumb_gpu.c', 'vka_crumb_gpu.h', 'vka_gkey.h'):
            shutil.copy(ROOT / ENGINES[0] / f, d / f)
        for name, flags in (('t', ['-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all']), ('race', ['-O1', '-g', '-fsanitize=thread']), ('fast', ['-O2'])):
            r = subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-Wno-missing-field-initializers', *flags, '-I' + str(d), '-I' + str(ROOT / 'dm/third_party/vulkan-headers/include'),
                                str(d / 'main.c'), str(d / 'vka_crumb_gpu.c'), '-o', str(d / name), '-lpthread'], capture_output=True, text=True)
            if r.returncode and name == 'race':   # (a compiler without that sanitizer)
                continue
            assert not r.returncode, r.stderr

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_it(self, what='frame', level='3', marker=1, lose=-1, ahead=0, tiles=1, tell=0, program='t'):
        env = {k: x for k, x in os.environ.items() if k != 'DM_VK_BREADCRUMB'}
        if level is not None:
            env['DM_VK_BREADCRUMB'] = level
        env['ASAN_OPTIONS'] = 'detect_leaks=0'
        r = subprocess.run([str(Path(self.tmp.name) / program), what] + [str(x) for x in (marker, lose, ahead, tiles, tell)], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        for l in r.stdout.splitlines():
            self.assertTrue(re.match(r'(\[RED\] vk: |\[vk\] |\[dm\] )GPU steps: |untouched|ns a draw', l), l)
        return r.stdout

    def line(self, out, words):
        got = [l for l in out.splitlines() if words in l]
        self.assertEqual(len(got), 1, out)
        return got[0]

    def test_off_wraps_nothing(self):
        for level in (None, '', '0', '1'):   # (1: the Mali engine's list of Vulkan calls, vka_crumb.c)
            self.assertEqual(self.run_it('off', level=level), 'untouched\n')

    def test_a_draw(self):
        o = self.run_it(lose=2, ahead=1)
        self.assertRegex(self.line(o, 'the last done'), r'draw, 3 x 1, in render pass \d+ \(1280 x 720\), pipeline [0-9a-f]{16} vs 00000000000000a1 fs 00000000000000b1 \(1 colours, the first\'s format 37; depth format 130')
        self.assertRegex(self.line(o, 'NOT DONE'), r'the first \(the likeliest\): step \d+, draw indexed, 600 x 2, .* vs 00000000000000a2 fs 00000000000000b2')
        self.assertIn('draw indexed, 900 x 1', self.line(o, 'the last begun'))
        self.assertIn('timeline 501', self.line(o, 'the GPU stopped in'))
        self.assertIn('; 0 command buffers wait after it', o)   # (the driver refused the next one)

    def test_the_same_lines_in_a_crash_report(self):   # (vka_crumb_gpu_crash: in the signal handler, a write() each instead of the log's own path)
        for lose, tiles in ((2, 1), (4, 2), (7, 1), (-1, 1)):
            a = [l.split('GPU steps: ', 1)[1] for l in self.run_it(lose=lose, ahead=1, tiles=tiles).splitlines() if '[RED]' in l]
            b = self.run_it('crash', lose=lose, ahead=1, tiles=tiles).splitlines()
            b = [l for l in b if l.startswith('[dm] ')]
            self.assertIn('as the crash found them', b[0])
            self.assertTrue(a)
            self.assertEqual([l.split('GPU steps: ', 1)[1] for l in b[1:]], a)

    def test_nothing_more_begun(self):
        o = self.run_it(lose=2)
        self.assertIn('600 x 2', self.line(o, 'NOT DONE'))
        self.assertIn('600 x 2', self.line(o, 'the last begun'))

    def test_compute_only(self):
        o = self.run_it(lose=7)   # reports 3497: a submission with no draw and no copy
        self.assertRegex(self.line(o, 'the last done'), r'dispatch of 8 x 8 x 1 groups, pipeline [0-9a-f]{16} cs 00000000000000c3')
        self.assertRegex(self.line(o, 'NOT DONE'), r'dispatch of 6420 x 1 x 1 groups, pipeline [0-9a-f]{16} cs 00000000000000c4')
        self.assertIn('timeline 502', o)

    def test_the_first_step_of_a_command_buffer(self):
        o = self.run_it(lose=6)
        self.assertIn('6420 x 1 x 1', self.line(o, 'the last done, in the command buffer before'))
        self.assertIn('8 x 8 x 1', self.line(o, 'NOT DONE'))

    def test_the_apps_own_pipeline(self):
        self.assertIn("a pipeline of the app's own (0x9000)", self.line(self.run_it(lose=8), 'NOT DONE'))

    def test_a_copy(self):
        self.assertIn('copy_image, 1 regions, the first 64 x 32', self.line(self.run_it(lose=0), 'NOT DONE'))

    def test_level_2_names_the_pass(self):
        o = self.run_it(level='2', lose=2)
        self.assertRegex(self.line(o, 'NOT DONE'), r'render pass 1280 x 720, 1 colours and depth, 3 draws, its first, pipeline [0-9a-f]{16} vs 00000000000000a1')
        self.assertIn('copy_image', self.line(o, 'the last done'))

    def test_without_the_extension(self):
        o = self.run_it(marker=0, lose=5)
        self.assertIn('no VK_AMD_buffer_marker', o)
        self.assertIn('8 x 8 x 1', self.line(o, 'the last done'))
        self.assertIn('6420 x 1 x 1', self.line(o, 'NOT DONE'))
        self.assertRegex(self.line(self.run_it(marker=0, lose=3), 'NOT DONE'), r'render pass 1280 x 720')
        self.assertIn('8 x 8 x 1', self.line(self.run_it(marker=0, lose=6), 'NOT DONE'))

    def test_a_pass_drawn_by_tiles(self):
        # Lost in the pass's first draw of the second tile (4: the copy and the first tile's three draws were done): the done word is the first tile's last draw
        o = self.run_it(lose=4, tiles=2, ahead=1)
        self.assertIn('again, for another tile', o)
        self.assertIn('draw, 3 x 1', self.line(o, 'NOT DONE'))
        self.assertIn('600 x 2', self.line(o, 'the last begun'))

    def test_the_submit_tells_of_the_loss(self):
        self.assertIn('600 x 2', self.line(self.run_it(lose=2, tell=1), 'NOT DONE'))

    def test_command_buffers_behind_the_one_lost(self):
        o = self.run_it(lose=2, tell=2)
        self.assertIn('600 x 2', self.line(o, 'NOT DONE'))
        self.assertIn('; 1 command buffers wait after it', o)

    def test_one_kept_open_for_long(self):
        o = self.run_it('held', lose=1)
        self.assertIn('7 x 7 x 7', self.line(o, 'the last done'))
        self.assertIn('9 x 9 x 9', self.line(o, 'NOT DONE'))

    def test_all_done(self):
        self.assertIn('every step of the last 3 command buffers was done', self.run_it())

    def test_after_the_lists_wrapped(self):
        o = self.run_it('long', lose=2)
        self.assertIn('600 x 2', self.line(o, 'NOT DONE'))

    def test_recorded_by_several_threads(self):
        self.assertIn('600 x 2', self.line(self.run_it('threads', lose=2), 'NOT DONE'))
        if (Path(self.tmp.name) / 'race').exists():
            self.run_it('threads', lose=2, program='race')


class Source(unittest.TestCase):
    def test_both_engines_have_the_same_file(self):
        for f in ('vka_crumb_gpu.c', 'vka_crumb_gpu.h'):
            self.assertEqual((ROOT / ENGINES[0] / f).read_bytes(), (ROOT / ENGINES[1] / f).read_bytes())

    def test_where_the_engines_call_it(self):
        for e in ENGINES:
            dev = (ROOT / e / 'vka_dev.c').read_text(encoding='utf-8')
            self.assertLess(dev.index('vka_crumb_gpu_init(x_mark)'), dev.index('    vka_enc_install();'), 'under the encoder: the steps in the order the driver gets the commands')
            self.assertIn('vka_crumb_gpu_want() && has_ext(de, nde, "VK_AMD_buffer_marker")', dev)
            hang = dev[dev.index('static void hang_declare(uint64_t want, uint64_t at, double s, const char *what) {'):]
            self.assertIn('vka_crumb_gpu_report();', hang[:hang.index('\n}\n')])
            draw = (ROOT / e / 'vka_draw.c').read_text(encoding='utf-8')
            self.assertEqual(draw.count('VKA_CRUMB_PIPE('), 3, 'a draw, an instanced run, a dispatch')
            self.assertIn('"DM_VK_BREADCRUMB"', (ROOT / e / 'vka_ctl.c').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
