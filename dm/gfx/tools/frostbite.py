#!/usr/bin/env python3
"""Frostbite's game data on the Switch (EA SPORTS FC 27, Frostbite 2025.1.2): the superbundle tables (.toc), the bundle manifests and the compressed data in the cas files, and the
NVN shaders of its CompiledBytecode resources. Used by shader_split.py (frostbite_jobs, frostbite_shaders) and dm/games/profile_guess.py (is_frostbite).

The RomFS holds Data/ (the base data) and Patch/ (the update's), each with NX/<superbundle>.toc files and NX/superbundlelayout/<install chunk>/cas_NN.cas files, and Data/layout.toc,
whose installManifest names the install chunks. Every .toc starts with the magic 00 D1 CE 01, a signature and padding; its body is at +0x22c. Data/initfs_NX is encrypted (the game decrypts
it); nothing here needs it.
· layout.toc's body is a DbObject (dbobject): installManifest.installChunks lists {name 'superbundlelayout/<name>', the folder under NX/, persistentIndex}, which the cas ids name
  (installBundle is the same path under NX/, empty for two install chunks with no bundles of their own).
· A superbundle .toc's body (big-endian): u32 offsets and counts, relative to the body: +4 bundle table, +8 bundle count, +0x14 chunk count, +0x18 chunk table. A bundle is
  {u32 name, u32 0x40000000 | data size, u64 data offset}; its data is {u32 0, 0, flag offset, entry count, entry offset, …}, then the entries, then one flag byte per entry: an entry is
  {u32 offset, u32 stored size} in a cas file, preceded by an 8-byte cas id when its flag has bit 7 set (the first one always). A cas id is {u8 0, u8 1 = Patch / 0 = Data,
  u32 the install chunk's persistentIndex, u16 the cas file's number}. Entry 0 is the bundle's manifest, the others its items in the manifest's order (ebx, res, chunks).
  A chunk is {cas id, u32 offset, u32 stored size}, 16 bytes.
· A manifest is stored as it is: u32 big-endian length, then (little-endian) the magic 0x9D798ED6, total count, ebx count, res count, chunk count, string offset (from the magic),
  meta offset, meta size, a SHA-1 per item, then the ebx {u32 name, u32 size}, the res {u32 name, u32 size}, the res types (u32 each, name_hash of the type's name), 16 bytes of meta and
  a u64 id per res, the chunks {16-byte GUID, u32 logical offset, u32 logical size}, the names.
· An item's stored data is a run of blocks: {u32 big-endian size (low 24 bits), u8 codec, u8 0x70 | bits 16..19 of the stored size, u16 big-endian stored size bits 0..15} and the
  stored bytes. Codec 0 is stored as it is, 0x19 Oodle (Leviathan, 8C 0C; 0x15 in the earlier layout of older_chunks), which only the game's own decoder reads (shader_split.py oodle). Blocks hold at most 256 KB.
· A CompiledBytecode resource (shaders/bytecode/<guid>) is a 0x20-byte header (u8 5, u8 stage: 0 vertex, 1 pixel, 5 compute; …) and a VNVN record, fb::NvnCustomShaderData
  (Engine.Render.Core2.PlatformNvn.nro, NvnCustomShaderData::read): 'VNVN', u32 size, u16 version (9), …, a byte from version 3 on, four lists of register mappings {u16 count, 4 bytes
  each}, one list {u16 count, 8 bytes each}, then {u32 code offset, u32 code length, u32 control offset, u32 control length, u64 GPU code bits}, offsets from the record. The code area and
  control section are NVN's own (compiled offline); 10,401 of them in FC 27 1.8d.310c, 7,084 graphics and 3,317 compute."""
import os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../tools'))
from romfs import os, open, mmap

TOC_MAGIC, TOC_BODY = bytes.fromhex('00d1ce01'), 0x22c
BUNDLE_MAGIC = 0x9D798ED6


def name_hash(name):
    """Frostbite's hash of a type name (res types): djb2 with xor over the lower-case name; name_hash('CompiledBytecode') = 0x0e2b02f7, 'Texture' 0x6bde20ba, 'MeshSet' 0x49b156d4"""
    h = 5381
    for c in name.lower().encode(): h = (h * 33 ^ c) & 0xffffffff
    return h


