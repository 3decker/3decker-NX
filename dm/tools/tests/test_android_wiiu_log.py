"""3DECKER-NX: a Wii U game's report may carry a part of Cemu's log (android/app/src/main/java/dev/nxnative/android/WiiULog.java), by a list of the lines that
may go. Made-up logs: one full of private data, of which nothing goes; a crash, whose useful lines do. The log of the last game is kept when Cemu starts again.
With NX_CEMU_SRC (Cemu's source), each message that Cemu can write is tried with a name in every place a text can take."""
import os
import re
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import javarun

REPO = Path(__file__).resolve().parents[3]
APP = REPO / 'android/app/src'
NX = APP / 'main/java/dev/nxnative/android'
GAME, OTHER = '0005000010111111', '0005000010222222'
HOME = '.'.join(('192', '168', '1', '20'))

START = '''[21:10:00.100] ------- Init Cemu 0.5 -------
[21:10:00.101] Init Wii U memory space (base: 0x0000007512340000)
[21:10:00.102] mlc01 path: /storage/emulated/0/Android/data/x/files/cemu/mlc01
[21:10:00.103] RAM: 11234MB
[21:10:00.104] Platform: Android
[21:10:00.105] Used CPU extensions: NEON
[21:10:00.300] ------- Init Vulkan graphics backend -------
[21:10:00.310] Vulkan instance version: 1.3
[21:10:00.320] Using GPU: Adreno (TM) 750
[21:10:00.321] Driver version: Driver Build: 5ab5e4a123, I1234567890, 1700000000
Date: 11/20/23
Compiler Version: E031.45.02.01
Driver Branch: fulano-branch
[21:10:00.322] Driver version (as stored in device info): 2150957056
[21:10:01.000] Mounting title {id}
[21:10:01.100] ------- Loaded title -------
[21:10:01.101] TitleId: {hi}-{lo}
[21:10:01.102] TitleVersion: v32
[21:10:01.103] TitleRegion: EU
[21:10:01.104] Save path:   /storage/emulated/0/Android/data/x/files/cemu/mlc01/usr/save/00050000/10111111/user/80000001
[21:10:01.105] Shader cache file: shaderCache/transferable/{id}.bin
[21:10:01.106] RPX hash (updated): 1a2b3c4d
[21:10:01.200] ------- Active settings -------
[21:10:01.201] CPU-Mode: Multi-core recompiler (gameprofile)
[21:10:01.300] ------- Run title -------
'''


def game(tid): return start(tid)[start(tid).index('[21:10:01.000]'):]   # its lines, in a log that began with another


def start(tid=GAME): return START.format(id=tid, hi=tid[:8], lo=tid[8:])


