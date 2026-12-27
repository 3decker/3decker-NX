# Saber Interactive's shader caches (.sdc members of its .pak ZIP archives, SnowRunner), for shader_split.py's zip_jobs and zip_shaders.
# 3DECKER-NX: after seedds/nxnative b69bc8a6, dm/gfx/tools/shader_split.py (seedds, MIT). ss is shader_split itself, as for the ssr_<name>.py readers
import re
import struct
import zlib


def saber_sdc_blocks(ss, d, label, combined):
    """Saber's Switch caches use either a dated, single-stream header or an index followed by consecutive zlib streams."""
    first, second, third = ss.field(d, '<3I', 0, label)
    if combined:
        if first != 20230112 or second != len(d) - 12 or not 0 < third <= 1 << 30:
            ss.red(f'{label}: invalid combined shader cache header')
        streams = [(12, second, third)]
    else:
        data = len(d) - third
        if not 16 <= data <= len(d) or not 0 < first <= (data - 16) // 8:
            ss.red(f'{label}: invalid indexed shader cache header')
        streams, at, index_count, offset = [], 16, 0, data
        for i in range(first):
            size, entries = ss.field(d, '<2I', at, label)
            at += 8
            if at + entries * 12 > data or not 0 < size <= len(d) - offset:
                ss.red(f'{label}: invalid shader cache block {i}')
            # Equal hashes can carry different suffixes. Each index entry is
            # hash, decoded size, suffix length, then that many bytes.
            for _ in range(entries):
                at += 12 + ss.field(d, '<I', at + 8, label)[0]
                if at > data: ss.red(f'{label}: invalid shader cache block {i}')
            streams.append((offset, size, None))
            index_count += entries
            offset += size
        if at != data or index_count != second or offset != len(d):
            ss.red(f'{label}: shader cache block sizes do not fill the file')
    for offset, size, expected in streams:
        where = f'{label} block at {offset:#x}'
        budget = expected if expected is not None else min(1 << 30, max(1 << 20, 256 * size))
        decoder = zlib.decompressobj()
        try:
            body = decoder.decompress(d[offset:offset + size], budget + 1)
        except zlib.error as e:
            ss.red(f'{where}: invalid zlib stream ({e})')
        if not decoder.eof or decoder.unused_data or len(body) > budget or (expected is not None and len(body) != expected):
            ss.red(f'{where}: zlib stream does not match its declared or bounded size')
        yield offset, body


def saber_sdc_kind(name):
    """Return 'combined' or 'indexed' for Saber's Switch / Switch 2 shader caches, or None."""
    base = name.replace('\\', '/').rsplit('/', 1)[-1].lower()
    if base in ('shadercachenx.sdc', 'shadercacheounce.sdc'):
        return 'combined'
    if base.startswith(('common_nx64_', 'nx64_', 'common_ounce64_', 'ounce64_')) and base.endswith('.sdc'):
        return 'indexed'
    return None


def saber_sdc_shaders(ss, d, label, combined):
    """Byte-packed stages. Four u64s before the NVN/NVN2 control give control offset (0x20), control length, code length and code offset."""
    out = []
    for block, body in saber_sdc_blocks(ss, d, label, combined):
        end = 0
        for magic in re.finditer(re.escape(ss.CTL_MAGIC), body):
            c = magic.start()
            if c < end + 0x20 or ss.field(body, '<Q', c - 0x20, label)[0] != 0x20: continue
            where = f'{label}#SDC@{block:#x}:{c - 0x20:#x}'
            nctl, ncode, pcode = ss.field(body, '<3Q', c - 0x18, where)
            is_nvn2 = c + ss.NVN2_KEY_CTL <= len(body) and ss.nvn2_ctl(body[c:c + ss.NVN2_KEY_CTL])
            min_ctl = ss.NVN2_KEY_CTL if is_nvn2 else 0x754
            if nctl < min_ctl or pcode != 0x20 + nctl or not ncode:
                ss.red(f'{where}: invalid shader record lengths')
            ctl = ss.span(body, c, nctl, where)
            code = ss.span(body, c + nctl, ncode, where)
            st = ss.nvn2_stage(ctl, code) if is_nvn2 else ss.glslc_stage(ctl, code)
            why = ss.check(where, st, ctl, code) if st else 'unknown stage'
            if why: ss.red(f'{where}: {why}')
            out.append((where, st, ctl, code))
            end = c + nctl + ncode
    if not out: ss.red(f'{label}: no NVN shader records in the cache')
    return out
