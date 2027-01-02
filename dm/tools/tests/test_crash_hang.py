"""A crash report that hangs ends with the process after its 15 seconds, not never (crash.c crash_gate). The time limit's SIGALRM goes to the process, and the kernel gives it to the main
thread, not to the thread whose report hangs: the gate took it for a second crash and parked the main thread, so the game stayed frozen. The real crash.c of each engine runs for arm64 (qemu) with
a report that never returns; the 15 seconds are one here."""
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
ENGINES = {'s1': 'dm', 's2': 's2/dm'}
ARM = platform.machine() == 'aarch64'
CC = 'cc' if ARM else 'aarch64-linux-gnu-gcc'

FIX = r'''
#include "dm.h"
#include <signal.h>
#include <unistd.h>
#include <pthread.h>
#include <stdlib.h>
#include <sys/time.h>
void crash_install(void); void crash_thread_init(void); void crash_set_dump_hook(void (*fn)(void));
module_t *g_mod; int g_nmod; module_t *module_of(const void *p) { (void)p; return 0; }
uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
uint64_t plat_uc_esr(ucontext_t *uc) { (void)uc; return 0; }
int plat_mem_read(uint64_t a, void *o, size_t n) { (void)a; (void)o; (void)n; return -1; }
unsigned test_alarm(unsigned s) {   // crash.c's alarm(): its seconds are told, and one passes
    fprintf(stderr, "ALARM %u\n", s);
    struct itimerval v = {.it_value = {1, 0}}; setitimer(ITIMER_REAL, &v, 0); return 0;
}
static void say(const char *s) { if (write(2, s, strlen(s)) < 0) {} }
static void hangs(void) { say("HANGS\n"); for (;;) pause(); }
static void dumped(void) { say("THREADS\n"); }
static void *crashes(void *a) { crash_thread_init(); *(volatile int *)8 = 1; return a; }
int main(int n, char **v) {   // <hang, whole> <main, other: the thread that crashes>
    (void)n; crash_install(); crash_set_dump_hook(!strcmp(v[1], "hang") ? hangs : dumped);
    if (!strcmp(v[2], "main")) { crashes(0); return 9; }
    pthread_t t; pthread_create(&t, 0, crashes, 0);
    for (;;) pause();
}
'''


@unittest.skipUnless(sys.platform.startswith('linux') and shutil.which(CC) and (ARM or shutil.which('qemu-aarch64')), 'Linux with an arm64 C compiler and qemu-aarch64')
class Hang(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        (d / 'game_profile.h').write_text('#define DM_GAME_PROGRAM_ID 1ull\n', encoding='utf-8')   # dm.h's dm_sdk_module reads it
        names = ('Elf64_Sym', 'Elf64_Dyn', 'Elf64_Rela')   # dm.h has its own (as in test_crash_gpu_state.py)
        (d / 'elf.h').write_text(''.join(f'#define {n} sys_{n}\n' for n in names) + '#include_next <elf.h>\n' + ''.join(f'#undef {n}\n' for n in names), encoding='utf-8')
        (d / 'main.c').write_text(FIX, encoding='utf-8')
        for name, base in ENGINES.items():
            r = subprocess.run([CC, '-std=gnu11', '-O1', '-g', '-D_GNU_SOURCE', '-D__ANDROID__', '-w', '-Dalarm=test_alarm', '-I' + str(ROOT / base / 'host'), '-I' + str(d), str(d / 'main.c'),
                                str(ROOT / base / 'host/crash.c'), '-o', str(d / name), '-lpthread', '-ldl'], capture_output=True, text=True)
            assert not r.returncode, r.stderr[-6000:]

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def run_it(self, name, *a):
        exe = str(Path(self.tmp.name) / name)
        try:
            r = subprocess.run([exe, *a] if ARM else ['qemu-aarch64', '-L', '/usr/aarch64-linux-gnu', exe, *a], capture_output=True, text=True, errors='replace', timeout=20)
        except subprocess.TimeoutExpired as e:
            self.fail(f'{name}: the process was still there after 20 s: {(e.stderr or b"")[-300:]!r}')
        self.assertIn('ALARM 15\n', r.stderr)
        return r

    def test_a_report_that_hangs_ends(self):
        for name in ENGINES:
            for thread in ('other', 'main'):
                with self.subTest(name, thread=thread):
                    r = self.run_it(name, 'hang', thread)
                    self.assertIn('HANGS\n', r.stderr)
                    self.assertEqual(r.returncode, 128 + 14)   # SIGALRM

    def test_a_report_that_does_not_hang_is_whole_and_keeps_its_signal(self):
        for name in ENGINES:
            for thread in ('other', 'main'):
                with self.subTest(name, thread=thread):
                    r = self.run_it(name, 'whole', thread)
                    self.assertEqual(r.stderr.count('THREADS\n'), 1)
                    self.assertIn('[dm] CRASH sig=11', r.stderr)
                    self.assertNotEqual(r.returncode, 128 + 14)


if __name__ == '__main__':
    unittest.main()
