"""nn::ldn::Initialize with no local wireless (dm/host/hle_offline.c, profile key ldn_device_disabled: Luigi's Mansion 2 HD), run on this computer: the hook's own lines with stand-ins."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
HARNESS = '''#include <stdint.h>
#include <stdio.h>
typedef uint32_t Result;
typedef struct coop_node coop_node;
static coop_node *node;
#define dm_coop_node() node
#define dm_coop_trace(f, r) ((void)(r))
#define coop_ldn_initialize(n) 0
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__)
@LINES@
int main(void) { unsigned off = h_ldn_Init(); node = (coop_node *)&node; printf("%#x %#x", off, (unsigned)h_ldn_Init()); return 0; }
'''


class LdnOff(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_initialize(self):
        s = (REPO / 'dm/host/hle_offline.c').read_text(encoding='utf-8')
        lines = [re.search(p, s, re.M)[0] for p in (r'^#define LDN_N .*$', r'^#define LDN_OFF .*$', r'^HLE_FORCE\("_ZN2nn3ldn10InitializeEv".*$')]
        fail = re.search(r'^#define RES_FAIL .*$', (REPO / 'dm/host/hle.h').read_text(encoding='utf-8'), re.M)[0]
        off = [re.search(r'^#define COOP_LDN_DEVICE_DISABLED +(\w+)', (REPO / p).read_text(encoding='utf-8'), re.M)[1] for p in ('dm/host/hle_coop.h', 'dm/peanuts/coop/coop.h')]
        self.assertEqual({int(x.rstrip('u'), 16) for x in off}, {22 << 9 | 203})   # the console's "device disabled", in both builds
        for key, want in ((0, '0x2a2 0'), (1, '0x2ccb 0')):
            with tempfile.TemporaryDirectory() as d:
                d = Path(d)
                (d / 't.c').write_text(HARNESS.replace('@LINES@', '\n'.join([fail, f'#define COOP_LDN_DEVICE_DISABLED {off[0]}', f'#define DM_GAME_LDN_DEVICE_DISABLED {key}', *lines])), encoding='utf-8')
                subprocess.run([CC, '-std=gnu11', str(d / 't.c'), '-o', str(d / 't.exe')], check=True)
                self.assertEqual(subprocess.run([str(d / 't.exe')], capture_output=True, text=True, check=True).stdout, want)

    def test_only_the_game_that_asks(self):
        on = [p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if re.search(r'^ldn_device_disabled\ton', p.read_text(encoding='utf-8'), re.M)]
        self.assertEqual(on, ['010048701995E000'])


if __name__ == '__main__': unittest.main()
