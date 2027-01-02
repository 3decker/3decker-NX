"""The fixes brought one by one from the later history of the consoles' cores (android/*lib/patches/<core>-fixes.patch) hold the intended lines, and each build script applies
them. NX_CORES_SRC (a folder with the pinned swanstation, flycast, ppsspp, melonds-src and dolphin checkouts, our own patch applied and the fixes not) makes it a dry run of git
apply too, and runs the fixed functions that stand by themselves."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ANDROID = Path(__file__).resolve().parents[3] / 'android'
SRC = os.environ.get('NX_CORES_SRC')
CXX = shutil.which('g++') or shutil.which('clang++')


def read(p):
    return Path(p).read_bytes().decode('utf-8').replace('\r\n', '\n')


def files(patch):
    """name -> the patch's text for that file"""
    return {part.split('\n', 1)[0].split(' b/')[-1]: part for part in re.split(r'^diff --git ', read(ANDROID / patch), flags=re.M)[1:]}


def lines(text, sign):
    return [l[1:].strip() for l in text.split('\n') if l.startswith(sign) and not l.startswith(sign * 3) and l[1:].strip()]


class Core:
    """The checks every core's fixes share"""
    lib = script = patch = src = ''

    def test_the_build_applies_it_last(self):
        s, name = read(ANDROID / self.lib / self.script), self.patch.split('/')[-1]
        self.assertIn(f"$fixes = Join-Path $here 'patches\\{name}'", s)
        self.assertIn('(Get-FileHash $fixes -Algorithm SHA256).Hash', s)   # an older checkout is patched again
        applied = [l.split()[-1] for l in s.split('\n') if re.match(r'\s+git -C \$\w+ apply ', l)]
        self.assertEqual([x for x in applied if x != '$frames'][-1], '$fixes')   # $frames, the overlay's count, goes on top of them
        self.assertIn(name, read(ANDROID / self.lib / 'README.md'))
        self.assertIn(name, read(ANDROID / 'NOTICE.md'))

    def test_applies_on_the_pinned_source(self):
        if not SRC:
            self.skipTest('NX_CORES_SRC not set')
        r = subprocess.run(['git', '-C', str(Path(SRC) / self.src), 'apply', '--check', '--ignore-whitespace', str(ANDROID / self.patch)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def function(self, name, head, fixed):
        """A function of the pinned source, as it is or with the fixes, from the line that starts it to its closing brace"""
        if not SRC or not CXX:
            self.skipTest('NX_CORES_SRC not set' if not SRC else 'no C++ compiler')
        with tempfile.TemporaryDirectory(prefix='corefix_') as t:
            at = Path(t) / name
            at.parent.mkdir(parents=True)
            at.write_bytes(read(Path(SRC) / self.src / name).encode('utf-8'))
            if fixed:
                r = subprocess.run(['git', 'apply', '--whitespace=nowarn', '--include=' + name, str(ANDROID / self.patch)], cwd=t, capture_output=True, text=True,
                                   env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(Path(t).parent)))
                self.assertEqual(r.returncode, 0, r.stderr)
            s = read(at)
        return s[s.index(head):].split('\n}\n', 1)[0] + '\n}\n'

    def run_cpp(self, code):
        with tempfile.TemporaryDirectory(prefix='corefix_') as t:
            (Path(t) / 't.cpp').write_text(code, encoding='utf-8')
            exe = Path(t) / 't.exe'
            r = subprocess.run([CXX, '-std=c++17', '-O1', '-w', '-o', str(exe), str(Path(t) / 't.cpp')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            return subprocess.run([str(exe)], capture_output=True, text=True, timeout=60).stdout.split()


class SwanStation(Core, unittest.TestCase):
    lib, script, patch, src = 'ps1lib', 'build_ps1.ps1', 'ps1lib/patches/swanstation-fixes.patch', 'swanstation'

    def test_only_the_bounds_check_and_the_pages(self):
        f = files(self.patch)
        self.assertEqual(sorted(f), ['src/core/bus.cpp', 'src/core/cpu_code_cache.cpp', 'src/core/cpu_recompiler_types.h'])
        part = f['src/core/bus.cpp']
        self.assertEqual(lines(part, '-'), [])
        self.assertEqual(lines(part, '+'), ['// The registers end before the range does.', 'if (offset >= sizeof(m_MEMCTRL.regs))',
                                            'return DoInvalidAccess(type, size, MEMCTRL_BASE | offset, value);'])
        self.assertIn('DoMemoryControlAccess(uint32_t offset, uint32_t& value)\n {\n+', part)
        for name, what in (('cpu_code_cache.cpp', 'static constexpr uint32_t RECOMPILER_GUARD_SIZE = '), ('cpu_recompiler_types.h', 'constexpr uint32_t CODE_STORAGE_ALIGNMENT = ')):   # ours: steps of 16 KB
            self.assertEqual(lines(f['src/core/' + name], '-'), [what + '4096;'])
            new = lines(f['src/core/' + name], '+')
            self.assertEqual((len(new), new[0].startswith(what + '16384;')), (1, True))

    def test_what_follows_the_registers_is_safe(self):
        """Each offset of the range read and written in the function itself, with a guard after the nine registers"""
        def run(fixed):
            body = self.function('src/core/bus.cpp', 'ALWAYS_INLINE static TickCount DoMemoryControlAccess(', fixed)
            return self.run_cpp(HARNESS_PS1.replace('@BODY@', body))
        self.assertEqual(run(True), ['guard', '7', 'reads', '0', 'registers', '9'])
        self.assertEqual(run(False), ['guard', '0', 'reads', '7', 'registers', '9'])


HARNESS_PS1 = r"""
#include <cstdint>
#include <cstdio>
#define ALWAYS_INLINE inline
typedef int TickCount;
enum class MemoryAccessType { Read, Write };
enum class MemoryAccessSize { Byte, HalfWord, Word };
#define FIXUP_WORD_OFFSET(size, offset) ((size == MemoryAccessSize::Word) ? (offset) : ((offset) & ~3u))
#define FIXUP_WORD_READ_VALUE(size, offset, value) ((size == MemoryAccessSize::Word) ? (value) : ((value) >> (((offset)&3u) * 8)))
#define FIXUP_WORD_WRITE_VALUE(size, offset, value) ((size == MemoryAccessSize::Word) ? (value) : ((value) << (((offset)&3u) * 8)))
struct COMDELAY { static constexpr uint32_t WRITE_MASK = ~0u; };
struct MEMDELAY { static constexpr uint32_t WRITE_MASK = ~0u; };
enum : uint32_t { MEMCTRL_BASE = 0x1F801000 };
/* the registers and the seven words the rest of the range reaches, in one allocation */
static volatile uint32_t memory[16];
struct Regs { struct Nine { volatile uint32_t& operator[](uint32_t i) const { return memory[i]; } uint32_t size[9]; } regs; } m_MEMCTRL;
static void RecalculateMemoryTimings() {}
static TickCount DoInvalidAccess(MemoryAccessType t, MemoryAccessSize, uint32_t, uint32_t& v)
{ if (t == MemoryAccessType::Read) v = 0xFFFFFFFFu; return t == MemoryAccessType::Read ? 1 : 0; }
template<MemoryAccessType type, MemoryAccessSize size>
@BODY@
int main()
{
  for (int i = 0; i < 16; i++) memory[i] = 0xA5A50000u + i;
  int reads = 0, guard = 0, regs = 0;
  for (uint32_t o = 0x24; o < 0x40; o += 4) { uint32_t v = 0; DoMemoryControlAccess<MemoryAccessType::Read, MemoryAccessSize::Word>(o, v); reads += v != 0xFFFFFFFFu; }
  for (uint32_t o = 0; o < 0x40; o += 4) { uint32_t v = 0x1234; DoMemoryControlAccess<MemoryAccessType::Write, MemoryAccessSize::Word>(o, v); }
  for (int i = 0; i < 9; i++) regs += memory[i] == 0x1234u;
  for (int i = 9; i < 16; i++) guard += memory[i] == 0xA5A50000u + i;
  printf("guard %d reads %d registers %d", guard, reads, regs);
}
"""


class Flycast(Core, unittest.TestCase):
    lib, script, patch, src = 'dclib', 'build_dc.ps1', 'dclib/patches/flycast-fixes.patch', 'flycast'

    def test_sizes_are_checked_before_the_copy(self):
        f = files(self.patch)
        self.assertEqual(sorted(f), ['core/hw/arm7/arm7_rec_arm64.cpp', 'core/hw/gdrom/gdromv3.cpp', 'core/hw/mem/addrspace.cpp', 'core/hw/pvr/ta_ctx.cpp', 'core/serialize.cpp'])
        drive = f['core/hw/gdrom/gdromv3.cpp']
        self.assertEqual(lines(drive, '-'), [])
        self.assertIn('+\t\tif (size > sizeof(cache))\n+\t\t\tthrow Deserializer::Exception("Invalid GD-ROM DMA buffer size");\n \t\tdeser.deserialize(&cache[0], size);', drive)
        self.assertIn('if (size > Capacity / sizeof(_data[0]) || index > size)', lines(drive, '+'))
        ta = f['core/hw/pvr/ta_ctx.cpp']
        self.assertLess(ta.index('+\tif (size > TA_DATA_SIZE)'), ta.index('+\t*pctx = tactx_Find(address, true);'))   # no context is made for a size that is refused

    def test_settings_are_written_only_when_all_three_are_right(self):
        part = files(self.patch)['core/serialize.cpp']
        self.assertEqual(sum(l.startswith('verify(config::') for l in lines(part, '-')), 3)
        added = lines(part, '+')
        self.assertFalse([l for l in added if l.startswith('verify(')])
        check = added.index('if (broadcast < 0 || broadcast > 4 || cable < 0 || cable > 3 || region < 0 || region > 3)')
        self.assertTrue(added[check + 1].startswith('throw Deserializer::Exception('))
        self.assertEqual(added[check + 2:], ['config::Broadcast.get() = broadcast;', 'config::Cable.get() = cable;', 'config::Region.get() = region;'])

    def test_logical_operations_keep_the_overflow_flag(self):
        part = files(self.patch)['core/hw/arm7/arm7_rec_arm64.cpp']
        added = lines(part, '+')
        self.assertEqual(added[0], 'if (set_carry_bit || logical_op_set_flags)')
        keep = added.index('Ldr(w3, arm_reg_operand(RN_PSR_FLAGS));')   # what loadFlags read, still there: storeFlags comes after the operation
        self.assertEqual([l.split(';')[0] for l in added[keep + 1:keep + 3]], ['Ubfx(w3, w3, 28, 1)', 'Bfi(x0, x3, 28, 1)'])
        self.assertIn('if (set_carry_bit)', added)   # the carry only where there is one to put in
        self.assertEqual(sum(l == '#ifdef STRICT_MODE' for l in lines(part, '-')), 4)

    def test_the_memory_table_goes_with_the_memory(self):
        part = files(self.patch)['core/hw/mem/addrspace.cpp']
        self.assertEqual(lines(part, '-'), [])
        self.assertLess(part.index(' \t\telan::RAM = nullptr;'), part.index('+\t\tmemset(memInfo_ptr, 0, sizeof(memInfo_ptr));'))


class Dolphin(unittest.TestCase):
    patch = 'gclib/dolphin-2609b-fixes.patch'

    def test_documented(self):
        for doc in (ANDROID / 'gclib/README.md', ANDROID.parent / 'NOTICE'):
            self.assertIn('dolphin-2609b-fixes.patch', read(doc))

    def test_not_a_number_on_both_paths(self):
        f = files(self.patch)
        name = 'Source/Core/Core/PowerPC/JitArm64/JitArm64_FloatingPoint.cpp'
        self.assertEqual(list(f), [name])
        self.assertEqual(lines(f[name], '-'), [])
        added = [l for l in lines(f[name], '+') if not l.startswith('//')]
        self.assertEqual(added, ['m_float_emit.FCMP(EncodeRegToSingle(VB));', 'm_float_emit.MOVI(32, EncodeRegToSingle(V0), 0x80, 24);',
                                 'm_float_emit.FCSEL(EncodeRegToSingle(VD), EncodeRegToSingle(V0), EncodeRegToSingle(VD), CC_VS);', 'const auto WB = gpr.GetScopedReg();',
                                 'm_float_emit.FCMP(EncodeRegToDouble(VB));', 'MOVI2R(WB, 0x80000000);', 'CSEL(WA, WB, WA, CC_VS);'])

    def test_applies_on_the_pinned_source(self):
        if not SRC:
            self.skipTest('NX_CORES_SRC not set')
        r = subprocess.run(['git', '-C', str(Path(SRC) / 'dolphin'), 'apply', '--check', str(ANDROID / self.patch)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


class Ppsspp(Core, unittest.TestCase):
    lib, script, patch, src = 'psplib', 'build_psp.ps1', 'psplib/patches/ppsspp-fixes.patch', 'ppsspp'

    def test_the_files_it_touches(self):
        self.assertEqual(sorted(files(self.patch)), ['Core/HLE/ReplaceTables.cpp', 'Core/HLE/sceKernelInterrupt.cpp', 'Core/HLE/sceKernelMbx.cpp', 'Core/HLE/sceKernelMemory.cpp',
                                                     'Core/HLE/sceKernelModule.cpp', 'Core/MIPS/MIPSAnalyst.cpp', 'ext/jpge/jpgd.cpp'])

    def test_checks_come_before_the_use(self):
        f = files(self.patch)
        jpeg = f['ext/jpge/jpgd.cpp']
        self.assertLess(jpeg.index('+\t\t\t\t\tif (m_blocks_per_mcu >= JPGD_MAX_BLOCKS_PER_MCU)'), jpeg.index('m_mcu_org[m_blocks_per_mcu++]'))
        vpl = f['Core/HLE/sceKernelMemory.cpp']
        self.assertLess(vpl.index('+\t\tif (!b.IsValid())'), vpl.index('b->sizeInBlocks > allocBlocks'))
        self.assertLess(vpl.index('+\t\t\tif (splitOffset > 0xFFFFFFFF - b.ptr'), vpl.index('SplitBlock(b, allocBlocks)'))
        irq = f['Core/HLE/sceKernelInterrupt.cpp']
        self.assertLess(irq.index('+\tif (pendingInterrupts.empty())'), irq.index('pendingInterrupts.front()'))
        mod = f['Core/HLE/sceKernelModule.cpp']
        self.assertEqual(sum('GetPointerOrException(' in l for l in lines(mod, '-')), 3)
        self.assertEqual(sum(re.match(r'if \(!Memory::IsValidRange\(\w+, sizeof\(SceKernelLMOption\)\)\)', l) is not None for l in lines(mod, '+')), 3)

    def test_each_hook_has_its_function(self):
        f = files(self.patch)
        hooks = re.findall(r'^\+\t\{ "(gow_anim_\w+)", &Hook_', f['Core/HLE/ReplaceTables.cpp'], re.M)
        self.assertEqual(hooks, ['gow_anim_update', 'gow_anim_sample', 'gow_anim_sample_2'])
        self.assertEqual(re.findall(r'^\+\t\{ 0x[0-9a-f]{16}, \d+, "(\w+)"', f['Core/MIPS/MIPSAnalyst.cpp'], re.M), hooks)

    def test_no_save_state_changes(self):
        for name, part in files(self.patch).items():
            self.assertFalse([l for l in lines(part, '+') + lines(part, '-') if re.search(r'\bDo\(p|DoState|p\.Section', l)], name)

class MelonDs(Core, unittest.TestCase):
    lib, script, patch, src = 'ndslib', 'build_nds.ps1', 'ndslib/patches/melonds-fixes.patch', 'melonds-src'

    def test_two_lines(self):
        f = files(self.patch)
        self.assertEqual(list(f), ['src/NDS.cpp'])
        self.assertEqual(lines(f['src/NDS.cpp'], '-'), ['u32 prod = 0;', 'prod = (res << 1) + 1;'])
        self.assertEqual(lines(f['src/NDS.cpp'], '+'), ['u64 prod = 0;', 'prod = ((u64)res << 1) + 1;'])

    def test_roots(self):
        """The function itself against the exact root, over small numbers, every power of two and the largest"""
        def run(fixed):
            return self.run_cpp(HARNESS_DS.replace('@BODY@', self.function('src/NDS.cpp', 'void NDS::SqrtDone(', fixed)))
        self.assertEqual(run(True), ['wrong32', '0', 'wrong64', '0'])
        before = run(False)
        self.assertEqual(before[:3], ['wrong32', '0', 'wrong64'])
        self.assertGreater(int(before[3]), 0)


HARNESS_DS = r"""
#include <cstdint>
#include <cstdio>
#include <cstring>
typedef uint32_t u32; typedef uint64_t u64;
struct NDS { u32 SqrtCnt; alignas(8) u32 SqrtVal[2]; u32 SqrtRes; void SqrtDone(u32); };
@BODY@
static int wrong(NDS& n, u64 v, u32 mode)
{
    memcpy(n.SqrtVal, &v, 8); n.SqrtCnt = 0x8000 | mode; n.SqrtDone(0);
    u64 x = mode ? v : (u32)v, r = n.SqrtRes;
    bool ok = r * r <= x && (r == 0xFFFFFFFFu || (r + 1) * (r + 1) > x);
    return !ok || (n.SqrtCnt & 0x8000);
}
int main()
{
    static NDS n; int a = 0, b = 0;
    for (int i = 0; i < 64; i++) for (int d = -3; d <= 3; d++) { u64 v = (1ull << i) + d; a += wrong(n, v, 0); b += wrong(n, v, 1); }
    for (u64 v = 0; v < 5000; v++) { a += wrong(n, v, 0); b += wrong(n, v, 1) + wrong(n, ~v, 1); }
    printf("wrong32 %d wrong64 %d", a, b);
}
"""

if __name__ == '__main__':
    unittest.main()