COMPILED_BYTECODE = name_hash('CompiledBytecode')


def is_frostbite(romfs):
    """The RomFS is Frostbite's: Data/layout.toc with the toc magic"""
    p = os.path.join(romfs, 'Data', 'layout.toc')
    if not os.path.exists(p): return False
    with open(p, 'rb') as f: return f.read(4) == TOC_MAGIC


def _leb(d, p):
    v = s = 0
    while True:
        if p >= len(d): raise ValueError('DbObject: a length runs past the end')
        b = d[p]; p += 1; v |= (b & 0x7f) << s; s += 7
        if not b & 0x80: return v, p


def dbobject(d, p):
    """One DbObject value at p → ((name or None, value), next offset). A type byte (bit 7 clear: a NUL-terminated name follows; low 5 bits the kind: 1 list, 2 object, 6 bool, 7 string,
    8 int32, 9 int64, 0xb float, 0xc double, 0xf GUID, 0x10 SHA-1, 0x13 blob), lists and objects with a LEB128 length and ending in a 0 byte"""
    t = d[p]; p += 1; name = None
    if not t & 0x80:
        e = d.index(b'\0', p); name = d[p:e].decode(errors='replace'); p = e + 1
    k = t & 0x1f
    if k in (1, 2):
        n, p = _leb(d, p); end = p + n; items = []
        while p < end and d[p]: it, p = dbobject(d, p); items.append(it)
        return (name, dict(items) if k == 2 else [v for _, v in items]), end
    if k == 7: n, p = _leb(d, p); return (name, d[p:p + n - 1].decode(errors='replace')), p + n
    if k == 19: n, p = _leb(d, p); return (name, bytes(d[p:p + n])), p + n
    fixed = {6: ('<?', 1), 8: ('<i', 4), 9: ('<q', 8), 0xb: ('<f', 4), 0xc: ('<d', 8)}
    if k in fixed: return (name, struct.unpack_from(fixed[k][0], d, p)[0]), p + fixed[k][1]
    if k in (0xf, 0x10): n = 16 if k == 0xf else 20; return (name, bytes(d[p:p + n])), p + n
    raise ValueError(f'DbObject: type {t:#x} at {p - 1:#x} is not known')


def _read(p):
    with open(p, 'rb') as f: return f.read()


def install_chunks(romfs):
    """{persistentIndex (u32): the install chunk's folder under NX/, 'superbundlelayout/<name>'} from Data/layout.toc. An earlier layout has no persistentIndex: see older_chunks"""
    return {c['persistentIndex'] & 0xffffffff: c['name'] for c in _chunks(romfs)}


def older_chunks(romfs):
    """3DECKER-NX: {ordinal: the install chunk's folder under its platform's} when layout.toc gives no persistentIndex at all, else None (every game read before has them: its files are read as
    they were). Plants vs. Zombies: Battle for Neighborville (Frostbite 2018.2): each toc points into the .sb beside it, which holds big-endian manifests and the item entries, whose 4-byte cas
    ids are {0, patch, chunk ordinal, cas number}; the platform's folder is Nx. After seedds/nxnative b6191ae3 (MIT)"""
    chunks = _chunks(romfs)
    return None if not chunks or any('persistentIndex' in c for c in chunks) else {i: c['name'] for i, c in enumerate(chunks)}


def _chunks(romfs):
    d = _read(os.path.join(romfs, 'Data', 'layout.toc'))
    (_, lay), _ = dbobject(d, TOC_BODY)
    if not isinstance(lay, dict) or 'installManifest' not in lay: raise ValueError('Data/layout.toc: no installManifest')
    return lay['installManifest']['installChunks']


def tocs(romfs):
    """The superbundle tables of Data/ and Patch/ (Patch/ holds the update's bundles and chunks, which name Patch/ cas files)"""
    out = []
    for top in ('Data', 'Patch'):
        root = os.path.join(romfs, top, 'NX')
        if not os.path.isdir(root): continue   # 3DECKER-NX: a base game without its update has no Patch/; walking a folder that is not there stops inside a .nup (#4155)
        for dp, _, fs in os.walk(root):
            out += [os.path.join(dp, f) for f in sorted(fs) if f.endswith('.toc')]
    return out


