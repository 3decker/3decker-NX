# PH3's / Falcom's deduplicated package archive, .pka (magic 0x7ff7cf0d), and the loose .pkg packages of a game that has one: The Legend of Heroes: Trails into
# Reverie, whose shaders are GLSLC outputs in Phyre RYHP effects inside them. Without it assets.pka (8 GB) went to the whole-file scan, which cannot hold it on a
# phone and finds none of its zstd-compressed shaders (reports 2883, 2925).
# From seedds/nxnative f1cc3fd (seedds, MIT): falcom_pka_index, falcom_pka_jobs, falcom_pkg. Loose packages are read only beside a .pka: other Falcom games' tables stay as they are.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import collections, struct

MAGICS = ()
JOB = 'Falcom package'
PKA = bytes.fromhex('0dcff77f')
SKIP = ('.dds.phyre', '.dae.phyre', '.xml')   # textures, meshes, manifests
GLSLC = b'\x91\x68\x86\x19'
MOST = 512 << 20   # the plain size of one entry


def _name(b): return b.split(b'\0', 1)[0].decode('utf-8', 'replace')


def index(ss, path, label):
    """magic, u32 packages, each {name[32], u32 n, n × {name[64], sha256}}, u32 files, each {sha256, u64 offset, u32 stored, u32 plain, u32 flags}, data
    → [(package/entry, offset, stored, plain, flags)] in the file table's order, one a blob, under the first name that has it"""
    with ss.open(path, 'rb') as f:
        size = f.seek(0, 2); f.seek(0)

        def take(n, what):
            if n > size - f.tell(): ss.red(f'{label}: {what} runs past the end of the archive')
            return f.read(n)
        if take(4, 'the header') != PKA: ss.red(f'{label}: not a PKA archive')
        names = {}
        for i in range(struct.unpack('<I', take(4, 'the header'))[0]):
            h = take(36, f'package {i}')
            raw, pkg = take(struct.unpack_from('<I', h, 32)[0] * 96, f'package {i}\'s list'), _name(h[:32])
            for o in range(0, len(raw), 96):
                nm = _name(raw[o:o + 64])
                if not nm.lower().endswith(SKIP): names.setdefault(raw[o + 64:o + 96], f'{pkg}/{nm}')
        table = take(struct.unpack('<I', take(4, 'the file count'))[0] * 52, 'the file table')
        start, out = f.tell(), []
    for o in range(0, len(table), 52):
        off, stored, plain, flags = struct.unpack_from('<QIII', table, o + 32)
        if not stored or (nm := names.get(table[o:o + 32])) is None: continue
        if off < start or stored > size - off: ss.red(f'{label}: file {o // 52} ({stored:#x} bytes at {off:#x}) lies outside the archive')
        out.append((nm, off, stored, plain, flags))
    return out


def package(ss, path):
    """u32 0, u32 n, n × {name[64], u32 plain, stored, offset, flags}, the first entry's data right after the table → the entries as index gives them, None for another file"""
    with ss.open(path, 'rb') as f:
        size = f.seek(0, 2); f.seek(0)
        h = f.read(8)
        if len(h) < 8: return None
        zero, n = struct.unpack('<II', h)
        end = 8 + 0x50 * n
        if zero or not n or end > size: return None
        d = f.read(0x50)
        if struct.unpack_from('<I', d, 0x48)[0] != end: return None
        d += f.read(end - 8 - 0x50)
    out = []
    for o in range(0, len(d), 0x50):
        plain, stored, off, flags = struct.unpack_from('<4I', d, o + 0x40)
        if stored > size - off or (stored and off < end): return None
        if stored and not (nm := _name(d[o:o + 0x40])).lower().endswith(SKIP): out.append((nm, off, stored, plain, flags))
    return out


def jobs(ss, files, parts=64):
    """The .pka entries in ranges of about equal stored size, then each loose .pkg → ([(path, rel, (JOB, entries or None, why)), …], the paths taken)"""
    out, taken, pkas = [], set(), []
    for p, r in files:
        if not p.lower().endswith('.pka'): continue
        with ss.open(p, 'rb') as f:
            if f.read(4) != PKA: continue
        taken.add(p)
        try: pkas.append((p, r, index(ss, p, '/' + r)))
        except (SystemExit, ValueError, OSError, struct.error) as e: out.append((p, r, (JOB, None, str(e).removeprefix('[RED] '))))
    if not taken: return out, taken
    step = max(sum(e[2] for *_, es in pkas for e in es) // parts, 1)
    for p, r, es in pkas:
        cur, size = [], 0
        for e in es:
            cur.append(e); size += e[2]
            if size >= step: out.append((p, r, (JOB, tuple(cur), None))); cur, size = [], 0
        if cur: out.append((p, r, (JOB, tuple(cur), None)))
    for p, r in files:
        if p.lower().endswith('.pkg') and (es := package(ss, p)) is not None:
            taken.add(p); out.append((p, r, (JOB, tuple(es), None)))
    return out, taken


def _plain(ss, raw, size, flags, where):
    """An entry's bytes: stored (0), an LZ4 block (1), a zstd frame (0x10); None for another storage"""
    if flags not in (0, 1, 0x10): return None
    if size > MOST: ss.red(f'{where}: an entry of {size:#x} bytes')
    if flags == 0: d = raw
    elif flags == 1:
        import lz4.block
        if size > 255 * len(raw) + 64: ss.red(f'{where}: LZ4 cannot expand {len(raw):#x} bytes to {size:#x}')
        try: d = lz4.block.decompress(raw, uncompressed_size=size)
        except lz4.block.LZ4BlockError as e: ss.red(f'{where}: invalid LZ4 block ({e})')
    else: d = ss.zstd_bounded(raw, size, where)
    if len(d) != size: ss.red(f'{where}: {len(d):#x} bytes, its table says {size:#x}')
    return bytes(d)


def scan(ss, path, rel, head, args, found, trees):
    _, ents, why = args[2]
    if ents is None: ss.red(why)
    other = collections.Counter()
    with ss.open(path, 'rb') as f:
        for nm, off, stored, plain, flags in ents:
            where = f'/{rel}/{nm}'
            f.seek(off)
            d = _plain(ss, f.read(stored), plain, flags, where)
            if d is None: other[flags] += 1; continue
            before = len(found)
            ss.scan_blob(d, where, found)
            if len(found) == before and GLSLC in d: found.extend(ss.glslc_shaders(d, where, need=False))
    if other: print(f'[RED] /{rel}: {sum(other.values())} entries left out, of storage {", ".join(f"{k:#x}" for k in sorted(other))}', flush=True)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
