"""The shader parts cache and its stamp when a save goes wrong (vka_pso.c pc_write_parts, both graphics trees), after Peanuts Native df720221: a write, a sync, a close or a
rename that fails, or a stop before any step, leaves the old pair, the new pair, or a cache without a stamp. Never an old stamp on new data, and no temporary file."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HEAD = r'''
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "posix_on_windows.h"
static int step, fail_at, stop_at;
static int bad(void) { ++step; if (step == stop_at) _exit(9); if (step == fail_at) { errno = EIO; return 1; } return 0; }
static FILE *t_open(const char *p, const char *m) { return bad() ? NULL : fopen(p, m); }
static size_t t_write(const void *d, size_t s, size_t n, FILE *f) { return fwrite(d, s, bad() ? n - 1 : n, f); }
static int t_sync(int fd) { return bad() ? -1 : fsync(fd); }
static int t_close(FILE *f) { int r = fclose(f); return bad() ? EOF : r; }
static int t_rename(const char *a, const char *b) { return bad() ? -1 : rename(a, b); }
#undef fopen
#undef fsync
#undef rename
#define fopen t_open
#define fwrite t_write
#define fsync t_sync
#define fclose t_close
#define rename t_rename
#include "vka_pcwrite.h"   // (a paced save, argument 5: the same steps, its pieces written by the same fwrite)
static vka_pcw_pace pace = {25, NULL, 0, 0}, *t_pace;
'''
MAIN = r'''
#undef fopen
#undef fwrite
#undef fclose
static void put(const char *p, const char *t) { FILE *f = fopen(p, "wb"); assert(f); fwrite(t, 1, strlen(t), f); fclose(f); }
int main(int argc, char **argv) {   // <fail step> <stop step> <delta> <seed>
    assert(argc == 5); t_pace = &pace; fail_at = atoi(argv[1]); stop_at = atoi(argv[2]);
    if (atoi(argv[4])) { put("parts", "old"); put("parts.done", "stamp-old"); put("parts.new", "left"); }
    int ok = pc_write_parts("parts", atoi(argv[3]) ? "parts.delta" : NULL, "new", 3, "stamp-new", 9);
    printf("%d %d", ok, step);
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class CacheSave(unittest.TestCase):
    def runs(self, tree):
        s = (REPO / tree / 'vka_pso.c').read_text(encoding='utf-8')
        code = s[s.index('static int pc_stage('):s.index('// The cache and the prewarm list to their files.')]
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / 't.c'; exe = Path(d) / 't.exe'; c.write_text(HEAD + code + MAIN, encoding='utf-8', newline='')
            subprocess.run(['cc', '-std=gnu11', '-w', '-UNDEBUG', '-pthread', '-I', str(REPO / 'dm/tools/tests'), '-I', str(REPO / tree), '-o', str(exe), str(c)], check=True, capture_output=True, text=True)

            def one(fail=0, stop=0, delta=0, seed=1):
                w = Path(d) / f'w{fail}_{stop}_{delta}_{seed}'; w.mkdir()
                r = subprocess.run([str(exe), str(fail), str(stop), str(delta), str(seed)], cwd=w, capture_output=True, text=True)
                self.assertIn(r.returncode, (0, 9), r.stderr)
                return r, {p.name: p.read_text() for p in w.iterdir()}
            yield one

    def test_a_failure_or_a_stop_never_mixes_the_pair(self):
        for tree in ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali'):
            for one in self.runs(tree):
                with self.subTest(tree):
                    r, f = one(); self.assertEqual(f, {'parts': 'new', 'parts.done': 'stamp-new'}); steps = int(r.stdout.split()[1])
                    r, f = one(seed=0); self.assertEqual((r.stdout[0], f), ('1', {'parts': 'new', 'parts.done': 'stamp-new'}))
                    kept = 0
                    for i in range(1, steps + 1):
                        r, f = one(fail=i); self.assertEqual(r.stdout[0], '0', i)
                        self.assertIn(f, ({'parts': 'old', 'parts.done': 'stamp-old'}, {'parts': 'new'}), i); kept += f['parts'] == 'old'
                        r, f = one(stop=i); self.assertEqual(r.returncode, 9)
                        self.assertIn((f.get('parts'), f.get('parts.done')), (('old', 'stamp-old'), ('old', None), ('new', None)), i)
                    self.assertEqual(kept, steps - 1)   # only the stamp's own rename, the last step, loses it
                    r, f = one(delta=1); self.assertEqual((f['parts'], f['parts.delta'], f['parts.done']), ('old', 'new', 'stamp-new')); n = int(r.stdout.split()[1])
                    for i in range(1, n + 1):
                        r, f = one(fail=i, delta=1); self.assertEqual((f['parts'], f['parts.done']), ('old', 'stamp-old'), i)


if __name__ == '__main__':
    unittest.main()
