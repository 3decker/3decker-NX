"""Three of Cemu's later fixes (android/wiiulib/cemu-0.5-fixes.patch) hold the intended lines, in the intended functions. NX_CEMU_SRC (Cemu 0.5 with our main patch
applied) makes it a dry run of git apply too."""
import os
import re
import subprocess
import unittest
from pathlib import Path

ANDROID = Path(__file__).resolve().parents[3] / 'android'
CEMU = ANDROID / 'wiiulib/cemu-0.5-fixes.patch'


def read(p):
    return p.read_bytes().decode('utf-8').replace('\r\n', '\n')


def files(patch):
    """name -> the patch's text for that file"""
    return {part.split('\n', 1)[0].split(' b/')[-1]: part for part in re.split(r'^diff --git ', read(patch), flags=re.M)[1:]}


def lines(text, sign):
    return [l[1:].strip() for l in text.split('\n') if l.startswith(sign) and not l.startswith(sign * 3)]


class Cemu(unittest.TestCase):
    def test_the_rest_of_a_draw_sequence_is_skipped(self):
        part = files(CEMU)['src/Cafe/HW/Latte/Renderer/Vulkan/VulkanRendererCore.cpp']
        self.assertEqual(lines(part, '+'), ['m_state.drawSequenceSkip = true;'])

    def test_the_scan_reads_only_mapped_memory(self):
        part = files(CEMU)['src/Cafe/HW/Espresso/Recompiler/PPCFunctionBoundaryTracker.h']
        added = '\n'.join(lines(part, '+'))
        self.assertIn('if (!memory_isAddressRangeAccessible(address, 4))', added)
        self.assertIn('memory_getMMURangeByAddress(startAddress)', added)

    def test_the_bad_copy_shader_is_the_geometry_shader(self):
        part = files(CEMU)['src/Cafe/HW/Latte/LegacyShaderDecompiler/LatteDecompiler.cpp']
        for hunk in re.split(r'^(?=@@)', part, flags=re.M)[1:]:
            self.assertIn('LatteDecompiler_DecompileGeometryShader', hunk.split('\n', 1)[0])
        self.assertEqual(lines(part, '+'), ['if (!shaderContext.parsedGSCopyShader)', 'shader->hasError = true;', 'if (!shader->hasError)',
                                            '_LatteDecompiler_Process(&shaderContext, programData, programSize);'])


class Renamed(unittest.TestCase):
    def test_the_originals_are_taken_out(self):
        """A resource renamed wiiu_* whose original stays in the AAR still collides with the app's and the other consoles'"""
        main = files(ANDROID / 'wiiulib/cemu-0.5-3decker.patch')
        renamed = [n for n in main if '/res/' in n and '/wiiu_' in n]
        self.assertGreaterEqual(len(renamed), 12)
        for n in renamed:
            old = n.replace('/wiiu_', '/')
            self.assertIn('\ndeleted file mode', main.get(old, ''), old)


class Pinned(unittest.TestCase):
    def test_applies(self):
        src = os.environ.get('NX_CEMU_SRC')
        if not src:
            self.skipTest('NX_CEMU_SRC not set')
        r = subprocess.run(['git', '-C', src, 'apply', '--check', str(CEMU)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
