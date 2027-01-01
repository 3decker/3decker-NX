"""scripts/pack_android.py's swap of rewritten code into a pack (the phone's packer updates the user's pack in place): the earlier code stays whole and playable until every
module is complete, then all of them go in from their staging folders by rename, the keys last, while no game runs. A swap cut short is refused and completed by the next run.
Also: the check of the modules' builds against every build row of the profile."""
import contextlib
import errno
import hashlib
import io
import os
import shutil
import struct
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'scripts'))
import pack_android   # noqa: E402


def module_files(m, tag):
    """A minimal Android module image and the layout read by loader.c. Both files distinguish old from new."""
    image = bytearray(0x8000)
    struct.pack_into('<I4sI', image, 4, 8, b'MOD0', 8)
    if m.startswith('nro'): struct.pack_into('<I', image, 0x30, 0x200)
    layout = ('# PATCH_OFF\t0x8000\n# KEY_PAGE_OFF\t0x4000\n# KEY_PAGE_SIZE\t0x4000\n# TEXT_END\t0x100\n# RO_OFF\t0x100\n# DATA_OFF\t0x200\n'
              '# KEY_K18_IDX\t0\n# KEY_KTLS_IDX\t1\n# KEY_KTLR_IDX\t2\n# KEY_KGATE_IDX\t3\n# TARGET_ANDROID\t1\n# BUILD_ID\t' + hashlib.sha256(tag.encode()).hexdigest()[:32] + '\n')
    return {m + '.patched.bin': image.decode() + tag.ljust(4), m + '.fixups.tsv': layout}


class Stop(BaseException):
    """The process ends here (a kill, a crash, a flat battery)"""