def toc_bundles(d, what='toc'):
    """[[(cas id, offset, stored size), …] per bundle] of a superbundle .toc (entry 0 the manifest); [] for a toc without a body"""
    if d[:4] != TOC_MAGIC: raise ValueError(f'{what}: not a Frostbite toc (magic {bytes(d[:4]).hex()})')
    if len(d) < TOC_BODY + 0x20: return []
    B = TOC_BODY; bo, nb = struct.unpack_from('>II', d, B + 4)
    out = []
    for i in range(nb):
        _, sz, off = struct.unpack_from('>IIQ', d, B + bo + 16 * i)
        s = B + off; end = s + (sz & 0xffffff)
        if end > len(d): raise ValueError(f'{what}: bundle {i}\'s data runs past the end')
        fo, n, p = struct.unpack_from('>III', d, s + 8)
        p += s; fo += s; cas, ents = None, []
        if fo + n > end: raise ValueError(f'{what}: bundle {i}\'s flags run past its data')
        for k in range(n):
            if d[fo + k] & 0x80 or cas is None: cas = bytes(d[p:p + 8]); p += 8
            ents.append((cas,) + struct.unpack_from('>II', d, p)); p += 8
        if p != fo: raise ValueError(f'{what}: bundle {i}\'s entries end at {p - s:#x}, its flags start at {fo - s:#x}')
        out.append(ents)
    return out


def older_tocs(romfs):
    """[(the platform's folder, a superbundle table)] of the earlier layout: every folder of Data/ and Patch/ (layout.toc, beside them, is a DbObject)"""
    out = []
    for top in ('Data', 'Patch'):
        root = os.path.join(romfs, top)
        if not os.path.isdir(root): continue   # as in tocs
        for dp, _, fs in os.walk(root):
            if dp != root: out += [(os.path.relpath(dp, root).split(os.sep)[0], os.path.join(dp, f)) for f in sorted(fs) if f.endswith('.toc')]
    return out


def sb_bundles(d, sb, what='toc'):
    """[((manifest offset, length), [(cas id, offset, stored size), …]) per bundle] of an earlier layout's .toc (d) and the .sb beside it (sb, read by slices): a bundle's record in the .sb is
    {u32 manifest offset, manifest length, flags offset, entry count, entries offset, …}, big-endian, then those; a flag's bit 0 says a new cas id comes before its entry"""
    if d[:4] != TOC_MAGIC: raise ValueError(f'{what}: not a Frostbite toc (magic {bytes(d[:4]).hex()})')
    if len(d) < TOC_BODY + 0x20: return []
    B = TOC_BODY; bo, nb = struct.unpack_from('>II', d, B + 4)
    out = []
    for i in range(nb):
        _, sz, s = struct.unpack_from('>IIQ', d, B + bo + 16 * i); sz &= 0xffffff
        b = bytes(sb[s:s + sz])
        if len(b) != sz or sz < 20: raise ValueError(f'{what}: bundle {i} is not inside the .sb')
        mo, ml, fo, n, p = struct.unpack_from('>5I', b)
        if not 20 <= mo <= mo + ml <= p <= fo <= sz - n: raise ValueError(f'{what}: bundle {i}\'s parts are not where its record says')
        cas, ents = None, []
        for k in range(n):
            if b[fo + k] & 1 or cas is None: cas = b[p:p + 4]; p += 4
            if p + 8 > fo: raise ValueError(f'{what}: bundle {i}\'s entries run into its flags')
            ents.append((cas,) + struct.unpack_from('>II', b, p)); p += 8
        if p != fo: raise ValueError(f'{what}: bundle {i}\'s entries end at {p:#x}, its flags start at {fo:#x}')
        out.append(((s + mo, ml), ents))
    return out


def older_cas_path(romfs, platform, cid, chunks):
    """The cas file a 4-byte cas id names"""
    if cid[2] not in chunks: raise ValueError(f'cas id {cid.hex()}: no install chunk {cid[2]}')
    return os.path.join(romfs, 'Patch' if cid[1] else 'Data', platform, *(x for x in chunks[cid[2]].split('/') if x), f'cas_{cid[3]:02d}.cas')


