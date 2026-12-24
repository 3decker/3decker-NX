# L.A. Noire's out.wad.nx: a WAD version 1 archive whose .vfp.nx members keep their GLSLC headers, control sections and code areas in three arrays.
# A reader of shader_split.py: shader_readers.py has the contract and the order
# 3DECKER-NX: ported from seedds/nxnative (MIT, Copyright (c) 2026 seedds, see NOTICE; noire_wad_shaders and noire_vfp_shaders of its shader_split.py), as a reader module of this tree
import struct

MAGICS = ((0, b'WAD\x01'),)
JOB = None
# no SINGLE_STAGE: the arrays do not say which vertex and pixel shaders go together, and the profile's shader_pairs.tsv was made without guessing it


def takes(ss, path, rel, head, args):   # the magic is short: the file's name too
    return head[:4] == MAGICS[0][1] and rel.replace('\\', '/').rsplit('/', 1)[-1] == 'out.wad.nx'


def wad_shaders(ss, d, label):
    """RAGE's WAD v1 (L.A. Noire's out.wad.nx): u32 member count, then 12 bytes per member (u32 unknown, offset, size). After the last member is a length-prefixed name per entry
    (u16 length, then that many bytes). Only the .vfp.nx members hold shaders."""
    count, = struct.unpack('<I', ss.span(d, 4, 4, label))
    if not count: ss.red(f'{label}: empty WAD table')
    directory = ss.span(d, 8, 12 * count, f'{label} directory')
    _, last_offset, last_size = struct.unpack_from('<III', directory, len(directory) - 12)
    data_start = 8 + len(directory)
    data_end = last_offset + last_size
    if not data_start <= last_offset <= data_end <= len(d): ss.red(f'{label}: WAD last member or names outside archive data')
    tail, names = d[data_end:len(d)], 0   # the names, read once: d may read each slice from the player's own dump
    out = []
    shader_end = data_start
    for _, offset, size in struct.iter_unpack('<III', directory):
        n, = ss.field(tail, '<H', names, f'{label} member name length')
        name = ss.span(tail, names + 2, n, f'{label} member name')
        names += 2 + n
        if not name.endswith(b'.vfp.nx'): continue
        try: member = name.decode('utf-8')
        except UnicodeDecodeError: ss.red(f'{label}: WAD shader member name is not UTF-8: {name!r}')
        if any(c in member for c in '\t\r\n'): ss.red(f'{label}: WAD shader member name would break the shader map: {name!r}')
        where = f'{label}/{member}'
        if offset < data_start or offset + size > data_end: ss.red(f'{where}: WAD member outside data region')
        if offset < shader_end: ss.red(f'{where}: overlapping or unordered WAD shader members')
        shader_end = offset + size
        out.extend(vfp_shaders(ss, d[offset:shader_end], where))
    if not out: ss.red(f'{label}: no VFP shader records')
    return out


def vfp_shaders(ss, d, label):
    """VFP stores GLSLC headers, control sections and code in three separate arrays at the end of the file."""
    _, headers_len, controls_len, code_len = ss.field(d, '<4Q', 0, label)
    header_size = 0x120
    headers = len(d) - headers_len - controls_len - code_len
    if not headers_len or headers_len % header_size or headers < 32:
        ss.red(f'{label}: invalid VFP array lengths')
    controls = headers + headers_len
    code = controls + controls_len
    out = []
    ctl_end = code_end = 0
    for h in range(headers, controls, header_size):
        where = f'{label}#VFP@{h:#x}'
        if d[h:h + 4] != b'\x91\x68\x86\x19': ss.red(f'{where}: missing GLSLC header')
        ctl_offset, code_offset, code_size, ctl_size = struct.unpack_from('<4I', d, h + 0xc0)
        if ctl_offset != ctl_end or code_offset != code_end or ctl_offset + ctl_size > controls_len or not 0 < code_size <= code_len - code_offset:
            ss.red(f'{where}: invalid VFP record spans')
        ctl_end, code_end = ctl_offset + ctl_size, code_offset + code_size
        ctl, instructions = d[controls + ctl_offset:controls + ctl_end], d[code + code_offset:code + code_end]
        stage = ss.glslc_stage(ctl, instructions) if ctl_size >= 0x708 else None
        why = ss.check(where, stage, ctl, instructions) if stage else 'invalid VFP shader header'
        if why: ss.red(f'{where}: {why}')
        out.append((where, stage, ctl, instructions))
    if ctl_end != controls_len or code_end != code_len: ss.red(f'{label}: unclaimed bytes in VFP arrays')
    return out


def scan(ss, path, rel, head, args, found, trees):
    from romfs import mmap
    with ss.open(path, 'rb') as f, mmap.whole(f) as d: found += wad_shaders(ss, d, '/' + rel)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
