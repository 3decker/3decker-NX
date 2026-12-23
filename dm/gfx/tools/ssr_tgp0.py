# Edelweiss' TGP0 archives (Sakuna: Of Rice and Ruin's dataSwitch/*.arc): the .nhshd shader files in their one LZ4 stream.
# A reader of shader_split.py: shader_readers.py has the contract and the order
# 3DECKER-NX: adapted from nx2android's nxnative/dm/gfx/tools/shader_split.py (rospec14, 2a49c7649, MIT, Copyright (c) 2026 seedds, see NOTICE)
import struct

TGP0 = b'TGP0'
MAGICS = ((0, TGP0),)
JOB = None
TAG = '#NHSHD@'
ENTRY = 0x70


def members(path, open_=open):
    """[(name, bytes)] of the archive's .nhshd members: 'TGP0', u16 3, u16 2, u32 count, u32 decoded size, then per member {0x60 bytes of NUL-padded path, u32 offset, u32 size, u32 flag,
    u32 0}, then one LZ4 block with every member back to back. An archive without one is not decoded"""
    import lz4.block
    with open_(path, 'rb') as f:
        head = f.read(16)
        if len(head) < 16: raise ValueError('truncated header')
        n, total = struct.unpack_from('<II', head, 8)
        tab = f.read(n * ENTRY)
        if len(tab) != n * ENTRY: raise ValueError(f'truncated table of {n} members')
        ents = [(tab[o:o + 0x60].split(b'\0')[0].decode('utf-8', 'replace'), *struct.unpack_from('<II', tab, o + 0x60)) for o in range(0, len(tab), ENTRY)]
        ents = [e for e in ents if e[0].lower().endswith('.nhshd')]
        if not ents: return []
        try: data = lz4.block.decompress(f.read(), uncompressed_size=total)
        except lz4.block.LZ4BlockError as e: raise ValueError(f'LZ4 stream: {e}') from None
    for nm, off, size in ents:
        if off + size > len(data): raise ValueError(f'{nm}: {size:#x} bytes at {off:#x} lie outside the {len(data):#x} decoded ones')
    return [(nm, data[off:off + size]) for nm, off, size in ents]


def nhshd_shaders(ss, d, label):
    """A .nhshd file's shaders: control sections (length at +0x20) each right followed by its code area (length at +0x704). It holds one vertex stage, maybe a geometry stage, and any number of
    pixel variations, each drawn with that vertex stage: they are paired by a label of their own ('#var')"""
    out, c = [], d.find(ss.CTL_MAGIC)
    while c >= 0:
        end = c + 4
        if not c & 3 and c + 0x708 <= len(d):
            nctl, ncode = struct.unpack_from('<I', d, c + 0x20)[0], struct.unpack_from('<I', d, c + 0x704)[0]
            ctl, code = d[c:c + nctl], d[c + nctl:c + nctl + ncode]
            st = ss.glslc_stage(ctl, code) if nctl >= 0x708 else None
            why = ss.check(label, st, ctl, code) if st else 'no stage'
            if why: ss.red(f'{label}: control section at {c:#x}: {why}')
            out.append((f'{label}{TAG}{c:#x}', st, ctl, code)); end = c + nctl + ncode
        c = d.find(ss.CTL_MAGIC, end)
    vs = next((o for o in out if o[1] == 'vs'), None); res = []
    for w, st, ctl, code in out:
        if st == 'ps' and vs: res += [(f'{w}#var', 'vs', *vs[2:]), (f'{w}#var', 'ps', ctl, code)]
        elif st != 'vs' or not any(o[1] == 'ps' for o in out): res.append((f'{w}#var', st, ctl, code))
    return res


def scan(ss, path, rel, head, args, found, trees):
    try: ms = members(path, ss.open)
    except ValueError as e: ss.red(f'/{rel}: TGP0 archive: {e}')
    for nm, d in ms: found += nhshd_shaders(ss, d, f'/{rel}/{nm}')
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
