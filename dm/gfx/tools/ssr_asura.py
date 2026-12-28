# Rebellion's Asura archives (Zombie Army 4: Dead War, misc/ChunkedLIRAData.asr): 'AsuraZsb', a short header, then one zstd frame of the engine's chunks. The shaders lie in
# the decoded bytes at any offset, each a control section with its code area right after it (at the next byte or the next multiple of 16) or right before it.
# A reader of shader_split.py: shader_readers.py has the contract and the order
# 3DECKER-NX: our own, written from the offsets in the game's shader_map.tsv (CarlosFGms/peanuts-kits, GPL-3.0-only); not tried on the game's file
import re, struct

MAGICS = ((0, b'AsuraZsb'),)
JOB = None
SINGLE_STAGE = ('#Asura@',)


def asura_shaders(ss, d, label):
    out, end, left = [], 0, 0
    for m in re.finditer(re.escape(ss.CTL_MAGIC), d):
        c = m.start()
        if c < end or c + 0x708 > len(d): continue   # inside the shader before it
        nctl, n = struct.unpack_from('<I', d, c + 0x20)[0], struct.unpack_from('<I', d, c + 0x704)[0]
        if not 0x760 <= nctl <= len(d) - c or not 0x80 <= n <= len(d): continue
        ctl, hit = d[c:c + nctl], None
        for k in dict.fromkeys((c - n, c + nctl, (c + nctl + 15) & ~15)):
            if k < end and k < c or k + n > len(d) or ss.CTL_MAGIC in d[k:k + n]: continue   # never in the shader before it, nor over the next one's control section
            code = d[k:k + n]
            if (st := ss.glslc_stage(ctl, code)) and not ss.check(label, st, ctl, code): hit = (st, code, k); break
        if hit is None: left += 1; continue
        st, code, k = hit
        out.append((f'{label}#Asura@{c:#x}', st, ctl, code)); end = max(c + nctl, k + n)
    if left: print(f'[RED] {label}: {left} control sections with no code area beside them; left out', flush=True)
    return out


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: raw = f.read()
    at = raw.find(ss.ZSTD_MAGIC, 8, 0x40)
    if at < 0: return None   # another file of the engine: read whole
    zstd = ss.zstd_mod(); z = zstd.ZstdDecompressor()
    try: d = z.decompress(raw[at:])
    except zstd.ZstdError as e: ss.red(f'/{rel}: invalid zstd frame ({e})')
    if not z.eof: ss.red(f'/{rel}: the zstd frame is cut short')
    found += asura_shaders(ss, d, '/' + rel)
    return (rel, ss.uniq_keys(found), set(), trees) if found else None
