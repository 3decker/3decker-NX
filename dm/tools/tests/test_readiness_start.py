"""3DECKER-NX: what the app says before a Prepare about a phone whose GPU driver lacks a function no game starts without (ApkFit.lacks, ApkGate, GpuCheck). Both engines'
readiness check runs here against a made-up Vulkan driver (dm/host/tests/t_readiness_start.c), and the three functions are the ones whose lack ends each engine (vka_dev.c):
an engine that learns to go on without one must stop naming it, or the app would warn on phones where games open. The rule itself: ApkFitJvmTest."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINES = {'vk_android': 'the phones of the standard and the Legacy APK', 'vk_android_mali': 'the Mali APK'}
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'
VKA = '''#pragma once
#define VK_NO_PROTOTYPES 1
#include <vulkan/vulkan_core.h>
typedef struct { PFN_vkMapMemory2KHR vkMapMemory2KHR; PFN_vkUnmapMemory2KHR vkUnmapMemory2KHR; PFN_vkCreateBuffer vkCreateBuffer; PFN_vkDestroyBuffer vkDestroyBuffer;
    PFN_vkGetBufferMemoryRequirements vkGetBufferMemoryRequirements; PFN_vkBindBufferMemory vkBindBufferMemory; PFN_vkAllocateMemory vkAllocateMemory; PFN_vkFreeMemory vkFreeMemory;
    PFN_vkMapMemory vkMapMemory; PFN_vkUnmapMemory vkUnmapMemory; PFN_vkGetMemoryFdKHR vkGetMemoryFdKHR;
    PFN_vkGetPhysicalDeviceExternalBufferProperties vkGetPhysicalDeviceExternalBufferProperties; } vka_fns;
void *vka_driver_open(void); const char *vka_driver_tag(void);
'''
FD = '#pragma once\n#define vka_fd_enabled() 0\n#define vka_fd_probe(...) 0\n'
PLACED = '#pragma once\n#define peanuts_placed_probe(...) 0\n'


class Facts(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'linux' and shutil.which('gcc'), 'needs gcc and glibc')
    def test_made_up_driver(self):
        for engine in ENGINES:
            for flags in ([], ['-DNX_VK_LEGACY=1']):
                with self.subTest(engine=engine, flags=flags), tempfile.TemporaryDirectory() as d:
                    at = Path(d) / 'dm/gfx/x'
                    at.mkdir(parents=True)
                    (Path(d) / 'dm/peanuts').mkdir()
                    shutil.copy(REPO / 'dm/gfx' / engine / 'vka_readiness.c', at)
                    for name, text in (('vka.h', VKA), ('vka_fd_alias.h', FD), ('../../peanuts/peanuts_memory_probe.h', PLACED)):
                        (at / name).write_text(text, encoding='utf-8')
                    r = subprocess.run(['gcc', '-std=gnu11', '-w', '-rdynamic', *flags, '-I', str(REPO / 'dm/third_party/vulkan-headers/include'), f'-DREADINESS="{at}/vka_readiness.c"',
                                        str(REPO / 'dm/host/tests/t_readiness_start.c'), '-o', f'{d}/t', '-ldl'], capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, r.stderr)
                    r = subprocess.run([f'{d}/t'], capture_output=True, text=True)
                    self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout + r.stderr)

    def test_same_functions_as_the_engines(self):
        mali = (REPO / 'dm/gfx/vk_android_mali/vka_dev.c').read_text(encoding='utf-8')
        other = (REPO / 'dm/gfx/vk_android/vka_dev.c').read_text(encoding='utf-8')
        self.assertEqual(re.findall(r'if \(!(has_\w+)\) VSTOP', mali), ['has_tl', 'has_eds'])
        self.assertIn('if (!has_tl || !has_dr || !has_eds) VSTOP(', other)
        self.assertIn('if (!f12.timelineSemaphore || !f13.dynamicRendering) VSTOP(', other)
        for t in (mali, other):
            self.assertRegex(t, r'has_tl = dev_v12 \? \(?f12\.timelineSemaphore != 0\)? : \(?x_tl12 && ftl12\.timelineSemaphore')
            self.assertIn('has_eds = dev_v13 || (x_eds1 && feds1.extendedDynamicState && x_eds2 && feds2.extendedDynamicState2)', t)
        fit = (JAVA / 'ApkFit.java').read_text(encoding='utf-8')
        self.assertIn('return timeline || !"mali".equals(flavor) && rendering || !"standard".equals(flavor) && state;', fit)

    def test_the_facts_are_kept_and_asked_before_a_prepare(self):
        rec = (JAVA / 'Recommend.java').read_text(encoding='utf-8')
        for engine in ENGINES:
            src = (REPO / 'dm/gfx' / engine / 'vka_readiness.c').read_text(encoding='utf-8')
            for k in re.findall(r'start\.\w+', src.split('vkGetPhysicalDeviceFeatures2)\n' if engine == 'vk_android' else 'vkGetPhysicalDeviceFeatures2) put', 1)[-1]):
                self.assertIn(f'"{k}"', rec)
        gate = (JAVA / 'ApkGate.java').read_text(encoding='utf-8')   # every tap that waits starts the check, and its answer leads to the notice
        self.assertRegex(gate, r'WAITING\.add\(new Tap\(a, titleId, action, go\)\);\s*if \(WAITING\.size\(\) == 1\) GpuCheck\.run\(a, ApkGate::answered\);')
        answered = gate.split('void answered(boolean ok) {', 1)[1].split('\n    }\n', 1)[0]
        self.assertIn('ask(a, game, false, false, ok ? driverFacts(a, null, any) : null, () ->', answered)
        self.assertIn('t.go.run()', answered)
        man = (REPO / 'android/app/src/main/AndroidManifest.xml').read_text(encoding='utf-8')
        self.assertIn('<service android:name=".GpuCheck" android:exported="false" android:process=":gpucheck" />', man)


if __name__ == '__main__':
    unittest.main()
