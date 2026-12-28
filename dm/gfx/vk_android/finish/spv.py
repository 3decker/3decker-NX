"""vka_present_finish.h from finish.frag with the NDK's glslc: python spv.py <glslc> (write the header in each engine's folder) or --check (exit 1 when one differs).
The files of SAME are copied to the other engines too, so the three stay one."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
DIRS = [REPO / d for d in ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali', 's2/dm/gfx/vk_android')]
SAME = ('finish/finish.frag', 'vka_finish.h', 'vka_present_finish.inc', 'vka_sampboost.h')
HEAD = '''// 3DECKER-NX: SPIR-V of the present's picture touch-ups (vka_present_finish.inc, DM_VK_FINISH), drawn with the FSR passes' covering triangle (vka_fsr_vert).
// Made from finish/finish.frag by dm/gfx/vk_android/finish/spv.py with the NDK's glslc:
//   glslc -O --target-env=vulkan1.1 -mfmt=num finish.frag -o -
#pragma once
#include <stdint.h>
static const uint32_t vka_finish_frag[] = {
'''


def header(glslc):
    r = subprocess.run([glslc, '-O', '--target-env=vulkan1.1', '-mfmt=num', 'finish.frag', '-o', '-'], cwd=HERE, capture_output=True, text=True, check=True)
    w = [f'0x{int(x, 16):08x}' for x in re.findall(r'0x[0-9a-fA-F]+', r.stdout)]
    return HEAD + ''.join(','.join(w[i:i + 4]) + ',\n' for i in range(0, len(w), 4)) + '};\n'


def main(a):
    check = '--check' in a
    text = header(next(x for x in a if x != '--check'))
    bad = []
    for d in DIRS:
        h = d / 'vka_present_finish.h'
        if check:
            if not h.is_file() or h.read_text(encoding='utf-8') != text: bad.append(h)
        else: h.write_text(text, encoding='utf-8', newline='\n')
        for f in SAME:
            src, dst = DIRS[0] / f, d / f
            if check:
                if not dst.is_file() or src.read_bytes() != dst.read_bytes(): bad.append(dst)
            elif src != dst: dst.parent.mkdir(exist_ok=True); shutil.copyfile(src, dst)
    for b in bad: print('differs:', b)
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
