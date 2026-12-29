"""3DECKER-NX: rejected submissions (dm/gfx/vk_android; the Switch 1 engine's test_vk_android_submit_safety and its fixes).

A commit whose vkQueueSubmit fails (vka_exec.c sub_commit) still owes its timeline value: an empty batch signals it through the queue; only if that fails too does the host
signal it, once the queue is idle; if it is not, a GPU hang is declared. A present whose submission fails leaves its fence reset: the slot's next wait must not wait for it, its
signalled acquire semaphore goes only once the queue is idle, and nothing of the swapchain is destroyed while the queue may still use it.
The code is taken from the engine's files and built with stand-ins that record the calls."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import hostcc  # the POSIX calls a Windows C library lacks

REPO = Path(__file__).resolve().parents[3]
VK = REPO / 'dm/gfx/vk_android'
CFLAGS = ['-std=gnu11', '-O1', '-Wall', '-Werror', '-Wno-unused-function', '-Wno-unused-variable', '-Wno-unused-but-set-variable', '-fsanitize=undefined',
          '-fsanitize-trap=undefined', '-pthread']


def read(name):
    return (VK / name).read_text(encoding='utf-8').replace('\r\n', '\n')


def build_and_run(test, code):
    cc = shutil.which('cc') or shutil.which('clang')
    if not cc:
        test.skipTest('needs a C compiler')
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = Path(tmp) / 't.c', Path(tmp) / 't.exe'
        src.write_text(code, encoding='utf-8', newline='')
        build = hostcc.run([cc, *CFLAGS, str(src), '-o', str(exe)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        test.assertEqual(build.returncode, 0, build.stderr)
        run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
        test.assertEqual(run.returncode, 0, run.stdout + run.stderr)


COMMON = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define assert(x) do { if (!(x)) { printf("line %d: %s (log \"%s\")\n", __LINE__, #x, g_log); exit(1); } } while (0)
#define VRED(...) ((void)0)
#define VRED_ONCE(...) ((void)0)
#define VK_SUCCESS 0
#define VK_TIMEOUT 2
#define VK_TRUE 1
#define VK_ERROR_DEVICE_LOST (-4)
#define VK_NULL_HANDLE 0
static char g_log[64]; static void note(char c) { size_t k = strlen(g_log); if (k < 60) { g_log[k] = c; g_log[k + 1] = 0; } }
static int g_hung; static int vka_hung(void) { return g_hung; }
typedef int VkResult; typedef uintptr_t VkSemaphore, VkCommandBuffer, VkFence;
'''

PRESENT_PRE = COMMON + r'''
enum { NFRAME = 3, MAXIMG = 8 };
typedef struct { int refs; } vka_img; typedef uintptr_t VkSwapchainKHR, VkSurfaceKHR, VkImageView, VkInstance, VkDevice;
static struct { VkDevice dev; VkInstance inst; } V = {1, 1};
static struct { VkCommandBuffer cb; VkFence fence; VkSemaphore acq; vka_img *held; int submitted, stale_acq; } g_fr[NFRAME];
static VkSwapchainKHR g_swap = 5; static VkSurfaceKHR g_surf = 6; static VkSemaphore g_sdone[MAXIMG]; static VkImageView g_sview[MAXIMG]; static uint32_t g_nimg;
static int idle_ok = 1, wait_r, waits;
static int vka_queue_idle(void) { note('i'); return idle_ok; }
static void fsr_free(unsigned k) { note('f'); } static void fin_free(void) { note('t'); }   // (c672fcb1c: the touch-ups' pictures, DM_VK_FINISH)
 static void vka_tex_drop(vka_img *i) { if (i) i->refs--; }
static void vka_device_lost(const char *w) { note('L'); g_hung = 1; }
static void d_sem(VkDevice d, VkSemaphore s, void *a) { if (s) note('a'); } static void d_view(VkDevice d, VkImageView v, void *a) {}
static void d_swap(VkDevice d, VkSwapchainKHR s, void *a) { note('w'); } static void d_surf(VkInstance d, VkSurfaceKHR s, void *a) { note('u'); }
static VkResult wait_f(VkDevice d, uint32_t n, const VkFence *f, int all, uint64_t ns) { if (++waits > 5) { printf("waits for good\n"); exit(1); } return wait_r; }
static struct { void (*vkDestroySemaphore)(VkDevice, VkSemaphore, void *); void (*vkDestroyImageView)(VkDevice, VkImageView, void *);
    void (*vkDestroySwapchainKHR)(VkDevice, VkSwapchainKHR, void *); void (*vkDestroySurfaceKHR)(VkInstance, VkSurfaceKHR, void *);
    VkResult (*vkWaitForFences)(VkDevice, uint32_t, const VkFence *, int, uint64_t); } vk = {d_sem, d_view, d_swap, d_surf, wait_f};
'''
PRESENT_MAIN = r'''
static int slot(unsigned k, vka_img *im) {   // present_one's wait for the slot's last copy: 1 = the slot is free
@WAIT@
    return !vka_hung();
}
int main(void) {
    vka_img im = {1}, held = {1};
    // a submission on the queue: waited for
    g_fr[0].submitted = 1; assert(slot(0, &im) && waits == 1 && im.refs == 1);
    // a rejected one: its fence never signals and is not waited for
    waits = 0; wait_r = VK_TIMEOUT; g_fr[1].submitted = 0; assert(slot(1, &im) && !waits);
    // a wait that fails is no completion: this frame is dropped, the slot stays pending
    wait_r = -1; assert(!slot(0, &im) && g_fr[0].submitted && im.refs == 0 && !g_hung);
    // the queue not confirmed idle: nothing is destroyed
    g_fr[1].stale_acq = 1; g_fr[1].acq = 9; g_fr[2].held = &held; idle_ok = 0; g_log[0] = 0;
    assert(!swap_destroy(1) && !strcmp(g_log, "i") && g_fr[1].acq == 9 && g_swap && g_surf && held.refs == 1);
    // idle: the swapchain goes, which gives the image back, then the rejected present's semaphore
    idle_ok = 1; g_log[0] = 0;
    assert(swap_destroy(0) && !strcmp(g_log, "iwa") && !g_fr[1].acq && !g_fr[1].stale_acq && !g_swap && g_surf && held.refs == 0);
    return 0;
}
'''


class Rejected(unittest.TestCase):
    def test_present_slot(self):
        s = read('vka_present.c')
        i = s.index('static int swap_destroy(int surface_too) {')
        a = s.index('    // Only a fence that is on the queue is waited for')
        wait = s[a:s.index('    if (vka_hung())', a)]
        build_and_run(self, PRESENT_PRE + s[i:s.index('\n}\n', i) + 3] + PRESENT_MAIN.replace('@WAIT@', wait))


if __name__ == '__main__':
    unittest.main()
