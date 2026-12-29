"""Disposable split results: exercise the real result, library, summary and delta writers without a translator."""
import ast
import collections
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import stat
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[2] / 'gfx/tools'
sys.path.insert(0, str(TOOLS))
import dmsh_chain
import vk_android_delta as delta


def select(source, names, ns):
    nodes = [n for n in ast.parse(source).body if getattr(n, 'name', None) in names or
             isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', None) in names]
    exec(compile(ast.Module(nodes, []), 'split-space', 'exec'), ns)


class Space(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.prepare = dict(hashlib=hashlib, json=json, os=os, Path=Path, re=re, runpy=runpy, stat=stat, sys=sys, tempfile=tempfile,
                            dmsh_chain=dmsh_chain, BUILD=TOOLS / 'vk_android_build.py')
        select((TOOLS / 'prepare_shaders.py').read_text(),
               ('main', 'SplitLibrary', 'signature', 'digest', 'PROOF_JSON', 'split_resume', 'build_split', 'file_hash', 'stream_hash', 'atomic_write'), self.prepare)
        self.source = (TOOLS / 'vk_android_build.py').read_text()
        self.peaks = []

    def fixture(self, out, interrupt, **scope):
        res = Path(os.environ['DMSH_VK_RESULTS'])
        keys = [f'{i:016x}' for i in reversed(range(16))]
        peak = 0

        def sample():
            nonlocal peak
            peak = max(peak, sum(p.stat().st_size for d in (res, out) for p in d.iterdir()))

        def stage(*args):
            sample()
            if interrupt is True and (out / 'dmsh_vk.lib.tmp').exists() and (out / 'dmsh_vk.lib.tmp').stat().st_size >= 1 << 20:
                raise InterruptedError

        ns = dict(**scope, collections=collections, hashlib=hashlib, json=json, os=os, re=re, struct=struct, sys=sys, delta=delta, dmsh_chain=dmsh_chain,
                  RES=str(res), out=str(out), VK=delta.VK, RAW=True, PS_BINDINGS=125, VAL_ID='val',
                  VKV='a' * 12, INPUTS='b' * 12, CHAIN='chain', ABI='abcdef123456', abi=SimpleNamespace(C0_BASE_INSTANCE=0), GAME=SimpleNamespace(id='0' * 16),
                  TOOLS='a' * 12, STAGE_OF=dict.fromkeys(keys, 'cs'), STAGE={'cs': delta.VK['STAGE_CS']},
                  ANSWERS=dict(subgroup_size=64, ssbo_align=16, gather_bias=8), zstd=None, NJ=1, keys=keys,
                  want=set(), LIVE=False, checkpoint=scope.get('_split_library'), resuming=False, REUSED={}, MANIFEST=None, progress=lambda _: sample(), stage=stage)
        select(self.source, ('RESULT_MAGIC', 'BLOB_MAX', 'Stored', 'StoredRefl', 'result_file', 'result_head', 'result_path',
                             'write_result', 'read_result', 'key_int', 'entry_parts', 'refl_of', 'stored_bytes', 'write_library'), ns)
        for i, key in enumerate(keys):
            reflection = dict(stage='cs', flags=0, vin={}, fout={}, c1='001122' if i % 2 else '', local=[], shared=0,
                              bindings=[], drv_reads={}, variants=[0, 1], caps=[], exts=[], hmma_fns=[], precise=0,
                              vs_pad=False, extra='x' * 8192)
            modules = [(v, n, bytes([2*i+v]) * n, delta.VK['CODEC_RAW'], None)
                       for v, n in enumerate((65536, 131072))]
            ns['write_result'](key, 'ok', '', (reflection, modules), None)
        ns['results'] = [ns['read_result'](k) for k in keys]
        if interrupt == 'failure':
            ns['results'][0] = (keys[0], 'translation failed', 'failed', None)
            ns.update(load_manifest=lambda: (None,), report_failures=lambda rows: None)
        if interrupt == 'all fail':
            ns['results'] = [(k, 'translation failed', 'no tool', None) for k in keys]
            ns.update(load_manifest=lambda: (None,), report_failures=lambda rows: None)
        sample()
        try:
            exec(self.source[self.source.index("progress('library')"):], ns)
        finally:
            sample()
            self.peaks.append(peak)
        self.assertEqual(len(list(res.glob('*.r'))), 0 if scope and interrupt != 'failure' else 1 if scope else len(keys))
        return ns

    def build(self, disposable, interrupt=False):
        out = self.root / str(disposable)
        out.mkdir()
        package = self.root / ('source' + str(disposable))
        package.mkdir()
        (package / '.split-source').write_text('source')
        old = out / 'dmsh_vk.lib'
        old.write_bytes(b'previous')
        argv = ['prepare', 'cache', 'apk', '--target', 'vulkan', str(package), str(out)]
        def run(*args, **kwargs):
            return self.fixture(out, interrupt, **kwargs.get('init_globals', {}))
        log = io.StringIO()
        with patch.dict(os.environ, {'DMSH_VK_REQUIRE_ALL': '1' if disposable else '0'}, clear=True), \
                patch.object(sys, 'argv', argv), patch.object(runpy, 'run_path', run), contextlib.redirect_stdout(log):
            if interrupt:
                if interrupt == 'failure':
                    with self.assertRaisesRegex(SystemExit, '1 of 16 shaders did not build'): self.prepare['main']()
                else:
                    with self.assertRaises(InterruptedError): self.prepare['main']()
                self.assertEqual(old.read_bytes(), b'previous')
                self.assertFalse((out / '.split-source').exists())
                self.assertNotIn('DMSH_VK_RESULTS', os.environ)
                return
            self.prepare['main']()
            self.assertNotIn('DMSH_VK_RESULTS', os.environ)
        self.assertEqual((out / 'index.json').exists(), not disposable)
        self.assertEqual((out / '.split-source').read_text(), 'source ' + hashlib.sha256(old.read_bytes()).hexdigest())
        return [log.getvalue().replace(str(out), 'out')] + [(out / f).read_bytes() for f in
                ('dmsh_vk.lib', 'vk_delta.tsv', '_vk_build.json', 'inputs.tsv')]

    @unittest.skipUnless(hasattr(os, 'O_DIRECTORY'), "the phone's Prepare holds its results folder open by a descriptor (O_DIRECTORY, dir_fd)")
    def test_complete(self):
        self.assertEqual(self.build(False), self.build(True))
        self.assertLess(self.peaks[1], self.peaks[0])

    def test_equal_modules_stored_once(self):
        out, res = self.root / 'out', self.root / 'res'
        out.mkdir(); res.mkdir()
        with patch.dict(os.environ, dict(DMSH_VK_RESULTS=str(res)), clear=True), contextlib.redirect_stdout(io.StringIO()):
            ns = self.fixture(out, False)
            def library(key_of, release=None):
                """The library of the same 16 names; key_of(i): whose modules the name i has"""
                rows = [ns['read_result'](k) for k in ns['keys']]
                ns['write_library']([(k, st, d, (rows[i][3][0], rows[key_of(i)][3][1])) for i, (k, st, d, _) in enumerate(rows)], release)
                path = out / 'dmsh_vk.lib'
                return path.stat().st_size, delta.library_hashes(str(path), None)[1]
            size, _ = library(lambda i: i)
            pair, hashes = library(lambda i: i // 2 * 2)
            self.assertAlmostEqual(pair / size, 0.5, delta=0.01)
            # the same entries as when each name has its own copy
            with patch.object(collections, 'Counter', return_value=collections.Counter()):
                whole, copies = library(lambda i: i // 2 * 2)
            self.assertEqual((whole, copies), (size, hashes))
            released = []
            self.assertEqual(library(lambda i: i, released.append)[0], size)
            self.assertEqual(len(released), 16)

    def test_only_complete_matching_library_can_resume(self):
        folder = self.root / 'job'
        folder.mkdir()
        out = self.root / 'out'
        out.mkdir()
        def checkpoint(scope='same', version='tools'):
            record = self.prepare['SplitLibrary'](folder, scope)
            record.start((version, 'inputs', 'validator'))
            return record
        def release(path):
            Path(path).unlink()
        with patch.dict(os.environ, {'DMSH_VK_RESULTS': str(folder)}, clear=True), contextlib.redirect_stdout(io.StringIO()):
            self.fixture(out, False, _split_library=checkpoint(), _release_split_result=release)
        library = out / 'dmsh_vk.lib'
        self.assertTrue(checkpoint().matches(library))
        self.assertFalse(checkpoint('changed').matches(library))
        self.assertFalse(checkpoint(version='other').matches(library))
        with library.open('r+b') as f:
            f.seek(-1, os.SEEK_END)
            changed = f.read()[0] ^ 1
            f.seek(-1, os.SEEK_END)
            f.write(bytes([changed]))
        self.assertFalse(checkpoint().matches(library))
        self.assertFalse(list(folder.glob('*.r')))

    @unittest.skipUnless(hasattr(os, 'O_DIRECTORY'), "the phone's Prepare holds its results folder open by a descriptor (O_DIRECTORY, dir_fd)")
    def test_interrupted(self):
        self.build(False, True)
        self.build(True, True)
        self.assertLess(self.peaks[1], self.peaks[0])

    @unittest.skipUnless(hasattr(os, 'O_DIRECTORY'), "the phone's Prepare holds its results folder open by a descriptor (O_DIRECTORY, dir_fd)")
    def test_strict_failure(self):
        self.build(True, 'failure')

    def test_failed_shaders_left_out_and_recorded(self):
        # a game with no bundled profile, whose missing shaders the layer can still be asked for in play: one shader in 9,769 no longer keeps the other 9,768 from it
        out, res = self.root / 'out', self.root / 'res'; failed = out / 'failed.tsv'
        out.mkdir(); res.mkdir()
        def build(how):
            log = io.StringIO()
            with patch.dict(os.environ, dict(DMSH_VK_REQUIRE_ALL='1', DMSH_VK_RESULTS=str(res), DMSH_VK_PARTIAL='1'), clear=True), contextlib.redirect_stdout(log):
                return self.fixture(out, how, _release_split_result=os.unlink), log.getvalue()
        ns, log = build('failure')
        lost, kept = ns['keys'][0], set(ns['keys'][1:])
        self.assertEqual(failed.read_text(), f'{lost}\tcs\ttranslation failed\tfailed\n')
        self.assertIn('[RED] 1 of 16 shaders did not build: the library is written without them', log)
        self.assertEqual(ns['_hashes'].keys(), kept)
        self.assertEqual({r['key'] for r in json.loads((out / '_vk_build.json').read_text()) if r['st'] == 'ok'}, kept)
        (res / f'{lost}.r').unlink()
        build(False)
        self.assertFalse(failed.exists(), 'a complete library has no record of an earlier one')
        whole = (out / 'dmsh_vk.lib').read_bytes()
        with self.assertRaisesRegex(SystemExit, '16 of 16 shaders did not build: no library written'): build('all fail')   # the tools, not the shaders
        self.assertEqual((out / 'dmsh_vk.lib').read_bytes(), whole)

    @unittest.skipUnless(hasattr(os, 'O_DIRECTORY'), "the phone's Prepare holds its results folder open by a descriptor (O_DIRECTORY, dir_fd)")
    def test_only_owned_files(self):
        folder = self.root / 'results'
        folder.mkdir()
        external = self.root / '0123456789abcdef.r'
        external.write_bytes(b'preserve')
        link = folder / external.name
        def run(*args, init_globals, **kwargs):
            release = init_globals['_release_split_result']
            with self.assertRaises(ValueError): release(str(external))
            link.symlink_to(external)
            with self.assertRaises(ValueError): release(str(link))
            self.assertTrue(link.is_symlink())
            link.unlink()
            os.link(external, link)
            with self.assertRaises(ValueError): release(str(link))
            self.assertEqual(link.read_bytes(), b'preserve')
        with patch.dict(os.environ, DMSH_VK_REQUIRE_ALL='1'), patch.object(runpy, 'run_path', run):
            self.prepare['build_split'](str(folder))
        self.assertEqual(external.read_bytes(), b'preserve')


if __name__ == '__main__': unittest.main()