# Made-up private data, in the forms Cemu writes it and in some it does not
PRIVATE = '''[21:10:02.000] Base: /storage/emulated/0/Juegos de Fulano/Mario [grupoX].wua
[21:10:02.001] Update: /storage/1A2B-3C4D/Fulano/update
[21:10:02.002] DLC: content://com.android.externalstorage.documents/tree/primary%3AFulano
[21:10:02.003] gameprofile path: /data/user/0/x/files/gameProfiles/default/Fulano.ini
[21:10:02.004] Failed to load "/storage/emulated/0/Fulano/game.rpx"
[21:10:02.005] Unable to open or create shader cache file "/storage/emulated/0/Fulano/x.bin"
[21:10:02.006] Activate graphic pack: Fulano's pack [preset: Mengano]
[21:10:02.007] Graphic pack "Fulano" prevents rendertarget size optimization. This warning can be ignored and is intended for graphic pack developers
[21:10:02.008] Account: fulano.x AccountId Fulano_Mii PersistentId 80000001
[21:10:02.009] Mii name: Mengano
[21:10:02.010] Friend request from Mengano (principal 1799999999)
[21:10:02.011] Serial number: FEM123456789
[21:10:02.012] deviceId 1a2b3c4d
[21:10:02.013] connect to {home}:443
[21:10:02.014] socket: fe80::1c2d:3eff:fe4f:5a6b closed
[21:10:02.015] curl https://account.nintendo.net/v1/api/people/fulano.x
[21:10:02.016] Controller: Fulano's DualSense 02:00:5e:00:53:01 connected
[21:10:02.017] disc key: 00112233445566778899aabbccddeeff
[21:10:02.018] ticket for 0005000010111111 key 00112233445566778899aabbccddeeff
[21:10:02.019] 00112233445566778899aabbccddeeff
[21:10:02.020] Loaded amiibo /storage/emulated/0/Fulano/amiibo.bin uid 04a1b2c3d4e5f6
[21:10:02.021] OSPanic!
[21:10:02.022] File: D:/build/mengano/main.cpp:12
[21:10:02.023] Msg: save of Fulano is damaged
[21:10:02.024] GLSL parsing failed for 00000000aabbccdd_0000000000000001: "ERROR: Fulano
ERROR: 0:12: 'Mengano' : undeclared identifier
"
[21:10:02.025] Using GPU: Fulano GPU
[21:10:02.026] Driver version: Fulano 12
[21:10:02.027] Failed to create graphics pipeline. Error -3 /storage/emulated/0/Fulano
[21:10:02.028] ------- Init Fulano -------
[21:10:02.029] TitleRegion: Fulano
[21:10:02.030] Loaded module 'fulano.rpl' with checksum 0x00000001
[21:10:02.031] fulano.x@example.com
[21:10:02.032] Truncating thread name Fulano because it was longer than 15 characters
Fulano
'''.format(home=HOME)
WORDS = ('fulano', 'mengano', 'juegos', 'grupox', '/storage', '/data', 'content:', '1a2b-3c4d', HOME, 'fe80', '02:00:5e', 'example.com', 'fem123', '80000001', '1799999999',
         '00112233', '04a1b2', 'nintendo', 'amiibo', 'mlc01', 'dualsense', '.wua', '.rpl', '4d6172696f', '46756c61', '0x0046', '0000007512340000', '.cpp', 'user')

CRASH = '''[21:12:03.500] Vulkan-Info: Pipeline creation failed due to invalid shader(s)
[21:12:03.600] Failed to create graphics pipeline. Error -13
[21:12:03.700] Unrecoverable error in Vulkan renderer
[21:12:03.701] Msg: failed to submit command buffer. Error -4
Error: signal 11:
Fault address 0x0000007512345678 host PC 0x0000007a11223344 LR 0x46756c616e6f2121 SP 0x0000007a00000010
Fault is in PPC address space: guest address 0x00005678
Host PC module /data/app/~~aBcD==/dev.x-1/lib/arm64/libCemuAndroid.so +0x1a2b3c (_ZN9LatteCP12processEv)
x0 =46756c616e6f2121 x1 =0000000000000001 x2 =0000000000000002 x3 =4d6172696f000000 
 0# handlerDumpingSignal(int, siginfo*, void*) in /data/app/~~aBcD==/dev.x-1/lib/arm64/libCemuAndroid.so
 1# 0x0000007A11223344 in /data/app/~~aBcD==/dev.x-1/lib/arm64/libCemuAndroid.so
 2# vkQueueSubmit in /data/user/0/dev.x/files/drivers/Fulano/vulkan.fulano.so
 3# __start_thread in /apex/com.android.runtime/lib64/bionic/libc.so
-----------------------------------------
   Game info
-----------------------------------------
Game: Fulano's Party
second line of the name
TitleId: {id}
RPXHash: 1a2b3c4d (Update: 1a2b3c4e)
-----------------------------------------
   Active PPC instance
-----------------------------------------
IP 0x02345678 LR 0x46756c61 Thread 0x10203040
r0 =46756c61 r1 =10203040 r2 =00000000 r3 =00000000 r4 =00000000 r5 =00000000 r6 =00000000 r7 =00000000
-----------------------------------------
   PPC stack trace
-----------------------------------------
[21:12:03.800] Trace starting at SP/r1 10203040
[21:12:03.801] SP 10203050 ReturnAddr 02345670   (coreinit.OSWaitEvent+0x14)
[21:12:03.802] SP 10203060 ReturnAddr 02345674   (fulano.saveMengano+0x10)
[21:12:03.803] SP 10203070 ReturnAddr 46756c61
-----------------------------------------
   PPC stack dump
-----------------------------------------
[0x10203040] 46756c61 6e6f0000 00000000 00000000 - 00000000 00000000 00000000 00000000
-----------------------------------------
   PPC threads
-----------------------------------------
10203040 Ent 02000100 IP 02345678 LR 0234567c RUNNING   Aff 010 Pri 16 Name Fulano
'''.replace('{id}', GAME)
USEFUL = ('Vulkan-Info: Pipeline creation failed', 'Failed to create graphics pipeline. Error -13', 'Msg: failed to submit command buffer. Error -4', 'Error: signal 11:',
          'Fault address data, host PC code, LR other, SP data', 'guest address code', 'Host PC module libCemuAndroid.so +0x1a2b3c (_ZN9LatteCP12processEv)',
          '0# in libCemuAndroid.so (handlerDumpingSignal(int, siginfo*, void*))', '1# in libCemuAndroid.so\n', '2# in (another library)', '3# in libc.so (__start_thread)',
          'RPXHash: 1a2b3c4d (Update: 1a2b3c4e)', 'IP code, LR data, Thread data', 'Trace starting at SP data',
          'SP data, ReturnAddr code (coreinit.OSWaitEvent+0x14)', 'SP data, ReturnAddr code\n', 'SP data, ReturnAddr data\n', 'Thread RUNNING Aff 010 Pri 16, Ent code, IP code, LR code')
