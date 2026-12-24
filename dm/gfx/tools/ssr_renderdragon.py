# RenderDragon's NVN materials (*.material.bin, Minecraft Legends): bgfx v5 graphics entries whose program is a control section and its code area.
# A reader of shader_split.py: shader_readers.py has the contract and the order
# 3DECKER-NX: ported from seedds/nxnative (MIT, Copyright (c) 2026 seedds, see NOTICE; renderdragon_nvn_material of its shader_split.py), as a reader module of this tree
import re
import struct

MAGICS = ((0, struct.pack('<Q', 0x0A11DA1A)),)
JOB = None
ENTRY = re.compile(rb'[VF]SH\x05')   # a bgfx v5 vertex or fragment entry; its u32 size is right before it, its I/O hash right after


def material(ss, d, label):
    """[(label#var<n>, stage, control section, code area)] of a material's NVN entries. An entry's reflection data ends in two u32 sizes (control, code), then the two
    sections; the stored control size includes padding that the section's own length (+0x20) leaves out. An entry with another API's program (Vulkan) is passed over"""
    rows, end = [], len(MAGICS[0][1])
    for m in ENTRY.finditer(d):
        at = m.start()
        if at - 4 < end: continue   # a tag inside the entry before
        stop = at + struct.unpack_from('<I', d, at - 4)[0]
        ctl_at = d.find(ss.CTL_MAGIC, at + 18, stop)
        if ctl_at < 0: continue
        where = f'{label} bgfx entry at {at:#x}'
        if ctl_at + 0x708 > stop or stop > len(d): ss.red(f'{where}: NVN sections exceed the bgfx entry')
        nctl, ncode = struct.unpack_from('<II', d, ctl_at - 8)
        if nctl < 0x708 or ncode < 0x80 or ctl_at + nctl + ncode != stop: ss.red(f'{where}: bgfx entry size does not match the NVN sections')
        st = 'vs' if d[at] == ord('V') else 'ps'
        ctl, code = d[ctl_at:ctl_at + nctl], d[ctl_at + nctl:stop]
        why = ss.check(where, st, ctl, code)
        if why or ss.sph_stage(code) != st: ss.red(f'{where}: {why or "SPH stage does not match the bgfx tag"}')
        rows.append((where, st, ctl, code, d[at + 4:at + 8]))
        end = stop
    # a variation keeps its vertex and fragment entries together, with one I/O hash
    if len(rows) % 2: ss.red(f'{label}: incomplete RenderDragon shader pair')
    out = []
    for i in range(0, len(rows), 2):
        vs, ps = rows[i:i + 2]
        if vs[1] != 'vs' or ps[1] != 'ps' or vs[4] != ps[4]: ss.red(f'{vs[0]}: inconsistent RenderDragon shader pair')
        out += [(f'{label}#var{i // 2}', *r[1:4]) for r in (vs, ps)]
    return out


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: found += material(ss, f.read(), '/' + rel)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