def cas_path(romfs, cid, chunks):
    """The cas file a cas id names"""
    pi, n = struct.unpack_from('>IH', cid, 2)
    if pi not in chunks: raise ValueError(f'cas id {cid.hex()}: no install chunk has persistentIndex {pi:#x}')
    return os.path.join(romfs, 'Patch' if cid[1] else 'Data', 'NX', *chunks[pi].split('/'), f'cas_{n:02d}.cas')   # PEANUTS: the chunk name's '/' as the host's separator (Windows)


def manifest(d, off, order='<'):
    """A bundle manifest at off in a cas file (order '>': in an earlier layout's .sb) → (manifest length, [(ebx name, size)], [(res name, size, type)], [(chunk GUID, logical offset, logical size)])"""
    hl, = struct.unpack('>I', d[off:off + 4]); magic, tot, ne, nr, nc, so = struct.unpack(order + '6I', d[off + 4:off + 0x1c])
    if magic != BUNDLE_MAGIC: raise ValueError(f'no bundle manifest at {off:#x} (magic {magic:#x})')
    d, at, off = d[off:off + 4 + hl], off, 0   # 3DECKER-NX: the manifest alone, one slice (romfs.mmap.whole's reader of slices); at: where it is, for the messages
    if ne + nr + nc != tot: raise ValueError(f'bundle manifest at {at:#x}: {ne} + {nr} + {nc} items, not the {tot} it counts')
    h = off + 4; p = h + 0x20 + 20 * tot
    ebx = [struct.unpack_from(order + 'II', d, p + 8 * i) for i in range(ne)]; p += 8 * ne
    res = [struct.unpack_from(order + 'II', d, p + 8 * i) for i in range(nr)]; p += 8 * nr
    types = struct.unpack_from(f'{order}{nr}I', d, p); p += 4 * nr + 24 * nr
    ch = [struct.unpack_from(order + '16sII', d, p + 24 * i) for i in range(nc)]
    def name(o):
        a = h + so + o; e = d.find(b'\0', a, h + hl)
        if e < 0: raise ValueError(f'bundle manifest at {at:#x}: a name at {a - off:#x} runs past the manifest')
        return bytes(d[a:e]).decode(errors='replace')
    return hl + 4, [(name(a), s) for a, s in ebx], [(name(a), s, t) for (a, s), t in zip(res, types)], [(g, lo, ls) for g, lo, ls in ch]


class Damaged(ValueError):   # PEANUTS
    """A superbundle table or a cas file that is not what the tables beside it say: path is the file, the message what was found there. resources raises it in
    place of the bare ValueError or struct.error of the reader that met it, so the split can name the file and say it is damaged (shader_split.frostbite_jobs)"""
    def __init__(self, path, why): super().__init__(str(why)); self.path = path


