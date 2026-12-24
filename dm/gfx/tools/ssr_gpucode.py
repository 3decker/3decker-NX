# 3DECKER-NX: Ubisoft's GPUCODEONLY shader archives (Anvil; Immortals Fenyx Rising's ShaderDataNVN.bin, and blobs inside its .forge archives, ssr_forge.py). After Polar's
# gpu_codeonly_shaders (hidayat077/Polar, MIT, NOTICE); the labels are its own, so the profile's shader_map.tsv keeps naming the places this reader finds.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import re, struct

MAGIC = b'GPUCODEONLY\0'
MAGICS = ((0, MAGIC),)
JOB = None


def programs(ss, d, label):
    """One or more blobs, each a 0x10-byte header (the magic, a u32) and then code areas and control sections → ([(label, stage, control section, code area)], how many control
    sections had no code area that passes the checks). A control section names its length at +0x20 and its code area's at +0x704; that code area ends four bytes before it. A graphics
    one starts with GFX_MAGIC, a compute one may have no header, and glslc_stage then takes the stage from the control section's thread group"""
    out, left = [], 0
    for m in re.finditer(re.escape(ss.CTL_MAGIC), d):
        c = m.start()
        if c + 0x708 > len(d): continue
        nctl, n = struct.unpack_from('<I', d, c + 0x20)[0], struct.unpack_from('<I', d, c + 0x704)[0]
        k = c - 4 - n
        if not (0x760 <= nctl <= 1 << 16 and 0x80 <= n <= 1 << 22 and c + nctl <= len(d) and k >= 0): left += 1; continue
        ctl, code = d[c:c + nctl], d[k:c - 4]
        st = ss.glslc_stage(ctl, code)
        if st and not ss.check(label, st, ctl, code): out.append((f'{label}#GPU@{c:#x}', st, ctl, code))
        else: left += 1
    return out, left


def said(rel, left):
    if left: print(f'/{rel}: {left:,} GPUCODEONLY control sections have no code area this reader knows; left out', flush=True)


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: got, left = programs(ss, f.read(), '/' + rel)
    said(rel, left)
    found += got
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
