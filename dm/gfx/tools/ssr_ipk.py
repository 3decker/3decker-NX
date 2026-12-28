# A UbiArt IPK archive (Ubisoft's UbiArt: Rayman Legends: Definitive Edition, version 7; Just Dance 2022 and 2019, version 5): whole GLSLC outputs in the
# engine's .fxb effect files of bundle_*.ipk (zlib entries). Without it the raw scan found 8 of Rayman Legends' shaders and the game showed a black screen.
# A reader of shader_split.py: shader_readers.py has the contract and the order.
# 3DECKER-NX: ported from Asterwake 3d0c21351 (Wick3dPhant0m), itself from seedds/nxnative eb2e27f8f and e0c300433 (seedds, MIT; PR #1540, PR #2976),
# as a reader module of this tree instead of an edit of shader_split.py.
import struct
import zlib

UBIART_IPK = bytes.fromhex('50ec12ba')
MAGICS = ((0, UBIART_IPK),)
JOB = None


def ipk_shaders(ss, path, rel, out):
    """Big-endian: magic 0x50EC12BA, version, platform, +0xc base offset (the data start), +0x10 file count; entries from the header end (0x38 bytes in version 7,
    0x30 in version 5): u32 offset count, u32 size, u32 compressed size (0: stored), u64 time, u64 offset × count (from the base), two u32+string fields
    (version 7: directory then name; version 5: name then directory), u32 CRC/path_id, u32 flags/0. Compressed entries are zlib. Only the .fxb entries are
    read (the .ckd cooked assets hold none); shaders_dev/ holds a development build of the same effects with other keys, which the game does not ask for"""
    label = f'/{rel}'
    with ss.open(path, 'rb') as f:   # romfs.open: a file inside a .nup (game.nup:update/<v>/romfs/...) too
        h = f.read(0x30)
        if len(h) < 0x30: ss.red(f'{label}: {len(h)} bytes, shorter than a UbiArt IPK header (0x30)')
        ver, plat, base, n = struct.unpack_from('>IIII', h, 4)
        if ver not in (5, 7): ss.red(f'{label}: UbiArt IPK version {ver} (only versions 5 and 7 are read)')
        hdr_len = 0x30 if ver == 5 else 0x38
        if hdr_len > 0x30:
            h += f.read(hdr_len - 0x30)
            if len(h) < hdr_len: ss.red(f'{label}: {len(h)} bytes, shorter than a UbiArt IPK header ({hdr_len:#x})')
        t = f.read(max(base - hdr_len, 0))
        if base < hdr_len or len(t) != base - hdr_len: ss.red(f'{label}: the IPK header puts its data at {base:#x}, outside the file')
        # 3DECKER-NX: Child of Light and Valiant Hearts (from seedds/nxnative e37235323, MIT): their version 7 table starts with the file count again, the header's last word being 0
        p = 4 if ver == 7 and plat == 12 and h[0x34:] == bytes(4) and t[:4] == h[0x10:0x14] else 0
        for i in range(n):
            try:
                noff, size, csize = struct.unpack_from('>III', t, p); p += 20
                if p + 8 * noff > len(t): raise struct.error('offset list truncated')
                off = struct.unpack_from('>Q', t, p)[0] if noff else 0; p += 8 * noff
                l1 = struct.unpack_from('>I', t, p)[0]
                if p + 4 + l1 > len(t): raise struct.error('entry string 1 truncated')
                s1 = t[p + 4:p + 4 + l1].decode('latin1'); p += 4 + l1
                l2 = struct.unpack_from('>I', t, p)[0]
                if p + 4 + l2 + 8 > len(t): raise struct.error('entry string 2 or trailer truncated')
                s2 = t[p + 4:p + 4 + l2].decode('latin1'); p += 4 + l2 + 8
                d, fname = (s2, s1) if ver == 5 and not s2.endswith('.fxb') else (s1, s2)   # 3DECKER-NX: some version 5 archives have the directory first (as above)
                name = f'{d}/{fname}' if d and not d.endswith('/') else d + fname
            except struct.error: ss.red(f'{label}: entry {i} of {n} runs past the IPK table ({len(t) + hdr_len:#x} bytes): not the layout of a version {ver} archive')
            if not name.endswith('.fxb') or '/shaders_dev/' in '/' + name: continue
            f.seek(base + off); b = f.read(csize or size)
            if len(b) != (csize or size): ss.red(f'{label}/{name}: the entry at {base + off:#x} runs past the end of the archive')
            if csize:
                try: b = zlib.decompress(b)
                except zlib.error as e: ss.red(f'{label}/{name}: invalid zlib stream ({e})')
            if len(b) != size: ss.red(f'{label}/{name}: {len(b)} bytes decoded, the entry says {size}')
            found = []
            ss.scan_blob(b, f'{label}/{name}', found)
            if not found: found = ss.glslc_shaders(b, f'{label}/{name}', need=False)
            out += found


def scan(ss, path, rel, head, args, found, trees):
    ipk_shaders(ss, path, rel, found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
