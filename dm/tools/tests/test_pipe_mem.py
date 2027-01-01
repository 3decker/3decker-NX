"""DM_VK_PIPE_MEM (vka_pipemem.h): the driver's memory reports are laid on the pipeline being made on their thread, a scratch block is told from code, and a freed block is no longer
held. A driver stands in for Qualcomm's: it reports from inside the create calls."""  # 3DECKER-NX
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
VKA = ROOT / 'dm/gfx/vk_android'
MAIN = r'''
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <vulkan/vulkan.h>
static char g_log[1 << 16]; static size_t g_len; static int g_lines;
#define VLOG(...) (g_len = (size_t)snprintf(g_log, sizeof g_log, __VA_ARGS__), g_lines++)
#include "vka_pipemem.h"
#define MB(x) ((uint64_t)((x) * 1048576.0))
static uint64_t g_id; static uint64_t g_code, g_block; static VkResult g_r;
static void say(VkDeviceMemoryReportEventTypeEXT t, uint64_t id, uint64_t size, VkObjectType o) { VkDeviceMemoryReportCallbackDataEXT d = {VK_STRUCTURE_TYPE_DEVICE_MEMORY_REPORT_CALLBACK_DATA_EXT, .type = t, .memoryObjectId = id, .size = size, .objectType = o}; pm_report(&d, NULL); }
static VkResult make(void) { if (g_r) return g_r; say(VK_DEVICE_MEMORY_REPORT_EVENT_TYPE_ALLOCATE_EXT, 900, MB(64), VK_OBJECT_TYPE_IMAGE);
    if (g_code) say(VK_DEVICE_MEMORY_REPORT_EVENT_TYPE_ALLOCATE_EXT, ++g_id, g_code, VK_OBJECT_TYPE_PIPELINE);
    if (g_block) say(VK_DEVICE_MEMORY_REPORT_EVENT_TYPE_ALLOCATE_EXT, ++g_id, g_block, VK_OBJECT_TYPE_PIPELINE);
    return VK_SUCCESS; }
static VKAPI_ATTR VkResult VKAPI_CALL gfx(VkDevice d, VkPipelineCache c, uint32_t n, const VkGraphicsPipelineCreateInfo *i, const VkAllocationCallbacks *a, VkPipeline *p) { (void)d; (void)c; (void)n; (void)i; (void)a; (void)p; return make(); }
static VKAPI_ATTR VkResult VKAPI_CALL cs(VkDevice d, VkPipelineCache c, uint32_t n, const VkComputePipelineCreateInfo *i, const VkAllocationCallbacks *a, VkPipeline *p) { (void)d; (void)c; (void)n; (void)i; (void)a; (void)p; return make(); }
static void *other(void *u) { (void)u; say(VK_DEVICE_MEMORY_REPORT_EVENT_TYPE_ALLOCATE_EXT, 500, MB(32), VK_OBJECT_TYPE_PIPELINE); return NULL; }
int main(void) {
    g_pm.level = 1; g_pm.gfx = gfx; g_pm.cs = cs;
    g_code = MB(.25); vka_pipemem_tag(0xa, 0xb); assert(!pm_graphics(NULL, NULL, 1, NULL, NULL, NULL) && !g_lines && g_pm.n[0] == 1 && g_pm.bytes[0] == MB(.25) && !g_pm.nbig[0]);   // code alone: counted, no line
    g_block = MB(24); vka_pipemem_tag(0xa, 0xb); pm_graphics(NULL, NULL, 1, NULL, NULL, NULL);
    assert(g_lines == 1 && strstr(g_log, "graphics pipeline 000000000000000a / 000000000000000b: 24.25 MiB") && strstr(g_log, "with a scratch block") && g_pm.nbig[0] == 1 && g_pm.big[0] == MB(24) && g_pm.nheld == 1 && g_pm.bheld == MB(24));
    uint64_t block = g_id; g_r = VK_PIPELINE_COMPILE_REQUIRED; assert(pm_graphics(NULL, NULL, 1, NULL, NULL, NULL) == VK_PIPELINE_COMPILE_REQUIRED && g_pm.n[0] == 2); g_r = 0;   // passed on, not counted
    g_block = MB(12); pm_compute(NULL, NULL, 1, NULL, NULL, NULL); assert(g_lines == 2 && strstr(g_log, "compute pipeline 0000000000000000 / ") && g_pm.n[1] == 1 && g_pm.bheld == MB(36));   // (the last tag was used up)
    say(VK_DEVICE_MEMORY_REPORT_EVENT_TYPE_FREE_EXT, 12345, 0, VK_OBJECT_TYPE_PIPELINE); say(VK_DEVICE_MEMORY_REPORT_EVENT_TYPE_FREE_EXT, block, 0, VK_OBJECT_TYPE_PIPELINE); assert(g_pm.nheld == 1 && g_pm.bheld == MB(12));
    pthread_t t; pthread_create(&t, NULL, other, NULL); pthread_join(t, NULL); g_block = 0; g_code = 0; pm_graphics(NULL, NULL, 1, NULL, NULL, NULL); assert(g_pm.unseen == 1 && g_pm.nbig[0] == 1 && g_pm.nheld == 2);   // another thread's is not this pipeline's
    g_code = 1000; while (g_pm.n[0] + g_pm.n[1] < 64) pm_graphics(NULL, NULL, 1, NULL, NULL, NULL);
    assert(g_lines == 3 && strstr(g_log, "63 graphics pipelines") && strstr(g_log, "blocks held now 2, 44.0 MiB; 1 pipelines with no report"));
    g_block = MB(8); for (int i = 0; i < PM_HELD + 300; i++) pm_graphics(NULL, NULL, 1, NULL, NULL, NULL);
    assert(g_pm.nheld == PM_HELD && g_pm.lines == PM_LINES);   // full tables
    return 0;
}
'''


class PipeMem(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp); (t / 't.c').write_text(MAIN, encoding='utf-8')
            subprocess.run(['cc', '-g', '-std=gnu11', '-fsanitize=address,undefined', '-Wall', '-Werror', '-I', str(VKA), '-I', str(ROOT / 'dm/third_party/vulkan-headers/include'), str(t / 't.c'), '-pthread', '-o', str(t / 't')], check=True)
            subprocess.run([str(t / 't')], check=True)

    def test_only_where_asked(self):   # off, or another driver: no extension, no reports, the driver's own create calls
        dev = (VKA / 'vka_dev.c').read_text(encoding='utf-8')
        self.assertIn('g_pm.level = pdr0.driverID == VK_DRIVER_ID_QUALCOMM_PROPRIETARY ? VKA_ENV("DM_VK_PIPE_MEM", 0) : 0;', dev)
        self.assertIn('if (x_pm) dci.pNext = &pmi;', dev)
        self.assertIn('if (x_pm) { g_pm.gfx = vk.vkCreateGraphicsPipelines;', dev)


if __name__ == '__main__':
    unittest.main()
