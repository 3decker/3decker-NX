"""Image memory comes back to the same level at the same resting place (dm/gfx/vk_android/vka_imgmem.c, DM_VK_IMGMEM_PACK).

Xenoblade Chronicles 3 walked the same five-minute loop again and again on a phone, and its image memory rose by a 64 MiB block that never went. Its images were level: the block made last was
filled first, so every block kept a few long-lived images and none emptied. The allocator is compiled as it is, with stand-ins for Vulkan's calls that count the memory it holds.

LOOP is a recording of that walk (AYN Thor, Turnip 26.2.6, docked): the images of 1 MiB to 4 MiB, in the order the game made them and let them go.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import hostcc

ROOT = Path(__file__).resolve().parents[3]
VKA = ROOT / 'dm/gfx/vk_android'

# A size (in 256-byte units, at 4 KiB) makes the next image, -n frees image n (from 0). AT_REST: the images alive as the loop starts, oldest first
AT_REST = """
16080 8208 8208 8208 8208 8208 8208 4112 8208 4384 8432 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8208 8208 8208
4624 8208 8208 5120 5120 8208 8208 8192 7408 4400 8208 8208 8432 8208 8208 8208 4400 8208 8208 8208 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 8544 4384 8160 4384
4384 8192 4096 11024 11024 11024 11024 11024 11024 5648 5648 5648 5648 5648 5648 5648
"""
LOOP = """
5648 -78 5648 -77 11024 -71 11024 -72 11024 -73 11024 -74 11024 -75 11024 -76 4272 4096 11024 5648 5648 -83 5648 11024 -95 5648 5648 5648 -82 5648 5648 5648 -81 11024
-100 5648 11024 -104 5648 5648 5648 5648 11024 5648 5648 5648 5648 5648 5648 5648 -79 5648 11024 -118 11024 5648 5648 5648 5648 -87 -88 -89 -90 -91 5648 -86 5648 11024
11024 11024 11024 11024 11024 -92 11024 -132 11024 -133 11024 -136 11024 -131 11024 -129 11024 -130 11024 -134 11024 -141 11024 -137 11024 -135 5648 5648 5648 5648 5648
5648 -94 -96 -97 -98 -99 -101 -102 -103 -105 -106 -107 -108 -109 -110 -111 -112 -114 -113 -115 -116 -117 -119 -120 -121 -122 -126 -123 -125 -124 -127 -128 -145 -146 5648
-80 5648 -150 5648 -84 5648 -85 5648 -149 5648 -148 5648 -147 4272 -142 11024 5648 5648 5648 -157 11024 -161 -143 5648 5648 5648 -156 5648 5648 5648 -155 11024 -165 5648
11024 -169 5648 -144 5648 5648 5648 11024 5648 5648 5648 5648 5648 5648 5648 -152 5648 11024 -183 5648 -151 11024 11024 -187 5648 5648 5648 11280 5648 5648 5648 -154
11024 11024 11024 -158 5648 11024 -197 11024 -198 11024 -199 11024 -202 11024 -203 11024 -204 5648 11024 -205 11024 -201 4272 -206 -208 -209 5648 13776 7424 -207 -193
-200 -211 -196 -195 -159 -160 -162 -163 -164 -166 -167 -168 -170 -171 -172 -173 -174 -175 -176 -177 -179 -178 -180 -181 -182 -184 -185 -186 -188 -189 -191 -190 -192 -194
-153 6752 6752 6752 6752 7712 7680 6752 6752 6752 6752 6752 6752 6752 6752 4112 6752 6752 6720 6752 6752 6752 6752 7872 7712 6752 6752 6720 7712 6912 6752 6912 4112 4128
7712 7712 7712 7712 7680 7712 7712 7872 7712 7712 7712 7712 7712 7712 4128 7712 7712 7712 7712 7712 4288 7712 -213 -210 -212 -69 -70 -138 -140 -139 5648 5648 5648 5648
5648 5648 5648 8192 4096 11024 5648 5648 -272 11024 -280 5648 5648 5648 5648 -273 11024 -284 5648 -271 11024 5648 -287 5648 5648 11024 11024 11024 11024 11024 11024 11024
11024 11024 -299 11024 -297 11024 -298 11024 -295 11024 -296 11024 -293 11024 -294 11024 -292 5648 5648 5648 -278 -279 -281 -282 -283 -285 -286 -289 -288 -290 -291 -275
5648 -308 5648 -310 5648 -312 5648 -269 5648 -274 5648 -270 5648 -309 5648 -313 5648 -311 -214 -215 -216 -217 -218 -219 -220 -221 -222 -223 -224 -225 -226 -227 -228 -229
-230 -231 -232 -233 -234 -235 -236 -237 -238 -239 -240 -241 -242 -243 -244 -245 -246 -247 -248 -249 -250 -251 -252 -253 -254 -255 -256 -257 -258 -259 -260 -261 -262 -263
-264 -265 -266 -267 -268 4272 11024 5648 5648 5648 -317 11024 -323 5648 5648 -318 5648 5648 5648 5648 -319 11024 -327 5648 11024 -330 5648 5648 5648 5648 11024 5648 5648
5648 5648 5648 5648 5648 -300 -301 -302 -303 -304 -305 -306 -307 -320 -276 -277 -93 8192 4096 11024 11024 11024 11024 11024 -321 -322 -324 -325 -326 -328 -331 -329 -332
-333 -334 -335 -336 -337 -338 -339 -340 -341 -342 -343 -344 -345 -346 -314 -315 -316 -347 -348 -351 -349 -350 -353 -352 5648 5648 5648 5648 5648 5648 8192 4096 11024
11024 11024 11024 11024 11024 11024 -367 11024 -365 11024 -366 5648 -359 11024 -364 11024 -363 11024 -362 5648 -358 5648 5648 -375 5648 -356 5648 -354 5648 -357 5648 -355
5648 -376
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
        r = subprocess.run([str(self.exe)], input=f'{AT_REST} rest {LOOP} rest', capture_output=True, text=True, timeout=60, env=env)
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
