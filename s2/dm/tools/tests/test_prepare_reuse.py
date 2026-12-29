"""Full Prepare cache boundaries, interrupted writes and shader dependencies."""
import concurrent.futures
import json
from pathlib import Path
import os
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import types
import zipfile

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / 'dm/gfx/tools'), str(REPO / 'scripts')]
with patch.dict(os.environ, DM_GAME='0400486024DEC000'):
    import prepare_shaders as shaders
    import prepare_split
    import pack_android


class Prepare(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        if os.name == 'nt':   # the tool runs on the phone: it syncs the folder itself and writes its index in text mode with '\n'
            def lf(path, proofs, pairs, hashes, real=shaders.save_index):
                real(path, proofs, pairs, hashes); path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n'))
            fake = types.SimpleNamespace(**vars(os))
            fake.open = lambda p, *a: os.open(self.root / '.folder', os.O_RDWR | os.O_CREAT) if Path(p).is_dir() else os.open(p, *a)
            for name, value in (('os', fake), ('save_index', lf)):
                cm = patch.object(shaders, name, value); cm.start(); self.addCleanup(cm.stop)

    def test_decode_bounds_and_multiple_frames(self):
        scan = prepare_split.PrepareScan(None, 1, None)
        zstd = prepare_split.split.zstd_mod()
        frame = zstd.compress(b'hello')
        self.assertEqual(scan.decode(frame, None), b'hello')
        self.assertIsNone(scan.decode(frame[:-1], None))
        self.assertIsNone(scan.decode(frame + frame, None))
        with patch.object(prepare_split, 'OUTPUT_LIMIT', 3):
            self.assertIsNone(scan.decode(frame, None))
        path = self.root / 'p.zs'
        path.write_bytes(frame)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            scan = prepare_split.PrepareScan(pool, 2, None)
            self.assertIsNone(scan.submit((str(path), 'p.zs', ('range',))))
            with patch.object(prepare_split, 'INPUT_LIMIT', 1):
                self.assertIsNone(scan.submit((str(path), 'p.zs')))

    def test_split_cache_replaces_changed_content_and_rejects_a_torn_entry(self):
        from dm.tools.tests.test_split_targeted import bnsh, ps, vs
        scan = prepare_split.PrepareScan(None, 1, self.root)
        split = prepare_split.split
        def read(n):
            return scan.buffer(bnsh(vs(1), ps(n)), 'shader.zs', 'shader.zs', split.ZSTD_MAGIC, split.Shaders(), {})
        original = read(1)
        self.assertEqual(read(1), original)
        self.assertEqual(scan.hits, 1)
        changed = read(2)
        self.assertNotEqual(changed, original)
        slot, = self.root.iterdir()
        slot.write_bytes(slot.read_bytes()[:-1])
        self.assertEqual(read(2), changed)
        self.assertEqual(scan.hits, 1)
        self.assertEqual(read(2), changed)
        self.assertEqual(scan.hits, 2)

    def test_masked_control_bytes_are_still_translation_inputs(self):
        split = prepare_split.split
        ctl = bytearray(0x880)
        struct.pack_into('<I', ctl, 0x20, len(ctl))
        code = b'code'
        with patch.object(split, 'KEY_SKIP', (0x770, 4)):
            key = split.skey(bytes(ctl), code)
            path = self.root / 'ps_test.bin'
            rows = {(path.name, 0): [path.name, '0', 'pixel', key, '/source']}
            path.write_bytes(split.package_record(ctl, code))
            first = shaders.record_hashes(self.root, rows)
            self.assertIn(key, first)
            ctl[0x770] = 9
            self.assertEqual(split.skey(bytes(ctl), code), key)
            path.write_bytes(split.package_record(ctl, code))
            self.assertNotEqual(shaders.record_hashes(self.root, rows)[key], first[key])
            path.write_bytes(split.EMPTY_RECORD)
            self.assertFalse(shaders.record_hashes(self.root, rows))

    def result(self, key):
        h = json.dumps(dict(key=key, inputs='old', st='ok', modules=[[0, 3, 3, 0]])).encode()
        p = self.root / (key + '.r')
        p.write_bytes(b'DMVKRES1' + struct.pack('<I', len(h)) + h + b'abc')
        return p

    def test_generated_version_label_changes_the_stamp_but_not_translation(self):
        g = type(shaders.split.GAME)(shaders.split.GAME.dir)
        g.dir = self.root
        g.rows = [('shader_versions', ['v0']), ('nvn_control', ['a'])]
        v, p, c = ['%016x' % i for i in (1, 2, 3)]
        g.table('shader_map.tsv').write_text(''.join(f'ps.bin\t{i}\tt\t{k}\tsrc\n' for i, k in enumerate((v, p, c))))
        g.table('shader_pairs.tsv').write_text(f'{v} {p}\n')
        records = {v: 'vertex', p: 'pixel', c: 'compute'}
        with patch.object(shaders.split, 'GAME', g), patch.object(shaders, 'record_hashes', return_value=records):
            def proofs(tool='tool'):
                return shaders.dependencies(self.root)[0](tool)
            stamp, original = shaders.dmsh_chain.inputs(g), proofs()
            self.assertEqual(set(original), set(records))
            g.rows[0] = ('shader_versions', ['v393216'])
            self.assertNotEqual(shaders.dmsh_chain.inputs(g), stamp)
            self.assertEqual(proofs(), original)
            self.assertNotEqual(proofs('different'), original)
            g.rows[1] = ('nvn_control', ['b'])
            self.assertNotEqual(proofs(), original)
            g.rows[1] = ('nvn_control', ['a'])
            g.rows[0] = ('shader_versions', ['v0 v393216'])
            self.assertNotEqual(proofs(), original)
            g.rows[0] = ('shader_versions', ['v393216'])
            records[p] = 'changed'
            changed = proofs()
            self.assertEqual({k for k in changed if changed[k] != original[k]}, {p, v})
            del records[p]
            self.assertEqual(set(proofs()), {c})

    def test_seeded_index_checks_the_previous_tool_and_label_against_current_records(self):
        g = type(shaders.split.GAME)(shaders.split.GAME.dir)
        g.dir = self.root
        g.rows = [('shader_versions', ['v65536'])]
        key, entry = '0123456789abcdef', 'abcdef0123456789'
        g.table('shader_map.tsv').write_text(f'ps.bin\t0\tt\t{key}\tsrc\n')
        index = self.root / 'index'
        def receipt(ver):
            return index / f'{g.id}-{ver}-{"a" * 64}.tsv'
        def producer(apk, previous):
            previous[shaders.LABELLED_CHAIN] = 'prior'
            return 'current'
        def build(record):
            args = ['tool', str(self.root / 'cache'), 'apk', '--target', 'vulkan', str(self.root), 'out']
            with patch.object(sys, 'argv', args), patch.dict(os.environ, DMSH_VK_PREPARE_INDEX=str(receipt(65536))), \
                 patch.object(shaders.split, 'GAME', g), patch.object(shaders, 'record_hashes', return_value={key: record}), \
                 patch.object(shaders, 'tool_id', producer), patch.object(shaders.runpy, 'run_path', return_value={'RAW': True, '_hashes': {}, 'MANIFEST': None}) as run:
                shaders.main()
                return run.call_args.kwargs['init_globals']['PREPARE_HASHES']
        common = shaders.signature(['prior', g.id, shaders.digest(b'shader_versions\tv0\n')])
        record = shaders.signature([common, 'pixel', None, False, [], False])
        old = shaders.signature([record, []])
        shaders.save_index(receipt(0), {key: old}, {}, {key: entry})
        self.assertEqual(build('pixel'), {key: entry})
        self.assertEqual(build('other'), {})
        receipt(0).rename(receipt(1))
        self.assertEqual(build('pixel'), {})
        g.rows.append(('shader_option', ['changed']))
        receipt(1).rename(receipt(0))
        self.assertEqual(build('pixel'), {})

    def test_only_whole_matching_results_and_their_dependents_survive(self):
        keys = ['pixel', 'vertex', 'compute', 'changed', 'interrupted']
        files = {k: self.result(k) for k in keys}
        proofs = {k: k for k in keys}
        old = dict(keys=proofs, inputs='old', results={k: shaders.file_hash(p) for k, p in files.items()})
        (self.root / 'proofs.json').write_text(json.dumps(old), encoding='utf-8', newline='')
        files['pixel'].write_bytes(files['pixel'].read_bytes()[:-1] + b'x')
        files['interrupted'].write_bytes(files['interrupted'].read_bytes()[:6])
        proofs['changed'] = 'new record'
        self.assertEqual(shaders.retained_results(self.root, proofs, {'vertex': {'pixel'}}, 'new'), 1)
        self.assertEqual([p.stem for p in self.root.glob('*.r')], ['compute'])
        self.assertIn(b'"inputs":"new"', files['compute'].read_bytes())
        self.assertTrue(files['compute'].read_bytes().endswith(b'abc'))

    def test_result_checksum_and_header_use_one_open_and_cover_the_last_byte(self):
        key = 'pixel'
        path = self.result(key)
        proofs = {key: 'proof'}
        marker = self.root / 'proofs.json'
        original = Path.open
        for size in (3, 131073):
            with self.subTest(size=size):
                h = json.dumps(dict(key=key, inputs='old', st='ok', modules=[[0, size, size, 0]])).encode()
                data = b'DMVKRES1' + struct.pack('<I', len(h)) + h + bytes(size)
                receipt = json.dumps(dict(inputs='old', keys=proofs, results={key: shaders.digest(data)}))
                for body, count in ((data, 1), (data[:-1] + b'x', 0)):
                    path.write_bytes(body)
                    marker.write_text(receipt)
                    reads = []
                    def track(p, *args, reads=reads, **kwargs):
                        if p == path: reads.append(p)
                        return original(p, *args, **kwargs)
                    with patch.object(Path, 'open', track):
                        self.assertEqual(shaders.retained_results(self.root, proofs, {}, 'old'), count)
                    self.assertEqual(reads, [path])

    def test_split_retry_scope_is_for_one_full_job_and_package(self):
        pkg = self.root / 'pkg'
        pkg.mkdir()
        marker = pkg / '.split-source'
        marker.write_text('a' * 64)
        data = pkg / 'ps.bin'
        data.write_bytes(b'one')
        game = type(shaders.split.GAME)(shaders.split.GAME.dir)
        game.dir = self.root / 'profile'
        game.dir.mkdir()
        results = self.root / 'job'
        argv = ['builder', '--target', 'vulkan', str(pkg), 'out']
        with patch.dict(os.environ, DMSH_VK_RESULTS=str(results), DMSH_VK_REQUIRE_ALL='1', DMSH_VK_LOOSE='0'), \
                patch.object(sys, 'argv', argv), patch.object(shaders.split, 'GAME', game), \
                patch.object(shaders, 'tool_id', return_value='tool') as producer:
            def setup(cache='enabled'):
                return shaders.split_resume(cache, 'apk', marker, marker.read_text())
            first = setup()
            self.assertEqual(first[0], str(results / 'strict-split'))
            self.assertEqual(first, setup())
            data.write_bytes(b'two')
            self.assertNotEqual(first, setup())
            data.write_bytes(b'one')
            pairs = self.root / 'pso_pairs.tsv'
            pairs.write_text('v p')
            self.assertNotEqual(first, setup())
            pairs.unlink()
            self.assertEqual(first, setup())
            marker.write_text('b' * 64)
            self.assertNotEqual(first, setup())
            marker.write_text('a' * 64)
            producer.return_value = 'other'
            self.assertNotEqual(first, setup())
            self.assertEqual(setup(''), (None, None))
            argv.append('0' * 16)
            self.assertEqual(setup(), (None, None))
            argv.pop()
            os.environ['DMSH_VK_REQUIRE_ALL'] = '0'
            self.assertEqual(setup(), (None, None))

    def test_split_source_bypasses_receipts_and_binds_the_whole_library(self):
        package = self.root / 'package'
        out = self.root / 'out'
        package.mkdir()
        out.mkdir()
        marker = package / '.split-source'
        published = out / '.split-source'
        library = bytes(131072) + b'x'
        (out / 'dmsh_vk.lib').write_bytes(library)
        cache = self.root / 'cache'
        args = ['tool', str(cache), 'apk', '--target', 'vulkan', str(package), 'out']
        for replace in (True, False):
            marker.write_text('source')
            def build(*args, replace=replace, **kwargs):
                self.assertEqual(os.environ['DMSH_VK_DELTA_FROM'], os.devnull)
                self.assertFalse(list(Path(os.environ['DMSH_VK_RESULTS']).iterdir()))
                self.assertNotIn('init_globals', kwargs)
                if replace: marker.write_text('other')
                return {'out': out}
            with patch.object(sys, 'argv', args), patch.dict(os.environ, DMSH_VK_RESULTS='previous'), \
                 patch.object(shaders, 'tool_id', side_effect=AssertionError), patch.object(shaders.runpy, 'run_path', build):
                if replace:
                    with self.assertRaisesRegex(SystemExit, 'split package changed'): shaders.main()
                    self.assertFalse(published.exists())
                else:
                    shaders.main()
                    self.assertEqual(published.read_text(), 'source ' + shaders.digest(library))
                self.assertEqual(os.environ['DMSH_VK_RESULTS'], 'previous')
                self.assertFalse(cache.exists())

    def test_corrupt_manifest_is_not_an_interrupted_build(self):
        proofs = {'compute': 'proof'}
        for invalid in ([], None, 'bad', {}):
            with self.subTest(results=invalid):
                self.result('compute')
                marker = dict(keys=proofs, inputs='old', results=invalid)
                (self.root / 'proofs.json').write_text(json.dumps(marker))
                self.assertEqual(shaders.retained_results(self.root, proofs, {}, 'old'), 0)

    def test_interrupted_warm_retry_does_not_drop_checked_hashes(self):
        p = self.result('pixel')
        v = self.result('vertex')
        proofs = {'pixel': 'p', 'vertex': 'v'}
        pairs = {'vertex': {'pixel'}}
        marker = self.root / 'proofs.json'
        checked = {f.stem: shaders.file_hash(f) for f in (p, v)}
        complete = json.dumps(dict(inputs='old', keys=proofs, results=checked))
        marker.write_text(complete)
        self.assertEqual(shaders.retained_results(self.root, proofs, pairs, 'old'), 2)
        self.assertEqual(marker.read_text(), complete)
        p.write_bytes(p.read_bytes()[:-1] + b'x')
        self.assertEqual(shaders.retained_results(self.root, proofs, pairs, 'old'), 0)
        self.assertFalse(p.exists() or v.exists())

    def test_retry_keeps_a_whole_pending_result_and_rejects_a_short_header(self):
        proofs = {'compute': 'c', 'short': 's'}
        self.result('compute')
        p = self.result('short')
        header = json.dumps(dict(inputs='old', key='short', st='ok', modules=[])).encode()
        p.write_bytes(b'DMVKRES1' + struct.pack('<I', len(header) + 1) + header)
        (self.root / 'proofs.json').write_text(json.dumps(dict(inputs='old', keys=proofs)))
        self.assertEqual(shaders.retained_results(self.root, proofs, {}, 'old'), 1)
        self.assertFalse(p.exists())

    def test_interrupted_update_keeps_validated_hashes_across_retag(self):
        for stamp in ('old', 'next'):
            with self.subTest(stamp=stamp):
                paths = {k: self.result(k) for k in ('pixel', 'vertex', 'compute', 'update')}
                proofs = {k: k for k in paths}
                pairs = {'vertex': {'pixel'}}
                marker = self.root / 'proofs.json'
                checks = {k: shaders.file_hash(p) for k, p in paths.items()}
                marker.write_text(json.dumps(dict(inputs='old', keys=proofs, results=checks)))
                proofs['update'] = 'changed'
                self.assertEqual(shaders.retained_results(self.root, proofs, pairs, stamp), 3)
                self.assertFalse(paths['update'].exists())
                p = paths['pixel']
                p.write_bytes(p.read_bytes()[:-1] + b'x')
                self.assertEqual(shaders.retained_results(self.root, proofs, pairs, stamp), 1)
                self.assertEqual([f.stem for f in self.root.glob('*.r')], ['compute'])

    def test_certificates_preserve_mesh_dual_and_pixel_dependencies(self):
        g = type(shaders.split.GAME)(shaders.split.GAME.dir)
        g.dir, g.rows = self.root, []
        v, p, m, c = ['%016x' % i for i in range(4)]
        records = {k: shaders.digest(k.encode()) for k in (v, p, m, c)}
        g.table('shader_map.tsv').write_text(''.join(f'ps.bin\t{i}\tt\t{k}\tsrc\n' for i, k in enumerate(records)))
        g.table('shader_pairs.tsv').write_text(f'{v} {p}\n{v} {p}\n')
        g.table('dual_want.tsv').write_text(p + '\n')
        def sig(items):
            return shaders.digest(json.dumps(items, sort_keys=True, separators=(',', ':')).encode())
        with patch.object(shaders.split, 'GAME', g), patch.object(shaders, 'record_hashes', return_value=records):
            for size in (32, 64):
                fact = json.dumps(dict(mesh=True, pair=[p], size=size))
                g.table('shader_facts.tsv').write_text(f'{m}\t{fact}\n')
                facts = shaders.digest(fact.encode())
                common = sig(['tool', g.id, shaders.digest(b'')])
                hashes = {k: sig([common, rec, facts if k == m else None, k == p,
                                  [(m, facts)] if k == p else [], k == p]) for k, rec in records.items()}
                expected = {k: sig([h, [hashes[p]] if k == v else []]) for k, h in hashes.items()}
                certify, pairs = shaders.dependencies(self.root)
                self.assertEqual(pairs, {v: {p}})
                self.assertEqual(certify('tool'), expected)
                self.assertNotEqual(certify('different'), expected)
                self.assertEqual(certify('tool'), expected)
                if size == 32: first = expected
                else: self.assertEqual({k for k in records if expected[k] != first[k]}, {m, v, p})

    def test_index_needs_exact_inputs_and_complete_pixel_dependencies(self):
        vs, ps, cs = ['%016x' % i for i in (1, 2, 3)]
        proofs = {k: k * 4 for k in (vs, ps, cs)}
        path = self.root / 'build.tsv'
        shaders.save_index(path, proofs, {vs: {ps}}, {vs: vs, cs: cs})
        self.assertEqual(shaders.indexed_hashes(self.root, proofs), {cs: cs})
        outputs = {k: k for k in proofs}
        shaders.save_index(path, proofs, {vs: {ps}}, outputs)
        self.assertEqual(shaders.indexed_hashes(self.root, proofs), outputs)
        self.assertEqual(shaders.indexed_hashes(self.root, {vs: 'changed', cs: proofs[cs]}), {cs: cs})
        path.write_bytes(path.read_bytes()[:-2])
        self.assertEqual(shaders.indexed_hashes(self.root, proofs), {vs: vs, ps: ps})

    def test_only_a_checked_previous_result_can_migrate(self):
        keys = ('verified', 'changed', 'damaged', 'other')
        files = {}
        for key in keys:
            path = self.result(key)
            raw = path.read_bytes()
            head = json.loads(raw[12:-3])
            head['vk'] = 'ffef6249a256' if key != 'other' else 'unknown'
            h = json.dumps(head).encode()
            path.write_bytes(raw[:8] + struct.pack('<I', len(h)) + h + raw[-3:])
            files[key] = path
        old = dict(keys=dict.fromkeys(keys, 'before'), inputs='old', results={k: shaders.file_hash(p) for k, p in files.items()})
        (self.root / 'proofs.json').write_text(json.dumps(old), encoding='utf-8', newline='')
        files['damaged'].write_bytes(files['damaged'].read_bytes()[:-1] + b'x')
        def migrate(v):
            return {**old['keys'], 'changed': 'different'} if v == 'ffef6249a256' else {}
        self.assertEqual(shaders.retained_results(self.root, dict.fromkeys(keys, 'after'), {}, 'new', migrate), 1)
        self.assertEqual([p.stem for p in self.root.glob('*.r')], ['verified'])
        self.assertEqual(json.loads(files['verified'].read_bytes()[12:-3])['vk'], '88438aab141a')

    def test_a_same_output_tool_change_keeps_the_cache(self):
        apk = self.root / 'a.apk'
        with zipfile.ZipFile(apk, 'w') as z:
            for n in ('assets/pack/python.zip', 'lib/arm64-v8a/libpython3.14.so', 'lib/arm64-v8a/libdmsh_xlate.so', 'lib/arm64-v8a/libSPIRV-Tools-shared.so'): z.writestr(n, n)
        real = shaders.file_hash
        def tool_id(**edited):   # the APK's tools with these files' contents changed
            with patch.object(shaders, 'file_hash', lambda p: edited.get(p.name) or real(p)), \
                 patch.dict(os.environ, XLATE='libdmsh_xlate.so', SPIRV_VAL='libSPIRV-Tools-shared.so'):
                return shaders.tool_id(str(apk))
        base = tool_id()
        self.assertEqual(tool_id(**{'vk_android_build.py': 'edited', 'shader_split.py': 'edited', 'vk_android_same.tsv': 'a new row'}), base)
        self.assertNotEqual(tool_id(**{'dmsh_chain_vk.h': 'another library version'}), base)
        self.assertNotEqual(tool_id(**{'prepare_shaders.py': 'edited'}), base)

    def test_variant_promotes_only_an_equivalent_key_with_its_own_suffix(self):
        out = self.root / '43'
        out.mkdir()
        (out / 'main.patched.bin').write_bytes(b'code')
        marker = out / 'main.android.key'
        marker.write_text('old variant=43\n', encoding='utf-8', newline='')
        with patch.object(pack_android, 'variants', return_value=[('43', ['main'])]), \
             patch.object(pack_android, 'shared_patches_only', return_value='0'), \
             patch.object(pack_android, 'module_problem', return_value=None), \
             patch.object(pack_android, 'rewrite_keys', return_value=['new', 'old']):   # b'code' stands for a whole module
            pack_android.rewrite_variants(None, {'main': None}, self.root, None, reuse='1')
        self.assertEqual(marker.read_text(encoding='utf-8'), 'new variant=43\n')


if __name__ == '__main__':
    unittest.main()
