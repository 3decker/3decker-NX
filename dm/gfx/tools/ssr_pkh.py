# 3DECKER-NX: Shift / Marvelous' .pk archives with a .pkh index beside each (GOD EATER 3: archive00, archive_patch10): BNSH files in KPKy containers. jobs reads the indexes and
# makes ranges of entries; scan looks at the first bytes of each entry and decodes only the shader ones. From Polar's pkh_entries / pk_jobs / _kpky_shaders / pk_shaders
# (hidayat077/Polar 34b4d85, MIT) with its labels, as in the profile's shader_map.tsv; the checks of the index after nxnative's shift_pkh_index (seedds/nxnative f1cc3fd, MIT).
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct
import zlib

MAGICS = ()
JOB = 'Shift PKH'
PKH, KPKY, BNSH = b'PKH\0', b'KPKy', b'BNSH\0\0\0\0'
MAX_ENTRIES = 1 << 20
LEAST, MOST = 0x40, 64 << 20   # an entry's decoded bytes: a shorter one holds no shader, a longer one is not read (Polar's bounds)


def index(ss, idx, path, label):
    """The entries of a .pkh: big-endian 'PKH\\0', u32 count, then count records {u32 hash, u32 0, u64 offset in the .pk, u32 length, u32 stored length (zlib; 0: stored as it is)}
    → [(hash, offset, length, stored length)] of those that can hold a shader, by offset"""
    size, total = ss.os.path.getsize(idx), ss.os.path.getsize(path)
    with ss.open(idx, 'rb') as f:
        head = f.read(8)
        if len(head) < 8: ss.red(f'{label}: a PKH index of {size} bytes')
        count = struct.unpack_from('>I', head, 4)[0]
        if count > MAX_ENTRIES or 8 + 24 * count > size: ss.red(f'{label}: a PKH index of {size:#x} bytes for {count} entries')
        table = f.read(24 * count)
    out = []
    for h, off, usz, csz in struct.iter_unpack('>I4xQII', table):
        if usz < LEAST: continue
        if off > total or (csz or usz) > total - off: ss.red(f'{label}: PKH entry {h:08x} ends past its .pk ({total:#x} bytes)')
        out.append((h, off, usz, csz))
    return sorted(out, key=lambda e: e[1])


def jobs(ss, files, parts=64):
    """Each .pk of files with a .pkh beside it, in ranges of about equal stored length → ([(path, rel, (JOB, entries)), …], the .pk paths taken). A damaged index gives one job that says why"""
    paths, out, taken = dict(files), [], set()
    for p, r in files:
        idx = p[:-3] + '.pkh'
        if not p.endswith('.pk') or idx not in paths or ss.file_head(idx) != PKH: continue
        taken.add(p)
        try: ents = index(ss, idx, p, '/' + paths[idx])
        except (SystemExit, OSError) as e: out.append((p, r, (JOB, None, ss.unreadable_why(e, r)))); continue
        step = max(sum(e[3] or e[2] for e in ents) / parts, 1); cur, size = [], 0
        for e in ents:
            cur.append(e); size += e[3] or e[2]
            if size >= step: out.append((p, r, (JOB, tuple(cur)))); cur, size = [], 0
        if cur: out.append((p, r, (JOB, tuple(cur))))
    return out, taken


def bnsh(ss, d, at, label):
    """A BNSH file's shaders; one that does not read is said and left out, the entry's others are kept"""
    try: return ss.bnsh_shaders(d, at, label)
    except (SystemExit, struct.error, IndexError) as e: print(f'[RED] {ss.unreadable_why(e, label)}; left out', flush=True); return []


def kpky(ss, d, label):
    """A KPKy container: 'KPKy', u32 count, u32 0, count u32 offsets, count u32 lengths, each a BNSH file. The files come as vertex, pixel, vertex, pixel ...: the two of a pair
    get one '#var<pair>' label, so that var_pairs pairs them"""
    count = struct.unpack_from('<I', d, 4)[0] if len(d) >= 12 else 0
    if not 0 < count <= 256 or 12 + count * 8 > len(d): return []
    offs, sizes = struct.unpack_from(f'<{count}I', d, 12), struct.unpack_from(f'<{count}I', d, 12 + count * 4)
    blocks = [bnsh(ss, d, o, f'{label}#KPKy#{j}') if n >= 0x80 and o + n <= len(d) and d[o:o + 8] == BNSH else [] for j, (o, n) in enumerate(zip(offs, sizes))]
    out, paired = [], set()
    for p in range(count // 2):
        a, b = blocks[2 * p], blocks[2 * p + 1]
        if [s[1] for s in a] == ['vs'] and [s[1] for s in b] == ['ps']:
            out += [(f'{label}#KPKy#var{p}', *s[1:]) for s in a + b]; paired |= {2 * p, 2 * p + 1}
    for j, b in enumerate(blocks):
        if j not in paired: out += b
    return out


def member(ss, f, e, label):
    """An entry's decoded bytes when it is a KPKy container or a BNSH file, else None; textures, sound and text cost one read of 512 bytes"""
    _, off, usz, csz = e
    f.seek(off); peek = f.read(min(csz or usz, 512))
    if csz:
        try: head = zlib.decompressobj().decompress(peek, 64)
        except zlib.error: return None
    else: head = peek
    if head[:4] != KPKY and head[:8] != BNSH: return None
    if usz > MOST: print(f'[RED] {label}: a shader entry of {usz:#x} bytes: not read', flush=True); return None
    f.seek(off); d = f.read(csz or usz)
    if csz:
        dec = zlib.decompressobj()
        try: d = dec.decompress(d, usz + 1)
        except zlib.error as x: print(f'[RED] {label}: damaged zlib stream ({x}); left out', flush=True); return None
    if len(d) != usz: print(f'[RED] {label}: {len(d):#x} bytes, its index says {usz:#x}; left out', flush=True); return None
    return d


def scan(ss, path, rel, head, args, found, trees):
    if args[2][1] is None: ss.red(args[2][2])
    with ss.open(path, 'rb') as f:
        for e in args[2][1]:
            label = f'/{rel}#{e[0]:08x}'
            if (d := member(ss, f, e, label)) is not None: found.extend(kpky(ss, d, label) if d[:4] == KPKY else bnsh(ss, d, 0, label))
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