class Swap(unittest.TestCase):
    MODULES = 'main', 'sdk'

    def setUp(self):
        self.out = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'pack'; self.out.mkdir()
        for m in self.MODULES: self.files(self.out, m, 'old'); (self.out / f'{m}.android.key').write_text('old\n')
        self.old = self.pack()
        self.ran, self.fail = [], None
        for name, value in (('rewrite_keys', lambda src, g, out=None, prefixes=None: [f'new-{Path(src).name}']), ('rewriter_prefixes', list),
                            ('nso_text_size', lambda src: 1), ('shared_patches_only', lambda g: '0'), ('rewrite_module_in_process', self.rewriter)):
            self.enterContext(mock.patch.object(pack_android, name, value))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def files(self, folder, m, text):
        for f, data in module_files(m, text).items(): (folder / f).write_text(data)

    def rewriter(self, local, out, m, *rest):
        self.ran.append(m)
        st = pack_android.staging(out, m); st.mkdir()
        if self.fail and self.fail[0] == m: (st / f'{m}.fixups.tsv').write_text('half'); raise self.fail[1]
        self.files(st, m, 'new')
        return 0

    def pack(self): return {p.name: p.read_text() for p in self.out.iterdir() if p.is_file()}

    def rewrite(self, **kw): return pack_android.rewrite(None, {m: Path(m) for m in self.MODULES}, self.out, 1, mock.Mock(id='0'), in_process=True, **kw)

    def assert_new(self):
        self.assertEqual(self.pack(), {f: t for m in self.MODULES for f, t in (module_files(m, 'new') | {m + '.android.key': f'new-{m}\n'}).items()})
        self.assertEqual([p.name for p in self.out.iterdir() if p.is_dir()], [])

    def test_a_key_alone_never_certifies_a_broken_module(self):
        pack_android.swap_in(self.out, self.rewrite())
        for bad in (None, '', 'half', self.pack()['main.fixups.tsv'].replace('TARGET_ANDROID', 'OTHER'),
                    self.pack()['main.fixups.tsv'].replace('KGATE_IDX\t3', 'KGATE_IDX\t1')):
            with self.subTest(bad=bad):
                layout = self.out / 'main.fixups.tsv'
                if bad is None: layout.unlink()
                else: layout.write_text(bad)
                self.ran = []
                parts = self.rewrite()
                self.assertTrue(self.ran == ['main'], f'only main needs rewriting, got {self.ran}')
                pack_android.swap_in(self.out, parts)
                self.assert_new()

    def test_broken_staging_cannot_replace_even_the_first_module(self):
        parts = self.rewrite()
        (pack_android.staging(self.out, 'sdk') / 'sdk.fixups.tsv').unlink()
        with self.assertRaisesRegex(pack_android.Error, 'sdk'):
            pack_android.swap_in(self.out, parts)
        self.assertEqual(self.pack(), self.old)
        self.ran = []
        parts = self.rewrite()
        self.assertEqual(self.ran, ['sdk'])
        pack_android.swap_in(self.out, parts)
        self.assert_new()

    def test_bad_manifest_cannot_replace_the_working_pack(self):
        parts = self.rewrite()
        coll = self.out.parent / 'collection'; coll.mkdir()
        for row in ('nro0\tbad\n', 'nro0\t' + 'ab' * 32 + '\t256\n'):
            (coll / 'nro.tsv').write_text(row)
            with self.assertRaises(pack_android.Error):
                pack_android.swap_in(self.out, parts, coll)
            self.assertEqual(self.pack(), self.old)

    def test_the_old_code_is_whole_until_everything_is_complete(self):
        parts = self.rewrite()
        self.assertEqual(self.pack(), self.old)
        pack_android.swap_in(self.out, parts)
        self.assert_new()

    def test_the_new_code_is_on_storage_before_the_old_goes(self):
        # a sudden restart of the phone can lose what was written and not synced, and keep the renames
        parts, seen = self.rewrite(), []
        with mock.patch.object(pack_android.os, 'sync', lambda: seen.append(self.pack()), create=True): pack_android.swap_in(self.out, parts)
        self.assertEqual(seen[0], self.old | {pack_android.SWAPPING: ''})
        self.assertEqual({k: v for k, v in seen[-1].items() if k != pack_android.SWAPPING}, self.pack())
        self.assertIn(pack_android.SWAPPING, seen[-1])

    def test_a_stopped_or_full_rewrite_leaves_the_old_code_and_keeps_complete_modules(self):
        for stop in KeyboardInterrupt(), OSError(errno.ENOSPC, 'No space left on device'), Stop():
            with self.subTest(stop=stop):
                for m in self.MODULES: shutil.rmtree(pack_android.staging(self.out, m), ignore_errors=True)
                self.fail, self.ran = ('sdk', stop), []
                with self.assertRaises(type(stop)): self.rewrite()
                self.assertEqual(self.pack(), self.old)
                self.fail, self.ran = None, []
                self.rewrite()
                self.assertEqual(self.ran, ['sdk'], 'main was complete')
                self.assertEqual(self.pack(), self.old)

    def test_a_staged_module_of_another_version_is_rewritten(self):
        self.rewrite()
        (pack_android.staging(self.out, 'main') / 'main.android.key').write_text('another\n')
        self.ran = []
        self.rewrite()
        self.assertEqual(self.ran, ['main'])
        self.ran = []
        self.rewrite(reuse='0')
        self.assertEqual(self.ran, ['main', 'sdk'])

    def test_a_swap_cut_anywhere_is_refused_and_completed(self):
        """Every file operation of the swap is a place to stop. Then the pack is all old, all new, or marked, and the next run needs no rewrite"""
        real = {n: getattr(pack_android.os, n) for n in ('replace', 'unlink')}
        for at in range(100):
            for p in self.out.iterdir(): shutil.rmtree(p) if p.is_dir() else p.unlink()
            for n, t in self.old.items(): (self.out / n).write_text(t)
            parts, count = self.rewrite(), [0]
            def step(name, count=count, at=at):
                def call(*a, **kw):
                    if count[0] == at: raise Stop()
                    count[0] += 1
                    return real[name](*a, **kw)
                return call
            try:
                with mock.patch.object(pack_android.os, 'replace', step('replace')), mock.patch.object(pack_android.os, 'unlink', step('unlink')): pack_android.swap_in(self.out, parts)
                break
            except Stop: pass
            if self.pack() != self.old: self.assertIn(pack_android.SWAPPING, self.pack(), at)
            self.ran = []
            pack_android.swap_in(self.out, self.rewrite())
            self.assertEqual(self.ran, [], at)
            self.assert_new()
        self.assertGreater(at, 8)
        self.assert_new()

    def test_full_storage_at_the_swap_leaves_the_old_code(self):
        parts = self.rewrite()
        with mock.patch.object(pack_android, 'place_nros', side_effect=OSError(errno.ENOSPC, 'No space left on device')), self.assertRaises(OSError):
            pack_android.swap_in(self.out, parts)
        self.assertEqual(self.pack(), self.old)

    def test_the_swap_waits_for_a_running_game(self):
        parts, asked = self.rewrite(), []
        def running():
            asked.append(self.pack())
            return len(asked) in (1, 3)   # one that runs, and one that starts just before the marker is there
        with mock.patch.object(pack_android, 'game_running', running), mock.patch.object(pack_android.time, 'sleep', lambda s: self.assertEqual(self.pack(), self.old)):
            pack_android.swap_in(self.out, parts)
        marked = self.old | {pack_android.SWAPPING: ''}
        self.assertEqual(asked, [self.old, self.old, marked, self.old, marked], 'no marker while a game runs, and one more look once it is there')
        self.assert_new()

    def test_game_running_reads_the_games_own_record(self):
        rec, name = self.out / 'last-exit.txt', [b'dev.asterwake.android:game\0']
        def cmdline(path):
            self.assertEqual(path, Path('/proc/12/cmdline'))
            if name[0] is None: raise FileNotFoundError
            return name[0]
        with mock.patch.dict(os.environ, NX_GAME_RECORD=str(rec)), mock.patch.object(Path, 'read_bytes', cmdline):
            self.assertFalse(pack_android.game_running(), 'no game ever ran')
            rec.write_text('v=1\ntitle=0\npid=12\nstate=running\n')
            self.assertTrue(pack_android.game_running())
            name[0] = b'dev.threedecker.nx:game_s2\0'; self.assertTrue(pack_android.game_running(), 'this engine inside 3decker-NX')
            name[0] = b'another.app\0'; self.assertFalse(pack_android.game_running(), 'the number belongs to another process')
            name[0] = None; self.assertFalse(pack_android.game_running(), 'it crashed')
            name[0] = b'dev.asterwake.android:game\0'
            rec.write_text(rec.read_text() + 'state=stopped\n'); self.assertFalse(pack_android.game_running())
        self.assertFalse(pack_android.game_running(), 'a desktop has no record')

    def test_the_app_takes_part_in_the_swap(self):
        """3DECKER-NX: the two halves the phone's side has to do: the pack step gets the game's record, and a game that starts looks for the mark first"""
        src = Path(__file__).resolve().parents[3] / 'android/app/src'
        def java(rel): return (src / rel).read_text(encoding='utf-8')
        self.assertIn('setenv("NX_GAME_RECORD", ExitWatch.record(this).getPath())', java('ondevice/java/dev/nxnative/android/PackService.java'))
        self.assertIn(f'SWAPPING = "{pack_android.SWAPPING}"', java('main/java/dev/nxnative/android/Pack.java'))
        game = java('main/java/dev/nxnative/android/GameActivity.java')
        self.assertLess(game.index('ExitWatch.game(this'), game.index('Pack.swapping(packDir)'), 'the record is there before the game looks')

    # 3DECKER-NX: a number of rewrite workers asked for (pc-prep's -RewriteJ, as DM_REWRITE_J) reaches each module's rewriter; it was replaced by the PC's threads
    def workers(self, asked):
        """Each module's DM_REWRITE_J, with the rewriter started as its own process"""
        seen, modules = {}, ('main', 'sdk', 'subsdk0')
        def popen(cmd, env=None, **kw):
            m = cmd[4]; seen[m] = env['DM_REWRITE_J']; st = Path(cmd[3]); st.mkdir(); self.files(st, m, 'new')
            return mock.Mock(returncode=0, poll=lambda: 0)
        env = {k: v for k, v in os.environ.items() if k != 'DM_REWRITE_J'} | ({} if asked is None else {'DM_REWRITE_J': asked})
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(pack_android.os, 'cpu_count', return_value=20), \
             mock.patch.object(pack_android.subprocess, 'Popen', popen), mock.patch.object(pack_android, 'nso_text_size', lambda src: {'main': 90, 'sdk': 9, 'subsdk0': 1}[src.name]):
            parts = pack_android.rewrite('py', {m: Path(m) for m in modules}, self.out, 2, mock.Mock(id='0'), reuse='0')
        self.assertEqual({m for d, m, key in parts}, set(modules))
        return seen

    def test_rewrite_workers_asked_for(self):
        self.assertEqual(self.workers('6'), {'main': '5', 'sdk': '1', 'subsdk0': '1'})
        self.assertEqual(self.workers('1'), {'main': '1', 'sdk': '1', 'subsdk0': '1'})

    def test_rewrite_workers_without_a_number(self):
        for none in (None, ''): self.assertEqual(self.workers(none), {'main': '6', 'sdk': '6', 'subsdk0': '6'})

    def test_rewrite_workers_no_number(self):
        for bad in ('0', '-1', 'many'):
            with self.subTest(bad=bad), self.assertRaisesRegex(pack_android.Error, 'must be a positive integer'): self.workers(bad)
        self.assertNotIn('pack_android.py', pack_android.REWRITER, 'no pack is rewritten for a change in this script')


