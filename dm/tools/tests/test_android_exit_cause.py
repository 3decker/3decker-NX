"""3DECKER-NX: Game settings › Memory (MemLevel) and why a game closed (ExitCause), on the JVM: Automatic adds nothing to a start, each level's lines name switches the
host reads, and every category needs its own sign in the log or in Android's exit reason. Skipped without a JDK."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import javarun  # UTF-8 javac/java and a timeout on every OS
from test_log_digest import CRASH, frames, start

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TESTS = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'
NONE, EXIT_SELF, SIGNALED, LOW_MEMORY, CRASH_NATIVE = -1, 1, 2, 3, 5
REFUSED = '[dm] [RED] StandardAllocator::Allocate: refused: 0x8000000 at 0x0; aligned so far 2048 (1490.6 MiB, 251 a whole number of 4 KB pages), refused aligned 0, refused 1; at most 120.0 MiB left unused before them; heap free 130.0 MiB, largest block 90.0 MiB'
ALIGNED = '[dm] StandardAllocator::Allocate: 64 KB aligned 0x11000 at 0x40a0700000; aligned so far 1 (0.1 MiB, 1 a whole number of 4 KB pages), refused aligned 0, refused 0; at most 0.1 MiB left unused before them; heap free 3131.0 MiB, largest block 3130.9 MiB'
GAME_SAYS = '[dm] [game] nx_video_player_init : Failed to allocate 134217728 for video player !'
BREAK = '[dm] Break#1 reason=0 Result=0 svc at sdk+0xfc4d0'
DRIVER = '[dm] CRASH sig=11 addr=0x40 pc=0x70d2142808 (libGLES_mali.so+0x1c0f808) lr=0x70d21427f0 (libGLES_mali.so+0x1c0f7f0) sp=0x6fb23ed2b0'
A32 = ['[dm] [RED] a32: the heap region is 1536 MB, less than a console\'s 2,048 MB', '[dm] a32: the fault (write (nil)) is in the translation of main+0x10',
       '[dm] CRASH sig=11 addr=0 pc=0x7100000000 lr=0x7100000000 sp=0x7000000000']


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='exitcause_'))
        r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(cls.tmp / 'c'),
                         *(str(SRC / f'{n}.java') for n in ('ExitCause', 'MemLevel', 'LogDigest', 'ExitNotice', 'Errors')),
                         *(str(TESTS / f'{n}.java') for n in ('ExitCauseJvmTest', 'MemLevelJvmTest'))], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def java(self, test, *a):
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-cp', str(self.tmp / 'c'), f'dev.nxnative.android.{test}', *map(str, a)], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.splitlines()

    def test_too_little_memory_only_after_try_anyway_and_a_memory_end(self):
        said = lambda cause, rec, bg=0: self.java('ExitCauseJvmTest', 'unfit', cause, rec, bg)[0] == 'true'
        for cause in ('PHONE_MEMORY', 'APP_LIMIT', 'APP_MEMORY'):
            self.assertTrue(said(cause, 'state=running\nunfit=1\n'), cause)
            self.assertFalse(said(cause, 'state=running\n'), 'the check passed: the usual words')
            self.assertFalse(said(cause, 'unfit=1\n', 1), 'closed in the background: the usual words')
        for cause in ('GAME_MEMORY', 'DRIVER', 'GAME', 'APP', 'SPACE_32', 'UNKNOWN', 'OTHER'):
            self.assertFalse(said(cause, 'unfit=1\n'), cause)
        self.assertIn('if (triedAnyway && Readiness.failed(Readiness.of(rChecks, Readiness.Status.FAIL), "ram_gib")) ExitWatch.unfit();', (SRC / 'GameActivity.java').read_text(encoding='utf-8'))
        self.assertIn('if (unfit) text = ExitNotice.message(', (SRC / 'ExitWatch.java').read_text(encoding='utf-8'))

    def test_levels(self):
        out = self.java('MemLevelJvmTest')
        self.assertEqual(out[-1], 'ok')
        rows = {p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if re.search(r'^alloc_big_align\ton\b', p.read_text(encoding='utf-8'), re.M)}
        self.assertEqual({l.split()[1] for l in out if l.startswith('needs ')}, rows, 'the games whose profile needs aligned blocks')

    def cause(self, lines, state='running', reason=NONE, status=0, desc='-'):
        log = '-'
        if lines is not None:
            log = self.tmp / 'run.log'
            log.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='')
        t = REPO / 'dm/tools'
        return self.java('ExitCauseJvmTest', 'cause', t / 'log_rules.tsv', t / 'log_noise.tsv', t / 'errors.tsv', log, state, reason, status, desc)[0].split()

    def test_each_category(self):
        s = start() + frames(2)
        crash = dict(state='native', reason=CRASH_NATIVE, status=11)
        for want, lines, kw in (
            ('DRIVER', s + [DRIVER], crash),
            ('DRIVER', s + ['[dm] [RED] vk: GPU hang: the host exits', '[dm] graceful exit done (0.001 s)'], dict(reason=EXIT_SELF)),
            ('DRIVER', s + ['[dm] FATAL Vulkan did not start on this phone: device Adreno (TM) 618 is Vulkan 1.1: the replay needs 1.3'], dict(reason=EXIT_SELF, status=43)),
            ('OTHER', [x.replace(': PASS;', ': FAIL; missing (required): Android 13 or newer;') for x in s] + CRASH, crash),   # the notice's own words say why
            ('GAME', s + CRASH, crash),
            ('GAME', s + [BREAK], dict(reason=EXIT_SELF, status=42)),
            ('GAME_MEMORY', s + [GAME_SAYS, BREAK], dict(reason=EXIT_SELF, status=42)),
            ('GAME_MEMORY', s + [REFUSED] + CRASH, crash),
            ('GAME', s + [REFUSED] + ['[dm] line'] * 40 + CRASH, crash),   # refused long before: the game went on
            ('SPACE_32', s + A32, crash),
            ('PHONE_MEMORY', s, dict(reason=LOW_MEMORY)),
            ('APP_MEMORY', s + ['Scudo ERROR: internal map failure (error desc=Out of memory)'], dict(state='native', reason=CRASH_NATIVE, status=6)),
            ('APP', s + ['[dm] CRASH sig=11 addr=0x21 pc=0x7025a25340 (libnxhost.so+0x41e340) lr=0x7025a25344 (libnxhost.so+0x41e344) sp=0x700a5a90'], crash),
            ('UNKNOWN', s, dict(reason=SIGNALED, status=9)),   # killed without a reason: often memory, not known
            ('UNKNOWN', s, crash),                             # a crash without a CRASH line
            ('UNKNOWN', s, {}),
            ('PHONE_MEMORY', None, dict(reason=LOW_MEMORY)),
            ('APP_LIMIT', None, dict(reason=13, desc='MemoryLimiter:AnonSwap')),   # 3DECKER-NX: Android 17
            ('APP_LIMIT', s, dict(reason=17)),
            ('UNKNOWN', s, dict(reason=LOW_MEMORY, desc='SwipeUpClean')),   # 3DECKER-NX: the player's swipe (report #3483)
            ('UNKNOWN', None, {}),
        ):
            with self.subTest(want=want, kw=kw, last=lines and lines[-1]):
                self.assertEqual(self.cause(lines, **kw)[0], want)

    def test_a_question_about_an_earlier_run_is_no_memory_end(self):
        """The shader step's note at every start (report #351) must not turn a crash into one for memory"""
        note = '[dm] [vk] preparing shaders: the last run ended inside 4 program(s) (killed while compiling: the phone ran out of memory?): left out of this step'
        self.assertEqual(self.cause(start() + [note] + frames(2) + CRASH, 'native', CRASH_NATIVE, 11)[0], 'GAME')

    def test_aligned_blocks(self):
        self.assertEqual(self.cause(start() + [ALIGNED] + frames(2) + CRASH, 'native', CRASH_NATIVE, 11)[1], 'true')
        self.assertEqual(self.cause(start() + frames(2) + CRASH, 'native', CRASH_NATIVE, 11)[1], 'false')

    def fix(self, why, choice=0, other=0, level=0, fits=1, aligned=1, maybe=0):
        return self.java('ExitCauseJvmTest', 'fix', why, choice, other, level, fits, aligned, maybe)[0]

    def test_the_button_only_where_it_can_help(self):
        self.assertEqual(self.fix('DRIVER', choice=1), 'DRIVER')
        self.assertEqual(self.fix('DRIVER', choice=0), 'NONE')          # a phone with its own driver alone
        self.assertEqual(self.fix('GAME', choice=1), 'NONE')
        self.assertEqual(self.fix('GAME', choice=1, other=1), 'DRIVER')  # a driver made for another GPU family
        self.assertEqual(self.fix('PHONE_MEMORY'), 'MEMORY')
        self.assertEqual(self.fix('PHONE_MEMORY', level=3), 'NONE')     # already at Save the most
        self.assertEqual(self.fix('GAME_MEMORY'), 'MEMORY')
        self.assertEqual(self.fix('GAME_MEMORY', aligned=0), 'NONE')    # the level changes nothing in this game
        self.assertEqual(self.fix('GAME_MEMORY', fits=0), 'NONE')
        self.assertEqual(self.fix('GAME_MEMORY', level=1), 'NONE')
        self.assertEqual(self.fix('UNKNOWN', maybe=1), 'MEMORY')
        for w in ('UNKNOWN', 'SPACE_32', 'APP', 'OTHER'): self.assertEqual(self.fix(w, choice=1), 'NONE', w)

    def test_tombstone(self):
        t = lambda f: self.java('ExitCauseJvmTest', 'tombstone', f"thread 'x', SIGSEGV (SEGV_MAPERR), fault 0x40; {f} libc.so+0x1")[0]
        self.assertEqual(t('libGLES_mali.so+0x1c0f808'), 'DRIVER')
        self.assertEqual(t('libnxhost.so+0x1c0f808'), 'APP')
        self.assertEqual(t('<anonymous:7715137000>+0x8c2fd8'), 'UNKNOWN')

    def test_in_the_languages(self):
        names = re.findall(r'"((?:[^"\\]|\\.)+)"', re.search(r'NAMES = \{.*?NOTES = \{.*?\};', (SRC / 'MemLevel.java').read_text(encoding='utf-8'), re.S).group(0))
        for lang in ('es', 'pt'):
            have = {l.split('\t')[0] for l in (I18N / f'{lang}.tsv').read_text(encoding='utf-8').splitlines()}
            for s in self.java('ExitCauseJvmTest', 'lines') + names: self.assertIn(s, have, lang)


