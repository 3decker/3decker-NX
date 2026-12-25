# Hello Games' HGPAK archives (No Man's Sky: NMSARC.*.pak) and the .nvb shader files in them.
# A reader of shader_split.py: shader_readers.py has the contract and the order
# 3DECKER-NX: after Polar's shader_split.py (hidayat077/Polar 6853f41cb3a1), MIT (NOTICE). Changed: a plain file job (the pak's magic claims it), one open file, and at most
# KEEP decoded chunks held, where Polar's keeps every chunk of the pak until the end
import collections
import re
import struct

HGPAK = b'HGPAK\0\0\0'
CHUNK = 0x20000   # what one Oodle chunk decodes to
KEEP = 256        # decoded chunks kept (32 MB): the members lie one after another, so a chunk is asked for again soon or not at all
MAGICS = ((0, HGPAK),)
JOB = None


def nvb_shaders(ss, d, label):
    """Hello Games' NVN shader binary (a .nvb member of NMSARC.Shaders.pak): one control section followed by its code area. The control magic is at the section's start,
    its own length at +0x20 and the code area's length at +0x704; the code area starts at the graphics / compute header magic (0x12345678 / 0x12345679), with the SPH word at +0x30.
    No file table is needed: the control and code magics and the two lengths are enough, as they are for the game's own nvnShaderData"""
    out = []
    for m in re.finditer(re.escape(ss.CTL_MAGIC), d):
        c = m.start()
        if c + 0x708 > len(d): continue
        nctl = struct.unpack_from('<I', d, c + 0x20)[0]
        ncode = struct.unpack_from('<I', d, c + 0x704)[0]
        if not (0x760 <= nctl <= 0x880) or not ncode or c + nctl > len(d): continue
        starts = [d.find(magic, c + nctl) for magic in (ss.GFX_MAGIC, ss.CS_MAGIC)]
        k = min((x for x in starts if x >= 0), default=-1)
        if k < 0 or k + ncode > len(d): continue
        ctl, code = d[c:c + nctl], d[k:k + ncode]
        st = ss.glslc_stage(ctl, code)
        why = ss.check(label, st, ctl, code)
        if why: ss.red(f'{label}: control section @{c:#x}: {why}')
        out.append((f'{label}#NVB@{c:#x}', st, ctl, code))
    return out


def hgpak_shaders(ss, path, rel, out):
    """A Switch HGPAK: header {magic, version 2, file count, chunk count, compressed, data offset}, file index {md5 name hash, offset, decompressed size}, the chunks' stored sizes, then
    one Oodle stream per 0x20000 bytes of data, each rounded up to 16 bytes. The first member is the manifest: CRLF-separated paths, in the order of the index. A pak whose manifest names no
    .nvb is not decoded past it (the audio pak is 1.65 GB)"""
    with ss.open(path, 'rb') as f:
        size = ss.os.path.getsize(path)
        ver, nfiles, nchunks, compressed, dataoff = ss.field(f.read(0x30), '<QQQ?7xQ', 8, f'/{rel}: HGPAK header')
        if ver != 2: ss.red(f'/{rel}: HGPAK version {ver}')
        if not nfiles or not 0x30 + 0x20 * nfiles + (8 * nchunks if compressed else 0) <= dataoff <= size: ss.red(f'/{rel}: the HGPAK index does not fit the file')
        f.seek(0); tab = f.read(dataoff)
        ents = [struct.unpack_from('<16xQQ', tab, 0x30 + 0x20 * i) for i in range(nfiles)]
        limit = nchunks * CHUNK if compressed else size - dataoff
        where, at, kept = [], dataoff, collections.OrderedDict()
        for s in struct.unpack_from(f'<{nchunks}Q', tab, 0x30 + 0x20 * nfiles) if compressed else (): where.append((at, s)); at += (s + 15) & ~15
        if at > size + 15: ss.red(f'/{rel}: the HGPAK chunks reach {at:#x}, past the file\'s {size:#x} bytes')

        def chunk(i):
            if i in kept: kept.move_to_end(i); return kept[i]
            f.seek(where[i][0]); comp = f.read(where[i][1])
            kept[i] = comp if len(comp) == CHUNK else ss.oodle(comp, CHUNK)   # a chunk whose data did not compress is stored whole
            if len(kept) > KEEP: kept.popitem(last=False)
            return kept[i]

        def member(i, name):
            off, n = ents[i][0] - dataoff, ents[i][1]
            if off < 0 or not n or off + n > limit: ss.red(f'/{rel}/{name}: a file outside the pak data')
            if not compressed: f.seek(dataoff + off); return f.read(n)
            first, last = off // CHUNK, (off + n - 1) // CHUNK
            data = b''.join(chunk(k) for k in range(first, last + 1))
            return data[off - first * CHUNK:off - first * CHUNK + n]

        names = member(0, 'manifest').rstrip(b'\r\n').split(b'\r\n')
        for i, raw in enumerate(names, 1):
            if not raw.endswith(b'.nvb'): continue
            name = raw.decode('utf-8', 'replace')
            if i >= nfiles: ss.red(f'/{rel}: the manifest names {len(names)} files, the index has {nfiles - 1}')
            out += nvb_shaders(ss, member(i, name), f'/{rel}/{name}')


def scan(ss, path, rel, head, args, found, trees):
    hgpak_shaders(ss, path, rel, found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
