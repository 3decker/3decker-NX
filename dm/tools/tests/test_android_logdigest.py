"""The launcher's digest of a run's log (LogDigest.java with android/app/src/jvmtest's LogDigestJvmTest; ExitWatch's "The game stopped unexpectedly" notice): on the
same synthetic logs and exit records it prints what dm/tools/log_digest.py prints in the sections it keeps (the first line, verdict with its likely cause, crash,
[RED] / error lines, rules), also for a log longer than the part it reads (line numbers counted from the file's start); every regex of dm/tools/log_rules.tsv and
log_noise.tsv compiles under Java's java.util.regex; its key-line patterns are scripts/bug_report.py's; its redaction is the tool's; the notice's likely cause
and doc link; and the APK takes the tables from dm/tools at build time, never from a copy. The JVM parts are skipped without a JDK."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import log_digest as L   # noqa: E402
from test_log_digest import CRASH, TID, frames, start   # noqa: E402

JAVA_DIR = REPO / 'android/app/src/main/java/dev/nxnative/android'
SRC = [JAVA_DIR / 'LogDigest.java', JAVA_DIR / 'ExitNotice.java', JAVA_DIR / 'Errors.java', REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/LogDigestJvmTest.java']
RULES, NOISE, ERRORS = REPO / 'dm/tools/log_rules.tsv', REPO / 'dm/tools/log_noise.tsv', REPO / 'dm/tools/errors.tsv'
GRADLE = REPO / 'android/app/build.gradle'
DOCS = 'https://github.com/3decker/3decker-NX/blob/main/'

NONE, SIGNALED, LOW_MEMORY, CRASH_NATIVE = -1, 2, 3, 5
RUN = f'v=1\ntitle={TID}\nname=Test Game\npid=1234\nstart=1700000000000\nstate=running\nlog={TID}-20261109-101010.log\n'
KEPT = ('== log digest', '-- error', '-- Settings changed from the defaults', '-- verdict', '-- crash', '-- [RED] / error lines', '-- rules')


def sections(text):
    """{first line of a section: its lines} for the sections the launcher keeps; lines in parentheses (notes) left out"""
    out, cur = {}, None
    for line in text.split('\n'):
        if line.startswith(('-- ', '== ')):
            cur = next((k for k in KEPT if line.startswith(k)), None)
            if cur: out[cur] = [line]
            continue
        if cur and line and not line.startswith('('): out[cur].append(line)
    return out


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class LauncherDigest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='logdigest_'))
        javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(cls.tmp / 'classes'), *map(str, SRC)], check=True, capture_output=True, text=True)
        cls.n = 0

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def java(self, *a):
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-cp', str(self.tmp / 'classes'), 'dev.nxnative.android.LogDigestJvmTest', *map(str, a)],
                           capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def file(self, text, name=None):
        if text is None: return '-'
        type(self).n += 1
        p = self.tmp / (name or f'f{self.n}')
        p.write_text(text, encoding='utf-8', newline='')
        return p

    def both(self, lines, record=None, reason=NONE, status=0, desc=None, bg=False, tail=1 << 21):
        """(the tool's sections, the launcher's sections, the launcher's verdict line fields) for one log"""
        d = self.tmp / f'run{self.n}'; d.mkdir(); type(self).n += 1
        log = d / f'{TID}-20261109-101010.log'
        log.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='')
        rec = L.parse_record(record or '')
        rec.update({'android_reason': str(reason), 'android_status': str(status), 'android_description': desc or '', 'android_importance': '400' if bg else '100'})
        dg = L.Digest(L.load_rules(), L.load_symptoms())
        with L.resolve(log).open_log() as f:
            for line in f: dg.feed(line)
        py = L.render(dg.result(log.name, log.stat().st_size, rec))
        out = self.java('digest', RULES, NOISE, log, self.file(record), reason, status, desc or '-', int(bg), tail, ERRORS)
        text, _, verdict = out.rpartition('== verdict ')
        return sections(py), sections(text), verdict.rstrip('\n').split('\t')

    def same(self, *a, **kw):
        py, jv, v = self.both(*a, **kw)
        self.assertEqual(jv, py)
        return py, v

    def test_crash(self):
        py, v = self.same(start() + frames(2) + CRASH, RUN + 'state=native\nsig=11\n', CRASH_NATIVE, 11)
        self.assertEqual(v[:2], ['crashed', 'crash-segv'])
        self.assertEqual(v[2], DOCS + 'peanuts-docs/agents/05-debugging.md#reading-a-crash-report')
        self.assertEqual(v[3], 'The game crashed reading or writing memory it should not (SIGSEGV).')   # the notice's line under its own sentence
        self.assertIn('  first game frame: main+0x8109d8', py['-- crash'])

    def test_host_fatal(self):
        _, v = self.same(start()[:20] + ['[dm] FATAL the game files /storage/emulated/0/Switch2/Game/romfs (rom:) are missing: neither a folder nor a RomFS image',
                                         '[dm] CRASH sig=6 addr=0x1 pc=abort+0xa0 lr=abort+0x7c sp=0x1'], RUN + 'state=native\nsig=6\n', CRASH_NATIVE, 6)
        self.assertEqual(v[:2], ['host_fatal', 'romfs-missing'])

    def test_gpu(self):
        _, v = self.same(start() + frames(2) + ['[dm] [RED] vk: upload batch 12: the wait failed after 0.01 s (-4: the device is lost)',
                                                '[dm] [RED] vk: GPU hang: queue; fence 9 not reached in 6.0 s: nothing more is submitted',
                                                '[dm] received GPU hang: graceful exit'], RUN, 1, 0)
        self.assertEqual(v[:2], ['driver_lost', 'gpu-hang'])
        self.assertTrue(v[2].startswith(DOCS + 'peanuts-docs/reference/rendering.md#'))

    def test_a_crash_of_the_game_is_not_the_drivers(self):   # 3DECKER-NX: report #7634, and the two lines that say "the device lost" of something else
        _, v = self.same(start() + frames(2) + ['[dm] [vk] dispatches left out: 3 (drawing off or the device lost)',
                                                '[dm] [RED] vk: psolist.bin holds only zeros (the device lost power while it was written): dropped',
                                                '[dm] CRASH sig=11 addr=0x10 pc=main+0x1000 lr=main+0x2000 sp=0x3000',
                                                '[dm] GPU at crash: timeline done 41, queued 45, reserved 46; 4 handed over and not done; no GPU hang declared'],
                         RUN + 'state=native\nsig=11\n', CRASH_NATIVE, 11)
        self.assertEqual(v[0], 'crashed')

    def test_memory_and_android_kills(self):
        _, v = self.same(start() + frames(1) + ['[dm] [RED] mmap: out of memory'], RUN, LOW_MEMORY, 0, bg=True)
        self.assertEqual(v[:2], ['out_of_memory', 'oom-line'])
        for r, d_ in ((13, 'MemoryLimiter:AnonSwap'), (17, None)):   # 3DECKER-NX: Android 17's limit for each app
            for bg in (False, True):
                _, v = self.same(start() + frames(1), RUN, r, 0, d_, bg=bg)
                self.assertEqual(v[0], 'out_of_memory')
        for r, d_ in ((3, 'SwipeUpClean'), (13, 'SwipeUpClean'), (13, '[Swipe-up clean] manual_swipUpClean')):   # 3DECKER-NX: swiped away (report #3483)
            for bg in (False, True):
                _, v = self.same(start() + frames(1), RUN, r, 0, d_, bg=bg)
                self.assertEqual(v[0], 'stopped', (r, d_, bg))
        _, v = self.same(start() + frames(1), RUN, SIGNALED, 9, 'killed by lmkd')
        self.assertEqual(v[:4], ['out_of_memory', '-', '-', '-'])          # no line says why: no likely cause, no link
        _, v = self.same(start() + frames(1), RUN, SIGNALED, 9)
        self.assertEqual(v[0], 'killed')

    def test_java_crash(self):
        _, v = self.same(start() + ['[RED] crash: uncaught exception on thread main, the game process ends',
                                    '[RED] crash: java.lang.IllegalStateException: DM_TEST_CRASH=java: a test crash on purpose',
                                    '[RED] crash: \tat dev.nxnative.android.X.run(X.java:1)'], RUN + 'state=java\n', 4)
        self.assertEqual(v[:2], ['java_crash', 'java-crash'])
        self.assertEqual(v[3], '-')   # its cause is the notice's sentence: not said twice

    def test_watchdog_and_cut_short(self):
        _, v = self.same(start() + frames(1) + ['[dm] [RED] watchdog: no progress since second 40, stuck at tick 12 / stage present', '[dm] CRASH sig=14 pc=0x1'],
                         RUN + 'state=native\nsig=14\n', CRASH_NATIVE, 14)
        self.assertEqual(v[:2], ['hang', 'watchdog'])
        py, v = self.same(start()[:22], RUN)
        self.assertEqual(v[0], 'cut_short')
        self.assertIn('It stopped before stage 6.', py['-- verdict'][1])

    def test_many_groups_keys_and_paths(self):
        lines = start() + [f'[dm] [RED] svc: unknown thing kind{chr(97 + i)} at /storage/emulated/0/Android/data/dev.nxnative.android/files/x{i}' for i in range(20)]
        lines += ['title_key = 0123456789abcdef0123456789abcdef', '[dm] [RED] ' + 'long line ' * 40, '[dm] [RED] naïve ünïcode ' + 'é' * 300]
        py, _ = self.same(lines, RUN, 1, 0)
        self.assertIn('  +7 more groups', py['-- [RED] / error lines'])
        # PEANUTS(upstream-candidate): flatten groups without repeated list copies.
        self.assertNotIn('0123456789abcdef', ''.join(line for group in py.values() for line in group))

    def test_long_log_tail(self):
        """a log longer than the part read: the launcher reads its end and numbers its lines from the file's start"""
        end = start() + frames(2) + CRASH
        filler = [f'[dm] audio #0 device callbacks {i}: 96–96 frames each, in these 2000, 0 underruns' for i in range(3000)]
        size = len(('\n'.join(end) + '\n').encode())
        py, v = self.same(filler + end, RUN + 'state=native\n', CRASH_NATIVE, 11, tail=size + 40)   # starts inside the filler, in the middle of a line
        self.assertTrue(py['== log digest'][0].startswith(f'== log digest: {TID}-20261109-101010.log ({3000 + len(end)} lines'))
        self.assertEqual(v[1], 'crash-segv')

    ADV = ['[nxlaunch] [adv] DM_VK_PIPELINE_CACHE=0 (Advanced, game)', '[nxlaunch] [adv] DM_FOO=/storage/emulated/0/Android/data/dev.nxnative.android/files/x (env.txt)',
           '[nxlaunch] [adv] DM_SAVE=<path> (Extra environment)']

    def test_adv_block(self):
        """the overrides the player set, from the log's [adv] lines: same block in both digests, "none" once, nothing for a log without them"""
        py, _ = self.same(start()[:3] + self.ADV + start()[3:] + frames(1), RUN, 1, 0)
        self.assertEqual(py['-- Settings changed from the defaults'][0], '-- Settings changed from the defaults (3)')
        self.assertIn('  DM_VK_PIPELINE_CACHE=0 (Advanced, game)', py['-- Settings changed from the defaults'])
        self.assertNotIn('/storage/emulated', ''.join(py['-- Settings changed from the defaults']))
        py, _ = self.same(start()[:3] + ['[nxlaunch] [adv] none: no Advanced row is set and no DM_ line of env.txt or Extra environment'] + start()[3:], RUN, 1, 0)
        self.assertEqual(py['-- Settings changed from the defaults'], ['-- Settings changed from the defaults: none'])
        py, _ = self.same(start() + frames(1), RUN, 1, 0)
        self.assertNotIn('-- Settings changed from the defaults', py)

    def test_adv_block_when_the_tail_misses_the_start(self):
        end = start() + frames(2) + CRASH
        filler = [f'[dm] audio #0 device callbacks {i}: 96–96 frames each, in these 2000, 0 underruns' for i in range(3000)]
        size = len(('\n'.join(end) + '\n').encode())
        py, _ = self.same(self.ADV + filler + end, RUN + 'state=native\n', CRASH_NATIVE, 11, tail=size + 40)
        self.assertEqual(py['-- Settings changed from the defaults'][0], '-- Settings changed from the defaults (3)')

    # ---- the error catalogue (dm/tools/errors.tsv): the same id, texts, technical line and fact in both, for each kind of end
    def error(self, lines, record=RUN + 'state=native\n', reason=CRASH_NATIVE, status=11, **kw):
        py, _ = self.same(start() + frames(1) + lines, record, reason, status, **kw)
        return py.get('-- error', [])

    def test_errors_crashes(self):
        segv = '[dm] fault: code 1 (SEGV_MAPERR: nothing mapped there), {}, 2 fault hooks did not claim it'
        cases = {
            'crash-game-null': CRASH,
            'crash-host-guest': ['[dm] CRASH sig=11 addr=0x40f5710000 pc=0x714ca59f7c (libnxhost.so+0x394f7c) lr=0x714ca59e70 (libnxhost.so+0x394e70) sp=0x70ee3877c0',
                                 '[dm] fault: code 2 (SEGV_ACCERR: mapped, no permission), read, 2 fault hooks did not claim it'],
            'crash-host': ['[dm] CRASH sig=11 addr=0x8 pc=0x714ca59f7c (libnxlaunch.so+0x4f7c) lr=0x714ca59e70 (libnxlaunch.so+0x4e70) sp=0x70ee3877c0'],
            'crash-game-jump': ['[dm] CRASH sig=11 addr=0 pc=0 lr=main+0x31c10 sp=0x70ee3877c0', segv.format('read')],
            'crash-driver': ['[dm] CRASH sig=11 addr=0x18 pc=0x7a1 (vulkan.adreno.so+0x1234) lr=0x7a2 (vulkan.adreno.so+0x1000) sp=0x70ee3877c0'],
            'crash-mod': ['[dm] subsdk9 comes from a mod and is an exlaunch-style hook module: shared module memory for its hooks',
                          '[dm] CRASH sig=11 addr=0x18 pc=subsdk9+0x40 lr=main+0x10 sp=0x1'],
            'crash-game-unmapped': ['[dm] CRASH sig=11 addr=0x4030001000 pc=main+0x40 lr=main+0x10 sp=0x1', segv.format('write')],
            'crash-stack': ['[dm] CRASH sig=11 addr=0x70ee37f7c0 pc=main+0x40 lr=main+0x10 sp=0x70ee3877c0'],
            'crash-cpu': ['[dm] CRASH sig=4 addr=main+0x44 pc=main+0x44 lr=main+0x10 sp=0x1'],
            'crash-game': ['[dm] CRASH sig=11 addr=0x5000000000 pc=sdk+0x44 lr=main+0x10 sp=0x1'],
            'crash-system': ['[dm] CRASH sig=11 addr=0x5000000000 pc=memcpy+0x44 lr=0x77 (libfoo.so+0x10) sp=0x1'],
        }
        for want, lines in cases.items():
            with self.subTest(want=want):
                e = self.error(lines)
                self.assertTrue(e and e[1].startswith(f'  {want}: '), e)
                self.assertTrue(e[3].startswith(f'  tech: {want}: SIG'), e)
        e = self.error(CRASH)
        self.assertEqual(e[3], '  tech: crash-game-null: SIGSEGV, address 0x100, pc main+0x8109d8, lr main+0x8109d0')
        self.assertEqual(e[4], '  fact: crash sig=11 fault=- access=- pc=game:main lr=game:main addr=null ready=pass')
        e = self.error(cases['crash-host-guest'])
        self.assertIn('read of 0x40f5710000 (accerr), pc libnxhost.so+0x394f7c, lr libnxhost.so+0x394e70', e[3])
        # the host's crash thread line (crash.c): the guest code that called the host last, in the technical line and the crash section, the same in Java
        guest = "thread 0x51 'MainThread', last svc 0x1d from main+0x31c10, last svcs 0x18 0x1c 0x1d; main build 0123abcd"
        py, _ = self.same(start() + frames(1) + cases['crash-host-guest'] + ['[dm] crash thread: ' + guest], RUN + 'state=native\n', CRASH_NATIVE, 11)
        self.assertTrue(py['-- error'][3].endswith(", guest call main+0x31c10 (svc 0x1d, thread 'MainThread')"), py['-- error'])
        self.assertIn('  guest: ' + guest, py['-- crash'])
        e = self.error(cases['crash-host'] + ['[dm] crash thread: not a guest thread; main build -'])
        self.assertNotIn('guest call', e[3])
        # SIGBUS on a mapped file (the shader library, vka_shlib.c) with pc in the host: the storage, not a host bug
        e = self.error(['[dm] CRASH sig=7 addr=0x7b00001000 pc=0x714ca59f7c (libnxhost.so+0x394f7c) lr=0x714ca59e70 (libnxhost.so+0x394e70) sp=0x70ee3877c0',
                        '[dm] fault: code 2 (BUS_ADRERR: nonexistent physical address), read, 2 fault hooks did not claim it'])
        self.assertTrue(e[1].startswith('  crash-storage: '), e)
        # abort() in a system library called from the GPU driver: the driver's
        e = self.error(['[dm] CRASH sig=6 addr=0x1 pc=abort+0xa0 lr=0x7a2 (vulkan.adreno.so+0x1000) sp=0x1'])
        self.assertTrue(e[1].startswith('  crash-driver: '), e)

    def test_errors_a32_short_heap(self):
        """3DECKER-NX: New Super Mario Bros. U Deluxe on an AYN Thor (reports 260/286): a 32-bit null fault in translated code on a heap region the log calls short is
        the phone's missing room below 4 GB, not "a function the app does not provide"; without the heap line, or with a fault elsewhere, it stays as it was"""
        heap = ("[dm] [RED] a32: the heap region is 1536 MB, less than a console's 2,048 MB: this phone's Android leaves no larger free range below 4 GB. A game that sizes "
                "its heaps by it can run out at its start (New Super Mario Bros. U Deluxe needs more than 1,604 MB, Luigi's Mansion 2 HD more than 1,664 MB)")
        los = "[dm] [RED] a32: Android's large object space gave nothing: the mapping below the free range is /memfd:jit-cache"
        fault = '[dm] a32: the fault (write 0x0) is in the translation of main+0x8f5b60 (guest 0x8f5b60)'
        crash = ['[dm] CRASH sig=11 addr=0 pc=0x7a12345678 lr=0x7a12340000 sp=0x70ee3877c0',
                 '[dm] fault: code 1 (SEGV_MAPERR: nothing mapped there), write, 2 fault hooks did not claim it']
        filler = [f'[dm] [vk] note {i:05d} ' + 'x' * 90 for i in range(800)]
        for lines, want in (([heap, los] + frames(1) + [fault] + crash, 'crash-a32-heap-short'),
                            ([heap] + filler + frames(1) + [fault] + crash, 'crash-a32-heap-short'),   # the heap line long before the launcher's tail
                            ([los] + frames(1) + [fault] + crash, 'crash-game-jump'),                   # no short heap said: as before
                            ([heap] + frames(1) + crash, 'crash-game-jump'),                            # not a fault in 32-bit code
                            ([heap] + frames(1) + [fault.replace('0x0)', '0x5000000000)')] + crash, 'crash-game-jump'),   # its fault not near 0
                            # a null the game passed to a host function (a pool its failed allocation left empty; Fold6 at 1,546 MB, 2026-12-22): after the crash line
                            ([heap] + frames(1) + ['[dm] [RED] BufferInitialize: pool has no storage (pool 0x0 flags 0 offset 0 size 0x1400)',
                              '[dm] CRASH sig=11 addr=0x4 pc=0x6ef74b9ae4 (libnxhost.so+0x4b8ae4) lr=0x6ef7628f04 (libnxhost.so+0x627f04) sp=0x5a8111a0',
                              '[dm] fault: code 1 (SEGV_MAPERR: nothing mapped there), read, 3 fault hooks did not claim it',
                              '[dm] a32: the crash is in a host function the game called'], 'crash-a32-heap-short')):
            with self.subTest(want=want, n=len(lines)):
                py, jv, _ = self.both(start() + lines, RUN + 'state=native\n', CRASH_NATIVE, 11, tail=8 << 10)
                self.assertEqual(jv['-- error'], py['-- error'])
                self.assertTrue(py['-- error'][1].startswith(f'  {want}: '), py['-- error'])
        # not started on so small a region (a32_host_app.c too_short_stop, report #3841): the same words, from the FATAL line
        py, jv, _ = self.both(start() + [heap, "[dm] FATAL a32: too little 32-bit memory: this phone's Android leaves 1230 MB in one piece and New Super Mario Bros. U Deluxe 1.0.2 closes with 1230 MB; "
                                         "not started (DM_A32_SHORT_START=1 starts it all the same)"], RUN + 'state=native\n', CRASH_NATIVE, 6, tail=8 << 10)
        self.assertEqual(jv['-- error'], py['-- error'])
        self.assertTrue(py['-- error'][1].startswith('  crash-a32-heap-short: This phone is short of 32-bit memory for this game'), py['-- error'])
        e = self.error([heap] + [fault] + crash)
        self.assertTrue(e[1].startswith('  crash-a32-heap-short: This phone is short of 32-bit memory for this game'), e)
        self.assertEqual(e[4], '  fact: crash sig=11 fault=maperr access=write pc=wild lr=wild addr=null heap32=1536 ready=pass')

    def test_errors_a_damaged_game_file(self):
        # 3DECKER-NX: the crash report's line about a game file whose bytes do not match their stored hash (dm/host/fs_reads.h), after the crash line; the lines around it name no damage
        crash = ['[dm] CRASH sig=11 addr=0x4d8b758fb982f8e pc=sdk+0x50a378 lr=main+0x11405a4 sp=0x402b446850',
                 '[dm] fault: code 1 (SEGV_MAPERR: nothing mapped there), write, 2 fault hooks did not claim it']
        bad = '[dm] [RED] fs: the game file Some Map.bfres is damaged on this phone: its 1014200 bytes do not match the SHA-256 stored with them'
        holes = '[dm] [RED] fs: the game file content:/Tex/A.bntx.zs is damaged on this phone: it and 7 more that the game asked for begin with zeros'   # a strong sign, no checksum compared: "most likely"
        for lines, want in ((crash + [holes], 'crash-file-holes: Your copy of the game is most likely damaged.'), (crash + [holes, bad], 'crash-file-damaged'), (crash + [bad, '[dm] file reads: the last 9 game files read: 1 damaged, 0 not checked'], 'crash-file-damaged'),
                            (crash + ['[dm] file reads: the last 9 game files read: 0 damaged, 0 not checked'], 'crash-game')):
            with self.subTest(want=want):
                e = self.error(lines)
                self.assertTrue(e[1].startswith(f'  {want}'), e)

    def test_errors_a_damaged_prepared_game(self):
        # 3DECKER-NX: a prepared shader that does not unpack (vka_shlib.c), minutes before the crash; a shader the driver or the device refused is no damage
        crash = ['[dm] CRASH sig=11 addr=0x18 pc=main+0x40 lr=main+0x10 sp=0x1']
        red = '[dm] [RED] vk: shader 80a7289ace814b35 (vertex): %s; its draws are skipped'
        for why, want in (('zstd: Error strings stripped (0 of 4932 bytes)', 'pack-damaged'), ('not SPIR-V (first word 0)', 'pack-damaged'),
                          ('no memory to unpack it (4932 bytes)', 'crash-game-null'), ('vkCreateShaderModule -3 (variant 0 of 80a7289ace814b35)', 'crash-game-null')):
            with self.subTest(why=why):
                e = self.error([red % why] + crash)
                self.assertTrue(e[1].startswith(f'  {want}: '), e)

    def test_errors_a_damaged_file_stops_the_game(self):
        # 3DECKER-NX: the game stops itself on a file it read as zeros (report 8143) and the host checks that file as it ends (fs_reads.h fs_stop_check): the notice says to import again
        stop = ['[dm] FATAL nn::diag abort: TeamFourCC 0: the team fourCC code does not match']
        bad = '[dm] [RED] fs: the game file Some Map.xxx is damaged on this phone: its 1014200 bytes do not match the SHA-256 stored with them'
        io = ["[dm] the game's fatal error: LowLevelFatalError [File:Unknown] [Line: 64] I/O Error ' (Not Found)'", '[dm] FATAL game aborted']   # Mortal Kombat 1 (report 3716): a container's table
        utoc = '[dm] [RED] fs: the game file MK12/Content/Paks/global.utoc is damaged on this phone: its first bytes are not those of an Unreal container'
        holes = '[dm] [RED] fs: the game file content:/Tex/A.bntx.zs is damaged on this phone: it and 7 more that the game asked for begin with zeros'   # s2/dm/host/hle_fs.c, before the game's own abort
        for lines, want in (([holes] + io[1:], 'game-file-holes: Your copy of the game is most likely damaged.'), ([holes] + stop + [bad], 'game-file-damaged'), (stop + [bad], 'game-file-damaged'), (stop, 'game-file-bad'), (io[:1] + [utoc] + io[1:], 'game-file-damaged'), (io, 'game-abort')):
            with self.subTest(want=want, lines=lines[0]):
                e = self.error(lines, RUN + 'state=running\n', 1, 42)
                self.assertTrue(e[1].startswith(f'  {want}'), e)

    def test_the_id_a_report_says(self):
        """What 2.1.9 finds out about damaged files waits for the owner's yes (Feedback.SEND_DAMAGED): beside the error that the player reads, the verdict has the id 2.1.8 finds in the same log"""
        crash = ['[dm] CRASH sig=11 addr=0x18 pc=main+0x40 lr=main+0x10 sp=0x1', '[dm] fault: code 1 (SEGV_MAPERR: nothing mapped there), read, 2 fault hooks did not claim it']
        bad = '[dm] [RED] fs: the game file Some Map.xxx is damaged on this phone: its 1014200 bytes do not match the SHA-256 stored with them'
        holes = '[dm] [RED] fs: the game file content:/Tex/A.bntx.zs is damaged on this phone: it and 7 more that the game asked for begin with zeros'
        pack = '[dm] [RED] vk: shader 80a7289ace814b35 (vertex): zstd: Error strings stripped (0 of 4932 bytes); its draws are skipped'
        cook, abort = ['[dm] FATAL nn::diag abort: TeamFourCC 0: the team fourCC code does not match'], ['[dm] FATAL game aborted']
        seen = set()
        for lines, found, before in ((crash + [bad], 'crash-file-damaged', 'crash-file-damaged'), (crash + [holes], 'crash-file-holes', 'crash-game-null'), (crash + [holes, bad], 'crash-file-damaged', 'crash-file-damaged'),
                                     ([pack] + crash, 'pack-damaged', 'crash-game-null'), ([pack] + crash + [bad], 'crash-file-damaged', 'crash-file-damaged'), ([bad] + crash, 'crash-file-damaged', 'crash-game-null'), (crash, 'crash-game-null', 'crash-game-null'),
                                     (cook + [bad], 'game-file-damaged', 'game-file-bad'), ([holes] + abort, 'game-file-holes', 'game-abort'), ([bad] + abort, 'game-file-damaged', 'game-abort'), ([pack] + abort, 'pack-damaged', 'game-abort'), (abort, 'game-abort', 'game-abort')):
            with self.subTest(found=found, before=before, first=lines[0]):
                py, jv, v = self.both(start() + frames(1) + lines, *((RUN + 'state=native\n', CRASH_NATIVE, 11) if crash[0] in lines else (RUN + 'state=running\n', 1, 42)))
                self.assertEqual(jv['-- error'], py['-- error']); self.assertTrue(jv['-- error'][1].startswith(f'  {found}: '), jv['-- error'])
                self.assertEqual(v[4], before); seen.add(found)
        new = {'game-file-damaged', 'game-file-holes', 'crash-file-holes', 'pack-damaged'}
        self.assertLessEqual(new, seen)
        rows = [r.split('\t') for r in ERRORS.read_text(encoding='utf-8').split('\n') if r and not r.startswith('#')][1:]
        self.assertEqual({r[0] for r in rows if re.search(r'files=|pack=', r[1])}, new | {'crash-file-damaged'})   # a new row of this kind needs its place here

    def test_errors_a_pipeline_left_out(self):
        # 3DECKER-NX: Arm's compiler crashed and the next start leaves the pipeline out (vka_pso.c build_explain); made without optimization first, or not noted: the driver's crash alone
        crash = ['[dm] CRASH sig=11 addr=0x40 pc=0x769949bb18 (libGLES_mali.so+0x1c0fb18) lr=0x769949bb00 (libGLES_mali.so+0x1c0fb00) sp=0x758038e080']
        memo = '[dm] [vk] graphics crash memory: the driver crashed on the pipeline of shaders 6abe555a43b05dd4 be98fd576faf99ac, '
        for end, want in (('left out at the next starts', 'crash-driver-left-out'), ('made without optimization at the next start', 'crash-driver'), ('not noted', 'crash-driver')):
            with self.subTest(end=end):
                e = self.error(crash + [memo + end])
                self.assertTrue(e[1].startswith(f'  {want}: '), e)

    def test_errors_facts_before_the_tail(self):
        # a mod's module line far before the launcher's tail (past its 64 KiB head): the launcher's digest still names the mod, as the tool's (whole log) does
        filler = [f'[dm] [vk] note {i:05d} ' + 'x' * 90 for i in range(800)]
        lines = (start() + filler + ['[dm] subsdk9 comes from a mod and is an exlaunch-style hook module: shared module memory for its hooks'] + filler[:60]
                 + frames(1) + ['[dm] CRASH sig=11 addr=0x18 pc=main+0x40 lr=subsdk9+0x10 sp=0x1'])
        py, jv, _ = self.both(lines, RUN + 'state=native\n', CRASH_NATIVE, 11, tail=8 << 10)   # the [RED] counts differ: the launcher counts its tail's only
        self.assertEqual(jv['-- error'], py['-- error'])
        self.assertTrue(py['-- error'][1].startswith('  crash-mod: A mod\'s code (subsdk9) crashed the game.'), py['-- error'])

    def test_errors_try_anyway(self):
        py, _ = self.same([x.replace(': PASS;', ': FAIL;') for x in start()] + frames(1) + CRASH, RUN + 'state=native\n', CRASH_NATIVE, 11)
        self.assertTrue(py['-- error'][1].startswith('  crash-try-anyway: '))

    def test_errors_standard_apk_on_android_12(self):
        """3DECKER-NX: reports 756, 769, 771: the standard APK on Android 12 after Try anyway: the notice names the APK to get, whether the host ended the run or it crashed;
        elsewhere the same FATAL line is the driver's"""
        def ready(gpu, sdk, missing):
            return [f'[nxlaunch] [readiness] 01008FE00E2F6000: FAIL; {gpu}/unknown, Vulkan 1.4.368; RAM 11.0 GiB, Android SDK {sdk}; missing (required): {missing}; the player chose Try anyway'
                    if '[readiness] ' in x else x for x in start()]
        old, adreno, mali = 'Android 13 or newer, Vulkan 1.3 loader', 'Adreno (TM) 725', 'Mali-G78'
        fatal = ['[dm] [RED] vk: Vulkan instance 1.1: the replay needs 1.3', '[dm] FATAL Vulkan did not start on this phone: Vulkan instance 1.1: the replay needs 1.3']
        null = ['[dm] CRASH sig=11 addr=0 pc=0 lr=0x6eb4764ee8 (libnxhost.so+0x5dcee8) sp=0x6ea3dfb710']
        native = RUN + 'state=native\n'
        self.assertTrue(any('[readiness] ' in x for x in start()))
        for head, lines, rec, reason, status, want in ((ready(adreno, 32, old), fatal, RUN, 1, 43, 'needs-legacy-apk'), (ready(mali, 31, old), fatal, RUN, 1, 43, 'needs-mali-apk'),
                                                       (ready(adreno, 32, old), fatal, RUN, NONE, 0, 'needs-legacy-apk'),
                                                       (ready(adreno, 32, old), null, native, CRASH_NATIVE, 11, 'needs-legacy-apk'),
                                                       (ready(adreno, 34, 'Vulkan 1.3 GPU driver'), fatal, RUN, 1, 43, 'vulkan-start'),
                                                       (ready(adreno, 34, 'Vulkan 1.3 GPU driver'), null, native, CRASH_NATIVE, 11, 'crash-try-anyway')):
            with self.subTest(want=want, reason=reason):
                py, _ = self.same(head + lines, rec, reason, status)
                self.assertTrue(py['-- error'][1].startswith(f'  {want}: '), py['-- error'])

    def test_errors_untested_version(self):
        """3DECKER-NX: a game started in a version the profile does not list (reports 489, 498): the notice names the version to add; without the line, as before"""
        # as a run's log has it: RunVersions' own prefix (RunVersionsJvmTest) after the one Native.note adds (reports 4494, 4559, 4562: with only one accepted, they said not-supported)
        line = '[nxlaunch] [nxlaunch] version not supported: runs 0 (base); this app supports 1.9.589692'
        filler = [f'[dm] [vk] note {i:05d} ' + 'x' * 90 for i in range(800)]
        ended, native = RUN.replace('state=running', 'state=host_exit') + 'rc=1\n', RUN + 'state=native\n'
        for lines, rec, reason, status, want in (([], ended, 1, 1, 'untested-version'), (CRASH, native, CRASH_NATIVE, 11, 'crash-untested-version'),
                                                 ([], RUN, LOW_MEMORY, 0, 'oom-android'), (['[dm] [RED] vk: VK_ERROR_DEVICE_LOST in vkQueueSubmit'], RUN, 1, 0, 'gpu-lost')):
            for mid in ([], filler):   # the line in the launcher's tail, and long before it
                with self.subTest(want=want, far=bool(mid)):
                    py, jv, _ = self.both(start() + [line] + mid + frames(1) + lines, rec, reason, status, tail=8 << 10)
                    self.assertEqual(jv['-- error'], py['-- error'])
                    self.assertTrue(py['-- error'][1].startswith(f'  {want}: '), py['-- error'])
        py, _ = self.same(start() + [line] + frames(1) + CRASH, native, CRASH_NATIVE, 11)
        self.assertEqual(py['-- error'][1], '  crash-untested-version: The game was started in a version this app was not made for.')
        self.assertEqual(py['-- error'][2], '  do: This app supports this version of the game: 1.9.589692. Add that version, then go to the game\'s page › Build › Prepare again.')
        self.assertIn('addr=null version="0 (base)" supported="1.9.589692" ready=pass', py['-- error'][4])
        py, _ = self.same(start() + [line.replace('[nxlaunch] ', '', 1)] + frames(1) + CRASH, native, CRASH_NATIVE, 11)   # one prefix: read too
        self.assertTrue(py['-- error'][1].startswith('  crash-untested-version: '))
        self.assertTrue(self.error([], ended, 1, 1)[1].startswith('  not-supported: '))
        self.assertTrue(self.error(CRASH)[1].startswith('  crash-game-null: '))

    def test_errors_ends(self):
        lost = ['[dm] [RED] vk: VK_ERROR_DEVICE_LOST in vkQueueSubmit']
        self.assertTrue(self.error(lost, RUN, 1, 0)[1].startswith('  gpu-lost: '))
        self.assertTrue(self.error([], RUN, 13, 0, desc='MemoryLimiter:AnonSwap')[1].startswith('  oom-app-limit: '))   # 3DECKER-NX
        self.assertTrue(self.error([], RUN, 17, 0, bg=True)[1].startswith('  oom-app-limit-background: '))
        self.assertTrue(self.error([], RUN, LOW_MEMORY, 0)[1].startswith('  oom-android: '))
        self.assertTrue(self.error([], RUN, LOW_MEMORY, 0, bg=True)[1].startswith('  oom-background: '))
        self.assertTrue(self.error([], RUN, SIGNALED, 9)[1].startswith('  killed-unknown: '))
        fatal = ['[dm] FATAL the game files /storage/emulated/0/Switch2/Game/romfs (rom:) are missing: neither a folder nor a RomFS image',
                 '[dm] CRASH sig=6 addr=0x1 pc=abort+0xa0 lr=abort+0x7c sp=0x1']
        e = self.error(fatal, RUN + 'state=native\n', CRASH_NATIVE, 6)
        self.assertTrue(e[1].startswith('  files-missing: '), e)
        self.assertIn('[romfs-missing] L', e[3])
        self.assertEqual(self.error([], RUN.replace('state=running', 'state=stopped'), NONE, 0), [])   # stopped by the player: no error

    def test_crlf(self):
        self.same([x + '\r' for x in start() + CRASH], RUN + 'state=native\n', CRASH_NATIVE, 11)

    def test_tables_compile_in_java(self):
        """every regex of both tables compiles under java.util.regex, with the same rows the tool reads"""
        for kind, path, rows in (('rules', RULES, L.load_rules()), ('noise', NOISE, L.load_noise()), ('errors', ERRORS, L.load_errors())):
            out = self.java('table', kind, path).split('\n')
            self.assertEqual([x for x in out if x], [f'ok {r["id"]}' for r in rows], kind)
        bad = self.file('id\tkind\tregex\tcause\tmeaning\tdoc\nx\tcrash\t(?P<n>a)\tc\tm\t\n')
        self.assertTrue(self.java('table', 'rules', bad).startswith('bad '))

    def test_meanings_match_java(self):
        """every rule has a meaning and Java and Python read the same meaning"""
        py_rules = L.load_rules()
        for r in py_rules:
            self.assertTrue(r['meaning'], f"{r['id']} has no meaning")
            self.assertTrue(r['meaning'].endswith('.'), f"{r['id']}: meaning must end with a period")
        out = self.java('meanings', RULES).splitlines()
        jv_map = dict(line.split('\t', 1) for line in out if '\t' in line)
        for r in py_rules:
            self.assertIn(r['id'], jv_map)
            self.assertEqual(jv_map[r['id']], r['meaning'], f"meaning mismatch for {r['id']}")

    def test_key_patterns_are_bug_reports(self):
        k1, k2 = self.java('keys').split('\n')[:2]
        self.assertEqual([k1, k2], [L.KEY_LINE.pattern.replace("\\'", "'"), L.KEY_LINE2.pattern])

    def test_redact_is_the_tools(self):
        # PEANUTS: construct the synthetic home path so the publish scan can distinguish this redaction fixture.
        lines = ['[dm] [RED] at 0x7a8d5de3b0 in /system/lib64/libc.so', '/storage/emulated/0/Android/data/dev.nxnative.android/files/logs/a.log', '/data/user/0/dev.x/cache/y',
                 '/data/app/~~a==/dev.nxnative.android-b==/base.apk', '/sdcard/Switch2/x', '/storage/1234-ABCD/g', '/'.join(('', 'home', 'someone', 'x')), 'abc' * 80,
                 'f' * 40, 'é' * 250]
        out = self.java('redact', self.file('\n'.join(lines))).split('\n')
        self.assertEqual(out[:len(lines)], [L.redact(x) for x in lines])

    # PEANUTS(upstream-candidate) begin: the log stays over the picture only for a host failure, not for a game's own FATAL text (Dead Cells' first start)
    def test_game_fatal_text_is_not_a_failure(self):
        cases = [
            ('[dm] [game] src/tool/File.hx:91: FATAL : Could not read save file.\n[dm] [nvn] frame 60', '0'),
            ('[dm] FATAL TSD layout mismatch', '1'),
            ('FATAL open main.patched.bin', '1'),
            ('[dm] [game] fine\nCRASH sig=11 pc=0x1234', '1'),
            ('[dm] [nvn] frame 60', '0'),
        ]
        for text, want in cases:
            with self.subTest(text=text):
                self.assertEqual(self.java('failed', self.file(text)).strip(), want)
        # the tail's 2 KB window starts at a byte offset: a game's FATAL line cut before its "[game] " is not counted, a whole host FATAL line after it is
        cut = [
            ('ol/File.hx:91: FATAL : Could not read save file.\n[dm] [nvn] frame 60', '0'),
            ('ol/File.hx:91: FATAL : Could not read save file.\n[dm] FATAL TSD layout mismatch', '1'),
            ('ol/File.hx:91: FATAL : Could not read save file.', '0'),
        ]
        for text, want in cut:
            with self.subTest(cut=text):
                self.assertEqual(self.java('failed-cut', self.file(text)).strip(), want)
    # PEANUTS(upstream-candidate) end


