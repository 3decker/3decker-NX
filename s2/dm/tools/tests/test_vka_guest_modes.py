"""The present modes a Vulkan game's surface lists (vka_guestvk.c): FIFO and MAILBOX, by Vulkan's two-call rules."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import hostcc  # noqa: E402

DM = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class GuestModes(unittest.TestCase):
    def test_modes(self):
        src = (DM / 'gfx/vk_android/vka_guestvk.c').read_text()
        i = src.index('GVK(vkGetPhysicalDeviceSurfacePresentModesKHR')
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'm.c').write_text(r"""
#include <assert.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#define COUNT(a) ((uint32_t)(sizeof(a) / sizeof *(a)))
#define GVK(name, ret, ...) static ret g_##name(__VA_ARGS__)
""" + src[i:src.index('\n}', i) + 3] + r"""
#define modes(n, m) g_vkGetPhysicalDeviceSurfacePresentModesKHR(0, 0, n, m)
int main(void) {
    uint32_t n = 99; assert(modes(&n, 0) == VK_SUCCESS && n == 2);
    VkPresentModeKHR m[4] = {77, 77, 77, 77};
    assert(modes(&n, m) == VK_SUCCESS && n == 2 && m[0] == VK_PRESENT_MODE_FIFO_KHR && m[1] == VK_PRESENT_MODE_MAILBOX_KHR && m[2] == 77);
    n = 4; assert(modes(&n, m) == VK_SUCCESS && n == 2 && m[2] == 77);
    m[1] = 77; n = 1; assert(modes(&n, m) == VK_INCOMPLETE && n == 1 && m[0] == VK_PRESENT_MODE_FIFO_KHR && m[1] == 77);
    m[0] = 77; n = 0; assert(modes(&n, m) == VK_INCOMPLETE && n == 0 && m[0] == 77);
}
""")
            hostcc.run(['cc', '-std=gnu11', '-Wall', '-Werror', '-I', DM / 'third_party/vulkan-headers/include', 'm.c', '-o', 'm'], cwd=tmp, check=True)
            subprocess.run([Path(tmp) / 'm'], check=True)


if __name__ == '__main__':
    unittest.main()
