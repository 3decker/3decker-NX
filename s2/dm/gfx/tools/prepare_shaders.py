"""Keep full Prepare translation results in the app cache, keyed by their build inputs."""
import collections
import contextlib
import hashlib
import json
import mmap
import os
import re
from pathlib import Path
import runpy
import shutil
import stat
import struct
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dmsh_chain
import shader_split as split

BUILD = HERE / 'vk_android_build.py'
LABELLED_CHAIN = 'afeb2fcd504c'
PRE_ENTRY_CHAIN = 'f4d0111e6090'
PROOF_JSON = json.JSONEncoder(separators=(',', ':'), sort_keys=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def signature(items):
    return digest(PROOF_JSON.encode(items).encode())


def stream_hash(f, prefix=b'', copy=None):
    # Most results occupy just a few KiB. Bound the buffer for large modules too.
    h = hashlib.sha256(prefix)
    while block := f.read(64 << 10):
        h.update(block)
        if copy is not None: copy.write(block)
    return h.hexdigest()


def file_hash(path):
    with path.open('rb') as f:
        return stream_hash(f)


def tool_id(apk, previous=None):
    # The library version in dmsh_chain_vk.h stands for DMSH_CHAIN's files and the vk tools: vk_android_build.py stops unless the header holds the version they make,
    # and a change vk_android_same.tsv shows byte-identical keeps that version, so it keeps these results too (until 2026-11-29 the files' bytes: a memory fix to
    # vk_android_build.py threw away Metroid Prime 4's 259,989 translations, ~4 h on the Thor). shader_split.py reaches a translation only through the package
    # records and their keys, which dependencies() hashes per record
    files = [HERE.parent / 'nvn/dmsh_chain_vk.h', Path(__file__)]
    binaries = []
    if apk:
        # 3DECKER-NX: inside 3decker-NX's APK the two libraries are *_s2.so and the assets sit under assets/s2/ (android/s2lib)
        libs = (os.environ.get('XLATE'), os.environ.get('SPIRV_VAL'))
        if libs not in (('libdmsh_xlate.so', 'libSPIRV-Tools-shared.so'), ('libdmsh_xlate_s2.so', 'libSPIRV-Tools-shared_s2.so')):
            return None
        with zipfile.ZipFile(apk) as z:
            python_zip = 'assets/s2/pack/python.zip' if 'assets/s2/pack/python.zip' in z.namelist() else 'assets/pack/python.zip'
            for name in (python_zip, 'lib/arm64-v8a/libpython3.14.so',
                         'lib/arm64-v8a/' + libs[0], 'lib/arm64-v8a/' + libs[1]):
                with z.open(name) as f:
                    binaries.append(hashlib.file_digest(f, 'sha256').hexdigest())
    else:
        # The desktop proof uses the pinned executable bundle and the selected .NET runtime.
        runtime = Path(os.environ.get('DOTNET_ROOT', '')) / 'shared/Microsoft.NETCore.App'
        validator = os.environ.get('SPIRV_VAL') or shutil.which('spirv-val')
        if os.environ.get('XLATE') or not runtime.is_dir() or not validator: return None
        files.extend(p for p in sorted(Path(dmsh_chain.XLATE_DIR).iterdir()) if p.is_file())
        files.append(Path(validator))
        binaries.extend(sorted(p.name for p in runtime.iterdir()))
    hashes = [file_hash(f) for f in files]
    def producer(tools):
        return signature([sys.version, sys.platform, split.zstd_mod().zstd_version, binaries, tools,
                          dmsh_chain.options(), os.environ.get('DMSH_VK_RAW')])
    # Reconstruct the old proof with the *same* translator, validator,
    # Python and options. The older front end differs only for two-part Maxwell vertices.
    if previous is not None and hashes[0] == '26b1703c9705c1b9d3b8e8257fa973a5a6f3fae05518c2efd6b6468bb31e9a4d':
        for vk, header in [('ffef6249a256', '5baf7e83b6bcf88efc901e39f0d87243ebb7f5f17570a4ebe5e5cecd6020c5bc'),
                           ('29046098b02d', '9ffddc07cc02edbbeaab80c4018b5c61559a5e22eeb611981cfb2dc033f27124')]:
            previous[vk] = producer([header, 'a969bceb130731d89fcf51315c113f722660aee1ddf935358a40e34df9c4c905', *hashes[2:]])
    if previous is not None and hashes[0] == '888c2936aec7cd0b0d0bcfd17a27c45b291bb319cae19cfe533333ebff3a038e':
        # Before single-version labels were excluded, on this exact Vulkan chain.
        previous[LABELLED_CHAIN] = producer([hashes[0], '210a45c622a2db2145fb2ac938966ddd9f05531dc792129fe3402b04c8719f52', *hashes[2:]])
    # Only the multipart path changed. Earlier ordinary proofs include this file's old
    # hash, the same version header and all current binaries, options and runtime inputs.
    if previous is not None and hashes[0] == '6723938b7c7fc67d120d705536b48d7ce81838650ddb5ee2a45ac445f82da45f':
        previous[PRE_ENTRY_CHAIN] = producer([hashes[0], 'a0b6a53a0f044aab20bcc1190c40dddd5003cd54db7bbf6a0105ec7f28575e79', *hashes[2:]])
    return producer(hashes)


def record_hashes(pkg, rows, legacy=None):
    # Certify the exact record, including control bytes masked out of the lookup key.
    # If a package is numbered differently, leave location discovery to the normal builder.
    records = {}
    for path in sorted(pkg.glob('*.bin')):
        if not path.stat().st_size: continue
        with path.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data, memoryview(data) as view:
            # Same delimiters as the builder's record_index, including an empty record's header.
            starts = [m.start() for m in re.finditer(b'BTCDBTCD', data)]
            for i, (a, b) in enumerate(zip(starts, starts[1:] + [len(data)])):
                row = rows.get((path.name, i))
                if not row or not 0x38 < b - a <= 16 << 20: continue
                nc, nb = struct.unpack_from('<II', data, a + 0x28)
                if nc < 0x24 or 0x38 + nb + nc != b - a: continue
                code = a + 0x38
                if split.skey(data[code + nb:b], view[code:code + nb], data[a + 8:a + 12] == b'CSL1') == row[3]:
                    # Ordinal, file name and source path can change when one record is
                    # inserted. Only the stage prefix and the record reach job_for.
                    if legacy == 'ffef6249a256' and path.name.startswith('vs') and nb >= 0x80 and nc >= 0x760:
                        if data[code:code + 4] == bytes.fromhex('78563412') and struct.unpack_from('<I', data, code + 0x30)[0] & 0x3c1f == 1:
                            continue
                    records[row[3]] = signature([row if legacy else row[0][:2], digest(view[a:b])])
    return records


def dependencies(pkg, legacy=None):
    g = split.GAME
    rows, seen = {}, set()
    for line in g.table('shader_map.tsv').read_text().splitlines():
        c = line.split('\t')
        if len(c) > 4 and c[0].endswith('.bin') and c[3] not in seen:
            seen.add(c[3])
            rows[c[0], int(c[1])] = c
    records = record_hashes(pkg, rows, legacy)
    del rows
    profile = dmsh_chain.profile_rows(g)
    extra = []
    pairs, paired_pixels, mesh = collections.defaultdict(set), set(), collections.defaultdict(set)
    facts, mesh_pairs, dual = {}, {}, set()
    for table in dmsh_chain.INPUT_TABLES:
        if table == 'shader_map.tsv': continue
        p = g.table(table)
        if table == 'pso_pairs.tsv' and not p.exists(): p = pkg.parent / table
        if table == 'shader_facts.tsv' and p.is_file():
            for line in p.read_text().splitlines():
                if not line.strip() or line.startswith('#'): continue
                key, data = line.split('\t', 1)
                facts[key] = digest(data.encode())
                fact = json.loads(data)
                if fact.get('mesh'): mesh_pairs[key] = fact.get('pair', ())
                else: mesh_pairs.pop(key, None)
        elif table == 'dual_want.tsv' and p.is_file():
            dual = {line.split()[0] for line in p.read_text().splitlines() if line.strip() and not line.lstrip().startswith('#')}
        elif p.is_file() and table in ('shader_pairs.tsv', 'pso_pairs.tsv'):
            for line in p.read_text().splitlines():
                if line.strip() and not line.startswith('#'):
                    vs, ps = line.split()
                    pairs[vs].add(ps)
                    paired_pixels.add(ps)
        elif legacy or table not in ('shader_map.tsv.conflicts.tsv', 'bf_want.tsv', 'geo_mesh.tsv',
                                     'shader_facts.tsv', 'dual_want.tsv', 'shader_pairs.tsv', 'pso_pairs.tsv'):
            extra.append((table, file_hash(p) if p.is_file() else None))
    for key, partners in mesh_pairs.items():
        for pixel in partners: mesh[pixel].add((key, facts[key]))
    pairs = {v: ps & seen for v, ps in pairs.items()}

    def certify(producer, label=b'*'):
        # A single shader_versions label describes the build. It stays in the library
        # stamp. Only the selected records and their dependencies reach translation.
        # Recreate a previous proof with its own label without rereading the packages.
        rows = profile
        if not legacy and label is not None and len(g.values('shader_versions')) == 1:
            rows = re.sub(rb'(?m)^shader_versions\tv[0-9]+$', b'shader_versions\tv' + label, rows)
        common = signature([producer, g.id, digest(rows), *extra])
        hashes = {k: signature([common, rec, facts.get(k), k in dual, sorted(mesh.get(k, ())), k in paired_pixels])
                  for k, rec in records.items()}
        proofs = {}
        for key, record in hashes.items():
            pixels = pairs.get(key)
            if not pixels:
                proofs[key] = signature([record, []])
            elif pixels <= hashes.keys():
                proofs[key] = signature([record, [hashes[p] for p in sorted(pixels)]])
        return proofs
    return certify, pairs


def atomic_write(path, body):
    tmp = path.with_suffix('.tmp')
    with tmp.open('wb') as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def retained_results(folder, proofs, pairs, inputs, migrate=None):
    marker = folder / 'proofs.json'
    try: old = json.loads(marker.read_bytes())
    except (FileNotFoundError, ValueError): old = {}
    paths = {p.stem: p for p in folder.glob('*.r')}
    if not isinstance(old, dict) or not isinstance(old.get('keys'), dict): old = {}
    kept, retag, prior = set(), {}, {}
    # A completed build certifies every result. An interrupted build can also have
    # new results from the builder, but must still check all hashes it inherited.
    complete = 'results' in old
    checksums = old.get('results', old.get('retained', {}))
    if not isinstance(checksums, dict): complete, checksums = True, {}
    for key, path in paths.items():
        if key not in proofs: continue
        changed = old.get('keys', {}).get(key) != proofs[key]
        if changed and (not migrate or not complete): continue
        if complete and key not in checksums: continue
        with path.open('rb') as f:
            pre = f.read(12)
            if len(pre) != 12 or pre[:8] != b'DMVKRES1': continue
            n = int.from_bytes(pre[8:], 'little')
            if n > 1 << 20: continue
            head = f.read(n)
            if len(head) != n: continue
            offset = 12 + n
            # Verify the exact header we parse and every stored module in one pass.
            if key in checksums and stream_hash(f, pre + head) != checksums[key]: continue
            try:
                h = json.loads(head)
                if (h['inputs'] == old.get('inputs') and h['key'] == key and h['st'] == 'ok' and not h.get('reused')
                        and offset + sum(m[2] for m in h['modules']) == os.fstat(f.fileno()).st_size):
                    if changed:
                        version = h.get('vk')
                        if version not in prior: prior[version] = migrate(version)
                        if key not in prior[version] or old['keys'].get(key) != prior[version][key]: continue
                        if version in ('ffef6249a256', '29046098b02d'): h['vk'] = '88438aab141a'
                    kept.add(key)
                    if changed or h['inputs'] != inputs: retag[key] = (h, offset)
            except (ValueError, KeyError, TypeError, IndexError): pass
    # A previous failed pixel shader may succeed on Retry and change vertex output padding.
    kept = {k for k in kept if k not in pairs or pairs[k] <= kept}
    # If the builder stops during an unchanged warm run, its last completed checksums
    # must still protect the next retry. Nothing has changed that needs publishing.
    if (complete and not retag and old.get('inputs') == inputs and old.get('keys') == proofs
            and len(kept) == len(paths) == len(proofs) == len(checksums)):
        return len(kept)
    for k in paths.keys() - kept: paths[k].unlink()
    retained = {k: checksums[k] for k in kept if k in checksums}
    for k in kept & retag.keys():
        h, offset = retag[k]
        h['inputs'] = inputs
        head = json.dumps(h, separators=(',', ':')).encode()
        tmp = paths[k].with_suffix('.tmp')
        with paths[k].open('rb') as src, tmp.open('wb') as dst:
            src.seek(offset)
            prefix = b'DMVKRES1' + struct.pack('<I', len(head)) + head
            dst.write(prefix)
            if k in retained: retained[k] = stream_hash(src, prefix, dst)
            else: shutil.copyfileobj(src, dst)
            dst.flush()
            os.fsync(dst.fileno())
        tmp.replace(paths[k])
    # Old results are gone before the new generation can publish its first .r by rename.
    pending = {'inputs': inputs, 'keys': proofs}
    if retained: pending['retained'] = retained
    atomic_write(marker, json.dumps(pending, separators=(',', ':')).encode())
    fd = os.open(folder, os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return len(kept)


def indexed_hashes(folder, proofs, previous=None):
    """Compact private receipts from earlier builds. The builder verifies each actual
    entry against the expected hash, including bindings, constants and every module."""
    expected = {}
    for path in folder.glob('*.tsv'):
        prior = None
        try:
            with path.open('rb') as f:
                for line in f:
                    if not re.fullmatch(rb'[0-9a-f]{16}\t[0-9a-f]{64}\t[0-9a-f]{16}\n', line): continue
                    key, proof, entry = line[:-1].decode('ascii').split('\t')
                    if proofs.get(key) != proof:
                        if not previous or key not in proofs: continue
                        if prior is None: prior = previous(path.stem)
                        if prior.get(key) != proof: continue
                    expected[key] = entry
        except FileNotFoundError: continue
    return expected


def save_index(path, proofs, pairs, hashes):
    # A vertex padded without a failed pixel shader is not evidence for the next Retry.
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    with tmp.open('w', encoding='ascii') as f:
        for key, entry in hashes.items():
            if key in proofs and all(p in hashes for p in pairs.get(key, ())):
                f.write(f'{key}\t{proofs[key]}\t{entry}\n')
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


class SplitEntries:
    """Use complete library entries only. Results in strict-split stay bound to one source."""
    def __init__(self, index):
        self.index = Path(index)
        self.proofs = self.expected = {}

    def prepare(self, pkg, producer):
        game = split.GAME
        if (os.environ.get('DM_GAMES_FIRST') != '1' or os.environ.get('DM_SPLIT_SELECTED') != '0' or
                os.environ.get('DM_SPLIT_TARGETED') != '0' or os.environ.get('DMSH_VK_RAW') == '1' or
                game.table('vk_delta.tsv').exists() or not self.index.is_absolute() or
                self.index.parent.name != game.id or self.index.parent.parent.name != 'shader-index' or
                not re.fullmatch(re.escape(game.id) + r'-[0-9]+-[0-9a-f]{64}\.tsv', self.index.name)):
            return
        certify, self.pairs = dependencies(pkg)
        self.proofs = certify(signature(['strict-entry-v1', producer]))
        roots = os.environ.get('DMSH_VK_DELTA_FROM', '').split(os.pathsep)
        if all(os.path.isabs(r) and r != os.devnull for r in roots):
            try: self.expected = indexed_hashes(self.index.parent, self.proofs)
            except OSError as e: print(f'Prepare: cannot read split index ({e}), translating', flush=True)

    def commit(self, built):
        if not self.proofs or built['RAW']: return
        hashes = built['_hashes']
        if hashes.keys() != set(built['keys']) - built['FAILED'] or any(
                k not in self.expected or hashes[k] != self.expected[k] for k in built['REUSED']):
            sys.exit('[RED] incomplete or inconsistent split library')
        try: save_index(self.index, self.proofs, self.pairs, hashes)
        except OSError as e: print(f'Prepare: could not save split index ({e})', flush=True)


def split_resume(cache, apk, marker, source, entries=None):
    """A stopped full build can continue in the job's result folder. Never seed a different split."""
    root = os.environ.get('DMSH_VK_RESULTS')
    if (not cache or not root or not os.path.isabs(root) or len(sys.argv) != 5 or
            os.environ.get('DMSH_VK_REQUIRE_ALL') != '1' or os.environ.get('DMSH_VK_LOOSE') == '1' or
            not re.fullmatch('[0-9a-f]{64}', source)):
        return None, None
    previous = {}
    try: producer = tool_id(apk, previous)
    except (FileNotFoundError, KeyError, zipfile.BadZipFile): producer = None
    if not producer: return None, None
    pkg, game = marker.parent, split.GAME
    contents = [[p.name, file_hash(p)] for p in sorted(pkg.glob('*.bin'))]
    for name in dmsh_chain.INPUT_TABLES:
        path = game.table(name)
        if name == 'pso_pairs.tsv' and not path.is_file(): path = pkg.parent / name
        contents.append([name, file_hash(path) if path.is_file() else None])
    # Entry indexing did not change the split result format. For the exact earlier
    # chain, keep its job identity with this compiler, runtime, options and validator.
    resume = previous.get(PRE_ENTRY_CHAIN, producer)
    scope = signature([source, resume, game.id, digest(dmsh_chain.profile_rows(game)), contents])
    results = Path(root) / 'strict-split'
    if Path(root).is_symlink() or results.is_symlink():
        raise ValueError('unexpected split result directory link')
    results.mkdir(parents=True, exist_ok=True)
    if entries: entries.prepare(pkg, producer)
    return str(results), scope


class SplitLibrary:
    """A strict job may stop after consuming every result, before recording completion."""
    def __init__(self, results, scope):
        self.path = Path(results) / 'written'
        self.scope = scope
        self.expected = None

    def start(self, identity):
        self.stamp = signature([self.scope, identity])

    def matches(self, library):
        if not self.path.exists() or not Path(library).exists(): return False
        for path in (self.path, Path(library)):
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError('unexpected split library link')
        with self.path.open('rb') as f: proof = f.read(130)
        if not re.fullmatch(rb'[0-9a-f]{64} [0-9a-f]{64}', proof): return False
        stamp, expected = proof.decode().split()
        if stamp != self.stamp or file_hash(Path(library)) != expected: return False
        self.expected = expected
        return True

    def seal(self, checksum):
        self.expected = checksum
        with tempfile.NamedTemporaryFile(dir=self.path.parent, suffix='.tmp', delete=False) as f:
            f.write((self.stamp + ' ' + checksum).encode())
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name, self.path)


def build_split(results, scope=None, expected=None):
    """Release a strict result once its last module is in the library."""
    if os.environ.get('DMSH_VK_REQUIRE_ALL') != '1':
        return runpy.run_path(str(BUILD), run_name='__main__')
    directory = os.open(results, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        def release(path):
            parent, name = os.path.split(path)
            if parent != results or not re.fullmatch(r'[0-9a-f]{16}\.r', name):
                raise ValueError('unexpected temporary shader result')
            info = os.stat(name, dir_fd=directory, follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError('unexpected temporary shader result link')
            os.unlink(name, dir_fd=directory)
        return runpy.run_path(str(BUILD), run_name='__main__', init_globals={'PREPARE_HASHES': expected,
                       '_release_split_result': release, '_split_scope': scope,
                       '_split_library': SplitLibrary(results, scope) if scope else None})
    finally:
        os.close(directory)


def main():
    cache, apk = sys.argv[1:3]
    sys.argv = [str(BUILD), *sys.argv[3:]]
    marker = Path(sys.argv[3]) / '.split-source'
    if marker.is_file():
        # Never promote a profile-only delta across a volume replacement.
        source = marker.read_text()
        saved = {k: os.environ.get(k) for k in ('DMSH_VK_DELTA_FROM', 'DMSH_VK_RESULTS')}
        try:
            index = os.environ.get('DMSH_VK_PREPARE_INDEX')
            entries = SplitEntries(index) if cache and index else None
            folder, scope = split_resume(cache, apk, marker, source, entries)
            expected = entries.expected if entries else None
            with (contextlib.nullcontext(folder) if folder else tempfile.TemporaryDirectory()) as results:
                if not expected: os.environ['DMSH_VK_DELTA_FROM'] = os.devnull
                os.environ['DMSH_VK_RESULTS'] = results
                built = build_split(results, scope, expected)
        finally:
            for key, value in saved.items():
                if value is None: os.environ.pop(key, None)
                else: os.environ[key] = value
        if marker.read_text() != source:
            sys.exit('[RED] split package changed during translation')
        folder = Path(built['out'])
        checksum = file_hash(folder / 'dmsh_vk.lib')
        receipt = built.get('_split_library')
        if receipt and receipt.expected and checksum != receipt.expected:
            sys.exit('[RED] split library changed during verification')
        if entries: entries.commit(built)
        atomic_write(folder / '.split-source', (source + ' ' + checksum).encode())
        return
    if not cache:
        os.environ['DMSH_VK_DELTA_FROM'] = os.devnull
        runpy.run_path(str(BUILD), run_name='__main__')
        return
    previous = {}
    try: producer = tool_id(apk, previous)
    except (FileNotFoundError, KeyError, zipfile.BadZipFile): producer = None
    if not producer:
        print('Prepare: tool fingerprint unavailable, using the job result folder', flush=True)
        runpy.run_path(str(BUILD), run_name='__main__')
        return
    folder = Path(cache)
    folder.mkdir(parents=True, exist_ok=True)
    pkg = Path(sys.argv[3])
    certify, pairs = dependencies(pkg)
    proofs = certify(producer)
    inputs = dmsh_chain.inputs(split.GAME)
    ordinary = None
    def migrate(version):
        nonlocal ordinary
        if version not in previous: return {}
        if version == PRE_ENTRY_CHAIN:
            if ordinary is None: ordinary = certify(previous[version])
            return ordinary
        if version == LABELLED_CHAIN: return certify(previous[version], None)
        return dependencies(pkg, version)[0](previous[version])
    n = retained_results(folder, proofs, pairs, inputs, migrate if previous else None)
    print(f'Prepare: {n} translation results with matching inputs', flush=True)
    os.environ['DMSH_VK_RESULTS'] = str(folder)
    index = Path(os.environ.get('DMSH_VK_PREPARE_INDEX') or folder / 'entries.tsv')
    def old_index(stem):
        if PRE_ENTRY_CHAIN in previous: return migrate(PRE_ENTRY_CHAIN)
        # An Android index is named for its title, decimal version and build digest.
        # This is a hint only. Require both the old proof and the builder's entry hash.
        match = re.fullmatch(re.escape(split.GAME.id) + r'-([0-9]+)-[0-9a-f]{64}', stem)
        return certify(previous[LABELLED_CHAIN], match[1].encode() if match else None)
    expected = indexed_hashes(index.parent, proofs, old_index if LABELLED_CHAIN in previous or PRE_ENTRY_CHAIN in previous else None)
    built = runpy.run_path(str(BUILD), run_name='__main__', init_globals={'PREPARE_HASHES': expected})
    if not built['RAW']:
        save_index(index, proofs, pairs, built['_hashes'])
    if folder.exists():
        # The published library already supplies entries whose hashes the profile certifies.
        manifest = (built['MANIFEST'] or {}).get('hashes', {})
        checksums = {}
        for p in folder.glob('*.r'):
            key = p.stem
            if key not in proofs or key not in built['_hashes'] or key in built['REUSED'] or manifest.get(key) == built['_hashes'][key]:
                p.unlink()
            else: checksums[key] = file_hash(p)
        atomic_write(folder / 'proofs.json', json.dumps({'inputs': inputs, 'keys': proofs, 'results': checksums},
                                                       separators=(',', ':')).encode())


if __name__ == '__main__':
    main()
