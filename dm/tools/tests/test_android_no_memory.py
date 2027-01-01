"""3DECKER-NX: a crash's registers, its stack and any other words of the game's memory do not go in a report (Feedback.NoMemory): places in modules and kinds go, and a register's number up to
0xffff. With made-up names in every place where dm/host/crash.c and hle_thread.c (Switch 1 and 2) write memory, as text of 8 and of 16 bits."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import javarun

REPO = Path(__file__).resolve().parents[3]
J = REPO / 'android/app/src/main/java/dev/nxnative/android'
T = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android'
NAMES = ('XuqVozekiw', 'KovJazquez', 'zuwox@qvuk')


def words(name, enc, size):
    b = name.encode(enc); b += b'\0' * (-len(b) % size)
    return [int.from_bytes(b[i:i + size], 'little') for i in range(0, len(b), size)]


def log(name, enc, size):
    w = words(name, enc, size) * 30; h = lambda i: '%#x' % w[i] if w[i] else '0'
    regs = [h(i) for i in range(29)]; raw = lambda a, n, d: ' '.join(f'%0{d}x' % v for v in w[a:a + n])
    return '\n'.join(['[nxlaunch] build 1',
        f'[dm] CRASH sig=11 addr={h(0)} pc={h(1)} lr=main+0x2f0 sp={h(0)}',
        ' '.join(f'x{i}={regs[i]}' for i in range(6)), ' '.join(f'x{i}={regs[i]}' for i in range(6, 12)), ' '.join(f'x{i}={regs[i]}' for i in range(12, 29)),
        f'[dm] fault: no address from the system: esr 0x92000046, instruction {w[0]:08x}, its address register holds {h(0)}', f'[dm] fault maps: > {h(0)} is in no mapping',
        '[dm] fault maps:   7b12340000-7b12380000 rw-p 00000000 fd:05 123456   [anon:dalvik-main space]',
        f'[dm] x3 text: "Assertion failed: the profile of {name} is corrupt"', '[dm] *x3: ' + ' '.join(h(i) for i in range(6)), '[dm] *x4: main+0x77 ' + ' '.join(h(i) for i in range(5)),
        f'[dm] null write, object {h(0)} (stack+8*5): vtable=main+0x66 ' + ' '.join(f'+{k * 8:#x}={h(k)}' for k in range(5, 10)) + f' +0xe0={h(0)} +0xe8={h(1)}',
        f'[dm] bt: main+0x1a0 {h(0)} (libnxhost.so+0x77) {h(1)}', f'[dm] null from: x8 was read at main+0x3e0 from [x19+0x30], x19={h(0)}',
        f'[dm] fp={h(0)}  0x100 bytes below sp:', '[dm]   ' + ' '.join('%x' % v for v in w[:4]), '[dm]   ? ' + ' '.join('%x' % v for v in w[4:7]),
        f'[dm] stack scan sp={h(0)}: [+16]main+0x12 [-8]sdk+0x99',
        f'[dm] file read: x5 is in Mobj.bfres, 0x12000 bytes at +0x40 read into {h(0)}; the file: whole on the phone (its SHA-256 matches); its first bytes {h(0)} {h(1)}, in memory: as read',
        f"[dm] thread 0x11050 'GameThread' priority 44 core 1 mask 0x7 CPU 12.34s svc 12 created at tick 12 (3.0 s ago) waits:cond addr={h(0)} lock word {h(1)} condvar key {h(0)}={h(1)} wait #5 last svc 0x1a lr=sdk+0x33",
        f'[dm]   0x11050 waited-for object, 64 bytes from {h(0)}: ' + raw(0, 8, 8 if size < 8 else 16), f'[dm]   0x11050 registers pc=main+0x10 ' + ' '.join(f'x{i}={regs[i]}' for i in range(19, 29)),
        f'[dm]   0x11050 x19 → 128 bytes from {h(0)} (first 8 bytes = main+0x44): ' + raw(0, 8, 8 if size < 8 else 16), '[dm]   0x11050 stack sp+0x000: ' + raw(0, 8, 16),
        '[dm]   0x11050 guest stack: [16]main+0x22 | ' + ' '.join(f'x{i}={regs[i]}' for i in range(19, 29)), f'[dm]   0x11050 history (age, svc(x0, x1) = result; of 9): | -0.100s 0x1a({h(0)}, {h(1)}) = {h(2)} ended by 0x11052',
        f'[dm]   0x11050 a32: last svc from main+0x33; stack main+0x5; thread object [0x10]main+0x5 [0x20]"{name}"', f'[dm] a32: svc 0x1a({h(0)}, {h(1)}) = 0x0', f"[dm] host thread 0x1234: 'binder:1' libc.so+0x5566 {h(0)}",
        '[dm] audren: ' + ' '.join('%02x' % c for c in name.encode(enc)), f'[dm] [vk] qtrace -5 ms: pool table slot 5 now holds view {h(0)} instead of {h(1)}', f'signal 11 (SIGSEGV), code 1, fault addr {h(0)}; #00 pc 00000000001234ab libnxhost.so (foo+12)', '']).replace('fault addr 0;', 'fault addr 0x0;')


def readable(line):
    """The texts of a line's numbers: each one alone, and all of them one after another, as bytes and as 16-bit characters"""
    line = re.sub(r'[\w.]+\+0x[0-9a-f]+|\b(?:libc|0x92000046|00000000001234ab)\b', '', line); out = [line]
    v = [int(x, 16) for x in re.findall(r'(?<![\w#])(?:0x)?([0-9a-f]{1,16})(?![\w.])', line)]
    for size in (1, 2, 4, 8):
        b = b''.join((x & (1 << 8 * size) - 1).to_bytes(size, 'little') for x in v); out += [b.decode('latin-1'), b.replace(b'\0', b'').decode('latin-1'), b.decode('utf-16le', 'replace')]
    return out


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class NoMemory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='nomem_'))
        javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(cls.tmp / 'c')] + [str(J / f'{n}.java') for n in ('Feedback', 'GpuStop', 'ExitNotice', 'NewLines', 'SendOnce', 'Unsent')] + [str(T / 'NoMemoryJvmTest.java')], check=True)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_on(self, text):
        d = Path(tempfile.mkdtemp(dir=self.tmp)); (d / 'run.log').write_bytes(text.encode('utf-8'))
        javarun.run(['java', '-Dfile.encoding=UTF-8', '-cp', str(self.tmp / 'c'), 'dev.nxnative.android.NoMemoryJvmTest', str(d / 'run.log'), str(d)], check=True)
        return {n: (d / n).read_text(encoding='utf-8') for n in ('excerpt', 'again', 'picked', 'report', 'share', 'unsent')}

    def test_made_up_names_do_not_go(self):
        for name in NAMES:
            for enc, size in (('latin-1', 8), ('latin-1', 4), ('utf-16le', 8), ('utf-16le', 4)):
                with self.subTest(name=name, enc=enc, size=size):
                    r = self.run_on(log(name, enc, size))
                    for where in ('excerpt', 'picked', 'report', 'unsent'):
                        for l in r[where].split('\n'):
                            for t in readable(l):
                                for i in range(len(name) - 2): self.assertNotIn(name[i:i + 3], t, f'{where}: {l}')
                    self.assertEqual(r['excerpt'], r['again'])

    def test_small_pieces_go_in_registers_alone(self):
        """A letter or two in each word: a register says it (agreed: small values have found causes), and no line of the stack or of an object does"""
        for enc, size in (('latin-1', 1), ('latin-1', 2), ('utf-16le', 2)):
            for l in self.run_on(log('XuqVozekiw', enc, size))['excerpt'].split('\n'):
                if re.search(r'\bx\d+=|CRASH|svc|lock word|x19=|a32: svc|host thread|qtrace|fault|bt:', l): continue
                for t in readable(l):
                    for i in range(8): self.assertNotIn('XuqVozekiw'[i:i + 3], t, l)

    def test_a_32_bit_game(self):
        """A name of three letters, or one cut at its accent, in one 32-bit word of each line a32_host_app.c and a32_os.c write"""
        for raw in ('Zuq', 'Zu\u00e9', 'Qo\u00f1a', 'Zuqx'):
            v = int.from_bytes(raw.encode('utf-8')[:4], 'little'); h = '%#x' % v; stack = 'main+0x5 sdk+0x66'
            lines = [f'[dm] a32: guest r0-r3 {h} 0x5 0 {h} r4-r7 {h} {h} {h} {h} r8-r12 {h} {h} {h} {h} {h} sp {h} lr {h}', f'[dm] a32: {h} is the bridge address of memcpy', f'[dm] a32: guest stack from {h}: [sp+0x10] main+0x66',
                f'[dm] a32: Break({h}, {h}, {h}) from main+0x10; stack {stack}', f'[dm] a32: the fault (write {h}) is in the translation of main+0x1234 (guest {h})', f'[dm] a32:   nvnBufferMap({h}, {h}, {h}, {h})',
                f'[dm] a32: GetInfo({h}, 0xffff8001, {h}) = 0, {h}:{h}', f'[dm] a32: svc 0x1a({h}, {h}, {h}, {h}) = 0xe401', f'[dm] UNIMPL nvnFoo (r0={h} r1={h} r2={h})', f'[dm] UNIMPL nvnFoo (x0={h} x1={h} x2={h})',
                f'[dm]   lock word {h} as nn::os::MutexType {h}: state {h} level {h} nest 1 owner {h} word {h}', f'[dm]     LockMutex a by {h} -0.000001s nest 1 owner {h} word {h} waited 0.000 ms from main+0x5', f'[dm]   mutex {h}: not in the trace (0 events lost to a full table)',
                f'[dm] lock {h} not lent: its owner 0x19052 has only yielded, but it is no nn::os::Mutex (state 0x1, count {v}, owner {h}) (DM_LOCK_LEND)', f'[dm] invalid handle {h} (wanted type 3): svc 0x1a from main+0x10, thread 0x11050', f'[dm] event SVC 0x12 invalid handle {h}',
                f"[dm] a32: a game thread (entry {h}) stopped at a fault at main+0x10, lr main+0x20, r0-r3 {h} {h} {h} {h}", f'[dm] a32: stopped at a fault during main at {h} (main+0x10), lr {h}, exit arg {h}', f'    lr  {v:016x}  sp  {v:016x}  pc  {v:016x}  pst {v:016x}']
            r = self.run_on('\n'.join(['[nxlaunch] build 1'] + lines) + '\n')
            for where in ('excerpt', 'picked', 'report', 'unsent'): self.assertNotRegex(r[where], f'(?i)0*{v:x}', where)
            self.assertEqual(r['excerpt'], r['again'])
            self.assertIn('[dm] a32: guest r0-r3 %s 0x5 0 ' % ('low' if v < 1 << 24 else 'other'), r['excerpt']); self.assertIn('the translation of main+0x1234 (guest ', r['excerpt'])
            self.assertIn('from main+0x10; stack ' + stack, r['excerpt']); self.assertIn(', 0xffff8001, ', r['excerpt']); self.assertIn('its owner 0x19052 has', r['report']); self.assertIn('thread 0x11050', r['excerpt'])
            self.assertNotIn(str(v), r['report'])

    def test_unreal_says_where_and_not_what(self):
        x = self.run_on("""[nxlaunch] build 1
[dm] the game's fatal error: LowLevelFatalError [File:D:/build/Engine/Source/AsyncLoading.cpp] [Line: 3121] The save of Xuqvozek Kovja is corrupt
[dm] the game's fatal error: Assertion failed: Profile->Name == TEXT("Xuqvozek") [File:Unknown] [Line: 77]
[dm] the game's fatal error: Fatal error: [File:Xuqvozek Kovja] hello Xuqvozek
""")
        for where in ('excerpt', 'picked', 'report', 'unsent'): self.assertNotRegex(x[where], 'Xuq|Kovja|hello')
        self.assertEqual(x['excerpt'], x['again'])
        self.assertEqual(x['excerpt'].strip().split('\n')[1:], ["[dm] the game's fatal error: LowLevelFatalError [File:AsyncLoading.cpp] [Line: 3121] corrupt", "[dm] the game's fatal error: [File:Unknown] [Line: 77] assert, fail", "[dm] the game's fatal error: fatal, error"])

    def test_what_finds_causes_stays(self):
        x = self.run_on("""[nxlaunch] build 1
[dm] CRASH sig=11 addr=0xffffe0 pc=main+0x7fe86c lr=sdk+0x62a78 sp=0x7b12345678
x0=0 x1=0xffffffffffffffff x2=0xfffffa00 x3=0x1000000 x4=0xd44b0 x19=0x5
[dm] bt: main+0x7fe86c sdk+0x10 0x7b00001234 (libnxhost.so+0x1234)
[dm] *x19: main+0x1000 0x5 0 0x7100002000
[dm] stack scan sp=0x7b12345678: [+16]main+0x12 [-8]sdk+0x99
[dm] fault maps:   7b12340000-7b12380000 rw-p 00000000 fd:05 123456   [anon:dalvik-main space]
[dm] thread 0x11050 'GameThread' priority 44 core 1 waits:mutex addr=0x7100002000 owner 0x19052 last svc 0x1a lr=sdk+0x33
[dm] [RED] vk: shader 616e615365637265 (program stage 1) is not in the shader library
[dm] [RED] StandardAllocator 0x5984000 refused 0x301000 (alignment 0x1000): the game gets null
""")['excerpt'].split('\n')
        self.assertEqual(x[1:], ['[dm] CRASH sig=11 addr=0xffffe0 pc=main+0x7fe86c lr=sdk+0x62a78 sp=data', 'x0=0 x1=0xffffffffffffffff x2=0xfffffa00 x3=0x1000000 x4=low x19=0x5', '[dm] bt: main+0x7fe86c sdk+0x10 code (libnxhost.so+0x1234)',
            '[dm] *x19: main+0x1000 small null data', '[dm] stack scan sp=data: [+16]main+0x12 [-8]sdk+0x99', '[dm] fault maps: 256 KiB rw-p [anon:dalvik-main space]',
            "[dm] thread 0x11050 'GameThread' priority 44 core 1 waits:mutex addr=data owner 0x19052 last svc 0x1a lr=sdk+0x33", '[dm] [RED] vk: shader 616e615365637265 (program stage 1) is not in the shader library',
            '[dm] [RED] StandardAllocator 0x5984000 refused 0x301000 (alignment 0x1000): the game gets null'])

    def test_share_log_is_as_it_was(self):
        """Share log's copy is not changed by this (it still has the numbers)"""
        self.assertIn('x0=' + '%#x' % words('XuqVozekiw', 'latin-1', 8)[0], self.run_on(log('XuqVozekiw', 'latin-1', 8))['share'])


if __name__ == '__main__': unittest.main()
