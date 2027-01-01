"""Six of Cemu's later fixes (android/wiiulib/cemu-0.5-fixes.patch) hold the intended lines, in the intended functions. NX_CEMU_SRC (Cemu 0.5 with our main patch
applied) makes it a dry run of git apply too, and runs the fixed function that resets the recompiler's tables."""
import os
import re
import shutil
import subprocess
import tempfile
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


    def test_every_range_of_a_function_is_tracked(self):
        f = files(CEMU)
        gen = f['src/Cafe/HW/Espresso/Recompiler/PPCRecompilerImlGen.cpp']
        self.assertIn('ppcRecFunc->list_ranges.push_back(recRange);', lines(gen, '-'))
        self.assertEqual(lines(gen, '+'), ['// track ranges covered by this recompiled function', 'for (auto& range : boundaryTracker.GetRanges())', '{', 'ppcRecRange_t recRange{};',
                                           'recRange.ppcAddress = range.startAddress;', 'recRange.ppcSize = range.length;', 'ppcRecFunc->list_ranges.push_back(recRange);', '}'])

    def test_one_line_each(self):
        f = files(CEMU)
        gx2 = f['src/Cafe/OS/libs/gx2/GX2_Command.cpp']
        self.assertEqual((lines(gx2, '-'), lines(gx2, '+')), (['if (numU32sForNextBuffer > s_commandState->commandPoolSizeInU32s)'], ['if (numU32sForNextBuffer > coreCBState.bufferSizeInU32s)']))
        alarm = f['src/Cafe/OS/libs/coreinit/coreinit_Alarm.cpp']
        self.assertEqual((lines(alarm, '-'), lines(alarm, '+')), (['while (true)'], ['while (!g_activeAlarmList.empty())']))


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

    def test_the_tables_are_written_only_where_they_have_memory(self):
        """PPCRecompiler_invalidateTableRange itself: a range inside a loaded block, one that runs out of it, one in a block never loaded and one past the code area"""
        src, cxx = os.environ.get('NX_CEMU_SRC'), shutil.which('g++') or shutil.which('clang++')
        if not src or not cxx:
            self.skipTest('NX_CEMU_SRC not set' if not src else 'no C++ compiler')
        name = 'src/Cafe/HW/Espresso/Recompiler/PPCRecompiler.cpp'
        with tempfile.TemporaryDirectory(prefix='cemufix_') as t:
            at = Path(t) / name
            at.parent.mkdir(parents=True)
            at.write_bytes(read(Path(src) / name).encode('utf-8'))
            r = subprocess.run(['git', 'apply', '--whitespace=nowarn', '--include=' + name, str(CEMU)], cwd=t, capture_output=True, text=True,
                               env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(Path(t).parent)))
            self.assertEqual(r.returncode, 0, r.stderr)
            s = read(at)
            body = s[s.index('void PPCRecompiler_invalidateTableRange('):].split('\n}\n', 1)[0] + '\n}\n'
            (Path(t) / 't.cpp').write_text(HARNESS.replace('@BODY@', body), encoding='utf-8')
            exe = Path(t) / 't.exe'
            r = subprocess.run([cxx, '-std=c++17', '-O1', '-w', '-o', str(exe), str(Path(t) / 't.cpp')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(subprocess.run([str(exe)], capture_output=True, text=True, timeout=60).stdout.split(), ['reset', '6', 'outside', '0'])


HARNESS = r"""
#include <bitset>
#include <cstdint>
#include <cstdio>
#include <map>
typedef uint32_t uint32;
#define PPC_REC_ALLOC_BLOCK_SIZE (4*1024*1024)
enum { PPCRecompiler_leaveRecompilerCode_unvisited = 7 };
static std::bitset<64> ppcRecompiler_reservedBlockMask;
/* the tables, as a record of what is written where */
struct Table { std::map<uint32, int> wrote; int& operator[](uint32 i) { return wrote[i]; } };
struct Data { struct F { std::map<uint32, void*> wrote; void*& operator[](uint32 i) { return wrote[i]; } } ppcRecompilerFuncTable; Table ppcRecompilerDirectJumpTable; } data;
static Data* ppcRecompilerInstanceData = &data;
@BODY@
int main()
{
    ppcRecompiler_reservedBlockMask[8] = true;                 /* 0x02000000 to 0x02400000 */
    PPCRecompiler_invalidateTableRange(0x02000100, 16);        /* 4 in it */
    PPCRecompiler_invalidateTableRange(0x023FFFF8, 16);        /* 2 in it, 2 in the next block */
    PPCRecompiler_invalidateTableRange(0x03000000, 4);         /* never loaded */
    PPCRecompiler_invalidateTableRange(0x10000000, 4);         /* past the code area */
    PPCRecompiler_invalidateTableRange(0xFFFFFFF8, 4);
    int in = 0, out = 0;
    for (auto& w : data.ppcRecompilerDirectJumpTable.wrote) (w.first / (PPC_REC_ALLOC_BLOCK_SIZE / 4) == 8 && w.second == 7 ? in : out)++;
    for (auto& w : data.ppcRecompilerFuncTable.wrote) out += w.first / (PPC_REC_ALLOC_BLOCK_SIZE / 4) != 8 || w.second;
    printf("reset %d outside %d", in, out);
}
"""


if __name__ == '__main__':
    unittest.main()
