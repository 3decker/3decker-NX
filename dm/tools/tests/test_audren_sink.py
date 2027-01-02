"""The audio renderer's DeviceSink is told by its shape when its ID is another command's (hle_audren.c capture, both hosts; Disgaea 4 Complete+, SDK 7.4). capture and the header
readers are cut out of the host and run on this computer; every other layout is t_audren_layout.c's."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HEAD = r'''
#include <assert.h>
#include <math.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define LOG(...) ((void)0)
#define LOGQ(...) ((void)0)
enum { FRAME_MAX = 1024 };
typedef struct { int sink_logged, cmds; _Atomic uint64_t frames, nonsilent; unsigned win_frames, win_nonsilent, win_peak; } ar_t;
int dm_guest_ptr4;
static int ar_index(ar_t *a) { (void)a; return 0; }
static uint32_t up_3_2(ar_t *a, const int32_t *in, uint32_t n, int32_t *out) { (void)a; (void)in; (void)out; return n; }
'''
MAIN = r'''
enum { SAMPLES = 240, NCMD = 6 };
static int32_t mix[8 * SAMPLES]; _Alignas(8) static uint8_t list[0x20 + NCMD * 0x148];
static uint8_t *put(uint8_t *q, int id, int size) { *(uint32_t *)q = 0xcafebabeu; q[4] = 1; q[5] = (uint8_t)id; *(int16_t *)(q + 6) = (int16_t)size; return q + size; }
int main(int argc, char **argv) {   // the sink's ID, how many small commands of ID 0x13 come first, their size
    int id = argc > 1 ? atoi(argv[1]) : 0x13, others = argc > 2 ? atoi(argv[2]) : 0, size = argc > 3 ? atoi(argv[3]) : 0x40;
    for (int s = 0; s < SAMPLES; s++) { mix[s] = 1000; mix[SAMPLES + s] = -1000; }
    *(uint32_t *)(list + 4) = NCMD; *(const int32_t **)(list + 8) = mix; *(uint32_t *)(list + 0x14) = SAMPLES; *(uint32_t *)(list + 0x18) = 48000;
    uint8_t *q = list + 0x20;
    for (int i = 0; i < NCMD - 1; i++) { uint8_t *c = q; q = put(q, i < others ? 0x13 : 6, i < others ? size : 0x40); memset(c + 8, 0x55, q - c - 8); }
    uint8_t *sink = q; q = put(q, id, 0x148); *(uint32_t *)(sink + 0x130) = 2; *(int16_t *)(sink + 0x134) = 0; *(int16_t *)(sink + 0x136) = 1;
    ar_t a = {0}; static int16_t out[FRAME_MAX * 2];
    for (int k = 0; k < 2; k++) {
        assert(capture(&a, list, (size_t)(q - list), out) == SAMPLES && g_sink_id == id);
        for (int s = 0; s < SAMPLES; s++) assert(out[2 * s] == 1000 && out[2 * s + 1] == -1000);
    }
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class DeviceSink(unittest.TestCase):
    def test_a_sink_whose_id_is_another_commands(self):
        for host in ('dm', 's2/dm'):
            with self.subTest(host), tempfile.TemporaryDirectory() as d:
                s = (REPO / host / 'host/hle_audren.c').read_text(encoding='utf-8')
                a = s.index('static int g_sink_id = 0x13'); code = s[a:s.index('// A renderer at 32 kHz', a)]
                code += re.search(r'\nstatic int capture\(ar_t \*a.*?\n}\n', s, re.S).group(0)
                c = Path(d) / 't.c'; c.write_text(HEAD + '#include <stdlib.h>\n' + code + MAIN, encoding='utf-8', newline='')
                subprocess.run(['cc', '-std=gnu11', '-w', '-UNDEBUG', '-o', str(Path(d) / 't.exe'), str(c)], check=True, capture_output=True, text=True)
                # 3DECKER-NX: the last is SDK 7.3.2 (LEGO Jurassic World): I3dl2ReverbEffect has ID 0x13 and 0xa0 bytes, the sink ID 0x10 (seen by hidayat077/Polar)
                for args in (['19', '0'], ['16', '0'], ['16', '2'], ['16', '1', '160']):
                    r = subprocess.run([str(Path(d) / 't.exe'), *args], capture_output=True, text=True); self.assertEqual(r.returncode, 0, (args, r.stderr))


if __name__ == '__main__':
    unittest.main()
