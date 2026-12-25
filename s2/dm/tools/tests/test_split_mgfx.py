"""3DECKER-NX: MonoGame MGFX effects of a Switch 2 build, whose shaders are NVN2's: an SPH at the code area's start, no code header (Stardew Valley Nintendo Switch 2 Edition, #935).
Laid out as MonoGame's Effect.cs reads version 8. Synthetic code and control data only."""
import struct
import unittest

from test_split_gzip import fz, ss


def nvn2(kind):   # (control section, code area): SPH word 0's shader type in bits 10..13
    code = struct.pack('<I', kind << 10 | 0x61) + bytes(0x8c)
    ctl = bytearray(0xd8)
    ctl[:8] = ss.CTL_MAGIC + b'\xc9\0\0\0'
    struct.pack_into('<I', ctl, 0x30, len(ctl))
    struct.pack_into('<I', ctl, 0x44, len(code))
    ctl[0x56] = 0xff   # no stage byte of compute, task or mesh
    return bytes(ctl), code


VS, PS = nvn2(1), nvn2(5)


def effect(shaders):
    out = b'MGFX\x08\x28' + struct.pack('<I', 0x1234) + b'\x00' + bytes([len(shaders)])   # no constant buffers
    for vertex, (ctl, code) in shaders:
        bytecode = struct.pack('<I', len(ctl)) + ctl + struct.pack('<I', len(code)) + code
        out += bytes([vertex]) + struct.pack('<I', len(bytecode)) + bytecode + bytes(3)   # no samplers, constant buffers or attributes
    return out + b'\x00' + b'\x01\x01t\x00\x01\x01p\x00\x00\x01' + bytes(3)   # no parameters; a technique, a pass: vertex 0, pixel 1, no states


class MgfxEffect(unittest.TestCase):
    def test_switch_2_shaders(self):
        got = ss.mgfx_effect(effect(((1, VS), (0, PS))), 0, 'main')
        self.assertEqual(got, [('main#MGFX@0x0#0', 'vs', *VS), ('main#MGFX@0x0#1', 'ps', *PS)])

    def test_switch_1_shaders_as_before(self):
        got = ss.mgfx_effect(effect(((1, fz.VS), (0, fz.PS))), 0, 'main')
        self.assertEqual(got, [('main#MGFX@0x0#0', 'vs', *fz.VS), ('main#MGFX@0x0#1', 'ps', *fz.PS)])

    def test_a_stage_that_does_not_match_still_stops(self):
        with self.assertRaisesRegex(SystemExit, 'the SPH stage is ps, the effect says vertex'):
            ss.mgfx_effect(effect(((1, PS), (0, PS))), 0, 'main')


if __name__ == '__main__':
    unittest.main()
