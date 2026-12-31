"""Image memory comes back to the same level at the same resting place (dm/gfx/vk_android/vka_imgmem.c, DM_VK_IMGMEM_PACK).

Xenoblade Chronicles 3 walked the same five-minute loop again and again on a phone, and its image memory rose by a 64 MiB block that never went. Its images were level: the block made last was
filled first, so every block kept a few long-lived images and none emptied. The allocator is compiled as it is, with stand-ins for Vulkan's calls that count the memory it holds.

LOOP is one round of that walk as recorded, the 25th of a four-hour run (AYN Thor, Turnip 26.2.6, docked): the images of 1 MiB to 4 MiB, in the order the game made them and let them go.
"""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

import hostcc

ROOT = Path(__file__).resolve().parents[3]
VKA = ROOT / 'dm/gfx/vk_android'

# A size (in 256-byte units, at 4 KiB) makes the next image, -n frees image n (from 0). AT_REST: the images alive as the loop starts, oldest first
AT_REST = """
16080 8208 8208 8208 8160 8160 8208 8208 4112 8208 4384 8432 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8208 8208
8208 4624 8208 8208 5120 5120 8208 8208 8192 7408 4400 8208 8208 8432 8208 8208 8208 4400 8208 8208 8208 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 4384 4384
4384 8192 4096 11024 11024 11024 11024 11024 11024 5648 5648 5648 5648 5648 5648 5648
"""
LOOP = """
11024 -71 11024 -72 11024 -73 11024 -74 11024 -85 11024 -86 11024 -87 11024 -75 11024 -76 4272 4096 11024 5648 5648 -82 5648 11024 -97 5648 5648 5648 5648 -81 5648 5648
-80 11024 -101 5648 11024 -105 5648 5648 5648 5648 11024 5648 5648 5648 5648 5648 5648 5648 5648 -79 11024 -119 11024 11024 5648 5648 11280 5648 5648 -88 11024 -89 -90
-91 -92 -84 11024 11024 11024 11024 11024 11024 -93 11024 -133 5648 5648 5648 5648 -95 -96 -98 -99 -100 -102 -103 -104 -106 -107 -108 -109 -110 -111 -112 -113 -114 -115
-116 -117 -118 -120 -121 -122 -123 -124 -125 -127 -126 -128 -130 -129 5648 -140 5648 -77 5648 -78 -83 5648 -138 5648 -141 5648 -139 5648 4272 -137 11024 5648 5648 5648
-147 5648 11024 -152 -142 5648 5648 5648 5648 -146 5648 11024 5648 -145 -157 5648 11024 -162 5648 5648 5648 5648 11024 5648 5648 5648 5648 5648 5648 -154 5648 5648 11024
-175 5648 -144 11024 11024 -179 5648 5648 11280 5648 5648 11024 -163 5648 5648 5648 5648 11024 -149 11024 -192 11024 -193 -148 5648 4272 -194 13776 7424 -195 -186 -191
-190 -189 -188 -187 -143 -150 -151 -153 -155 -156 -158 -159 -160 -161 -164 -165 -166 -167 -168 -169 -170 -171 -172 -173 -174 -176 -177 -178 -180 -181 -182 -184 -183 -185
-198 -196 -197 -69 -70 -136 -135 -134 -132 -131 5648 5648 5648 5648 5648 5648 5648 8192 4096 5648 5648 11024 5648 -202 5648 11024 -211 5648 5648 -203 5648 5648 5648 11024
-215 -201 5648 11024 -218 5648 5648 11024 11024 11024 11024 11024 11024 11024 11024 5648 5648 5648 -210 -212 -213 -214 -216 -217 -219 -220 -221 -222 -223 -205 11024 -229
11024 -230 11024 -231 11024 -227 11024 -228 11024 -226 11024 -225 11024 -224 5648 -232 5648 -200 5648 -204 5648 -199 5648 -234 5648 -233 -208 -209 4272 11024 5648 5648
5648 -248 11024 -252 5648 5648 5648 -247 5648 5648 5648 -243 11024 -256 5648 11024 -260 5648 5648 5648 5648 11024 5648 5648 5648 5648 5648 5648 5648 5648 -235 -236 -237
-238 -239 -240 -241 -242 -249 -206 -207 -94 8192 4096 11024 11024 11024 11024 11024 -250 -251 -253 -254 -255 -257 -258 -259 -261 -262 -263 -264 -265 -266 -267 -268 -269
-270 -271 -272 -273 -274 -275 -276 -244 -245 -246 -277 -278 -281 -279 -280 -283 -282 5648 5648 5648 5648 5648 5648 8192 4096 11024 11024 11024 11024 11024 11024 11024
-297 11024 -295 11024 -296 11024 -294 11024 -293 11024 -292 5648 -287 5648 5648 -304 5648 -289 5648 -284 5648 -285 5648 -288 5648 -286 5648 -305
"""

