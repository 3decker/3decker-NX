"""An abort's report names the pipelines being made and the last counts of the memory maps (report #3457: std::bad_alloc in the driver's compiler, and nothing said of which shader).
It runs in the signal handler while the aborting thread may hold the allocator's lock, so what it may call is checked too."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import hostcc  # the POSIX calls a Windows C library lacks

DM = Path(__file__).resolve().parents[2]


def block(s, start, end='\n}\n'):
    i = s.index(start)
    return s[i:s.index(end, i) + len(end)]


class AbortNote(unittest.TestCase):
    @unittest.skipUnless(shutil.which('clang'), 'no clang')
    def test_the_lines_and_that_they_come_once(self):
        crash = (DM / 'host/crash.c').read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'note.inc').write_text(block(crash, 'static void (*_Atomic g_abort_note)(void);'), encoding='utf-8')
            exe = Path(tmp) / 'note.exe'
            r = hostcc.run(['clang', '-O1', '-g', '-Wall', '-Werror', '-fsanitize=address,undefined', '-I', tmp, '-DCRASH_NOTE="note.inc"', '-o', str(exe),
                            str(DM / 'host/tests/t_android_abortnote.c')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_nothing_that_allocates_or_locks(self):
        pso = (DM / 'gfx/vk_android/vka_pso.c').read_text(encoding='utf-8')
        head = (DM / 'gfx/vk_android/vka_abortnote.h').read_text(encoding='utf-8')
        mem = (DM / 'gfx/vk_android/vka_mem.c').read_text(encoding='utf-8')
        code = block(pso, 'static void abort_out(') + block(pso, 'static void abort_note(void) {') + head[head.index('static inline'):] + block(mem, 'int vka_maps_last(', '}')
        code = re.sub(r'"(?:\\.|[^"\\])*"', '""', re.sub(r'//[^\n]*', '', code))
        calls = set(re.findall(r'\b([a-z_]\w*)\s*\(', code)) - {'if', 'for', 'while', 'sizeof', 'void', 'out'}
        own = {c for c in calls if c.startswith(('vkan_', 'abort_'))} | {'vka_maps_last'}
        self.assertEqual(calls - own, {'atomic_load', 'write', 'gettid', 'now_ns'})
        self.assertNotRegex(code, r'\b(?:float|double)\b')

    def test_where_it_is_said(self):
        crash = (DM / 'host/crash.c').read_text(encoding='utf-8')
        on = crash[crash.index('static void on_crash('):]
        self.assertLess(on.index('"[dm] CRASH sig=%d"'), on.rindex('crash_abort_note(sig)'))   # after the line a report keeps the rest from
        self.assertLess(on.rindex('crash_abort_note(sig)'), on.index('plat_mem_read(a, w'))    # before what can fault again
        self.assertIn('crash_set_abort_note(abort_note)', (DM / 'gfx/vk_android/vka_pso.c').read_text(encoding='utf-8'))


if __name__ == '__main__': unittest.main()
