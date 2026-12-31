"""Turnip on an Adreno 8xx (vka_hangset.h): a game starts with the normal set, and with the safe one after a run of that game with that driver ended because the GPU stopped.
Compiles vka_dev.c's own hangset_load and the record in hang_declare, and vka_sparse.c's vks_on. Each start is a new process, as on the phone."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import hostcc

VKA = Path(__file__).resolve().parents[1] / 'vk_android'
DEV = (VKA / 'vka_dev.c').read_text(encoding='utf-8')
LOAD = DEV[DEV.index('static char g_hs_path['):DEV.index('// One placed map of a 64 KiB host-visible')]
NOTE = DEV[DEV.index('    if (g_hs_path[0] && vkhs_counts('):DEV.index('    vka_exec_hang_report(at + 1);\n')]
VKS_ON = next(l for l in (VKA / 'vka_sparse.c').read_text(encoding='utf-8').splitlines() if l.startswith('int vks_on(void)'))
TURNIP, QCOM = 18, 8
A740, A750, A830, A850 = 0x43050a01, 0x43051401, 0x44050001, 0x44070001
TOOL = r'''#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vka_auto.h"
#include "vka_hangset.h"
enum { VK_DRIVER_ID_MESA_TURNIP = 18 };
static struct { int driver_id, safe_set, sparse_res; struct { uint32_t driverVersion, deviceID; } props; } V = {.sparse_res = 1};
static const char *vka_driver_tag(void) { return getenv("TAG"); }
static int vka_env_str(const char *k, char *b, size_t n) { const char *e = getenv(k); if (!e || !*e) return 0; snprintf(b, n, "%s", e); return 1; }
static int env(const char *k, int def) { char b[64]; return vka_env_str(k, b, sizeof b) ? atoi(b) : def; }
#define VLOG(...) (fprintf(stderr, __VA_ARGS__), fputc('\n', stderr))
static _Atomic int g_device_lost; static int held;
static int gate_holds_gpu(void) { return held; }
''' + LOAD + VKS_ON + '\nstatic void declare(const char *what) {\n' + NOTE + r'''}
int main(int argc, char **argv) {   // driver ID, device ID, driverInfo, the run's end
    V.driver_id = atoi(argv[1]); V.props.deviceID = (uint32_t)strtoul(argv[2], NULL, 0); V.props.driverVersion = 7; hangset_load(argv[3]);
    printf("%d %d %d", vks_on(), env("DM_VK_ZSHARE_BIND_MB", vka_auto_zero_bind_mb(V.driver_id, V.safe_set)), env("DM_VK_RC_GPU", vka_auto_rc_gpu(V.driver_id, V.safe_set)));
    fflush(stdout); const char *end = argv[4];
    if (!strcmp(end, "lost")) { atomic_store(&g_device_lost, 1); declare("a submission returned -4 (the device is lost)"); }
    else if (!strcmp(end, "stopped")) declare("no progress");
    else if (!strcmp(end, "waits")) { held = 1; declare("no progress"); }
    else if (!strcmp(end, "failed")) declare("ending a replay part returned -2");
    else if (!strcmp(end, "crash")) _Exit(139);
    return argc != 5;
}
'''
NORMAL, SAFE, OFF_740 = '1 32 1', '0 0 0', '0 32 1'
ZELDA, KART = '0400486024DEC000', '0100000000000001'


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class HangSet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        src, cls.exe = Path(cls.dir.name, 't.c'), Path(cls.dir.name, 't')
        src.write_text(TOOL, encoding='utf-8')
        hostcc.run(['cc', '-std=gnu11', '-Wall', '-Werror', '-Wno-unused-function', '-I', VKA, src, '-o', cls.exe], check=True)

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.temp = Path(t.name, 'temp')

    def start(self, end='player', game=ZELDA, build='', driver=TURNIP, chip=A830, info='Mesa 26.3.0 (git-aaaa)', tag='', **switches):
        d = self.temp / game / build
        d.mkdir(parents=True, exist_ok=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith('DM_')} | {'DM_TEMP': str(d)} | switches
        env.pop('TAG', None)
        if tag: env['TAG'] = tag
        r = subprocess.run([self.exe, str(driver), hex(chip), info, end], capture_output=True, text=True, env=env)
        self.log = r.stderr
        return ' '.join(r.stdout.split())

    def test_first_start(self):
        for chip in (A830, A850):
            self.assertEqual(self.start(chip=chip), NORMAL)
            self.assertIn('normal set, because no run', self.log)

    def test_after_the_gpu_stopped(self):
        for end, game in (('lost', ZELDA), ('stopped', KART)):
            self.assertEqual(self.start(end, game=game), NORMAL)
            self.assertIn('the next starts of this game with this driver use the safe set', self.log)
            for _ in range(2):   # and it stays so
                self.assertEqual(self.start(game=game), SAFE)
                self.assertIn('safe set', self.log)
                self.assertIn('because the GPU stopped in an earlier run', self.log)
                self.assertNotIn('GPU hang', self.log)   # ExitNotice.java would take a later end of any kind for a hang

    def test_after_another_kind_of_end(self):
        for end in ('crash', 'failed', 'waits', 'player'):
            self.assertEqual(self.start(end), NORMAL)
            self.assertEqual(self.start(), NORMAL, end)
        self.assertEqual(list(self.temp.rglob('*.txt')), [])

    def test_another_game(self):
        self.start('lost')
        self.assertEqual(self.start(game=KART), NORMAL)

    def test_another_build_of_the_same_game(self):
        self.start('lost', build='b1')
        self.assertEqual(self.start(build='b2'), SAFE)
        self.assertEqual(self.start(), SAFE)

    def test_another_driver(self):
        self.start('lost', tag='v39')
        self.assertEqual(self.start(tag='v40'), NORMAL)
        self.assertEqual(self.start(tag='v39', info='Mesa 26.3.0 (git-bbbb)'), NORMAL)
        self.assertEqual(self.start(driver=QCOM), '1 0 0')
        self.assertEqual(self.start(tag='v39'), SAFE)   # back to the one that stopped

    def test_the_players_switch_wins(self):
        self.start('lost')
        self.assertEqual(self.start(DM_VK_SPARSE_RES='1'), '1 0 0')
        self.assertIn('set by the player and kept: DM_VK_SPARSE_RES=1', self.log)
        self.assertEqual(self.start(DM_VK_RC_GPU='1', DM_VK_ZSHARE_BIND_MB='64'), '0 64 1')
        self.assertEqual(self.start(game=KART, DM_VK_RC_GPU='0'), '1 32 0')

    def test_other_chips_and_drivers_keep_no_record(self):
        for driver, chip, want in ((TURNIP, A740, OFF_740), (TURNIP, A750, NORMAL), (QCOM, A830, '1 0 0')):
            self.assertEqual(self.start('lost', driver=driver, chip=chip), want)
            self.assertEqual(self.start(driver=driver, chip=chip), want)
            self.assertEqual(self.log, '')
        self.assertEqual(list(self.temp.rglob('*.txt')), [])

    def test_the_record(self):
        for i in range(10): self.start('lost', tag=f'd{i}')
        f = self.temp / ZELDA / 'vk_gpu_stop.txt'
        self.assertEqual(len(f.read_text().splitlines()), 8)   # the oldest two went
        self.assertEqual((self.start(tag='d1'), self.start(tag='d2')), (NORMAL, SAFE))
        f.write_text('damaged\n' + f.read_text()[17:])
        self.assertEqual((self.start(tag='d2'), self.start(tag='d9')), (NORMAL, SAFE))


if __name__ == '__main__':
    unittest.main()