STUB = r"""
#pragma once
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#define VRED_ONCE(...) (fprintf(stderr, __VA_ARGS__), exit(3))
#define VKA_ENV(key, def) (getenv(key) ? atoi(getenv(key)) : (def))
#define F(f) PFN_##f f;
extern struct vkfns { F(vkAllocateMemory) F(vkFreeMemory) F(vkBindImageMemory) F(vkGetImageMemoryRequirements2) F(vkCreateBuffer) F(vkDestroyBuffer) F(vkGetBufferMemoryRequirements) F(vkBindBufferMemory) } vk;
extern struct vkv { VkDevice dev; uint64_t max_alloc; } V;
typedef struct { VkDeviceMemory dm; uint64_t off, size; void *blk; uint32_t units; uint32_t z : 1, fam : 1; } vka_imem;
VkResult vka_imem_bind(VkImage img, uint32_t type, const VkMemoryRequirements *mr, vka_imem *m);
void vka_imem_free(vka_imem *m);
"""

MAIN = r"""
#include "vka.h"
struct vkfns vk; struct vkv V = {.max_alloc = 1u << 30};
static uint64_t held;   // the bytes the allocator holds; a VkDeviceMemory here points at its size
static VkResult VKAPI_PTR allocate(VkDevice d, const VkMemoryAllocateInfo *a, const VkAllocationCallbacks *c, VkDeviceMemory *m) {
    (void)d; (void)c; uint64_t *p = malloc(sizeof *p); *p = a->allocationSize; held += *p; *m = (VkDeviceMemory)(uintptr_t)p; return VK_SUCCESS; }
static void VKAPI_PTR release(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks *c) { (void)d; (void)c; uint64_t *p = (uint64_t *)(uintptr_t)m; held -= *p; free(p); }
static VkResult VKAPI_PTR bind(VkDevice d, VkImage i, VkDeviceMemory m, VkDeviceSize o) { (void)d; (void)i; (void)m; (void)o; return VK_SUCCESS; }
static void VKAPI_PTR wants(VkDevice d, const VkImageMemoryRequirementsInfo2 *i, VkMemoryRequirements2 *r) { (void)d; (void)i; (void)r; }   // (no image wants memory of its own)
int main(void) {
    static vka_imem im[4096]; char t[32]; int n = 0;
    vk.vkAllocateMemory = allocate; vk.vkFreeMemory = release; vk.vkBindImageMemory = bind; vk.vkGetImageMemoryRequirements2 = wants;
    while (scanf("%31s", t) == 1) {
        if (!strcmp(t, "rest")) printf("%llu\n", (unsigned long long)(held >> 20));
        else if (*t == '-') vka_imem_free(&im[atoi(t + 1)]);
        else { VkMemoryRequirements mr = {(VkDeviceSize)atoi(t) * 256, 4096, 1}; if (n == 4096 || vka_imem_bind(VK_NULL_HANDLE, 0, &mr, &im[n++])) return 4; }
    }
    return 0;
}
"""


class ImageMemoryLevel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which('cc'):
            raise unittest.SkipTest('no C compiler')
        cls.dir = tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.dir.cleanup); d = Path(cls.dir.name)
        (d / 'vka.h').write_text(STUB, encoding='utf-8'); (d / 't.c').write_text(MAIN, encoding='utf-8'); shutil.copy(VKA / 'vka_imgmem.c', d)   # (its "vka.h" is the one above)
        cls.exe = d / 't.exe'
        r = hostcc.run(['cc', '-std=gnu11', '-O1', '-w', '-D__ANDROID__', '-I', str(d), '-I', str(VKA), '-I', str(ROOT / 'dm/third_party/vulkan-headers/include'),
                        str(d / 't.c'), str(d / 'vka_imgmem.c'), '-o', str(cls.exe), '-lpthread'], capture_output=True, text=True)
        if r.returncode: raise AssertionError(r.stderr[-4000:])

    def rests(self, **env):
        """MiB held at rest before and after the recorded loop"""
        r = subprocess.run([str(self.exe)], input=f'{AT_REST} rest {LOOP} rest', capture_output=True, text=True, timeout=60, env={**os.environ, **env})   # Windows finds the C runtime through PATH
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return [int(x) for x in r.stdout.split()]

    def test_a_loop_ends_with_the_memory_it_started_with(self):
        before, after = self.rests()
        self.assertEqual(after, before)

    def test_a_game_that_has_not_taken_the_gate_keeps_the_old_order(self):
        """Its default gate's old default: 64 MiB blocks, the newest first, one more of them after the loop"""
        before, after = self.rests(DM_VK_IMGMEM_PACK='0')
        self.assertEqual(after, before + 64)


if __name__ == '__main__':
    unittest.main()