class Builds(unittest.TestCase):
    def test_every_build_row_counts(self):
        class G:   # a profile with an update's row and the base's, as dm/games/game.py builds() gives them
            def builds(self): return {'v131072': {'display': 'unknown', 'main': 'aa', 'sdk': 'bb'}, 'v0': {'display': 'unknown', 'main': 'cc', 'sdk': 'dd'}}
        self.assertEqual(pack_android.unregistered(G(), {'main': 'aa', 'sdk': 'bb'}), {}, 'the update, named by the first row')
        self.assertEqual(pack_android.unregistered(G(), {'main': 'cc', 'sdk': 'dd'}), {}, 'the base, named by the last row')
        self.assertEqual(pack_android.unregistered(G(), {'main': 'ee', 'subsdk0': 'ff'}), {'main': ['aa', 'cc']}, 'an unknown main; a module no row names is not listed')


class Progress(unittest.TestCase):
    """The phone's rewrite step: a tool run in process passes its progress lines on, placed in the module's share of the step's 1000 (Prepare's bar)"""
    def test_run_in_process_passes_progress_on_in_the_module_share(self):
        import io
        with tempfile.TemporaryDirectory() as d:
            tool = Path(d) / 'tool.py'
            tool.write_text("print('working')\nprint('progress 0 1000 load')\nprint('progress 500 1000 x18', flush=True)\nprint('progress 1000 1000 write')\n", encoding='utf-8', newline='')
            out, real = io.StringIO(), sys.stdout
            sys.stdout = out
            try: rc = pack_android.run_in_process(tool, [], {}, Path(d) / 'tool.log', (200, 600))
            finally: sys.stdout = real
            self.assertEqual(rc, 0)
            self.assertEqual(out.getvalue().splitlines(), ['progress 200 1000 code', 'progress 500 1000 code', 'progress 800 1000 code'])
            self.assertIn('working', (Path(d) / 'tool.log').read_text(encoding='utf-8'))
            self.assertIn('progress 500 1000 x18', (Path(d) / 'tool.log').read_text(encoding='utf-8'), 'the tool\'s own log keeps its lines')

    def test_nso_text_size(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'main'
            f.write_bytes(b'NSO0' + bytes(0x14) + (0x123400).to_bytes(4, 'little') + bytes(0x80))
            self.assertEqual(pack_android.nso_text_size(f), 0x123400)
            f.write_bytes(b'NOPE' + bytes(0x40))
            self.assertEqual(pack_android.nso_text_size(f), 0)


class CodeMods(unittest.TestCase):
    def setUp(self):
        from dm.tools.tests.test_android_discovery import module
        from dm.tools.tests.test_nup import dump, VER
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.game = self.root / 'Game'
        dump(self.game)
        self.exe = self.game / f'updates/{VER}/exefs'
        for name in ('main', 'sdk'):
            (self.exe / name).write_bytes(module(name))
        self.raw = (self.exe / 'main').read_bytes()
        self.payload = self.root / (self.raw[0x40:0x60].hex() + '.ips')
        self.digest = hashlib.sha256(self.raw).hexdigest()
        self.guard = Path(str(self.payload) + '.sha256')
        self.guard.write_text(self.digest, encoding='utf-8', newline='')
        self.payload.write_bytes(b'PATCH' + bytes.fromhex('002100 0001 ff') + b'EOF')

    def pack(self, dest, *args):
        argv = ['pack_android.py', str(self.game), '--out', str(dest), '--in-process', *map(str, args)]
        with mock.patch.object(sys, 'argv', argv), contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), 'utf-8')):   # (main sets its encoding on Windows)
            pack_android.main()

    def test_real_rewrite_with_each_patch_format_and_replacement(self):
        normal = self.root / 'normal'
        self.pack(normal, '--no-shaders')
        ver = pack_android.VK_PREFIX + pack_android.vk_chain()
        lib = normal / 'shaders' / ver
        lib.mkdir(parents=True)
        g = pack_android.game.load('040074A01BF12000')
        header = bytearray(72)
        header[40:56] = g.id.encode()
        inputs = pack_android.dmsh_chain.inputs(g).encode()
        header[56:56+len(inputs)] = inputs
        (lib / pack_android.VK_LIB).write_bytes(header)
        (lib / 'source-programs.tsv').write_bytes(b'programs')
        snapshot = lambda d: {p.relative_to(d): p.read_bytes() for p in d.rglob('*') if p.is_file()}
        before = snapshot(normal)
        rep = self.root / 'main'
        replacement = bytearray(self.raw)
        replacement[0x2100] = 0xff
        rep.write_bytes(replacement)
        Path(str(rep) + '.sha256').write_text(self.digest, encoding='utf-8', newline='')
        patch32 = self.payload.with_suffix('.ips32')
        patch32.write_bytes(b'IPS32' + bytes.fromhex('00002100 0000 0001 ff') + b'EEOF')
        Path(str(patch32) + '.sha256').write_text(self.digest, encoding='utf-8', newline='')
        outputs = []
        for i, (option, path) in enumerate([('--mod-patches', self.payload), ('--mod-patches', patch32), ('--mod-exefs', rep)]):
            variant = self.root / f'variant-{i}'
            self.pack(variant, '--modules', 'main,sdk', option, f'main={path}', '--shader-cache', normal / 'shaders')
            outputs.append((variant / 'main.patched.bin').read_bytes())
            self.assertNotEqual(outputs[-1], (normal / 'main.patched.bin').read_bytes())
            self.assertNotEqual((variant / 'main.android.key').read_bytes(), (normal / 'main.android.key').read_bytes())
            for f in ('sdk.android.key', 'sdk.patched.bin'):
                self.assertEqual((variant / f).read_bytes(), (normal / f).read_bytes())
            self.assertIn(f'shaders\tshaders/{ver}/{pack_android.VK_LIB}', (variant / 'pack.tsv').read_text(encoding='utf-8'))
            self.assertEqual((variant / 'shaders' / ver / pack_android.VK_LIB).read_bytes(), header)
            self.assertTrue((variant / 'shaders' / ver / pack_android.dmsh_chain.STAMP).is_file())
            self.assertEqual((variant / 'shaders' / ver / 'source-programs.tsv').read_bytes(), b'programs')
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[1], outputs[2])
        self.assertEqual(snapshot(normal), before)
        self.assertEqual((self.exe / 'main').read_bytes(), self.raw)

    def test_refuse_wrong_bytes_build_module_and_normal_output(self):
        normal = self.root / 'normal'
        self.pack(normal, '--no-shaders')
        snapshot = {p: p.read_bytes() for p in normal.iterdir() if p.is_file()}
        for out in (normal, normal / 'nested'):
            with self.assertRaisesRegex(SystemExit, 'output folder|separate --out'):
                self.pack(out, '--mod-patches', f'main={self.payload}', '--no-shaders')
        for i, (name, expected, why) in enumerate([('main', '0'*64, 'expected source bytes'), ('sdk', self.digest, 'build ID'),
                                                   ('../main', self.digest, 'existing module'), ('main', None, 'missing')]):
            if expected: self.guard.write_text(expected, encoding='utf-8', newline='')
            else: self.guard.unlink()
            dest = self.root / f'bad-{i}'
            with self.assertRaisesRegex(SystemExit, why):
                self.pack(dest, '--mod-patches', f'{name}={self.payload}', '--no-shaders')
            self.assertFalse((dest / 'pack.tsv').exists())
        self.assertEqual({p: p.read_bytes() for p in normal.iterdir() if p.is_file()}, snapshot)

    def test_bad_records_and_conflicts(self):
        srcs = {'main': self.exe / 'main'}
        for records in (b'PATCH', b'IPS32bad', b'PATCHEOFextra', b'PATCH' + bytes.fromhex('000000 0001 aa') + b'EOF',
                        b'IPS32' + bytes.fromhex('ffffffff 0001 ff') + b'EEOF'):
            self.payload.write_bytes(records)
            with self.assertRaises(ValueError):
                pack_android.mod_sources(srcs, None, [], [f'main={self.payload}'], self.root)
        self.payload.write_bytes(b'PATCH' + bytes.fromhex('002100 0001 ff 002100 0001 ee') + b'EOF')
        repeated = pack_android.mod_sources(srcs, None, [], [f'main={self.payload}'], self.root)
        import nso
        self.assertEqual(nso.read(repeated['main']).image[0x2000], 0xee)
        with self.assertRaisesRegex(ValueError, 'previous patch changed expected bytes'):
            pack_android.mod_sources(srcs, None, [], [f'main={self.payload}'] * 2, self.root)
        replacement = self.root / 'main'
        replacement.write_bytes((self.exe / 'sdk').read_bytes())
        Path(str(replacement) + '.sha256').write_text(self.digest, encoding='utf-8', newline='')
        with self.assertRaisesRegex(ValueError, 'same NSO build'):
            pack_android.mod_sources(srcs, None, [f'main={replacement}'], [], self.root)
        self.assertEqual((self.exe / 'main').read_bytes(), self.raw)


