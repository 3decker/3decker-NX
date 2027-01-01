"""A save file that came back without its owner's write permission is opened all the same (hle_fs.c open_own_again, both hosts): reports #7523 and #5813, where the game stopped because its save
answered EACCES. The function is cut out of each host and built for this computer. The file is opened read and write: with its permission given back or, where that is refused (a file of
another user), through a copy in its place. What is not a permission (a folder, another error) is left alone."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HOSTS = {'dm': REPO / 'dm/host/hle_fs.c', 's2': REPO / 's2/dm/host/hle_fs.c'}
HEAD = r'''
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef _WIN32
#define lstat stat
#define geteuid() 0
#endif
#define LOG(...) (printf(__VA_ARGS__), printf("\n"))
static int foreign;   // the file is another user's: its permission cannot be changed
static int t_chmod(const char *p, int m) { size_t l = strlen(p); if (foreign && (l < 7 || strcmp(p + l - 7, ".dm-own"))) { errno = EPERM; return -1; } return chmod(p, (mode_t)m); }
static int plat_clone_tree(const char *a, const char *b) {
    FILE *i = fopen(a, "rb"), *o = fopen(b, "wb"); int c; if (!i || !o) return -1;
    while ((c = fgetc(i)) != EOF) fputc(c, o);
    fclose(i); fclose(o); return t_chmod(b, 0444);
}
#define chmod t_chmod
'''
MAIN = r'''
int main(int c, char **v) {
#ifndef _WIN32
    if (!geteuid() && (setegid(65534) || seteuid(65534))) return 77;   // root may open anything
#endif
    foreign = atoi(v[2]); int fd = open(v[1], O_RDWR);
    if (fd >= 0) { puts("opened at once"); return 0; }
    fd = open_own_again(v[1], O_RDWR); int e = errno; char b[8] = {0};
    if (fd < 0) { printf("refused %s\n", e == EACCES ? "EACCES" : e == ENOENT ? "ENOENT" : "other"); return 0; }
    if (read(fd, b, 7) < 0 || write(fd, "+", 1) != 1) return 3;
    printf("holds %s\n", b); return 0;
}
'''


def cut(src, name):
    m = re.search(r'^static int ' + name + r'\(.*?^}\n', src, re.M | re.S)
    assert m, name
    return m.group(0)


@unittest.skipUnless(shutil.which('cc') or shutil.which('clang'), 'no C compiler')
class SaveFileMode(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name); os.chmod(self.d, 0o777)

    def each(self, foreign=0, missing=False):
        for host, path in HOSTS.items():
            with self.subTest(host=host):
                src = path.read_text(encoding='utf-8'); exe = self.d / f'own-{host}'
                (self.d / f'{host}.c').write_text(HEAD + cut(src, 'folder_takes_files') + cut(src, 'open_own_again') + MAIN, encoding='utf-8')
                subprocess.run([shutil.which('cc') or shutil.which('clang'), '-O1', '-w', str(self.d / f'{host}.c'), '-o', str(exe)], check=True)
                box = self.d / f'save-{host}'; box.mkdir(); os.chmod(box, 0o777); f = box / 'slot'
                if not missing:
                    f.write_text('old'); os.chmod(f, 0o444)
                    if os.name != 'nt' and not os.geteuid() and not foreign: os.chown(f, 65534, 65534)
                r = subprocess.run([str(exe), str(f), str(foreign)], capture_output=True, text=True)
                if r.returncode == 77: self.skipTest('cannot stop being root')
                self.assertEqual(r.returncode, 0, r.stdout)
                yield f, r.stdout

    def test_permission_is_given_back(self):
        for f, out in self.each():
            self.assertIn('holds old', out); self.assertIn('its permission given back', out); self.assertIn('mode 444', out)
            self.assertNotIn('slot', out)   # never the path
            self.assertTrue(f.stat().st_mode & 0o200); self.assertEqual(f.read_text(), 'old+')
            self.assertEqual([p.name for p in f.parent.iterdir()], ['slot'])

    @unittest.skipIf(os.name == 'nt', 'Windows does not replace a read-only file')
    def test_a_file_of_another_user_is_replaced_by_a_copy(self):
        for f, out in self.each(foreign=1):
            self.assertIn('holds old', out); self.assertIn('a copy put in its place', out)
            self.assertEqual(f.read_text(), 'old+'); self.assertEqual([p.name for p in f.parent.iterdir()], ['slot'])

    def test_another_error_is_left_alone(self):
        for f, out in self.each(missing=True):
            self.assertEqual(out.strip(), 'refused ENOENT'); self.assertFalse(f.exists())

    def test_the_open_asks_it(self):   # only for what the game may change: a read-only mount's file is left as it is
        for host, path in HOSTS.items():
            s = path.read_text(encoding='utf-8'); i = s.index('h_fs_OpenFile, uint64_t *out')
            self.assertIn('if (fd < 0 && !ro) fd = open_own_again(hp, w ?', s[i:i + 6000], host)


if __name__ == '__main__':
    unittest.main()
