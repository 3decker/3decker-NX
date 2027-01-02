"""3DECKER-NX: the four facts that a report takes from the run's log since 2.1.7 (Feedback.fromLog, agreed by the project's owner on 2027-01-01): the game's own files read before a closing, what was
not drawn, the missing shaders and the graphics memory. With made-up private data in every place of the log's lines: none of it may leave the phone, in those lines or in the log's part."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import javarun

REPO = Path(__file__).resolve().parents[3]
J = REPO / 'android/app/src/main/java/dev/nxnative/android'
T = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android'
NEW = ('last_files', 'not_drawn', 'missing_shaders', 'graphics_memory', 'stuck_at', 'file_check')
OFF, ON = '[nxlaunch] this start: mods off, cheats off', '[nxlaunch] this start: mods on, cheats off'
READS = '[dm] last reads of game files, the newest first: '
LOG = f'''[nxlaunch] build 1
{OFF}
[vk] image cache limit 2048 MiB: images 0 MiB, MemTotal 7500 MiB, MemAvailable 3000 MiB (reserve 900), image heap 7000 MiB, budget 6500 MiB, usage 100 MiB
[RED] vk: shader 00112233445566aa (program stage 1) is not in the shader library
[vk] missing shader 00112233445566aa: pixel, control 2200 bytes at main+0x12ab, code 4096 bytes at subsdk1+0x99; key made at SetShaders, its bytes now give another key
[RED] vk: shader 00112233445566bb (program stage 0) is not in the shader library
[vk] missing shader 00112233445566bb: control at 0x7f12345678 (in no module) cannot be read, code at none; key made when is not known
[vk] render conditions per frame: 3.00 asked, 2.50 said no: 12.25 draws left out, 1.00 of them on counters no report wrote, read from memory (4 in this run; DM_VK_RC_UNWRITTEN=1 draws those, DM_RENDER_COND=0 everything)
[vk] texture serial 12 256x128 format 0x26 (3 levels) begins where serial 9 does (9 levels, the GPU's content): an image of its own, not shared (DM_VK_MIP_PREFIX=1 shares it)
[vk] image cache limit 1500 MiB: images 1400 MiB, MemTotal 7500 MiB, MemAvailable 300 MiB (reserve 900), image heap 7000 MiB, budget 6500 MiB, usage 6000 MiB
[dm] CRASH sig=11
{READS}Mobj_Item.bfres +0 0x12000, pakchunk0-Switch.pak +0x41a2b000 0x10000, 00112233445566778899aabbccddeeff.bundle +0x10 0x2000
'''
# 2.1.9: a stop's lines as hle_thread.c stopped_thread writes them, the skipped draws' and the damaged shaders'
STOP = '''[dm] stopped picture: 20 s: 0x1001 'MainThread' in a mutex for 18.0 s, held by 0x1014 'AnaSecreta'; stack: main+0x10
[dm] stopped picture: 20 s: 0x1014 'AnaSecreta' in no guest wait, in svc 0xb; stack: main+0x20
[dm] stopped picture: 0x1014 guest stack: [0]main+0x20 | x19=0x41424344
[dm] stopped picture: 50 s: 0x1001 'MainThread' in a mutex for 48.2 s, held by 0x1014 'AnaSecreta'; stack: main+0x12ab sdk+0x99 subsdk12+0x1 MiMod+0x44 main+0x41424344 main+0x5 main+0x6 main+0x7 main+0x8 main+0x9
[dm] stopped picture: 50 s: 0x1014 'AnaSecreta' in no guest wait, runs at main+0x1f00000 (from rtld+0), main+0x1f00004, (host code); stack:
[dm] stopped picture: 50 s: 0x1020 'x' in a mutex' in a mutex for 30.0 s, its word 0x41424344 names no live thread; stack: main+0x1
[dm] stopped picture: 50 s: 0x1021 '' in an address for 3.0 s; stack: main+0x2
[dm] stopped picture: 50 s: 0x1022 'a' in a mutex for 9.0 s, held by 0x2000 'AnaSecreta'; stack:
[dm] stopped picture: 50 s: 0x1023 'a' in no guest wait, in a host wait; stack: main+0x3
[dm] stopped picture: 50 s: 0x1024 'a' in no guest wait, ended
[dm] stopped picture: 50 s: 0x1025 'a' in no guest wait, not read; stack:
'''
STUCK = ('no picture for 50 s | main thread: a mutex for 48.2 s held by thread 2; stack main+0x12ab sdk+0x99 module+0x1 module+0x44 ? main+0x5 main+0x6 main+0x7 | thread 2: runs at main+0x1f00000 from rtld+0x0, main+0x1f00004, host'
         ' | thread 3: a mutex for 30.0 s held by no thread; stack main+0x1 | thread 4: an address for 3.0 s; stack main+0x2 | thread 5: a mutex for 9.0 s held by another thread | thread 6: in the host; stack main+0x3 | thread 7: ended | thread 8: not read')
SKIPS = '''[dm] [RED] vk: 72 % of draws skipped over the last 300 frames (causes: shaders missing from the pack 417, pipelines not made 3, AnaSecreta 7): the pack's shader library lacks shaders
[dm] [RED] vk: shader 00112233445566dd (tess control): zstd: Data corruption detected (4096 of 9000 bytes); its draws are skipped
[dm] [RED] vk: shader 00112233445566ee (?): not SPIR-V (first word 0x41424344); its draws are skipped
[dm] [RED] vk: shader 00112233445566ff (fragment): AnaSecreta; its draws are skipped
'''
# what must never be in a report, each with something of a player
PRIVATE = ['AnaSecreta', 'ana@correo.es', '203.0.113.77', '/storage/emulated/0', 'Mis Juegos', 'save:/Ana.sav', 'MiMod', '4c:5e:0c:11:22:33', 'ghp_' + 'a1B2' * 6]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Facts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='facts_'))
        src = (J / 'Feedback.java').read_text(encoding='utf-8'); cls.was, cls.was2 = 'SEND_FILE_CHECK = false', 'SEND_DAMAGED = false'
        (cls.tmp / 'src').mkdir(); (cls.tmp / 'src/Feedback.java').write_text(src.replace(cls.was, 'SEND_FILE_CHECK = true', 1).replace(cls.was2, 'SEND_DAMAGED = true', 1), encoding='utf-8', newline='')
        for d, feedback in ((cls.tmp, J / 'Feedback.java'), (cls.tmp / 'on', cls.tmp / 'src/Feedback.java')):   # on: the app the day the owner says yes to file_check and to the damaged files
            javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(d), str(feedback)] + [str(J / f'{n}.java') for n in ('GpuStop', 'ExitNotice', 'SendOnce', 'NewLines')] + [str(T / 'ReportFactsJvmTest.java')], check=True)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def report(self, log, *more, on=False):
        """({line: value} of the report, without the log, the log's part)"""
        f = self.tmp / 'run.log'; f.write_bytes(log.encode('utf-8'))
        r = javarun.run(['java', '-Dfile.encoding=UTF-8', '-cp', str(self.tmp / 'on' if on else self.tmp), 'dev.nxnative.android.ReportFactsJvmTest', str(f), *more], stdout=subprocess.PIPE)
        self.assertEqual(r.returncode, 0)
        text = r.stdout if isinstance(r.stdout, str) else r.stdout.decode('utf-8'); self.all = text
        a, b, c = text.split('\n--\n', 2)
        return dict(l.split(': ', 1) for l in a.split('\n')), b, c

    def test_the_four_lines(self):
        m, without, log = self.report(LOG)
        self.assertEqual(m['last_files'], 'Mobj_Item.bfres +0 0x12000 | pakchunk0-Switch.pak +0x41a2b000 0x10000 | 00112233….bundle +0x10 0x2000')
        self.assertEqual(m['not_drawn'], 'render conditions: 3.00 asked, 2.50 said no, 12.25 draws left out per frame | texture 256x128 format 0x26 levels 3 over one of levels 9')
        self.assertEqual(m['missing_shaders'], '00112233445566aa stage 1 pixel control 2200 at main+0x12ab code 4096 at subsdk1+0x99 made set now other | 00112233445566bb stage 0 made ?')
        self.assertEqual(m['graphics_memory'], 'images 1400 of 1500 MiB, used 6000, free 500, limit 6500, heap 7000 MiB')
        self.assertEqual(without, 'format: 1\ncategory: crash')   # the log left out: none of them
        for stays in 'last reads of game', 'missing shader ', 'render conditions per', 'begins where serial', '0x7f12345678': self.assertNotIn(stays, log)   # the log's own lines stay on the phone

    def test_where_it_is_stuck_and_what_was_skipped(self):
        on = self.report(OFF + '\n' + STOP + SKIPS, on=True)[0]
        self.assertEqual(on['missing_shaders'], '00112233445566dd tess control damaged | 00112233445566ee ? damaged')   # with the owner's yes (SEND_DAMAGED)
        m, without, log = self.report(OFF + '\n' + STOP + SKIPS)
        self.assertEqual(m['stuck_at'], STUCK)   # the last stop's, whole
        self.assertEqual(m['not_drawn'], '72 % of draws skipped: shaders missing from the pack 417, pipelines not made 3')
        self.assertNotIn('missing_shaders', m)   # as 2.1.8: it does not name them
        self.assertEqual(without, 'format: 1\ncategory: crash')
        for v in ('AnaSecreta', 'MainThread', 'MiMod', '0x41424344', '0x10', 'zstd'): self.assertNotRegex('\n'.join(m.values()), re.escape(v) + r'(?![0-9a-f])', v)
        self.assertNotIn('stopped picture', log)   # the engine's own lines stay on the phone
        for bad in ('no picture for 5 s | AnaSecreta', 'main thread: a mutex for 1.0 s held by Ana', 'thread 2: runs at main+0x41424344', 'thread 2: runs at main+0x1; stack Ana+0x1'): self.assertNotIn('Ana', self.report(OFF + '\n', 'stuck_at', bad)[0].get('stuck_at', ''))
        self.assertNotIn('stuck_at', self.report(OFF + '\n', 'stuck_at', 'thread 2: runs at main+0x41424344')[0])
        self.assertEqual(self.report(SKIPS.replace('pipelines not made 3', 'pipelines not made 1094861636'))[0]['not_drawn'], '72 % of draws skipped: shaders missing from the pack 417')

    def test_the_check_of_the_file_it_stopped_at(self):
        """New data that waits for the owner's yes (SEND_FILE_CHECK): nothing of it is sent, whoever made the line. With it on: one fixed word of fs_stop_check's lines, never the file; the words
        are read from fs_reads.h, so a change there is seen here"""
        self.assertEqual((J / 'Feedback.java').read_text(encoding='utf-8').count(self.was), 1, 'sending it needs the yes of the owner')
        host = (REPO / 'dm/host/fs_reads.h').read_text(encoding='utf-8')
        self.assertIn('"[dm] fs: the game stopped; %s: %s%s\\n"', host)
        whole, other = 'as it was imported (its SHA-256 matches)', ", but the game got other first bytes than a container's"
        for s in ('"not checked: "', f'"{whole}"', f'"{other}"', '"the file it names"', '"a container\'s table"', '"a file whose first bytes it read as zeros"'): self.assertIn(s, host)
        line = lambda said, what="a container's table": f'[dm] fs: the game stopped; {what}: {said}\n'
        red = '[dm] [RED] fs: the game file MK12/Content/Paks/global.utoc is damaged on this phone: its first bytes are not those of an Unreal container\n'
        none, w, d = line('not checked: no stored hash'), line(whole), line(whole + other)
        for log, word in ((w, 'whole'), (line(whole, 'the file it names'), 'whole'), (line(whole, 'a file whose first bytes it read as zeros'), 'whole'), (none, 'not checked'), (line('not checked: ?'), 'not checked'), (d, 'read differently'),
                          (w + none, 'not checked'), (none + w, 'not checked'), (w + d + none, 'read differently'), (d + w, 'read differently'),
                          (red + w, None), (w + red, None), (line('AnaSecreta'), None), (line(whole + ' AnaSecreta'), None), (line(whole, 'AnaSecreta.sav'), None), ('x ' + w, None)):
            with self.subTest(log):
                m, without, part = self.report('[nxlaunch] build 1\n' + log, on=True)
                self.assertEqual(m.get('file_check'), word); self.assertNotIn('file_check', without)
                for stays in ('the game stopped;', 'global.utoc', 'AnaSecreta'): self.assertNotIn(stays, self.all)
                self.report('[nxlaunch] build 1\n' + log)
                for stays in ('file_check', 'whole', 'not checked', 'read differently', 'SHA-256', 'the game stopped;', 'global.utoc', 'AnaSecreta'): self.assertNotIn(stays, self.all)
        for bad in ('whole AnaSecreta', 'damaged', 'AnaSecreta'): self.assertNotIn('file_check', self.report('[nxlaunch] build 1\n', 'file_check', bad, on=True)[0])
        self.assertEqual(self.report('[nxlaunch] build 1\n', 'file_check', 'AnaSecreta | whole', on=True)[0]['file_check'], 'whole')
        for word in ('whole', 'not checked', 'read differently'): self.assertNotIn('file_check', self.report('[nxlaunch] build 1\n', 'file_check', word)[0])

    def test_a_damaged_file_as_2_1_8_sent_it(self):
        """SEND_DAMAGED is off: the line with the damaged file goes after a crash, as in 2.1.8, and not when the game stopped itself (fs_stop_check writes the same words); a damaged shader is not listed,
        whoever made the line; and a report's crash_id is what 2.1.8 finds"""
        self.assertEqual((J / 'Feedback.java').read_text(encoding='utf-8').count(self.was2), 1, 'sending it needs the yes of the owner')
        self.assertIn('c.put("crash_id", Feedback.crashId(v.error.id, v.idBefore))', (J / 'FeedbackFlow.java').read_text(encoding='utf-8'))
        red = lambda name: f'[dm] [RED] fs: the game file {name} is damaged on this phone: its 4096 bytes do not match the SHA-256 stored with them\n'
        start, crash, far = '[nxlaunch] build 1\n', '[dm] CRASH sig=11 addr=0 pc=main+0x1\n', ''.join(f'[dm] step {i} {i * 7919}\n' for i in range(3000))
        for log, sent, stays in ((start + red('a.ucas') + '[dm] FATAL game aborted\n', (), ('a.ucas',)), (start + far + red('a.ucas') + '[dm] FATAL game aborted\n', (), ('a.ucas',)), (start + crash + red('b.ucas'), ('b.ucas',), ()),
                                 (start + red('a.ucas') + crash + red('b.ucas'), ('b.ucas',), ('a.ucas',)), (start + far + red('a.ucas') + crash + red('b.ucas') + far, ('b.ucas',), ('a.ucas',)),
                                 (start + crash + '[dm] [RED] fs: the game file c.ucas is damaged on this phone: it and 7 more that the game asked for begin with zeros\n', (), ('c.ucas',))):
            with self.subTest(log[-200:]):
                self.report(log)
                for w in sent: self.assertIn(w, self.all)
                for w in stays: self.assertNotIn(w, self.all)
        self.assertIn('a.ucas', self.report(start + red('a.ucas'), on=True)[2])
        item = '00112233445566dd vertex damaged'
        self.assertNotIn('missing_shaders', self.report(start, 'missing_shaders', item)[0]); self.assertEqual(self.report(start, 'missing_shaders', item, on=True)[0]['missing_shaders'], item)

    def test_no_text_promises_what_is_not_sent(self):
        """SEND_FILE_CHECK, SEND_MK1_30FPS and SEND_DAMAGED are off: the note under the report (in every language), the privacy text and the history of changes say nothing of them"""
        app = REPO / 'android/app/src/main'
        note = (J / 'FeedbackFlow.java').read_text(encoding='utf-8'); self.assertNotIn('file_check', note)
        key = re.search(r'FROM_LOG_NOTE = "([^"]*)"', note).group(1); self.assertNotIn('could not read', key)
        for f in sorted((app / 'assets/3decker-nx/i18n').glob('*.tsv')):
            t = f.read_text(encoding='utf-8'); self.assertNotIn('file_check', t, f.name); self.assertNotIn('did not find or could not read', t, f.name); self.assertEqual(t.count('\n' + key + '\t'), 1, f.name)
        privacy = (REPO / 'PRIVACY.md').read_text(encoding='utf-8')
        for text in ('Mortal Kombat 1 ', 'Mortal Kombat 1,', 'sin comprobar o leído', 'not checked or read', 'file_check', 'no se pudieron leer', 'could not be read'): self.assertNotIn(text, privacy)
        history = (app / 'assets/3decker-nx/history.tsv').read_text(encoding='utf-8')
        for text in ('2.1.9-reportes-archivo-palabra', '2.1.9-mortal-kombat-1-motivo', 'códigos de los gráficos que no se pudieron leer', 'codes of the graphics that could not be read'): self.assertNotIn(text, history)

    def test_no_number_can_hold_the_games_memory(self):
        """Four letters read as a number (0x41424344, 1094861636) in each place of the log's lines: the item goes without it, or not at all"""
        big, hx = '1094861636', '0x41424344'
        for a, b in (('control 2200', 'control ' + big), ('code 4096', 'code ' + big), ('main+0x12ab', 'main+' + hx), ('subsdk1+0x99', 'subsdk1+' + hx), ('256x128', big + 'x128'), ('256x128', '256x' + big), ('format 0x26', 'format ' + hx),
                     ('(3 levels)', f'({big} levels)'), ('(9 levels', f'({big} levels'), ('3.00 asked', big + '.00 asked'), ('12.25 draws', big + '.25 draws'), ('limit 1500', 'limit ' + big), ('usage 6000', 'usage ' + big),
                     ('+0x41a2b000 0x10000', '+0x4142434445464748 0x10000'), ('+0x41a2b000 0x10000', '+0x41a2b000 0x414243444')):
            with self.subTest(b):
                self.assertIn(a, LOG); self.report(LOG.replace(a, b)); text = self.all
                for v in (big, hx, '0x4142434445464748', '0x414243444'): self.assertNotIn(v, text.split('\n--\n')[0])
                self.assertNotIn('0x7f12345678', text)
        for l, v in (('not_drawn', f'texture 256x128x1 format {hx} read empty'), ('missing_shaders', f'00112233445566aa stage 1 pixel control {big} at none code 1 at none'), ('graphics_memory', f'images {big} of 1 MiB')):
            self.assertNotIn(l, self.report(OFF + '\n', l, v)[0])   # also when something else made the line

    def test_no_box_no_lines(self):
        """A build without the service has no box to leave the log out with: those lines do not go"""
        flow = (J / 'FeedbackFlow.java').read_text(encoding='utf-8')
        self.assertIn('boolean[] noLog = {Feedback.SEND_URL.isEmpty()};', flow)
        self.assertIn('ReportHints.with(noLog[0] ? Feedback.withoutLog(base) : base', flow)
        self.assertIn('boolean auto = !Feedback.SEND_URL.isEmpty();', flow)

    def test_no_line_without_its_fact(self):
        self.assertEqual(set(self.report('[nxlaunch] build 1\n[dm] CRASH sig=11\n')[0]), {'format', 'category'})

    def test_with_mods_or_without_knowing_no_file_is_named(self):
        for start in (ON, '[nxlaunch] x', OFF + '\n' + ON): self.assertNotIn('last_files', self.report(LOG.replace(OFF, start))[0])

    def test_made_up_private_data_stays(self):
        for p in PRIVATE:
            own = f'{p}.pak'
            log = (LOG.replace('Mobj_Item.bfres', own).replace('at main+0x12ab', f'at {p.replace(" ", "")}+0x12ab').replace('said no:', f'said no ({p}):')
                   .replace('usage 6000 MiB', f'usage 6000 MiB {p}').replace('not shared (', f'not shared {p} (').replace('at SetShaders', f'at SetShaders {p}'))
            log = log.replace('[dm] CRASH', f'[vk] missing shader 00112233445566cc: {p}, control 1 bytes at main+0x1, code 1 bytes at main+0x1; key made at SetShaders\n[dm] CRASH')
            m, _, part = self.report(log)
            word = p in ('AnaSecreta', 'MiMod', 'Mis Juegos')
            for k in NEW[1:] if word else NEW: self.assertNotIn(p, m.get(k, ''), (p, k))
            if not word: self.assertNotIn(p, part)   # (a bare word in an old line of the engine is no name the filter can know: nothing of a player is written there)
        # a name of the game's data that is only a word cannot be told from a person's: what keeps a player's own out is where it is read from (the game's image, and no mods)
        for bad in ('Partida de Ana.sav', 'Mi juego.nsp', 'prod.keys', 'copia.zip', 'sub/otro.pak', 'C:\\Users\\Ana\\x.pak', 'niño.pak', '<b>.pak', 'a`b.pak', 'token=abc.pak'):
            m, _, _ = self.report(LOG.replace('Mobj_Item.bfres', bad))
            self.assertEqual(m['last_files'], 'pakchunk0-Switch.pak +0x41a2b000 0x10000 | 00112233….bundle +0x10 0x2000', bad)

    def test_a_line_made_elsewhere_is_looked_at_again(self):
        m, _, _ = self.report(LOG, 'last_files', '/storage/emulated/0/Ana/x.pak +0 0x1 | save:/Ana.sav | ok.pak +0 0x1', 'not_drawn', 'Ana | texture 1x1x1 format 0x1 read empty', 'missing_shaders', 'Ana', 'graphics_memory', 'images 1 of 2 MiB at home')
        self.assertEqual((m['last_files'], m['not_drawn']), ('ok.pak +0 0x1', 'texture 1x1x1 format 0x1 read empty'))
        self.assertNotIn('missing_shaders', m); self.assertNotIn('graphics_memory', m)

    def test_the_size_has_a_limit(self):
        """with the most of everything, the five lines are under what the reports' service takes (12,000 characters a report)"""
        key = '[RED] vk: shader {0:016x} (program stage 5) is not in the shader library\n[vk] missing shader {0:016x}: geometry, control 99999999 bytes at subsdk9+0x1fffffff, code 99999999 bytes at subsdk9+0x1fffffff; key made when is not known, its bytes now give another key\n'
        tex = '[vk] texture serial 12 {0}x99999 format 0x26 (3 levels) begins where serial 9 does (9 levels, the GPU\'s content)\n'
        log = LOG.replace('[dm] CRASH', ''.join(key.format(i) for i in range(1, 90)) + ''.join(tex.format(i) for i in range(1, 50)) + '[dm] CRASH')
        log = log.split(READS)[0] + READS + ', '.join(f'{"n" * 59}{i % 10} +0xffffffffff 0xffffffff' for i in range(12)) + '\n'
        full = ' '.join(['subsdk9+0x1fffffff'] * 14)
        log = ''.join(f"[dm] stopped picture: 99999 s: {0x1001 + i:#x} 'x' in no guest wait, runs at {full[:18]} (from {full[:18]}), {full[:18]}, {full[:18]}; stack: {full}\n" for i in range(8)) + log
        m, _, _ = self.report(log)
        self.assertEqual(m['stuck_at'].count(' | '), 8)
        self.assertTrue(m['missing_shaders'].startswith('at least | ')); self.assertEqual(m['missing_shaders'].count(' | '), 32)
        self.assertEqual((m['last_files'].count(' | '), m['not_drawn'].count(' | ')), (5, 3))
        self.assertLess(sum(len(m.get(k, '')) for k in NEW), 8000)   # file_check, one short word, is not in this log
        # and with long answers beside them the report still fits: the log's longest lines give up their last items, the rest stays whole
        more = [x for i in range(25) for x in (f'fact{i}', 'a b ' * 70)]
        m, _, _ = self.report(log, *more); text = self.all.split('\n--\n')[0]
        self.assertLessEqual(len(text), 11000); self.assertGreater(len(text), 10000)
        self.assertEqual([k for k in m if k.startswith('fact')], more[::2]); self.assertEqual(set(NEW) - set(m), {'file_check'})

        self.assertLess(sum(len(m.get(k, '')) for k in NEW), 6000)

    def test_what_was_not_agreed_stays(self):
        for l in ('[dm] input: sticks 60 reports a second', '[dm] fs: a file the game keeps cannot be opened: mode 600', '[vk] GPU at crash: step 5', '[vk] shaders saved while playing: 3'):
            self.report(LOG.replace('[dm] CRASH', l + '\n[dm] CRASH')); self.assertNotIn(l, self.all.split('\n--\n')[0])


class Told(unittest.TestCase):
    def test_the_player_sees_them_and_can_leave_them_out(self):
        flow = (J / 'FeedbackFlow.java').read_text(encoding='utf-8')
        self.assertIn('if (withLog(k)) f.putAll(Feedback.fromLog(log));', flow)
        self.assertIn('noLog[0] = !on; paint.run(); ', flow)
        self.assertIn('noLog[0] ? Feedback.withoutLog(base) : base', flow)
        self.assertIn('log == null ? Feedback.withoutLog(o.report) : o.report', flow)   # one kept because it could not be sent, sent later without its log
        note = re.search(r'FROM_LOG_NOTE = "(.*)";', flow)[1]
        for lang in ('ar', 'vi', 'ru', 'es', 'fr', 'id', 'ko', 'pt', 'th'):
            rows = dict(l.split('\t', 1) for l in (REPO / f'android/app/src/main/assets/3decker-nx/i18n/{lang}.tsv').read_text(encoding='utf-8').splitlines() if '\t' in l)
            for k in NEW[:-1]: self.assertIn(k, rows.get(note, ''), lang)   # file_check is not sent: below

    def test_the_privacy_page(self):
        es, en = (REPO / 'PRIVACY.md').read_text(encoding='utf-8').split('\n## English\n')
        for t in ('cuatro datos técnicos', '6 como máximo, y ninguno si juegas con mods', '32 como máximo', 'de 8 hilos como máximo', 'si desmarcas la casilla no se mandan'): self.assertIn(t, es)
        for t in ('four technical facts', '6 at most, and none if you play with mods', '32 at most', 'for 8 threads at most', 'if you untick the box they are not sent'): self.assertIn(t, en)

    def test_the_engine_writes_what_is_read(self):
        """the words of the engines' formats that Feedback looks for"""
        src = (J / 'Feedback.java').read_text(encoding='utf-8')
        for f, t in (('dm/host/hle_thread.c', 'stopped picture: '), ('s2/dm/gfx/vk_android/vka_exec.c', ' of draws skipped over the last '), ('dm/gfx/vk_android_mali/vka_shader.c', '; its draws are skipped'), ('dm/host/fs_reads.h', '[dm] last reads of game files, the newest first: '), ('dm/gfx/nvn/nvn_rcstat.h', 'render conditions per frame: '), ('dm/gfx/nvn/nvn_keylook.h', 'missing shader '),
                     ('s2/dm/gfx/nvn/nvn_keylook.h', 'missing shader '), ('dm/gfx/vk_android/vka_tex.c', 'begins where serial '), ('dm/gfx/vk_android_mali/vka_tex.c', 'image cache limit '), ('s2/dm/gfx/vk_android/vka_tex.c', 'image cache limit ')):
            self.assertIn(t, (REPO / f).read_text(encoding='utf-8')); self.assertIn(t, src)
        for s2 in ('', 's2/'):   # the causes' names
            names = re.search(r'vks_name\[VKS_N\] = \{(.*?)\}', (REPO / f'{s2}dm/gfx/vk_android/vka_skipwarn.h').read_text(encoding='utf-8'), re.S)[1]
            for n in re.findall(r'"(.*?)"', names): self.assertIn(n, re.search(r'String CAUSE = (.*)', src)[1])


if __name__ == '__main__': unittest.main()