class Packaging(unittest.TestCase):
    def test_tables_come_from_dm_tools(self):
        g = GRADLE.read_text(encoding='utf-8')
        self.assertIn("tasks.register('nxDigestAssets', Sync)", g)
        self.assertIn("from(new File(repo, 'dm/tools')) { include 'log_rules.tsv', 'log_noise.tsv', 'errors.tsv' }", g)
        self.assertIn("into layout.buildDirectory.dir('generated/nxdigest/assets/digest')", g)
        self.assertIn("dependsOn nxDigest", g)
        src = (JAVA_DIR / 'LogDigest.java').read_text(encoding='utf-8')
        self.assertIn('RULES_ASSET = "digest/log_rules.tsv", NOISE_ASSET = "digest/log_noise.tsv"', src)
        self.assertIn('ASSET = "digest/errors.tsv"', (JAVA_DIR / 'Errors.java').read_text(encoding='utf-8'))
        copies = [p for p in [*(REPO / 'android').rglob('log_*.tsv'), *(REPO / 'android').rglob('errors.tsv')] if 'build' not in p.relative_to(REPO / 'android').parts
                  and REPO / 'android/s2lib/src/main/assets/s2' not in p.parents]   # 3DECKER-NX: nor the assets import_s2.py makes there for a build (not in git)
        self.assertEqual(copies, [], 'a hand copy of a digest table in android/')

    def test_docs_base_is_this_projects_repository(self):   # 3DECKER-NX: the notice's links open this project's own repository, where the updater looks too
        u = (JAVA_DIR / 'UpdateCheck.java').read_text(encoding='utf-8')
        self.assertIn('REPO = "3decker/3decker-NX"', u)
        self.assertIn(f'DOCS_BASE = "{DOCS}"', (JAVA_DIR / 'LogDigest.java').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
