"""The host's own arm64 code around a guest thread, run under unicorn: dm/host/entry.S (as the Android build converts it) and the gate part of dm/host/hle.c.
 - a new guest thread finds 0 in every register but the argument (x0) and its stack, as Horizon's kernel leaves them
 - mrs xN, cntpct_el0 / cntvct_el0 gives the counter in xN for every N, also x18 (a thread slot here), x29 and x30 (which the gate block itself pushes and pops)
Needs unicorn and an NDK (ANDROID_NDK_HOME, or the newest of ANDROID_HOME)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import unicorn as uc
    from unicorn import arm64_const as arm
except ImportError:
    uc = None

REPO = Path(__file__).resolve().parents[3]
HOST = REPO / 'dm/host'
BASE, STACK, HOST_STACK, TP, SLOTS = 0x10000000, 0x20000000, 0x30000000, 0x40000000, 0x40001000
TICKS, DONE = 0x123456789AB, BASE + 0x8
READ = range(31)


def ndk():
    found = [Path(os.environ[k]) for k in ('ANDROID_NDK_HOME', 'ANDROID_NDK_ROOT') if os.environ.get(k)]
    sdks = [os.environ.get('ANDROID_HOME'), os.environ.get('ANDROID_SDK_ROOT'), Path.home() / 'AppData/Local/Android/Sdk', Path.home() / 'Android/Sdk', Path.home() / 'Library/Android/sdk']
    for s in sdks:
        if s and (Path(s) / 'ndk').is_dir(): found += sorted((Path(s) / 'ndk').iterdir(), reverse=True)
    for n in found:
        for b in (n / 'toolchains/llvm/prebuilt').glob('*/bin'):
            if list(b.glob('clang.exe')) or list(b.glob('clang')): return b
    return None


BIN = ndk()

# What the gate part of hle.c takes from the rest of the host
SHIM = r'''
#include <stdint.h>
#include <stddef.h>
typedef struct { void *slot18, *slottls, *slottlr, *slotgate; } plat_slots_t;
static inline plat_slots_t *plat_slots(void) { void **tp; __asm__ volatile("mrs %%0, tpidr_el0" : "=r"(tp)); return (plat_slots_t *)tp[2]; }
#define dm_slot_set(s, v) (plat_slots()->slot##s = (void *)(v), 0)
#define dm_slot_get(s) (plat_slots()->slot##s)
static const char *dm_main_build(void) { return ""; }
#define OBS_MAX 256
static struct { const char *name; void *base; size_t size; } g_mod[1]; static int g_nmod;
#define die(...) __builtin_trap()
int strcmp(const char *a, const char *b) { while (*a && *a == *b) a++, b++; return (unsigned char)*a - (unsigned char)*b; }
void *memcpy(void *d, const void *s, size_t n) { for (size_t i = 0; i < n; i++) ((volatile char *)d)[i] = ((const char *)s)[i]; return d; }
void *memset(void *d, int c, size_t n) { for (size_t i = 0; i < n; i++) ((volatile char *)d)[i] = (char)c; return d; }
uint64_t guest_ticks(void) { return %#xull; }
void guest_clock_read_wait(void) {}
void thr_svc_enter(uint64_t *r, uint64_t o) { __builtin_trap(); }
void thr_svc_leave(void) { __builtin_trap(); }
void dm_spin_wait(uint64_t a, uint64_t b) { __builtin_trap(); }
void unimpl_c(void) { __builtin_trap(); }
void dm_gate_nested(void) { __builtin_trap(); }
void dm_thread_returned(void) { __builtin_trap(); }
void dm_spawn_body(void) { __builtin_trap(); }
%s
uint64_t svc_dispatch(int n, uint64_t *r, uint64_t o) { __builtin_trap(); }
extern uint64_t dm_gate_top[];
extern const uint8_t dm_gate_stubs[];
'''


def gate_part():
    text = (HOST / 'hle.c').read_text(encoding='utf-8')
    a = text.index('enum { G_SVC,'); b = text.index('\nuint64_t gate_dispatch('); b = text.index('\n}\n', b) + 3
    part = text[a:b]
    # 3DECKER-NX: the count of the threads that only read the clock needs the rest of the host (t_clock_poll tests it): none here
    a = part.index('// 3DECKER-NX begin: the threads that only read the clock'); b = part.index('// 3DECKER-NX end', a)
    return part[:a] + '#define clock_poll(g, regs, t) (void)0\n#define clock_poll_svc() (void)0\n' + part[b:]


@unittest.skipUnless(uc and BIN, 'needs unicorn and an Android NDK')
class ThreadEntryAndGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.tmp.cleanup)
        d = Path(cls.tmp.name)
        subprocess.run([sys.executable, str(REPO / 'android/host/macho_asm_to_elf.py'), str(HOST / 'entry.S'), str(d / 'entry.S')], check=True)
        (d / 'gate.c').write_text(SHIM % (TICKS, gate_part()), encoding='utf-8')
        # the gate block as patch_nso.py writes it (site_gate), without its load of the gate's address: x30 has it already
        (d / 'site.S').write_text('.text\n.globl site\nsite:\n  blr x30\n.globl site_ret\nsite_ret:\n  ldp x29, x30, [sp], #16\n.globl site_end\nsite_end:\n  nop\n', encoding='utf-8')
        (d / 'link.ld').write_text('SECTIONS { . = %#x; .text : { *(.text*) } .rodata : { *(.rodata*) } . = ALIGN(4096); .data : { *(.data*) *(.got*) *(.bss*) } }' % (BASE + 0x1000), encoding='utf-8')
        out = d / 'host.elf'
        subprocess.run([str(BIN / 'clang'), '--target=aarch64-linux-android28', '-O2', '-w', '-ffreestanding', '-fno-pic', '-fno-stack-protector', '-nostdlib', '-static', '-Wl,--build-id=none', '-Wl,-e,0',
                        '-Wl,-T,' + str(d / 'link.ld'), str(d / 'gate.c'), str(d / 'entry.S'), str(d / 'site.S'), '-o', str(out)], check=True)
        names = subprocess.run([str(BIN / 'llvm-nm'), str(out)], check=True, capture_output=True, text=True).stdout
        cls.sym = {p[2]: int(p[0], 16) for p in (l.split() for l in names.splitlines()) if len(p) == 3}
        subprocess.run([str(BIN / 'llvm-objcopy'), '-O', 'binary', '--set-section-flags', '.data=alloc,load,contents', str(out), str(d / 'host.bin')], check=True)
        cls.image = (d / 'host.bin').read_bytes()

    def machine(self):
        m = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM)
        m.mem_map(BASE, 0x400000); m.mem_write(BASE + 0x1000, self.image)
        for a in (STACK, HOST_STACK): m.mem_map(a, 0x200000)
        m.mem_map(TP, 0x2000); m.mem_write(TP + 0x10, SLOTS.to_bytes(8, 'little'))
        m.reg_write(arm.UC_ARM64_REG_CPACR_EL1, 3 << 20); m.reg_write(arm.UC_ARM64_REG_TPIDR_EL0, TP)
        m.reg_write(arm.UC_ARM64_REG_SP, HOST_STACK + 0x100000)
        return m

    @staticmethod
    def x(n): return (arm.UC_ARM64_REG_X29, arm.UC_ARM64_REG_X30)[n - 29] if n > 28 else arm.UC_ARM64_REG_X0 + n

    def test_a_thread_starts_with_clear_registers(self):
        m = self.machine(); top = STACK + 0x100000
        for n in range(3, 31): m.reg_write(self.x(n), 0xBAD0 + n)
        for n in range(32): m.reg_write(arm.UC_ARM64_REG_Q0 + n, 0xBAD << 64 | n + 1)
        for n, v in enumerate((DONE, 0x77, top)): m.reg_write(self.x(n), v)
        m.emu_start(self.sym['dm_thread_enter'], DONE, count=1000)
        self.assertEqual(m.reg_read(arm.UC_ARM64_REG_PC), DONE)
        self.assertEqual((m.reg_read(self.x(0)), m.reg_read(arm.UC_ARM64_REG_SP), m.reg_read(self.x(18))), (0x77, top, 0xBAD0 + 18))   # x18 is the host's
        # x16 is the way in and x30 the report of an entry that returns
        self.assertEqual({n: m.reg_read(self.x(n)) for n in range(1, 30) if n not in (16, 18) and m.reg_read(self.x(n))}, {})
        self.assertEqual({n: m.reg_read(arm.UC_ARM64_REG_Q0 + n) for n in range(32) if m.reg_read(arm.UC_ARM64_REG_Q0 + n)}, {})

    def read(self, kind, n):
        """mrs xn, <kind>_el0 through the gate -> the guest's x0..x30 after it (x18: its slot), and sp"""
        m = self.machine(); y = self.sym
        m.mem_write(HOST_STACK, kind.encode() + b'\0')
        for k, v in enumerate((y['site_ret'], HOST_STACK, n, 0)): m.reg_write(self.x(k), v)
        m.reg_write(self.x(30), DONE)
        m.emu_start(y['gate_register'], DONE, count=10000)
        m.mem_write(y['dm_gate_top'], (HOST_STACK + 0x180000).to_bytes(8, 'little'))
        sp = STACK + 0x100000 - 16
        for k in range(29): m.reg_write(self.x(k), 0x1000 + k)
        m.mem_write(SLOTS, (0x1000 + 18).to_bytes(8, 'little'))
        m.mem_write(sp, (0x1000 + 29).to_bytes(8, 'little') + (0x1000 + 30).to_bytes(8, 'little'))   # the block's stp x29, x30, [sp, #-16]!
        m.reg_write(arm.UC_ARM64_REG_SP, sp); m.reg_write(self.x(30), y['dm_gate_stubs'])
        m.emu_start(y['site'], y['site_end'], count=10000)
        self.assertEqual(m.reg_read(arm.UC_ARM64_REG_PC), y['site_end'], f'{kind} x{n}: the gate did not come back')
        got = [m.reg_read(self.x(k)) for k in range(31)]; got[18] = int.from_bytes(m.mem_read(SLOTS, 8), 'little')
        return got, m.reg_read(arm.UC_ARM64_REG_SP) - sp

    def test_the_counter_arrives_in_any_register(self):
        for kind in ('cntpct', 'cntvct'):
            for n in READ:
                with self.subTest(f'{kind} x{n}'):
                    try: got = self.read(kind, n)
                    except uc.UcError as e: self.fail(f'the gate jumped away: {e}')
                    self.assertEqual(got, ([TICKS if k == n else 0x1000 + k for k in range(31)], 16))


if __name__ == '__main__': unittest.main()