JAVA_CRASH = '''Unhandled exception from java code
java.lang.IllegalStateException: cannot open /storage/emulated/0/Fulano/x
\tat info.cemu.cemu.emulation.EmulationActivity.onCreate(EmulationActivity.kt:120)
\tat com.fulano.Thing.run(Thing.java:1)
Caused by: java.io.FileNotFoundException: Fulano.wua
\t... 12 more
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Log(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='wiiulog_'))
        javarun.run(['javac', '-sourcepath', str(APP / 'main/java'), '-d', str(cls.tmp / 'c'), str(NX / 'WiiULog.java'), str(NX / 'Feedback.java'),
                     str(APP / 'jvmtest/java/dev/nxnative/android/WiiULogJvmTest.java')], check=True)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def java(self, *a):
        r = javarun.run(['java', '-cp', str(self.tmp / 'c'), 'dev.nxnative.android.WiiULogJvmTest', *map(str, a)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def put(self, name, text):
        p = self.tmp / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode('utf-8'))
        return p

    def clean(self, text, most=48000): return self.java('excerpt', self.put('log.txt', text), most)

    def nothing_private(self, out):
        for w in WORDS: self.assertNotIn(w, out.lower())

    def test_nothing_private_goes(self):
        out = self.clean(start() + PRIVATE + CRASH + JAVA_CRASH)
        self.nothing_private(out)
        for clock in ('21:10', '21:12'): self.assertNotIn(clock, out)   # seconds since the log began
        # line by line too: of this list only what has no private part in it
        got = [x for x in self.java('lines', self.put('p.txt', re.sub(r'(?m)^\[[0-9:.]{12}\] ', '', PRIVATE))).splitlines() if x != '-']
        self.assertEqual(got, ['OSPanic!', 'GLSL parsing failed for 00000000aabbccdd_0000000000000001'])

    def test_a_crash_says_where(self):
        out = self.clean(start() + PRIVATE + CRASH)
        for u in USEFUL: self.assertIn(u, out)
        for u in ('Init Cemu 0.5', 'Using GPU: Adreno (TM) 750', 'Driver Build: 5ab5e4a123', f'TitleId: {GAME[:8]}-{GAME[8:]}', 'TitleVersion: v32', 'CPU-Mode: Multi-core recompiler (gameprofile)',
                  '[+123.500] Vulkan-Info', 'other lines stayed on the phone'):
            self.assertIn(u, out.replace('[+123.400]', '[+123.500]'))
        out = self.clean(start() + JAVA_CRASH)
        for u in ('java.lang.IllegalStateException\n', 'at info.cemu.cemu.emulation.EmulationActivity.onCreate(EmulationActivity.kt:120)', 'Caused by: java.io.FileNotFoundException', '... 12 more'):
            self.assertIn(u, out)

    def test_size(self):
        noise = ''.join(f'[21:11:{i % 60:02d}.000] Unable to compile shader {i:016x}\n' for i in range(40000))
        for most in (48000, 16000):
            out = self.clean(start() + noise + CRASH, most)
            self.assertLessEqual(len(out), most)
            self.assertIn('Using GPU', out)
            for u in USEFUL: self.assertIn(u, out)
        same = self.clean(start() + '[21:11:00.000] Skipping drawcalls due to shader error\n' * 900 + CRASH)
        self.assertEqual(same.count('Skipping drawcalls'), 5)

    def test_only_this_game(self):
        two = start(OTHER) + '[21:11:00.000] Unable to compile shader 00000000deadbeef\n' + game(GAME) + CRASH
        out = self.clean(two)
        self.assertNotIn('deadbeef', out); self.assertNotIn(OTHER[8:], out)
        cemu, cache = self.tmp / 'f/cemu', self.tmp / 'cache'
        cache.mkdir(exist_ok=True)
        self.put('f/cemu/title_list_cache.xml', f'<title_list><title titleId="{GAME}" version="0"><name>A</name><path>/g/A &amp; B.wua</path></title>'
                 f'<title titleId="{OTHER}" version="0"><name>C</name><path>/g/C.wua</path></title></title_list>')
        log = self.put('f/cemu/log.txt', start() + PRIVATE + CRASH)
        got = self.java('report', cemu, cache, '/g/A & B.wua', 48000)
        self.assertTrue(got.startswith('true\n')); self.assertIn('Error: signal 11:', got); self.nothing_private(got)
        self.assertEqual(self.java('report', cemu, cache, '/g/C.wua', 48000), 'none')
        self.assertFalse((cache / 'wiiu-report-log.txt').exists())   # the one before does not stay for another game's report
        self.assertEqual(self.java('report', cemu, cache, '/g/unknown.wua', 48000), 'none')
        # Cemu starts again: the crash's log is kept, the menus' alone does not take its place
        self.assertEqual(self.java('keep', cemu), 'true')
        self.nothing_private((cemu / 'log-last-game.txt').read_text(encoding='utf-8'))   # never the log itself
        log.write_text('[21:20:00.000] ------- Init Cemu 0.5 -------\n', encoding='utf-8')
        self.assertEqual(self.java('report', cemu, cache, '-', 48000), 'none')   # the pause menu: the log now, never the last game's
        self.assertEqual(self.java('keep', cemu), 'false')
        self.assertIn('Error: signal 11:', self.java('report', cemu, cache, '/g/A & B.wua', 48000))
        log.write_text(start(OTHER), encoding='utf-8')
        self.assertIn(OTHER[8:], self.java('report', cemu, cache, '-', 48000))   # the pause menu: the game that runs
        self.assertEqual(self.java('keep', cemu), 'true')
        self.assertEqual(self.java('report', cemu, cache, '/g/A & B.wua', 48000), 'none')   # the last one only
        self.assertEqual(sorted(p.name for p in cemu.iterdir()), ['log-last-game.txt', 'log.txt', 'title_list_cache.xml'])
        self.assertEqual(self.java('switch', cemu / 'log-last-game.txt'), 'null')   # the Switch log's rules never see it

    def cemu(self, name, log, titles=(GAME, OTHER)):
        c = self.tmp / name / 'cemu'
        self.put(f'{name}/cemu/title_list_cache.xml', '<title_list>' + ''.join(f'<title titleId="{t}" version="0"><path>/g/{t}.wua</path></title>' for t in titles) + '</title_list>')
        if log is not None: self.put(f'{name}/cemu/log.txt', log)
        (self.tmp / 'cache').mkdir(exist_ok=True)
        return c

    def report(self, cemu, tid=None, most=48000): return self.java('report', cemu, self.tmp / 'cache', '-' if tid is None else f'/g/{tid}.wua', most)

    def test_a_long_log_of_two_games(self):
        noise = ''.join(f'[21:11:{i % 60:02d}.000] Unable to compile shader {i:016x}\n' for i in range(45000))
        self.assertGreater(len(noise), 2_400_000)
        c = self.cemu('long', start() + noise + game(OTHER) + noise + CRASH.replace(GAME, OTHER))
        self.assertEqual(self.report(c, GAME), 'none')   # the crash is the other game's
        for who in (OTHER, None):
            out = self.report(c, who)
            self.assertIn('Error: signal 11:', out); self.assertIn(f'TitleId: {OTHER[:8]}-{OTHER[8:]}', out); self.assertNotIn(GAME[8:], out); self.assertIn('Init Cemu 0.5', out)
        self.assertEqual(self.java('keep', c), 'true')
        self.assertTrue((c / 'log-last-game.txt').read_text(encoding='utf-8').startswith(OTHER + ' -\n'))

    def test_no_log_when_the_game_is_not_certain(self):
        loaded = '[21:11:00.000] ------- Loaded title -------\n'
        for name, log in (('no id at all', start() + loaded), ('another id', start() + CRASH.replace(GAME, OTHER)),
                          ('an id cut by the other process', start() + loaded + f'[21:11:00.001] TitleId: {OTHER[:8]}-10[21:11:00.002] RAM: 1MB\n'),
                          ('a mount cut', start() + '[21:11:00.000] Mounting title 00050000[21:11:00.002] RAM: 1MB\n' + CRASH),
                          ('mounted one, loaded another', start() + game(OTHER).replace(f'{OTHER[:8]}-{OTHER[8:]}', f'{GAME[:8]}-{GAME[8:]}'))):
            with self.subTest(name):
                c = self.cemu('unsure', log)
                for who in (GAME, OTHER, None): self.assertEqual(self.report(c, who), 'none')
                self.assertEqual(self.java('keep', c), 'false')
                self.assertFalse((c / 'log-last-game.txt').exists())
        # a newer log of a game that is not certain: the one kept is not offered in its place
        c = self.cemu('unsure2', start() + CRASH); self.java('keep', c)
        self.cemu('unsure2', start() + loaded)
        self.assertEqual(self.report(c, GAME), 'none')
        # a file with more than one game in it
        c = self.cemu('pack', start() + CRASH)
        for ids, offered in ((('0005000e10111111', GAME, '0005000c10111111'), True), ((GAME, OTHER), False)):
            self.put('pack/cemu/title_list_cache.xml', '<title_list>' + ''.join(f'<title titleId="{t}" version="0"><path>/g/{GAME}.wua</path></title>' for t in ids) + '</title_list>')
            self.assertEqual(self.report(c, GAME) != 'none', offered)

    def test_no_address_goes(self):
        for a in ('4a75616e', '4A75616E'.lower(), '004a7561', '0a4a7561', '4d617269'):   # "Juan", "Maria" and parts of them
            wide = a + a
            crash = '''Error: signal 11:
