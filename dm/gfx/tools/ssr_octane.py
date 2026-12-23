# Digital Eclipse's Octane zips (Toy Story 3: Complete Edition): the NVN stages in their .tfx effects.
# A reader of shader_split.py: shader_readers.py has the contract and the order
# 3DECKER-NX: adapted from nx2android's nxnative/dm/gfx/tools/shader_split.py (Christiano Guedes, 996965629, MIT, Copyright (c) 2026 seedds, see NOTICE)
import struct, zlib

END = b'PK\x05\x06'   # the end-of-central-directory record, which these archives start with (another zip starts with a member, or with this record only when it is empty)
MAGICS = ((0, END),)
JOB = None
TAG = '#OCT@'
SINGLE_STAGE = (TAG,)   # the technique combines the vertex and pixel stages of a pass per draw


def members(ss, d, label):
    """[(name, read)] of the archive: the directory record at +0 (+0xa entry count, +0x10 central directory offset), the central directory, local headers with raw deflate or stored data.
    The CRCs are 0, so zipfile does not open them"""
    n, cd = ss.field(d, '<H', 0xa, label)[0], ss.field(d, '<I', 0x10, label)[0]; out = []
    for _ in range(n):
        if ss.span(d, cd, 4, label) != b'PK\x01\x02': ss.red(f'{label}: Octane zip: no central directory entry at {cd:#x}')
        meth, csz, usz, fnl, exl, cml = ss.field(d, '<H8xII3H', cd + 10, label); lho = ss.field(d, '<I', cd + 42, label)[0]
        name = d[cd + 46:cd + 46 + fnl].decode('utf-8', 'replace'); cd += 46 + fnl + exl + cml
        def read(name=name, meth=meth, csz=csz, usz=usz, lho=lho):
            if ss.span(d, lho, 4, label) != b'PK\x03\x04': ss.red(f'{label}/{name}: Octane zip: no local header at {lho:#x}')
            raw = ss.span(d, lho + 30 + sum(ss.field(d, '<2H', lho + 26, label)), csz, f'{label}/{name}')
            if meth not in (0, 8): ss.red(f'{label}/{name}: Octane zip: method {meth}')
            return raw if not meth else zlib.decompress(raw, -15, usz or 65536)
        out.append((name, read))
    return out


def tfx_shaders(ss, d, label):
    """A .tfx effect's NVN stages, after the PC build's bytecode: each a code area (length at control +0x704) right before its control section (length at +0x20)"""
    out, c = [], d.find(ss.CTL_MAGIC)
    while c >= 0:
        n = struct.unpack_from('<I', d, c + 0x704)[0] if c + 0x708 <= len(d) else 0
        nctl = struct.unpack_from('<I', d, c + 0x20)[0] if c + 0x24 <= len(d) else 0
        code, ctl = d[c - n:c] if 0 < n <= c else b'', d[c:c + nctl]
        st = ss.glslc_stage(ctl, code) if code[:4] in (ss.GFX_MAGIC, ss.CS_MAGIC) else None
        why = ss.check(label, st, ctl, code) if st else 'no code area right before it'
        if why: ss.red(f'{label}: Octane effect: control section at {c:#x}: {why}')
        out.append((f'{label}{TAG}{c:#x}', st, ctl, code))
        c = d.find(ss.CTL_MAGIC, c + max(nctl, 4))
    return out


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: d = f.read()
    if len(d) < 0x16 or not struct.unpack_from('<H', d, 0xa)[0]: return None   # an empty zip
    for nm, read in members(ss, d, '/' + rel):
        if nm.lower().endswith('.tfx') and ss.CTL_MAGIC in (m := read()): found += tfx_shaders(ss, m, f'/{rel}/{nm}')
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