class RewritePass(unittest.TestCase):
    def test_modules_extend_independent_keys_within_each_pass(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            g = SimpleNamespace(dir=root)
            (root / 'game.tsv').write_text('name\tfixture\n')
            srcs = {name: root / name for name in ('main', 'sdk', 'extra')}
            for name, src in srcs.items():
                src.write_bytes(name.encode())
                (root / f'{name}.android.key').write_text(pack_android.rewrite_key(src, g))
            with mock.patch.object(pack_android, 'canonical', wraps=pack_android.canonical) as read:
                pack_android.upgrade_keys(srcs, root, g, require_current=True)
                self.assertEqual(read.call_count, len(pack_android.REWRITER))
            with mock.patch.object(pack_android, 'canonical', return_value=b'changed rewriter'):
                with self.assertRaises(pack_android.StaleCode):
                    pack_android.upgrade_keys(srcs, root, g, require_current=True)
            srcs['sdk'].write_bytes(b'changed module')
            with self.assertRaisesRegex(pack_android.StaleCode, 'sdk'):
                pack_android.upgrade_keys(srcs, root, g, require_current=True)


class CopyOnExfat(unittest.TestCase):
    """Issue #360: exFAT storage under Android's FUSE (/mnt/media_rw) refuses chmod and utime, so shutil.copystat raised PermissionError at the end of Prepare"""

    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.addCleanup(self.d.cleanup)
        self.src = Path(self.d.name) / 'src.bin'; self.src.write_bytes(os.urandom(300_000))
        os.utime(self.src, ns=(10**18, 10**18))   # old: two files written in one tick of Windows' clock have the same time
        self.dst = Path(self.d.name) / 'dst.bin.partial'
        import shutil
        def deny(*a, **k): raise PermissionError(1, 'Operation not permitted')
        for mod, name in ((shutil, 'copystat'), (os, 'utime'), (os, 'chmod')):
            old = getattr(mod, name); setattr(mod, name, deny); self.addCleanup(setattr, mod, name, old)

    def test_copy_counted_completes_without_metadata(self):
        pack_android.copy_counted(self.src, self.dst, 'x')
        self.assertEqual(self.dst.read_bytes(), self.src.read_bytes())

    def test_copy_file_completes_without_metadata(self):
        pack_android.copy_file(self.src, self.dst)
        self.assertEqual(self.dst.read_bytes(), self.src.read_bytes())

    def test_current_copy_survives_metadata_loss(self):
        pack_android.copy_file(self.src, self.dst)
        self.assertNotEqual(self.dst.stat().st_mtime_ns, self.src.stat().st_mtime_ns)
        self.assertTrue(pack_android.same_copy(self.src, self.dst))
        self.dst.write_bytes(b'short')
        self.assertFalse(pack_android.same_copy(self.src, self.dst))
        self.assertFalse(pack_android.same_copy(self.src, self.dst.with_name('none')))

    def test_large_library_late_difference(self):
        data = b'x' * ((2 << 20) + 1)
        self.src.write_bytes(data)
        self.dst.write_bytes(data)
        self.assertTrue(pack_android.same_copy(self.src, self.dst))
        for index in (0, 1 << 20, len(data) - 1):
            with self.subTest(index=index):
                self.dst.write_bytes(data[:index] + b'y' + data[index+1:])
                self.assertFalse(pack_android.same_copy(self.src, self.dst))

    def test_code_only_pack_reuses_its_own_library_without_reading(self):
        with mock.patch('builtins.open', side_effect=AssertionError), mock.patch.object(Path, 'open', side_effect=AssertionError):
            self.assertTrue(pack_android.same_copy(self.src, self.src))
            self.assertFalse(pack_android.same_copy(self.dst, self.dst))

    def test_repack_publishes_changed_bytes_before_stamp(self):
        from types import SimpleNamespace
        root = Path(self.d.name)
        g = SimpleNamespace(id='fixture', dir=root, rows=[], table=lambda name: root / name)
        args = SimpleNamespace(shader_cache=root / 'cache', shader_pkg=root / 'pkg')
        chain = pack_android.dmsh_chain
        version = pack_android.VK_PREFIX + 'test'
        cache = args.shader_cache / version
        cache.mkdir(parents=True)
        dst = root / 'out' / 'shaders' / version
        dst.mkdir(parents=True)
        lib = dst / pack_android.VK_LIB
        stale = dst / 'source-programs.tsv'
        stale.write_text('previous')
        prefix = b'x' * (1 << 20)
        lib.write_bytes(prefix + b'a')
        (cache / lib.name).write_bytes(prefix + b'b')
        chain.write_stamp(str(dst), g.id, 'old')
        chain.write_stamp(str(cache), g.id, chain.inputs(g))
        with mock.patch.object(pack_android, 'vk_chain', return_value='test'), mock.patch.object(os, 'replace', wraps=os.replace) as publish:
            pack_android.pack_shaders(args, g, root, root / 'out', root)
            self.assertEqual([c.args[1] for c in publish.call_args_list], [lib, dst / chain.STAMP])
            self.assertEqual(lib.read_bytes(), prefix + b'b')
            self.assertFalse(stale.exists())
            publish.reset_mock()
            pack_android.pack_shaders(args, g, root, root / 'out', root)
            publish.assert_not_called()


if __name__ == '__main__':
    unittest.main()
