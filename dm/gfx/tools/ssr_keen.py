# Kaiko / Keen PakFileDevice archives ('KPKl' / 'bKPK', Darksiders Warmastered Edition): aPLib blocks holding BNSH shaders, in the RomFS and in main.
# A reader of shader_split.py: shader_readers.py has the contract and the order
# 3DECKER-NX: after seedds/nxnative b69bc8a6, dm/gfx/tools/shader_split.py (seedds, MIT)
# main's own archive is ssr_keen_main.py's
import struct

MAGICS = ((0, b'KPKl'), (0, b'bKPK'))
JOB = None


def aplib_decompress(src, max_out):
    """Decompress one aPLib block (aP_depack; used by Kaiko / Keen PakFileDevice, e.g. Darksiders Warmastered Edition main+0xeb5e20)."""
    if not src or max_out <= 0:
        raise ValueError('empty aPLib block')
    n = len(src)
    out = bytearray()
    pos = 1
    out.append(src[0])
    tag = 0
    bitcount = 0

    def getbit():
        nonlocal pos, tag, bitcount
        if bitcount == 0:
            if pos >= n:
                raise ValueError('truncated aPLib bitstream')
            tag = src[pos]; pos += 1
            bitcount = 8
        bit = (tag >> 7) & 1
        tag = (tag << 1) & 0xff
        bitcount -= 1
        return bit

    def getgamma():
        res = 1
        while True:
            res = (res << 1) | getbit()
            if res > 0x1000000:
                raise ValueError('overflow in aPLib gamma code')
            if not getbit():
                return res

    lwm = 0
    r0 = 0
    while True:
        if getbit():
            if getbit():
                if getbit():
                    offs = 0
                    for _ in range(4):
                        offs = (offs << 1) | getbit()
                    if len(out) >= max_out:
                        raise ValueError('aPLib block exceeds expected size')
                    if offs:
                        if offs > len(out):
                            raise ValueError(f'aPLib 4-bit offset {offs} exceeds output {len(out)}')
                        out.append(out[-offs])
                    else:
                        out.append(0)
                    lwm = 0
                else:
                    if pos >= n:
                        raise ValueError('truncated aPLib short match')
                    b = src[pos]; pos += 1
                    offs = b >> 1
                    if offs == 0:
                        break
                    length = 2 + (b & 1)
                    if offs > len(out):
                        raise ValueError(f'aPLib short offset {offs} exceeds output {len(out)}')
                    if len(out) + length > max_out:
                        raise ValueError('aPLib block exceeds expected size')
                    for _ in range(length):
                        out.append(out[-offs])
                    r0 = offs
                    lwm = 1
            else:
                offs = getgamma()
                if lwm == 0 and offs == 2:
                    length = getgamma()
                    if r0 == 0 or r0 > len(out):
                        raise ValueError(f'aPLib repeat offset {r0} invalid at output {len(out)}')
                    if len(out) + length > max_out:
                        raise ValueError('aPLib block exceeds expected size')
                    for _ in range(length):
                        out.append(out[-r0])
                else:
                    offs -= 3 if lwm == 0 else 2
                    if pos >= n:
                        raise ValueError('truncated aPLib match offset')
                    offs = (offs << 8) | src[pos]; pos += 1
                    length = getgamma()
                    if offs >= 32000: length += 1
                    if offs >= 1280: length += 1
                    if offs < 128: length += 2
                    if offs == 0 or offs > len(out):
                        raise ValueError(f'aPLib offset {offs} invalid at output {len(out)}')
                    if len(out) + length > max_out:
                        raise ValueError('aPLib block exceeds expected size')
                    for _ in range(length):
                        out.append(out[-offs])
                    r0 = offs
                lwm = 1
        else:
            if pos >= n:
                raise ValueError('truncated aPLib literal')
            if len(out) >= max_out:
                raise ValueError('aPLib block exceeds expected size')
            out.append(src[pos]); pos += 1
            lwm = 0
    return bytes(out)


