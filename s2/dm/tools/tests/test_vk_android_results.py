"""vk_android_build.py's result files (<RES>/<key>.r): written whole (temporary name, fsync, rename), and a file shorter or longer than its head says, what a stop left
on storage that lost the end of a renamed file (#82), is not a result: the start's check (result_file) has it translated again, and read_result raises ResultCut for one
cut later, which the build translates again instead of stopping. The functions are taken from the script (it cannot be imported) with stand-in globals."""
import ast
import collections
import hashlib
import json
import stat
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import oscaps

REPO = Path(__file__).resolve().parents[3]
TOOLS = REPO / 'dm/gfx/tools'
sys.path.insert(0, str(TOOLS))
NAMES = ('split_files', 'report_failures', 'load_mismatch', 'ResultCut', 'Stored', 'stored_bytes', 'StoredRefl', 'refl_of', 'result_path', 'result_file', 'result_head', 'pack_module', 'write_result', 'read_result', 'sync_results', '_tmp_owner_gone')


def vk_functions(res):
    src = (TOOLS / 'vk_android_build.py').read_text()
    keep = [n for n in ast.parse(src).body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in NAMES
            or isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'RESULT_MAGIC' for t in n.targets)]
    ns = {'stat': stat, 're': re, 'hashlib': hashlib, 'os': os, 'sys': sys, 'json': json, 'struct': struct, 'RES': str(res), 'TOOLS': 'tools0', 'VKV': 'vk0', 'INPUTS': 'in0', 'RAW': False, 'VAL_ID': 'val0',
          'STAGE_OF': {}, 'VK': {'CODEC_ZSTD': 1}, 'zstd': None}
    exec(compile(ast.Module(body=keep, type_ignores=[]), 'vk_android_build.py', 'exec'), ns)
    return ns


