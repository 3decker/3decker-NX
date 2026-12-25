# Firaxis's CIVBSF shader libraries (Sid Meier's Civilization VI and VII: ShaderAutoGen_*.bs).
# A reader of shader_split.py: shader_readers.py has the contract and the order
# 3DECKER-NX: civbsf_shaders after Polar's shader_split.py (hidayat077/Polar 6853f41cb3a1, itself after seedds/nxnative), MIT (NOTICE). A file of its own only:
# no profile's map names a library inside an archive
import struct

CIVBSF = b'CIVBSF\0\0'
MAGICS = ((0, CIVBSF),)
JOB = None
SINGLE_STAGE = ('#CIVBSF@',)


def civbsf_shaders(ss, d, label):
    """Firaxis's shader library (Civilization VI / VII): +0x20 the shader table, +0x68 its count. Revision 0x1118 (Civilization VI 1.2.19) has 0x48-byte entries; +8 points to four
    {u64 offset, u32 size, u32 platform} descriptors, platform 3 holding NVBC: an 0x28-byte header, GLSLC output and reflection. Revision 0x1218 has 0x50-byte entries; each entry's +8
    points to {u64 data offset, u64 size}; the data is {u32 0xff00ff00, code length, control length, flags}, then code and control. Civilization VII 1.5.1 keeps revision 0x1118
    in the header but uses the 0x1218-style entries: detect it by the payload tag instead of the revision word. All records are single stages; other sections describe effects and
    resources, whose stage-pair relation is not established."""
    where = f'{label} CIVBSF'
    ss.span(d, 0, 0x90, where)
    version, = ss.field(d, '<I', 8, where)
    size, = ss.field(d, '<I', 0xc, where)
    if size != len(d): ss.red(f'{where}: file size {size:#x} does not match {len(d):#x} bytes')
    table, = ss.field(d, '<Q', 0x20, where)
    count, = ss.field(d, '<I', 0x68, where)
    if table < 0x90: ss.red(f'{where}: shader table overlaps the header')
    if version not in (0x1118, 0x1218): ss.red(f'{where}: unknown revision {version:#x}')

    def pair(entry):
        """An entry whose +8 points to a plain {data offset, length} pair with the 0xff00ff00 payload tag, or None (the old four-platform-descriptor layout)"""
        if not 0 <= entry + 8 <= len(d) - 8: return None
        descriptor, = struct.unpack_from('<Q', d, entry + 8)
        if not 0x90 <= descriptor <= len(d) - 16: return None
        off, ln = struct.unpack_from('<QQ', d, descriptor)
        if not (0x90 <= off <= len(d) - 16 and 16 <= ln <= len(d) - off): return None
        tag, ncode, nctl, _ = struct.unpack_from('<4I', d, off)
        return (descriptor, off, ln, ncode, nctl) if tag == 0xff00ff00 and 16 + ncode + nctl == ln else None

    probe = range(min(count, 4))
    # Civilization VII 1.5.1 keeps revision 0x1118 in the header but uses 0x1218's 0x50-byte entries. Pick the
    # stride whose entries decode as plain payload pairs; Civ VI 1.2.19's 0x48-byte four-platform entries do not.
    stride = 0x50 if version == 0x1218 or all(pair(table + i * 0x50) for i in probe) else 0x48
    ss.span(d, table, count * stride, f'{where} shader table')
    out = []
    for i in range(count):
        entry = table + i * stride
        source = f'{label} CIVBSF shader {i}'
        descriptor, = ss.field(d, '<Q', entry + 8, source)
        p = pair(entry)
        if p is not None:
            _, off, ln, ncode, nctl = p
            payload = ss.span(d, off, ln, source)
            code, ctl = payload[16:16 + ncode], payload[16 + ncode:]
            st = ss.glslc_stage(ctl, code)
            why = ss.check(source, st, ctl, code) if st else 'unknown shader stage'
            if why: ss.red(f'{source}: {why}')
            out.append((f'{label}#CIVBSF@{entry:#x}', st, ctl, code))
            continue
        if version == 0x1118:
            ss.span(d, descriptor, 0x40, f'{source} platform descriptors')
            for platform in range(4):
                offset, length, kind = ss.field(d, '<QII', descriptor + platform * 16, source)
                if kind != platform: ss.red(f'{source}: platform descriptor {platform} has kind {kind}')
                payload = ss.span(d, offset, length, f'{source} platform {platform} data')
                if platform != 3: continue
                ss.span(payload, 0, 0x28, f'{source} NVBC')
                if payload[:8] != b'NVBC\0\0\0\0': ss.red(f'{source}: unknown NVBC tag')
                nout, nrefl = struct.unpack_from('<QQ', payload, 8)
                if 0x28 + nout + nrefl != length: ss.red(f'{source}: NVBC output and reflection lengths do not match the data size')
                output = payload[0x28:0x28 + nout]
                if output[:4] != b'\x91\x68\x86\x19' or ss.glslc_layout(output, 0)[0] != nout: ss.red(f'{source}: invalid NVBC GLSLC output length or tag')
                out.extend(ss.glslc_shaders(output, f'{label}#CIVBSF@{entry:#x}'))
            continue
        offset, length = ss.field(d, '<QQ', descriptor, source)
        payload = ss.span(d, offset, length, source)
        tag, ncode, nctl, _ = ss.field(payload, '<4I', 0, source)
        if tag != 0xff00ff00: ss.red(f'{source}: unknown data tag {tag:#x}')
        if 16 + ncode + nctl != length: ss.red(f'{source}: code and control lengths do not match the data size')
        code, ctl = payload[16:16 + ncode], payload[16 + ncode:]
        st = ss.glslc_stage(ctl, code)
        why = ss.check(source, st, ctl, code) if st else 'unknown shader stage'
        if why: ss.red(f'{source}: {why}')
        out.append((f'{label}#CIVBSF@{entry:#x}', st, ctl, code))
    return out


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: found += civbsf_shaders(ss, f.read(), '/' + rel)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
