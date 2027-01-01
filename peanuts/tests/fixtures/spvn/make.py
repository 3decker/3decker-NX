#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
# SPDX-License-Identifier: GPL-3.0-or-later
"""The modules of this folder from the sources beside them: make.py [folder for the .spv files, default this one]. Needs glslang and spirv-val on PATH.
Written for the test (dm/tools/tests/test_vk_android_spvn.py); none of it comes from a game. <name>.<stage>.glsl goes through glslang and then gets what the shader
translator's modules have: the capabilities and the interlock extension strip_unused_caps drops, version 1.3 with BufferBlock storage buffers, and no capability for a
storage image without a format or with an extended one (formatless_storage_caps and extended_format_caps add them, so spirv-val looks at the module before that)."""
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGES = {'vs': 'vert', 'ps': 'frag', 'gs': 'geom', 'ds': 'tese', 'cs': 'comp'}
CAPS = {'vs': (10, 61, 64), 'ps': (10, 61, 64, 5378), 'gs': (10, 61), 'ds': (10, 61), 'cs': (10, 61, 64)}   # Float64, GroupNonUniform(Ballot), FragmentShaderPixelInterlockEXT
LEFT_OUT = (49, 55, 56)   # StorageImageExtendedFormats, StorageImageReadWithoutFormat, StorageImageWriteWithoutFormat


def words(op, *w): return struct.pack('<%dI' % (1 + len(w)), (1 + len(w)) << 16 | op, *w)


def dressed(data, stage):
    """data as the translator writes it: see above"""
    i, out = 20, []
    while i < len(data):
        n = struct.unpack_from('<I', data, i)[0]; out.append(data[i:i + (n >> 16) * 4]); i += (n >> 16) * 4
    op = lambda x: struct.unpack_from('<I', x)[0] & 0xffff
    out = [x for x in out if op(x) != 17 or struct.unpack_from('<I', x, 4)[0] not in LEFT_OUT]
    caps = {struct.unpack_from('<I', x, 4)[0] for x in out if op(x) == 17}
    if not any(op(x) == 12 for x in out): out = [x for x in out if op(x) != 11]   # no GLSL.std.450 import without an instruction of it
    functions = {struct.unpack_from('<I', x, 8)[0] for x in out if op(x) == 54}
    out = [x for x in out if op(x) != 5 or struct.unpack_from('<I', x, 4)[0] not in functions]   # functions have no names
    for k in range(1, len(out)):   # a member's Invariant before its BuiltIn
        if len(out[k]) == 16 and struct.unpack('<4I', out[k])[::3] == (4 << 16 | 72, 18): out[k - 1:k + 1] = out[k], out[k - 1]
    out[1:1] = [words(17, c) for c in CAPS[stage] if c not in caps]
    if stage == 'ps':
        name = b'SPV_EXT_fragment_shader_interlock'; name += b'\0' * (4 - len(name) % 4)
        out.insert(max(k for k, x in enumerate(out) if op(x) == 17) + 1, words(10, *struct.unpack('<%dI' % (len(name) // 4), name)))
        k = next(k for k, x in enumerate(out) if op(x) == 15); out.insert(k + 1, words(16, struct.unpack_from('<I', out[k], 8)[0], 5366))   # PixelInterlockOrderedEXT
    return data[:4] + struct.pack('<I', 0x10300) + data[8:20] + b''.join(out)


def main(out):
    for f in sorted(HERE.glob('*.*.glsl')):
        name, stage, _ = f.name.split('.'); to = out / f'{name}.{stage}.spv'
        subprocess.run(['glslang', '-V', '--target-env', 'vulkan1.0', '-S', STAGES[stage], '-o', to, f], check=True, stdout=subprocess.DEVNULL)
        subprocess.run(['spirv-val', '--target-env', 'vulkan1.0', to], check=True)
        to.write_bytes(dressed(to.read_bytes(), stage))


if __name__ == '__main__':
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE)
