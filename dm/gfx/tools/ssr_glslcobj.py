# .glslcobj files, a vertex and a pixel shader each (Game Atelier's engine, Monster Boy and the Cursed Kingdom: 202 files in glsl/compiled, 398 shaders):
# {u32 stage count (2), u32 length of the name with its zero, u64 offset per stage}, the name, and at each offset {u32 stage (0 vertex, 1 pixel), u32 code size, u32 control section size,
# u32 the control section's offset in the file}, the code area, the control section. No GLSLC header, so nothing else finds them, and no magic: the claim is the file's name.
# 3DECKER-NX: after seedds/nxnative 05e9a1c0, dm/gfx/tools/shader_split.py glslcobj_shaders (seedds, MIT).
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct

MAGICS = ()
JOB = None
STAGES = {0: 'vs', 1: 'ps'}


def takes(ss, path, rel, head, args): return len(args) < 3 and rel.lower().endswith('.glslcobj')


def shaders(ss, d, label):
    count, name, *starts = ss.field(d, '<IIQQ', 0, label)
    if count != 2 or not name or not 24 + name <= starts[0] < starts[1] < len(d) or d[23 + name]: ss.red(f'{label}: {count} stages at {starts}, a name of {name} bytes: not a layout this reader knows')
    out = {}
    for at, end in zip(starts, (starts[1], len(d))):
        n, ncode, nctl, ctl_at = ss.field(d, '<4I', at, label)
        if not at + 16 + ncode <= ctl_at <= end - nctl: ss.red(f'{label}: the stage at {at:#x} does not end before {end:#x}')
        code, ctl = d[at + 16:at + 16 + ncode], d[ctl_at:ctl_at + nctl]
        st = ss.glslc_stage(ctl, code)
        if st is None or st != STAGES.get(n) or st in out: ss.red(f'{label}: the stage at {at:#x} is numbered {n} and its code is {st}')
        if why := ss.check(label, st, ctl, code): ss.red(f'{label}: {st}: {why}')
        out[st] = (f'{label}#var', st, ctl, code)   # one label: the two are a pair (var_pairs)
    return list(out.values())


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: found += shaders(ss, f.read(), '/' + rel)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