Fault address 0x{w} host PC 0x{w} LR 0x{w} SP 0x{w}
Fault address 0x00000000{a} host PC 0x0000007a00000000 LR 0x0000{a}0000 SP 0xb400{a}0000
Fault is in PPC address space: guest address 0x{a}
 0# 0x{w}
 1# 0x{w} in /data/app/x/libCemuAndroid.so
IP 0x{a} LR 0x{a} Thread 0x{a}
[21:12:03.800] Trace starting at SP {a} r1 = {a}
[21:12:03.800] Trace starting at SP/r1 {a}
[21:12:03.801] SP {a} ReturnAddr {a}
[21:12:03.801] SP {a} ReturnAddr {a}   (coreinit.OSWaitEvent+0x{a})
{a} Ent {a} IP {a} LR {a} RUNNING   Aff 010 Pri 16 Name x
[21:12:03.900] Invalid itHeaderType 0x{a}
[21:12:03.900] Recompiler was unable to link segment [0x{a}-0x{a}] to 0x{a}
[21:12:03.900] Texture readback is not supported for textures with modified resolution. Texture: {a} 64x64
[21:12:03.900] Failed to allocate memory for recompiler (0x{a})
[21:12:03.900] The title terminated the process by calling coreinit.exit(1249206638)
'''.replace('{a}', a).replace('{w}', wide)
            out = self.clean(start() + crash)
            self.assertIn('Error: signal 11:', out)
            self.assertNotIn(a, out.lower()); self.assertNotIn('1249206638', out)
            crashed = out[out.index('Error: signal'):]
            self.assertNotRegex(crashed, r'\b[0-9a-f]{5,}\b')
        kinds = self.java('lines', self.put('k.txt', '\n'.join(f'Fault is in PPC address space: guest address 0x{x}' for x in ('00000010', '02345678', '10203040', 'f4000000', '60000000')))).split('\n')
        self.assertEqual([k.rsplit(' ', 1)[1] for k in kinds if k], ['null', 'code', 'data', 'data', 'other'])
        self.assertIn('exit(-1)', self.clean(start() + 'The title terminated the process by calling coreinit.exit(-1)\n'))

    def test_what_is_kept_goes_with_its_game(self):
        last = self.tmp / 'gone/cemu/log-last-game.txt'
        def keep(save):
            c = self.cemu('gone', start() + CRASH)
            shutil.rmtree(c / 'mlc01', ignore_errors=True)
            if save: self.put(f'gone/cemu/mlc01/usr/save/{GAME[:8]}/{GAME[8:]}/user/x', 'x')
            self.assertEqual(self.java('keep', c), 'true'); self.java('tidy', c); self.assertTrue(last.exists())
            return c
        c = keep(False); self.cemu('gone', None, (OTHER,)); self.java('tidy', c); self.assertFalse(last.exists())   # not on Cemu's list
        c = keep(True); shutil.rmtree(c / f'mlc01/usr/save/{GAME[:8]}/{GAME[8:]}'); self.java('tidy', c); self.assertFalse(last.exists())   # its saves deleted
        c = keep(True); self.java('tidy', c)
        self.assertEqual((c / f'mlc01/usr/save/{GAME[:8]}/{GAME[8:]}/user/x').read_text(), 'x')   # it touches no save

    @unittest.skipUnless(os.environ.get('NX_CEMU_SRC'), 'NX_CEMU_SRC: Cemu\'s source')
    def test_every_message_of_cemu(self):
        """A name in each place where a message of Cemu puts something: none goes"""
        msgs = set()
        for p in (Path(os.environ['NX_CEMU_SRC']) / 'src').rglob('*'):
            if p.suffix not in ('.cpp', '.h', '.hpp'): continue
            for m in re.finditer(r'(?:cemuLog_log\w*\(LogType::\w+,\s*|CrashLog_WriteLine\(|UnrecoverableError\()(?:fmt::format\()?"((?:[^"\\]|\\.)*)"', p.read_text(encoding='utf-8', errors='replace')):
                msgs.add(m.group(1).replace('\\n', '').replace('\\"', '"').replace('\\t', ' ').replace("\\'", "'"))
        self.assertGreater(len(msgs), 700)
        msgs = sorted(msgs)
        for filler in ('Fulano', '/storage/emulated/0/Fulano', '12 Fulano'):
            text = '\n'.join(re.sub(r'\{[^{}]*\}|%[-0-9.]*(?:ll)?[a-z]', filler, x) for x in msgs)
            for src, out in zip(msgs, self.java('lines', self.put('m.txt', text)).splitlines()):
                self.assertNotIn('Fulano', out, src)
        # and each kind in the list is one that Cemu still writes
        forms = {re.sub(r'\{[^{}]*\}|%[-0-9.]*(?:ll)?[a-z]', '#', x).replace('0x#', '#').strip() for x in msgs}   # @: a number that is left out
        listed = re.findall(r'"((?:[^"\\]|\\.)*)"', re.search(r'String\[\] LINES = \{(.*?)\n    \};', re.sub(r'(?m)^\s*//.*$', '', (NX / 'WiiULog.java').read_text(encoding='utf-8')), re.S).group(1))
        listed = [x.replace('@', '#') for x in listed]
        self.assertGreater(len(listed), 150)
        loose = {re.sub(r'\b(true|false|supported|unsupported|not supported)$', '#', x) for x in forms} | forms
        gone = [x for x in listed if x not in forms and re.sub(r'\b(?:true|false|supported|unsupported|not supported)$', '#', x) not in loose and not (x.startswith('Msg: ') and x[5:] in forms)]
        self.assertEqual([x for x in gone if x not in HEADINGS], [])


HEADINGS = ('Game info', 'Active PPC instance', 'PPC stack trace', 'PPC threads', 'RPXHash: # (Update: #)')   # CrashLog_WriteHeader, sprintf


class Wiring(unittest.TestCase):
    def read(self, p): return (NX / p).read_text(encoding='utf-8')

    def test_only_wii_u_seen_first_and_off_when_unticked(self):
        f = self.read('FeedbackFlow.java')
        other = f.split('static void otherConsole(')[1].split('\n    }\n')[0]
        self.assertIn('OtherGames.consoleWord(OtherGames.WIIU).equals(console) ? wiiuLog(a, path) : null', other)
        self.assertNotIn('put("log', other)
        self.assertIn('log != null && attach.isChecked() ? log : null', f)
        self.assertIn('if (WiiULog.cleaned(log)) box.under(Ui.button(a, t(a, "See the logs")', f)
        self.assertIn('WiiULog.cleaned(log) ? WiiULog.cut(WiiULog.read(log), max) : Feedback.logExcerpt(log, max)', f)   # what was seen is what goes
        self.assertIn('OtherGames.core(k), null);', self.read('EmuReportActivity.java'))

    def test_kept_before_cemu_starts(self):
        n = self.read('NxApp.java').split('void attachBaseContext(')[1].split('\n    }\n')[0]
        self.assertIn('WiiU.keepLog(this);', n)
        k = self.read('WiiU.java').split('static void keepLog(')[1]
        self.assertIn('!p.equals(pkg + ":wiiu") && !p.equals(pkg + ":wiiu_emu")', k)

    def test_backups_leave_the_logs_out_and_nothing_else_of_cemu(self):
        res = APP / 'main/res/xml'
        parts = [ET.parse(res / 'backup_rules.xml').getroot(), *ET.parse(res / 'data_extraction_rules.xml').getroot()]
        self.assertEqual([p.tag for p in parts], ['full-backup-content', 'cloud-backup', 'device-transfer'])
        for p in parts:
            self.assertEqual({x.tag for x in p}, {'exclude'})   # one include would leave everything else out
            out = [x.get('path').rstrip('/') for x in p if x.get('domain') == 'external']
            self.assertEqual(sorted(x for x in out if x.split('/')[0] == 'cemu'), ['cemu/keys.txt', 'cemu/log-last-game.txt', 'cemu/log.txt'])
            def kept(f): return not any(f == x or f.startswith(x + '/') for x in out)
            for f in ('cemu/log.txt', 'cemu/log-last-game.txt', 'cemu/keys.txt'): self.assertFalse(kept(f), (p.tag, f))
            for f in (f'cemu/mlc01/usr/save/{GAME[:8]}/{GAME[8:]}/user/80000001/save.dat', 'cemu/mlc01/usr/save/system/act/80000001/account.dat', 'cemu/mlc01/usr/title/x', 'cemu/settings.xml',
                      'cemu/title_list_cache.xml', 'cemu/controllerProfiles/controller0.xml', 'cemu/shaderCache/transferable/x.bin', 'cemu/graphicPacks/x', 'cemu/gameProfiles/x.ini'):
                self.assertTrue(kept(f), (p.tag, f))
        java = self.read('WiiULog.java')
        self.assertIn('LOG = "log.txt", LAST = "log-last-game.txt"', java)
        self.assertIn('WiiULog.tidy(new File(ext, "cemu"));', self.read('OtherGames.java'))

    def test_the_privacy_text_says_it(self):
        es, en = (REPO / 'PRIVACY.md').read_text(encoding='utf-8').split('\n## English\n')
        self.assertIn('registro de Cemu', es); self.assertIn("Cemu's log", en)
        self.assertIn('copias de seguridad de Android', es); self.assertIn("Android's backups", en)
        self.assertIn("Cemu's log", (REPO / 'README.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