class Results(unittest.TestCase):
    def setUp(self):
        self.res = Path(tempfile.mkdtemp(prefix='vkres_'))
        self.ns = vk_functions(self.res)

    def tearDown(self):
        shutil.rmtree(self.res, ignore_errors=True)

    def write(self, key, mods=((0, b'\x03\x02\x23\x07' * 8), (1, b'\x03\x02\x23\x07' * 3))):
        self.ns['STAGE_OF'][key] = 'ps'
        self.ns['write_result'](key, 'ok', '', ({'stage': 'ps'}, [(v, len(b), b, 0, None) for v, b in mods]), {'in0'})
        return self.res / f'{key}.r'

    def test_split_retry_requires_matching_inputs_and_all_stored_bytes(self):
        key = '00000000000000aa'
        read = self.ns['result_file']
        path = self.write(key)
        scope = 'a' * 64
        self.assertIsNone(read(str(path), scope)[0])
        self.ns['_split_scope'] = scope
        self.write(key)
        self.assertEqual(read(str(path), scope)[0]['key'], key)
        self.assertIsNone(read(str(path), 'b' * 64)[0])
        saved = path.read_bytes()
        for bad in (saved[:-1], saved[:-1] + b'x', saved.replace(b'in0', b'in1')):
            path.write_bytes(bad)
            self.assertIsNone(read(str(path), scope)[0])
        self.ns['write_result'](key, 'translation failed', 'retry', None, None)
        self.assertIsNone(read(str(path), scope)[0])

    def test_split_retry_reclaims_only_the_unpublished_library(self):
        self.ns['VK']['LIB_FILE'] = 'dmsh_vk.lib'
        files = self.ns['split_files']
        old = self.res / 'dmsh_vk.lib'
        old.write_bytes(b'previous')
        partial = self.res / 'dmsh_vk.lib.tmp'
        partial.write_bytes(b'unfinished')
        saved = self.write('00000000000000bb')
        self.assertEqual(files(self.res, self.res), {saved.stem})
        self.assertFalse(partial.exists())
        if oscaps.CAN_SYMLINK:
            partial.symlink_to(old)
            with self.assertRaises(ValueError): files(self.res, self.res)
            self.assertTrue(partial.is_symlink())
            partial.unlink()
        saved.unlink()
        os.link(old, saved)
        with self.assertRaises(ValueError): files(self.res, self.res)
        self.assertEqual(old.read_bytes(), b'previous')

    def test_whole_file(self):
        p = self.write('00000000000000aa')
        self.assertEqual(self.ns['result_file'](str(p))[1], False)
        self.assertEqual(self.ns['result_head'](str(p))['ps_inputs'], ['in0'])
        key, st, _, (refl, mods) = self.ns['read_result']('00000000000000aa')
        self.assertIsInstance(refl, self.ns['StoredRefl'])   # left in the file until the library needs it: a large game's reflections took 4.4 GB as dicts
        self.assertEqual((key, st, self.ns['refl_of'](refl)), ('00000000000000aa', 'ok', {'stage': 'ps'}))
        self.assertEqual(self.ns['read_result']('00000000000000aa', in_memory=True)[3][0], {'stage': 'ps'})
        self.assertEqual([self.ns['stored_bytes'](m[2]) for m in mods], [b'\x03\x02\x23\x07' * 8, b'\x03\x02\x23\x07' * 3])
        self.assertEqual([n for n in os.listdir(self.res)], ['00000000000000aa.r'])   # no temporary file left

    def test_zstd_level_is_no_part_of_a_shader(self):
        """Prepare asks for zstd 3 (it was the builder's 19): a stopped job's results made at 19 stay results, and a shader's manifest hash is the same at either level, so
        nothing prepared before is asked to be prepared again"""
        import vk_android_delta as delta
        try: from compression import zstd
        except ImportError: self.skipTest('no zstd in this Python')
        self.ns['zstd'] = zstd
        self.ns['VK']['CODEC_RAW'] = 0
        data = b''.join(struct.pack('<I', i * i % 977) for i in range(4096))
        ent, hashes, sizes = bytes(delta.ENTRY.size), set(), []
        for key, level in (('00000000000000aa', 19), ('00000000000000bb', 3)):
            self.ns['ZSTD_LEVEL'] = level
            self.ns['STAGE_OF'][key] = 'ps'
            stored, codec = self.ns['pack_module'](data)
            self.assertEqual(codec, 1)
            sizes.append(len(stored))
            self.ns['write_result'](key, 'ok', '', ({'stage': 'ps'}, [(0, len(data), stored, codec, None)]), set())
        self.ns['ZSTD_LEVEL'] = 3
        for key in ('00000000000000aa', '00000000000000bb'):
            self.assertEqual(self.ns['result_head'](str(self.res / f'{key}.r'))['key'], key)
            mod = self.ns['read_result'](key)[3][1][0]
            spirv = delta.spirv(self.ns['stored_bytes'](mod[2]), mod[3], zstd)
            self.assertEqual(spirv, data)
            hashes.add(delta.entry_hash(ent, b'', b'', [(0, spirv)]))
        self.assertEqual(len(hashes), 1)
        self.assertNotEqual(*sizes)   # (the two levels did make different bytes)

    def test_prepare_sets_the_level(self):
        src = (REPO / 'android/app/src/ondevice/java/dev/nxnative/android/PackService.java').read_text(encoding='utf-8')
        at = src.index('PackEngine.setenv("DMSH_VK_ZSTD", "3");')
        self.assertLess(at, src.index('File envFile = new File(od, "env.txt");'))   # before the tests' env.txt, which may name another

    def test_cut_modules(self):   # #82: the head whole, the modules not: not a result, so the shader is translated again
        p = self.write('00000000000000bb')
        with open(p, 'r+b') as f: f.truncate(p.stat().st_size - 5)
        self.assertEqual(self.ns['result_file'](str(p)), (None, True))
        self.assertIsNone(self.ns['result_head'](str(p)))
        with self.assertRaises(self.ns['ResultCut']): self.ns['read_result']('00000000000000bb')

    def test_cut_head(self):
        p = self.write('00000000000000cc')
        with open(p, 'r+b') as f: f.truncate(20)
        self.assertEqual(self.ns['result_file'](str(p)), (None, True))

    def test_longer_than_head(self):   # bytes past the modules: not what write_result made
        p = self.write('00000000000000dd')
        with open(p, 'ab') as f: f.write(b'\0' * 16)
        self.assertEqual(self.ns['result_file'](str(p)), (None, True))

    def test_stale_is_not_cut(self):   # another library version's result: rebuilt, but not reported as cut
        p = self.write('00000000000000ee')
        self.ns['VKV'] = 'vk1'
        self.assertEqual(self.ns['result_file'](str(p)), (None, False))

    def test_same_version_other_tools_kept(self):   # tools vk_android_same.tsv maps to the same version: the result is still valid (a phone's layer is not rebuilt)
        p = self.write('00000000000000ec')
        self.ns['TOOLS'] = 'tools1'
        h, cut = self.ns['result_file'](str(p))
        self.assertEqual((h['key'], cut), ('00000000000000ec', False))

    def test_failure_without_modules(self):
        self.ns['STAGE_OF']['00000000000000ff'] = 'vs'
        self.ns['write_result']('00000000000000ff', 'translation failed', 'no spv', None, None)
        h, cut = self.ns['result_file'](str(self.res / '00000000000000ff.r'))
        self.assertEqual((h['st'], cut), ('translation failed', False))

    def test_failed_module_diagnostics(self):
        key = '00000000000000fa'
        self.ns['STAGE_OF'][key] = 'cs'
        self.ns.update(out=self.res, GAME=mock.Mock(id='fixture'), re=re, collections=collections)
        err = 'OpLoad Result Type differs and does not match Pointer'
        status = 'spirv-val failed'
        self.ns['write_result'](key, status, err, {'vk_module': 4, 'raw_validation': 'pass'}, None, arch='Ampere')
        report = self.res / 'last-failed-in0.jsonl'

        def row(message):
            with mock.patch('builtins.print'):
                self.ns['report_failures']([(key, status, message, None)])
            return json.loads(report.read_text())

        failure = row(err)
        self.assertEqual((failure['stage'], failure['architecture'], failure['vk_module'], failure['raw_validation']),
                         ('compute', 'Ampere', 4, 'pass'))
        self.assertEqual((failure['translation'], failure['validation']), ('pass', 'fail'))
        self.assertNotIn('variant', failure)
        self.assertNotIn('vk_module', row('unrelated failure'))
        (self.res / (key + '.r')).write_bytes(b'cut')
        self.assertNotIn('raw_validation', row(err))
        self.assertEqual(row(err)['architecture'], '?')

    def test_what_the_translator_left_out_is_named(self):   # the preparation's log counts these; how it solved something else is not one of them
        src = (TOOLS / 'vk_android_build.py').read_text(); ns = {'re': re}
        exec(src[src.index('GAP = re.compile('):src.index('def reflection_counts(')], ns)
        self.assertEqual(ns['gaps_of'](['translator: Shader instruction Jmx is not implemented.', 'translator: Invalid instruction at 0x0001A8 (0x5080000000000000).',
                                        'translator: Invalid instruction at 0x0002F0 (0x5080000000000000).', 'translator: Attribute offset 0x2C is not valid.', 'translator: Attribute offset 0x5C is not valid.',
                                        'translator: Global memory operation "Load" traced to no storage buffer: it goes through the memory pool table.',
                                        'FP64 lowered to FP32 (DoubleToFloat)']),
                         {'Shader instruction Jmx is not implemented.', 'Invalid instruction (5080...).', 'Attribute offset 0x2C is not valid.'})

    def test_not_a_result(self):
        (self.res / '0000000000000011.r').write_bytes(b'not a result')
        self.assertEqual(self.ns['result_file'](str(self.res / '0000000000000011.r')), (None, False))
        self.assertEqual(self.ns['result_file'](str(self.res / 'missing.r')), (None, False))

    def test_kept_shaders_one_sync(self):   # a delta's kept shaders: written unflushed and unnamed, then one os.sync for all of them before they take their names
        keys = [f'{i:016x}' for i in range(1, 6)]; tmps = []
        for k in keys:
            self.ns['STAGE_OF'][k] = 'ps'
            t = self.ns['write_result'](k, 'ok', '', ({'stage': 'ps', 'reused': 'v0'}, [(0, 8, b'\x03\x02\x23\x07' * 2, 0, None)]), None, sync=False)
            self.assertTrue(t.endswith('.tmp') and os.path.isfile(t)); tmps.append((t, k))
        self.assertEqual([n for n in os.listdir(self.res) if n.endswith('.r')], [])   # no result under its name before the sync
        order = []
        with mock.patch.object(os, 'sync', lambda: order.append('sync'), create=True), mock.patch.object(os, 'fsync', side_effect=AssertionError('an fsync each')), \
                mock.patch.object(os, 'replace', side_effect=lambda a, b, _r=os.replace: (order.append('replace'), _r(a, b))):
            self.ns['sync_results'](tmps)
        self.assertEqual(order, ['sync'] + ['replace'] * len(keys))
        self.assertEqual(sorted(os.listdir(self.res)), [k + '.r' for k in keys])
        for k in keys: self.assertEqual(self.ns['result_file'](str(self.res / f'{k}.r'))[0]['reused'], 'v0')

    def test_kept_shaders_without_os_sync(self):   # Windows: an fsync each, still before the rename
        self.ns['STAGE_OF']['0000000000000077'] = 'ps'
        t = self.ns['write_result']('0000000000000077', 'ok', '', ({'stage': 'ps'}, []), None, sync=False)
        n = []
        real = os.fsync
        with mock.patch.object(os, 'sync', create=True) as sy:
            del os.sync
            try:
                with mock.patch.object(os, 'fsync', side_effect=lambda fd: (n.append(fd), real(fd))): self.ns['sync_results']([(t, '0000000000000077')])
            finally: os.sync = sy
        self.assertEqual(len(n), 1); self.assertTrue((self.res / '0000000000000077.r').is_file())

    def test_stale_temporary_files(self):   # a stopped build's (this process, or one that ended) go at the start; a running build's stay
        gone = self.ns['_tmp_owner_gone']
        self.assertTrue(gone(f'0000000000000001.r.{os.getpid()}.tmp'))
        self.assertTrue(gone('0000000000000001.r.notapid.tmp'))
        if os.name != 'nt':
            self.assertFalse(gone(f'0000000000000001.r.{os.getppid()}.tmp'))
            child = subprocess.Popen([sys.executable, '-c', '']); child.wait()   # a pid whose process has ended
            self.assertTrue(gone(f'0000000000000001.r.{child.pid}.tmp'))
            self.assertTrue(gone('0000000000000001.r.99999999999.tmp'))   # no pid is that large

    def test_flushed_before_rename(self):   # the order that keeps a renamed file whole
        src = (TOOLS / 'vk_android_build.py').read_text()
        body = src[src.index('def write_result('):src.index('def read_result(')]
        self.assertLess(body.index('os.fsync('), body.index('os.replace('))


if __name__ == '__main__':
    unittest.main()