def keen_pak_shaders(ss, d, label):
    """Kaiko / Keen PakFileDevice compressed archives ('KPKl' little-endian or 'bKPK' big-endian) embedded in main or RomFS.
    Header: {4s magic, u32 flags, u32 align, u32 chunk_size, u64 dir_off, u64 reserved}; directory at dir_off: {u32 count,
    count * {u32 hash, u32 off_units}}; each entry at off_units * align: {u32 uncomp_size, u32 nblk, u32 comp_size[nblk],
    aPLib blocks (or raw bytes when nblk == 0)}. Darksiders Warmastered Edition embeds its 77 built-in engine BNSH shaders
    (Scaleform, FXAA, bloom, video, post-processing) in main's /linkedresourcespakfile KPKl archive."""
    found = []
    n = len(d)
    for magic, order in ((b'KPKl', '<'), (b'bKPK', '>')):
        pos = 0
        while True:
            base = d.find(magic, pos)
            if base < 0:
                break
            pos = base + 4
            if base + 0x20 > n:
                continue
            flags, align, chunk_sz, dir_off = struct.unpack_from(order + 'IIIQ', d, base + 4)
            if flags != 0 or align == 0 or align > 0x10000 or (align & (align - 1)) != 0:
                continue
            if not (0x100 <= chunk_sz <= 0x1000000) or not (0x20 <= dir_off <= n - base - 4):
                continue
            count, = struct.unpack_from(order + 'I', d, base + dir_off)
            if count == 0 or count > 0x100000 or dir_off + 4 + count * 8 > n - base:
                continue
            entries = [struct.unpack_from(order + 'II', d, base + dir_off + 4 + i * 8)[1] * align for i in range(count)]
            if any(not (0x20 <= off <= dir_off - 8) for off in entries):
                continue
            for i, rel_off in enumerate(entries):
                off = base + rel_off
                uncomp_sz, nblk = struct.unpack_from(order + 'II', d, off)
                where = f'{label}#KPK@{base:#x}#{i}'
                if nblk == 0:
                    if rel_off + 8 + uncomp_sz <= dir_off:
                        raw = d[off + 8:off + 8 + uncomp_sz]
                    elif uncomp_sz >= 8 and rel_off + uncomp_sz == dir_off:
                        # Keen KPKl's trailing filename table stores its own 8-byte header inside its size word
                        raw = d[off + 8:base + dir_off]
                    else:
                        ss.red(f'{where}: raw entry exceeds KPK directory')
                else:
                    hdr_end = rel_off + 8 + nblk * 4
                    if hdr_end > dir_off or uncomp_sz > nblk * chunk_sz:
                        ss.red(f'{where}: invalid KPK block table ({nblk} blocks for {uncomp_sz} bytes)')
                    blk_sizes = struct.unpack_from(order + f'{nblk}I', d, off + 8)
                    p = base + hdr_end
                    if hdr_end + sum(blk_sizes) > dir_off:
                        ss.red(f'{where}: KPK block payloads exceed directory')
                    chunks = []
                    rem = uncomp_sz
                    for bsz in blk_sizes:
                        want = min(chunk_sz, rem)
                        try:
                            dec = aplib_decompress(d[p:p + bsz], want)
                        except ValueError as e:
                            ss.red(f'{where}: {e}')
                        chunks.append(dec)
                        rem -= len(dec)
                        p += bsz
                    raw = b''.join(chunks)
                    if len(raw) != uncomp_sz:
                        ss.red(f'{where}: decoded {len(raw)} bytes, expected {uncomp_sz}')
                ss.scan_blob(raw, where, found)
            pos = base + dir_off + 4 + count * 8
    return found


def scan(ss, path, rel, head, args, found, trees):
    with open(path, 'rb') as f: found += keen_pak_shaders(ss, f.read(), '/' + rel)
    return (rel, ss.uniq_keys(found), ss.var_pairs(found), trees) if len(found) else None
