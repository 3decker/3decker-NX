"""Save states: a game's RAM disks (dm/host/hle_fs.c ss_disk_*, MountRamDisk; Paper Mario: The Thousand-Year Door). The host's own code, cut out of its source and built for this
computer (save_root_harness.py): a state brings back every folder and file, an open file under its handle, disks made or gone since, and a refusal leaves everything as it was."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from save_root_harness import HERE, MAIN as SAVE_MAIN, between, source

HOST = HERE.parents[1] / 'host'

MORE = r'''
#define dm_ss_on() 1
#ifdef _WIN32
#include <direct.h>
static ssize_t pread_(int fd, void *b, size_t n, long long at) { long long p = _lseeki64(fd, 0, SEEK_CUR); _lseeki64(fd, at, SEEK_SET); int r = _read(fd, b, (unsigned)n); _lseeki64(fd, p, SEEK_SET); return r; }
static ssize_t pwrite_(int fd, const void *b, size_t n, long long at) { long long p = _lseeki64(fd, 0, SEEK_CUR); _lseeki64(fd, at, SEEK_SET); int r = _write(fd, b, (unsigned)n); _lseeki64(fd, p, SEEK_SET); return r; }
#define pread pread_
#define pwrite pwrite_
#undef O_CLOEXEC
#define O_CLOEXEC _O_BINARY
#define dup3(a, b, f) (_dup2(a, b) ? -1 : (b))
#endif
#define IMG_H(h) (((h) >> 58) == 1)
#define IMG_HANDLE(si, gen, k) 0ull
#define FH_OUT(h) ((uint64_t)(h) << 4)
#define FH_IN(h) ((uint64_t)(h) >> 4)
static uint8_t g_fmode[65536]; static _Atomic uint16_t t_ftxn[65536];
#define g_ftxn t_ftxn
static int img_get_handle_ref(uint64_t h, int *s, uint32_t *k) { (void)h; (void)s; (void)k; return 0; }
static void img_put_ref(int s) { (void)s; }
static int img_path_ref(const char *p, int *mi, int64_t *k, int *si, uint16_t *g) { (void)p; (void)mi; (void)k; (void)si; (void)g; return 0; }
static int labels_open(const char *p, int m) { (void)p; (void)m; return -1; }
static int ss_img_hold(uint64_t h, int on) { (void)h; (void)on; return 0; }
'''

PACK = r'''
int dm_ss_pack(const uint8_t *src, size_t n, ss_blob *o) { o->n = n; o->nb = 1; o->b = calloc(1, sizeof *o->b); o->b->d = malloc(n + 1); memcpy(o->b->d, src, n); return 1; }
static int no_unpack; int dm_ss_unpack(const ss_blob *o, uint8_t *dst) { if (no_unpack) return 0; memcpy(dst, o->b->d, o->n); return 1; }
void dm_ss_pack_free(ss_blob *o) { if (o->b) free(o->b->d); free(o->b); memset(o, 0, sizeof *o); }
void dm_ss_pack_io(ss_ar *a, ss_blob *o) { ss_io(a, &o->n, sizeof o->n); if (a->rd) o->b = calloc(1, sizeof *o->b); ss_arr(a, &o->b->d, o->n); }
'''

MAIN = r'''
#undef LOG
static int bad_n;
#define OK(c) do { if (!(c)) { bad_n++; fprintf(stderr, "line %d: %s (errno %d)\n", __LINE__, #c, errno); } } while (0)
static void hostp(const char *g, char *hp, size_t n) { if (!host_path(g, hp, n, NULL) && !host_path_ex(g, hp, n, NULL, 1)) hp[0] = 0; }
static void put_(const char *g, const char *s, size_t n) { char hp[1100]; hostp(g, hp, sizeof hp); FILE *f = fopen(hp, "wb"); if (!f) { OK(!"put"); return; } fwrite(s, 1, n, f); fclose(f); }
static int is_(const char *g, const char *s, size_t n) { char hp[1100], *b = malloc(n + 2); hostp(g, hp, sizeof hp); FILE *f = fopen(hp, "rb"); if (!f) { free(b); return 0; } size_t k = fread(b, 1, n + 1, f); fclose(f); int r = k == n && !memcmp(b, s, n); free(b); return r; }
static int there(const char *g) { char hp[1100]; struct stat st; hostp(g, hp, sizeof hp); return hp[0] && !lstat(hp, &st); }
static uint64_t open_(const char *g, int mode) { char hp[1100]; hostp(g, hp, sizeof hp); int fd = open(hp, (mode & MODE_WRITE ? O_RDWR : O_RDONLY) | O_CLOEXEC); OK(fd >= 0); dup3(fd, fd + 40, 0); close(fd); fd += 40; g_fmode[fd] = (uint8_t)mode; fh_note(FH_OUT(fd), g, mode); return FH_OUT(fd); }
static int folders(void) { char b[1100]; const char *r = ramdisk_root(b, sizeof b); DIR *d = opendir(r); int n = 0; struct dirent *e; while (d && (e = readdir(d))) n += e->d_name[0] != '.'; if (d) closedir(d); return n; }
static struct ss_fs *again(struct ss_fs *o, const char *file) {   // through a file, as a state goes
    ss_ar a = {fopen(file, "wb"), 0, 0}; dm_ss_fs_io(&a, &o); OK(!a.bad); fclose(a.f); dm_ss_fs_free(o);
    struct ss_fs *n = NULL; a = (ss_ar){fopen(file, "rb"), 1, 0}; dm_ss_fs_io(&a, &n); OK(!a.bad); fclose(a.f); return n;
}
int main(int argc, char **argv) {
    char why[300] = "", file[1100]; snprintf(file, sizeof file, "%s.state", getenv("DM_TEMP")); static char big[300000]; for (size_t i = 0; i < sizeof big; i++) big[i] = (char)(i * 7);
    OK(h_fs_MountRamDisk("ram", 0, 0) == RES_OK); OK(h_fs_MountRamDisk("two", 0, 0) == RES_OK);
    OK(h_fs_CreateDirectory("ram:/d") == RES_OK); OK(h_fs_CreateDirectory("ram:/d/e") == RES_OK); OK(h_fs_CreateDirectory("ram:/none") == RES_OK);
    put_("ram:/a", "one", 3); put_("ram:/d/e/big", big, sizeof big); put_("ram:/zero", "", 0); put_("two:/t", "two", 3);
    uint64_t h = open_("ram:/a", MODE_READ | MODE_WRITE); OK(!dm_ss_fs_saving(why, sizeof why));
    struct ss_fs *o = dm_ss_fs_save(); OK(o && o->nd == 2 && o->nr == 7); if (!o) return 1; o = again(o, file);
    // the game goes on: files changed, made and gone, a disk gone, another made, the handle closed and one more open
    fh_drop(h); close((int)FH_IN(h)); put_("ram:/a", "changed", 7); put_("ram:/new", "x", 1); { char hp[1100]; hostp("ram:/d/e/big", hp, sizeof hp); OK(!unlink(hp)); }
    h_fs_Unmount("two"); OK(h_fs_MountRamDisk("three", 0, 0) == RES_OK); put_("three:/q", "q", 1); uint64_t q = open_("three:/q", MODE_READ); (void)q;
    // refused: nothing changes and nothing stays behind
    int n0 = folders(); no_unpack = 1; OK(!dm_ss_fs_fit(o, why, sizeof why) && why[0]); no_unpack = 0; dm_ss_fs_free(o); OK(folders() == n0 && is_("ram:/a", "changed", 7) && is_("three:/q", "q", 1));
    { ss_ar a = {fopen(file, "rb"), 1, 0}; o = NULL; dm_ss_fs_io(&a, &o); fclose(a.f); } OK(dm_ss_fs_fit(o, why, sizeof why)); OK(folders() == n0 + 2 && is_("ram:/a", "changed", 7)); dm_ss_fs_free(o); OK(folders() == n0 && is_("ram:/a", "changed", 7));
    // loaded
    for (int foreign = 0; foreign < 2; foreign++) {
        { ss_ar a = {fopen(file, "rb"), 1, 0}; o = NULL; dm_ss_fs_io(&a, &o); fclose(a.f); } OK(dm_ss_fs_fit(o, why, sizeof why)); dm_ss_fs_load(o, foreign); dm_ss_fs_free(o);
        OK(is_("ram:/a", "one", 3)); OK(is_("ram:/d/e/big", big, sizeof big)); OK(is_("ram:/zero", "", 0)); OK(there("ram:/none")); OK(!there("ram:/new")); OK(is_("two:/t", "two", 3)); OK(!there("three:/q")); OK(folders() == 2);
        char b[8] = ""; OK(pread((int)FH_IN(h), b, 7, 0) == 3 && !strcmp(b, "one")); OK(pwrite((int)FH_IN(h), "O", 1, 0) == 1); OK(is_("ram:/a", "One", 3)); OK(g_nfh == 1); OK(!dm_ss_fs_saving(why, sizeof why));
    }
    // a state whose open file is not in it, one with a path that leaves the disk, a mount of another kind with the disk's name
    { ss_ar a = {fopen(file, "rb"), 1, 0}; o = NULL; dm_ss_fs_io(&a, &o); fclose(a.f); } snprintf(o->f[0].path, sizeof o->f[0].path, "ram:/gone"); OK(!dm_ss_fs_fit(o, why, sizeof why)); dm_ss_fs_free(o);
    { ss_ar a = {fopen(file, "rb"), 1, 0}; o = NULL; dm_ss_fs_io(&a, &o); fclose(a.f); } snprintf(o->r[0].rel, sizeof o->r[0].rel, "/../x"); { ss_ar a = {fopen(file, "wb"), 0, 0}; dm_ss_fs_io(&a, &o); fclose(a.f); dm_ss_fs_free(o); a = (ss_ar){fopen(file, "rb"), 1, 0}; o = NULL; dm_ss_fs_io(&a, &o); fclose(a.f); OK(a.bad); dm_ss_fs_free(o); }
    close((int)FH_IN(h)); h_fs_Unmount("ram"); h_fs_Unmount("two"); OK(folders() == 0);
    return bad_n != 0;
}
'''


def program():
    fs = (HOST / 'hle_fs.c').read_text(encoding='utf-8'); head = (HOST / 'hle_savestate.h').read_text(encoding='utf-8')
    s = source(HOST); s = s[:s.index(SAVE_MAIN)]
    s = s.replace('static int dm_ss_on(void) { return 0; }', '', 1)
    marks = s.index('#define RES_PATH_NOT_FOUND')
    s = s[:marks] + MORE + between(head, 'typedef struct { FILE *f; int rd, bad; } ss_ar;', 'typedef struct { char name[40]') + between(head, 'typedef struct { size_t n, nb, bytes;', '\n') + '\n' + PACK + s[marks:]
    s += between(fs, 'static const char *ramdisk_root(', 'HLE_FORCE("_ZN2nn2fs12MountRamDisk') + between(fs, 'HLE_FORCE("_ZN2nn2fs12MountRamDiskEPKcPvm"', '\n}\n') + '\n}\n'
    st = between(fs, 'typedef struct { char name[64]; int img, save, held, scratch; } ss_mnt;', '// (save states end)')
    return s + st.replace(between(st, 'static int ss_img_hold(', '\n}\n') + '\n}\n', '') + MAIN


class RamDisks(unittest.TestCase):
    def test_saved_and_put_back(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); (d / 'r.c').write_text(program(), encoding='utf-8', newline='')
            r = subprocess.run(['cc', '-std=gnu11', '-w', '-O1', '-I', str(HERE), '-o', str(d / 'r'), str(d / 'r.c'), '-lpthread'], capture_output=True, text=True, encoding='utf-8', errors='replace')
            self.assertEqual(r.returncode, 0, r.stderr[-6000:])
            r = subprocess.run([str(d / 'r')], env=dict(os.environ, DM_TEMP=(d / 'temp').as_posix()), capture_output=True, text=True, encoding='utf-8', errors='replace')
            self.assertEqual(r.returncode, 0, r.stderr[-4000:])


if __name__ == '__main__': unittest.main()