def resources(romfs, rtype):
    """Every res of type rtype (a name_hash) the bundles of every superbundle hold → {(cas path, offset, stored size): (size, name)}, each stored copy once. Data/ and Patch/ are read
    alike: a shader's key is its content, so a base copy the update replaced only adds a shader the game no longer uses"""
    older, maps, out = older_chunks(romfs), {}, {}
    chunks = older if older is not None else install_chunks(romfs)
    def view(p):
        if p not in maps:
            f = open(p, 'rb')   # 3DECKER-NX: slices only (manifest), so a direct NSP's cas files are not copied for a map; the file stays open with its reader
            try: maps[p] = f, mmap.whole(f)
            except BaseException: f.close(); raise
        return maps[p][1]
    try:
        for platform, t in older_tocs(romfs) if older is not None else ():   # 3DECKER-NX: the earlier layout; a file that does not fit its table is named, as below
            sb = t[:-4] + '.sb'
            try: d = _read(t); bundles = sb_bundles(d, view(sb) if len(d) >= TOC_BODY + 0x20 and struct.unpack_from('>I', d, TOC_BODY + 8)[0] else b'', t)
            except FileNotFoundError: raise Damaged(sb, 'the file is not there') from None
            except (ValueError, struct.error) as e: raise Damaged(t, e) from None
            for (off, size), ents in bundles:
                try: mlen, ebx, res, ch = manifest(view(sb), off, '>')
                except (ValueError, struct.error) as e: raise Damaged(sb, e) from None
                if mlen != size: raise Damaged(sb, f'a bundle manifest of {mlen:#x} bytes at {off:#x}, its record says {size:#x}')
                if len(ebx) + len(res) + len(ch) != len(ents): raise Damaged(sb, f'a bundle of {len(ebx) + len(res) + len(ch)} items at {off:#x} has {len(ents)} entries')
                for (nm, sz, ty), (c, o, s) in zip(res, ents[len(ebx):]):
                    if ty != rtype: continue
                    try: out[(older_cas_path(romfs, platform, c, chunks), o, s)] = (sz, nm)
                    except ValueError as e: raise Damaged(sb, e) from None
        for t in tocs(romfs) if older is None else ():
            # PEANUTS begin: a table that cannot be read, a manifest that is not where its table says, or one that does not fit its table, names its file (Damaged).
            # The same game version's files read whole elsewhere, so this is the file, not the format: an update that does not belong to the base, or a bad copy
            try: bundles = toc_bundles(_read(t), t)
            except (ValueError, struct.error) as e: raise Damaged(t, e) from None
            for ents in bundles:
                cid, off, size = ents[0]
                try: cas = cas_path(romfs, cid, chunks)
                except (ValueError, struct.error) as e: raise Damaged(t, e) from None
                try: mlen, ebx, res, ch = manifest(view(cas), off)
                except FileNotFoundError: raise Damaged(cas, 'the file is not there') from None
                except (ValueError, struct.error) as e: raise Damaged(cas, e) from None
                if mlen != size: raise Damaged(cas, f'a bundle manifest of {mlen:#x} bytes at {off:#x}, {os.path.basename(t)} says {size:#x}')
                if len(ebx) + len(res) + len(ch) != len(ents) - 1: raise Damaged(cas, f'a bundle of {len(ebx) + len(res) + len(ch)} items at {off:#x}, {os.path.basename(t)} has {len(ents) - 1} entries for it')
                # PEANUTS end
                for (nm, sz, ty), (c, o, s) in zip(res, ents[1 + len(ebx):]):
                    if ty == rtype: out[(cas_path(romfs, c, chunks), o, s)] = (sz, nm)
    finally:
        for f, m in maps.values(): m.close(); f.close()
    return out


def read(d, off, stored, size, decode):
    """An item's data: its blocks at off (stored bytes in all) decoded; decode(compressed, size) is the game's Oodle"""
    o, end, out = off, off + stored, bytearray()
    while o < end:
        if o + 8 > end: raise ValueError(f'a block header at {o:#x} runs past the item')
        n, codec, cs, c = struct.unpack('>IBBH', d[o:o + 8])   # 3DECKER-NX: a slice, so d may be romfs.mmap.whole's reader of slices
        n &= 0xffffff; c |= (cs & 0xf) << 16
        if cs & 0xf0 != 0x70 or o + 8 + c > end: raise ValueError(f'a damaged block at {o:#x} ({bytes(d[o:o + 8]).hex()})')
        blk = d[o + 8:o + 8 + c]
        if codec == 0: out += blk
        elif codec in (0x15, 0x19): out += decode(bytes(blk), n)
        else: raise ValueError(f'block at {o:#x}: codec {codec:#x} is not known')
        o += 8 + c
    if len(out) != size: raise ValueError(f'item at {off:#x}: {len(out):#x} bytes decoded, not {size:#x}')
    return bytes(out)


def nvn_shader(b):
    """A CompiledBytecode resource → (code area, control section), or None when it holds no VNVN record"""
    if len(b) < 0x24 or b[0x20:0x24] != b'VNVN': return None
    r = 0x20; v = struct.unpack_from('<H', b, r + 8)[0]; p = r + (0x11 if v >= 3 else 0x10)
    for _ in range(4): p += 2 + 4 * struct.unpack_from('<H', b, p)[0]
    p += 2 + 8 * struct.unpack_from('<H', b, p)[0]
    co, cl, ko, kl = struct.unpack_from('<4I', b, p)
    if r + co + cl > len(b) or r + ko + kl > len(b): raise ValueError(f'VNVN record: code {co:#x}+{cl:#x} or control {ko:#x}+{kl:#x} outside its {len(b) - r:#x} bytes')
    return b[r + co:r + co + cl], b[r + ko:r + ko + kl]
