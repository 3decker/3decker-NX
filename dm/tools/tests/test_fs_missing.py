"""The game's own files it asked for and did not get, in the log when it crashes, stops or shows an error, and from there in a player's report (dm/host/fs_missing.h, the same file in s2/).
What is kept and its limits: dm/host/tests/t_fs_missing.c on any PC with a C compiler. Which opens count, and the crash handler: the real hle_fs.c and crash.c of each host, run for arm64
(qemu). What the report says: FeedbackJvmTest (test_android_feedback.py)."""
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
ARM = platform.machine() == 'aarch64'
ACC = 'cc' if ARM else 'aarch64-linux-gnu-gcc'
HEAD = '[dm] game files not found, the newest first: '
JAVA = REPO / 'android/app/src/main/java/dev'


def read(p): return (REPO / p).read_text(encoding='utf-8')


class Missing(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_c(self):
        sets = [[]] + ([['-fsanitize=thread'], ['-fsanitize=address,undefined']] if sys.platform.startswith('linux') else [])
        for san in sets:
            with self.subTest(san=san), tempfile.TemporaryDirectory() as d:
                exe = str(Path(d) / 't.exe')
                flags = ['-Wno-tsan'] if san == ['-fsanitize=thread'] and CC != 'clang' else []   # (gcc: atomic_thread_fence is not modelled)
                subprocess.run([CC, '-std=gnu11', '-O1', '-Wall', '-Werror', *san, *flags, '-o', exe, str(REPO / 'dm/host/tests/t_fs_missing.c'), '-lpthread'], check=True)
                r = subprocess.run([exe], capture_output=True, text=True)
                self.assertEqual((r.returncode, r.stdout.strip()), (0, 't_fs_missing: ok'), r.stdout + r.stderr)

    def test_wired(self):
        self.assertEqual(read('s2/dm/host/fs_missing.h'), read('dm/host/fs_missing.h'))
        for t in ('dm', 's2/dm'):
            fs = read(f'{t}/host/hle_fs.c'); crash = read(f'{t}/host/crash.c')
            self.assertEqual(len(re.findall(r'fs_missing_note\(', fs)), 1, t)   # one way in, by the mount
            self.assertIn('if (g_mnt[i].game) fs_missing_note(&g_fsmiss, g_mnt[i].game, c + 1);', fs, t)
            self.assertEqual(crash.count('    fs_missing_crash();'), 2, t)
            self.assertIn('fs_missing_say();', read(f'{t}/host/hle_sdk16.c'), t)
        self.assertEqual(len(re.findall(r'^HLE_FORCE_BIG\("_ZN2nn3err.*fs_missing_error\(\); \}$', read('dm/host/hle_offline.c'), re.M)), 5)
        self.assertIn('    fs_missing_error();', read('s2/dm/host/hle_err.c'))

    def test_the_app_and_the_host_agree(self):
        h = read('dm/host/fs_missing.h'); f = (JAVA / 'nxnative/android/Feedback.java').read_text(encoding='utf-8')
        self.assertEqual('[dm] ' + re.search(r'FS_MISS_HEAD "(.*?)"', h)[1], re.search(r'GAME_FILES = "(.*?)"', f)[1])
        self.assertEqual(int(re.search(r'#define FS_MISS (\d+)', h)[1]), int(re.search(r'MISSING_MAX = (\d+)', f)[1]))
        self.assertEqual(int(re.search(r'#define FS_MISS_LEN (\d+)', h)[1]) - 1, int(re.search(r'MISSING_LEN = (\d+)', f)[1]))

    def test_the_player_is_told(self):
        flow = (JAVA / 'nxnative/android/FeedbackFlow.java').read_text(encoding='utf-8')
        self.assertIn('f.put(Feedback.MISSING, missing);', flow)
        self.assertIn('(missed ? t(a, MISSING_NOTE) + "\\n" : "")', flow)
        texts = re.findall(r'MISSING_NO(?:TE|NE) = "(.*)";', flow); self.assertEqual(len(texts), 2)
        for lang in ('ar', 'vi', 'ru', 'es', 'fr', 'id', 'ko', 'pt', 'th'):
            rows = dict(l.split('\t', 1) for l in read(f'android/app/src/main/assets/3decker-nx/i18n/{lang}.tsv').splitlines() if '\t' in l)
            for t in texts: self.assertTrue(rows.get(t), (lang, t))
            self.assertIn('missing_files', rows[texts[0]], lang)
        p = read('PRIVACY.md'); es, en = p.split('\n## English\n')
        self.assertIn('si el juego pidió archivos suyos que no estaban', es); self.assertIn('5 como máximo', es)
        self.assertIn('if the game asked for files of its own that were not there', en); self.assertIn('5 at most', en)

    def test_a_start_with_mods_names_none(self):
        self.assertIn('ModRuntime.missingFilesEnv(modHome, id, packDir)', (JAVA / 'nxnative/android/GameActivity.java').read_text(encoding='utf-8'))
        self.assertIn('return forStart(gameHome, titleId, packDir).isEmpty() ? null : "DM_FS_MISSING=0";', (JAVA / 'peanuts/mods/ModRuntime.java').read_text(encoding='utf-8'))


FIX = r'''
#include "hle_fs.c"
#include <pthread.h>
#include <signal.h>
#include <sys/mman.h>
void crash_install(void);
struct dm_flags g_flag; uint64_t g_t0_ns; module_t *g_mod; int g_nmod; module_t *module_of(const void *p) { (void)p; return 0; }
uint64_t now_ns(void) { return 1; }
uint64_t plat_clock_ns(clockid_t c) { (void)c; return 1; }
uint64_t plat_uc_esr(ucontext_t *uc) { (void)uc; return 0; }
int plat_mem_read(uint64_t a, void *o, size_t n) { (void)a; (void)o; (void)n; return -1; }
void dm_thread_service_request(void) {} void dm_thread_save_request(void) {}
const char *dm_mod_rom_redirect(const char *r) { (void)r; return NULL; }
ssize_t plat_getxattr(const char *p, const char *n, void *b, size_t k) { (void)p; (void)n; (void)b; (void)k; errno = ENODATA; return -1; }
void plat_swap_recover(const char *d) { (void)d; }
void save_sync_mount(const char *s, const char *t) { (void)s; (void)t; }
static int noclone;
int plat_update_tree(const char *a, const char *b) { (void)a; (void)b; return -1; }
int plat_clone_tree(const char *a, const char *b) { (void)a; if (noclone) { errno = EIO; return -1; } return mkdir(b, 0755); }
static int miss(const char *p) { uint64_t h = 0; return h_fs_OpenFile(&h, p, MODE_READ) != RES_OK; }
static _Atomic int inside, taken, held;   // the allocator entered in the handler
extern void *__libc_malloc(size_t); extern void *__libc_calloc(size_t, size_t); extern void __libc_free(void *);
void *malloc(size_t n) { if (inside) taken++; return __libc_malloc(n); }
void *calloc(size_t a, size_t b) { if (inside) taken++; return __libc_calloc(a, b); }
void free(void *p) { if (inside) taken++; __libc_free(p); }
static int hold_err;
static void *holder(void *a) { (void)a; pthread_mutex_lock(&g_fsmiss.mu); pthread_mutex_lock(&g_path_lock); pthread_mutex_lock(&g_lock); if (hold_err) flockfile(stderr); held = 1; for (;;) pause(); }
int main(int n, char **v) {   // <how it ends: abort segv held none error> <rom: a folder or an image> [what else]
    const char *how = v[1], *more = n > 3 ? v[3] : "";
    setenv("DM_ROMFS", v[2], 1); setenv("DM_AOC_DIR", "aoc", 1); setenv("DM_SDCARD", "sd", 1); setenv("DM_TEMP", "temp", 1);
    if (!strcmp(more, "overlay")) setenv("DM_ROMFS_OVERLAY", "mod", 1);
    if (!strcmp(more, "aocoverlay")) setenv("DM_AOC_OVERLAY_1", "mod", 1);
    if (!strcmp(more, "code")) setenv("DM_FS_MISSING", "0", 1);
    setbuf(stdout, NULL);
    noclone = 1; printf("save %x\n", mount_ex("Ana Save", "save", 1, 1, 0)); noclone = 0;   // a save the phone could only mount read-only, and one as usual
    printf("save2 %x\n", mount_ex("save", "save2", 0, 1, 0));
    h_fs_MountRom("Ana Save", NULL, 0); h_fs_MountAoc("save", 1, NULL, 0);   // a game that gives its own files a name a save holds
    printf("rom %x\n", h_fs_MountRom("Hers", NULL, 0)); printf("aoc %x\n", h_fs_MountAoc("extra", 1, NULL, 0));
    printf("sd %x\n", mount("sd", "sd", 0)); printf("temp %x\n", mount("temp", "temp", 0)); printf("cache %x\n", mount("cache", "temp", 1));
    if (strcmp(how, "none")) {
        int all = miss("Hers:/old.bin") + miss("Hers:/old2.bin") + miss("Hers:/MK12/Content/Paks/pakchunk7-Switch.utoc") + miss("extra:/Ana/costume.ucas") + miss("Hers:\\Data\\level.dat")
                + miss("Hers:/MK12/Content/Paks/pakchunk7-Switch.utoc") + miss("Hers:/Paks/storage/emulated/0/x.pak");
        all += miss("Ana Save:/Ana.sav") + miss("save:/profile/Ana.dat") + miss("sd:/engage/mods/AnaMod/a.bin") + miss("temp:/Ana.tmp") + miss("cache:/Ana.bin") + miss("/storage/emulated/0/Ana/My Games/x.pak")
             + miss("nomount:/Ana.pak") + miss("Ana.pak") + miss(":/Ana.pak") + miss("C:\\Users\\Ana\\x.pak");
        printf("missed %d, there %d\n", all, !miss("Hers:/there.bin"));
    } else printf("there %d\n", !miss("Hers:/there.bin"));
@OWN@
    if (!strcmp(how, "error")) { fs_missing_error(); fs_missing_error(); miss("Hers:/later.bin"); fs_missing_error(); return 0; }
    crash_install(); hold_err = !strcmp(how, "held");
    pthread_t t; pthread_create(&t, 0, holder, 0); while (!held) usleep(1000);
    if (!strcmp(more, "writing")) for (int i = 0; i < FS_MISS; i++) atomic_fetch_add(&g_fsmiss.f[i].seq, 1);
    inside = 1; fs_missing_crash(); inside = 0; printf("allocator %d\n", taken);   // first by itself: the handler's other lines use stdio
    if (!strcmp(how, "abort")) abort();
    raise(SIGSEGV); return 9;
}
'''
NAMES = ['romfs:/Paks/storage/emulated/0/x.pak', 'romfs:/MK12/Content/Paks/pakchunk7-Switch.utoc', 'romfs:/Data/level.dat', 'dlc:/Ana/costume.ucas', 'romfs:/old2.bin']


@unittest.skipUnless(sys.platform.startswith('linux') and shutil.which(ACC) and (ARM or shutil.which('qemu-aarch64')), 'Linux with an arm64 C compiler and qemu-aarch64')
class Host(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); d = Path(cls.tmp.name)
        (d / 'game_profile.h').write_text('#define DM_GAME_PROGRAM_ID 1ull\n#define DM_GAME_ID "0000000000000001"\n', encoding='utf-8')
        names = ('Elf64_Sym', 'Elf64_Dyn', 'Elf64_Rela')   # dm.h has its own; Android's sys/auxv.h does not bring the system's in
        (d / 'elf.h').write_text(''.join(f'#define {n} sys_{n}\n' for n in names) + '#include_next <elf.h>\n' + ''.join(f'#undef {n}\n' for n in names), encoding='utf-8')
        for host in ('dm', 's2/dm'):
            s2 = host != 'dm'; c = d / ('s2.c' if s2 else 's1.c')
            own = '    { size_t z; free(dm_fs_read_game("Hers:/the-host-asks.bin", &z)); }' if s2 else ''   # the app's own read of a game file is not the game's
            c.write_text(FIX.replace('@OWN@', own), encoding='utf-8')
            r = subprocess.run([ACC, '-std=gnu11', '-O1', '-g', '-D_GNU_SOURCE', '-D__ANDROID__', '-w', '-I' + str(REPO / host / 'host'), '-I' + str(d), str(c), str(REPO / host / 'host/crash.c'),
                                '-o', str(c.with_suffix('')), '-Wl,--unresolved-symbols=ignore-all', '-lpthread', '-ldl'], capture_output=True, text=True)
            assert not r.returncode, r.stderr[-6000:]

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def run_it(self, host, how, rom='romfs', more=''):
        with tempfile.TemporaryDirectory() as w:
            for p in ('romfs/Paks', 'aoc/1', 'sd', 'temp', 'save', 'save2', 'mod'): (Path(w) / p).mkdir(parents=True)
            (Path(w) / 'romfs/there.bin').write_bytes(b'x'); (Path(w) / 'aoc/1/a.bin').write_bytes(b'x')
            if rom == 'image': subprocess.run([sys.executable, str(REPO / 'dm/tools/romfs_image.py'), w + '/romfs', w + '/image'], check=True, capture_output=True)
            exe = str(Path(self.tmp.name) / host)
            r = subprocess.run(([] if ARM else ['qemu-aarch64', '-L', '/usr/aarch64-linux-gnu']) + [exe, how, rom, more], capture_output=True, text=True, errors='replace', timeout=60, cwd=w)
            return r, [l[len(HEAD):].split(' | ') for l in r.stderr.splitlines() if l.startswith(HEAD)]

    def test_only_the_games_own_files(self):
        for host in ('s1', 's2'):
            for rom in ('romfs', 'image'):
                for how in ('abort', 'segv', 'held'):   # while another thread holds every lock of the files, and the log's
                    with self.subTest(host=host, rom=rom, how=how):
                        r, got = self.run_it(host, how, rom)
                        self.assertIn('missed 17, there 1\n', r.stdout, r.stderr[-3000:])
                        for m in ('save', 'save2', 'rom', 'aoc', 'sd', 'temp', 'cache'): self.assertIn(f'\n{m} 0\n', '\n' + r.stdout)
                        self.assertIn('allocator 0\n', r.stdout)
                        self.assertEqual(got, [NAMES, NAMES], r.stderr[-3000:])   # called by itself, then by the handler
                        self.assertIn('[dm] CRASH sig=' if how != 'held' else 'stderr held for 1 s', r.stderr)
                        for l in r.stderr.splitlines():
                            if l.startswith(HEAD): self.assertLess(len(l), 560)

    def test_nothing_missed_says_nothing(self):
        for host in ('s1', 's2'):
            r, got = self.run_it(host, 'segv' if host == 's1' else 'abort', more='writing'); self.assertEqual(got, [], r.stderr[-2000:]); self.assertIn('[dm] CRASH sig=', r.stderr)
            r, got = self.run_it(host, 'none'); self.assertIn('there 1\n', r.stdout); self.assertEqual(got, [], r.stderr[-2000:])

    def test_with_a_mod_on(self):
        for host in ('s1', 's2'):
            for more in ('overlay', 'code'):
                with self.subTest(host=host, more=more):
                    r, got = self.run_it(host, 'segv', more=more); self.assertIn('missed 17', r.stdout, r.stderr[-2000:]); self.assertEqual(got, [])
        r, got = self.run_it('s1', 'segv', more='aocoverlay'); self.assertEqual(len(got), 2)   # a mod for an add-on's files alone (the app sets DM_FS_MISSING then)
        self.assertFalse([x for l in got for x in l if x.startswith('dlc')])

    def test_an_error_the_game_shows(self):
        for host in ('s1', 's2'):
            r, got = self.run_it(host, 'error'); self.assertEqual(got, [NAMES, ['romfs:/later.bin'] + NAMES[:4]], r.stderr[-2000:])   # once until it misses another


if __name__ == '__main__': unittest.main()