class Wiring(unittest.TestCase):
    def test_the_switches_are_read(self):
        read = lambda p: (REPO / p).read_text(encoding='utf-8')
        for name, src in (('DM_ALLOC_BIG_ALIGN', 'dm/host/hle_os.c'), ('DM_NUP_CACHE_MB', 'dm/host/nup_image.h'), ('DM_VK_UPLOAD_INFLIGHT_MB', 'dm/gfx/vk_android/vka_dev.c'),
                          ('DM_VK_IMG_RESERVE_MB', 'dm/gfx/vk_android/vka_tex.c'), ('DM_VK_UPLOAD_INFLIGHT_MB', 'dm/gfx/vk_android_mali/vka_dev.c'), ('DM_VK_IMG_RESERVE_MB', 'dm/gfx/vk_android_mali/vka_tex.c')):
            self.assertIn(f'"{name}"', read(src))
            self.assertIn(name + '=', (SRC / 'MemLevel.java').read_text(encoding='utf-8'))

    def test_mali_textures_of_a_small_phone(self):
        """Demon Slayer on Mali phones of 8 GB (#3438 and ten more): the line goes to the Mali edition alone, after its defaults and before the player's own lines"""
        src = (SRC / 'GameActivity.java').read_text(encoding='utf-8')
        call = 'env.addAll(MemLevel.maliTextures(id, LightMode.ram(this)));'
        self.assertEqual(src.count(call), 1)
        mali = src.index('if ("mali".equals(BuildConfig.NX_FLAVOR) && id != null && id.startsWith("01")) {')
        self.assertIn(call, src[mali:src.index('\n        }', mali)])
        self.assertLess(src.index('env.addAll(maliDefaults(id));'), src.index(call))
        self.assertIn('VKA_ENV("DM_VK_MALI_TEX_OUTPUT", 0)', (REPO / 'dm/gfx/vk_android_mali/vka_tex.c').read_text(encoding='utf-8'))

    def test_mali_textures_games(self):
        """Each game of the list has a note on its memory with the report that proves it, and none is set for every phone as well (GameActivity.maliDefaults)"""
        mem = (SRC / 'MemLevel.java').read_text(encoding='utf-8')
        ids = re.findall(r'"([0-9A-F]{16})"', mem[mem.index('MALI_TEXTURES = '):mem.index('static final long SMALL_RAM')])
        self.assertEqual(len(ids), len(set(ids))); self.assertEqual(len(ids), 9)
        act = (SRC / 'GameActivity.java').read_text(encoding='utf-8')
        every = [l for l in act.splitlines() if 'DM_VK_MALI_TEX_OUTPUT=1' in l]
        for i in ids:
            self.assertFalse(any(i in l for l in every), i)
            self.assertTrue((REPO / 'dm/games' / i / 'game.tsv').is_file(), i)
        for i in ('0100309016E7A000', '0100AD80208A8000', '0100F2200C984000', '01006560184E6000', '01001040220E8000', '010093C01F256000'):
            note = (REPO / 'dm/games' / i / 'README.md').read_text(encoding='utf-8')
            self.assertIn('DM_VK_MALI_TEX_OUTPUT', note, i); self.assertRegex(note, r'#\d{4}', i)
        for i in ('010097100EDD6000', '010066101A55A000'): self.assertNotIn(i, ids)   # Little Nightmares II and III: no climb in any log

    def test_the_memory_line_says_what_the_textures_took(self):
        """The Mali engine's memory line with ASTC textures is still read by the digest, and is as before without them"""
        sys.path.insert(0, str(REPO / 'dm/tools')); import log_digest
        src = (REPO / 'dm/gfx/vk_android_mali/vka_dev.c').read_text(encoding='utf-8')
        note = re.search(r'snprintf\(astc, sizeof astc, "([^"]+)"', src).group(1) % (900, 310, 1240)
        left = re.search(r'snprintf\(lft, sizeof lft, "([^"]+)"', src).group(1) % (70, 10, 45, 15, 0)
        line = re.search(r'VLOG\("(memory: placed pools [^"]+)"', src).group(1)
        self.assertIn('char astc[96] = "";', src)
        for n, m in (('', ''), (note, left), (note, '')):
            t = '[dm] [vk] ' + line % (914, 1200, 4200, n, m, 0, 80, 5, 2194)
            self.assertEqual(log_digest.VKMEM_RX.match(t).group(1), '2194', t)
        self.assertIn('images 1200 MiB (4200; 900 textures as ASTC: 310 MiB instead of 1240 since the start), sparse', t)

    def test_streamed_textures_are_packed_too(self):
        """Unreal Engine 4 marks every texture it streams SPARSE in ordinary pools: the engine asks vka_astcpick.h, which takes them (dm/host/tests/t_android_mali_astcpick.c)"""
        mali = REPO / 'dm/gfx/vk_android_mali'
        tex, ex = ((mali / f).read_text(encoding='utf-8') for f in ('vka_tex.c', 'vka_exec.c'))
        body = tex[tex.index('int vka_astc_eligible('):]; body = body[:body.index('\n}')]
        self.assertIn('!t->pool ? 0 : pool_sparse(t->pool) ? 2 : 1', body)
        self.assertNotIn('NVN_TEXTURE_FLAGS_SPARSE', body)
        demote = tex[tex.index('static int vka_tex_demote_astc_locked(vka_img *im, VkCommandBuffer cb) {'):]
        self.assertRegex(demote[:demote.index('if (!n) return 0;')], r't_astc_off = 1;[^\n]*\n\s+vka_img \*n = img_create\(&t, &uf, im->base\);\n\s+t_astc_off = 0;')
        self.assertIn('vka_astc_copy_axis_ok(c->sr.xoffset, c->dr.xoffset, c->sr.width, aw, bw)', ex)

    def test_the_players_own_lines_win(self):
        """The level's lines are among the launcher's own, which start() and the readiness check put before Advanced, env.txt and the game's lines"""
        src = (SRC / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertEqual(src.count('MemLevel.lines('), 1)
        body = src[src.index('String settingsEnv('):]
        self.assertLess(body.index('MemLevel.lines('), body.index('return gpuNote;'))
        self.assertIn('settingsEnv(id, pack, genv);   // PEANUTS: pass the pack build for FPSLocker selection\n        genv.addAll(AdvancedSettings.lines(', src)
        scale = (SRC / 'ResScale.java').read_text(encoding='utf-8')
        self.assertIn('Prefs.of(c).contains(KEY) ? global(c) : MemLevel.scale(', scale)


if __name__ == '__main__': unittest.main()
