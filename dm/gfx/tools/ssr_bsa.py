# Bethesda's Creation Engine archives on Switch (The Elder Scrolls V: Skyrim): BSA version 105, whose .fxp members hold NVN shader records.
# A reader of shader_split.py: shader_readers.py has the contract and the order
# 3DECKER-NX: from seedds/nxnative (MIT, Copyright (c) 2026 seedds, see NOTICE), changed for the reader modules of this tree
import struct

MAGICS = ((0, b'BSA\0i\0\0\0'),)
JOB = None
SINGLE_STAGE = ('#FXP@',)
RECORD = 0x11223344


def fxp_shaders(ss, d, label):
    """A shader pack: groups of records, headed by one compute count, or by a vertex and a pixel count and then each stage's records. A record: marker, body length and
    permutation key, metadata of the stage's own length, then a body with the offsets and lengths of its control section and code area"""
    red, field, span = ss.red, ss.field, ss.span
    out, at = [], 0
    while at < len(d):
        count, word = field(d, '<II', at, label)
        if word == RECORD: stages = (('cs', count, 0x30),); at += 4
        else: stages = (('vs', count, 0x28), ('ps', word, 0x50)); at += 8
        for stage, count, header in stages:
            for _ in range(count):
                where = f'{label}#FXP@{at:#x}'
                magic, length = field(d, '<II', at, where)
                if magic != RECORD: red(f'{where}: invalid shader record marker')
                body = span(d, at + header, length, where)
                co, cn, ko, kn = field(body, '<4I', 0, where)
                if co != 16 or ko != co + cn or not kn or ko + kn != len(body): red(f'{where}: inconsistent control and code ranges')
                ctl, code = bytes(body[co:ko]), bytes(body[ko:])
                nvn2 = ss.nvn2_ctl(ctl)
                if not nvn2 and cn < 0x760: red(f'{where}: the control section is too short')
                if field(ctl, '<I', 0x30 if nvn2 else 0x20, where)[0] != cn or ss.glslc_stage(ctl, code) != stage: red(f'{where}: control length or stage disagrees with the record')
                if why := ss.check(where, stage, ctl, code): red(f'{where}: {why}')
                out.append((where, stage, ctl, code))
                at += header + length
    if not out: red(f'{label}: no shader records')
    return out


def bsa_shaders(ss, path, label):
    """The .fxp members of one archive. Its index is read first, so meshes, textures and sound are not. Directory offsets count the length of the filename table"""
    red, field = ss.red, ss.field
    with ss.open(path, 'rb') as f:
        _, _, index, flags, ndirs, nfiles, dirs_size, names_size, _ = field(f.read(36), '<4s8I', 0, label)
        if flags & 3 != 3: return []   # no directory or file names, so no member can be told to be a shader
        size = f.seek(0, 2)
        dirs_end = index + 24 * ndirs
        names_at = dirs_end + ndirs + dirs_size + 16 * nfiles
        if index < 36 or names_at + names_size > size: red(f'{label}: BSA index outside the archive')
        f.seek(index); idx = f.read(names_at + names_size - index)
        *names, padding = idx[names_at - index:].split(b'\0', nfiles)   # zeros may follow the last name
        if len(names) != nfiles or not all(names) or padding.strip(b'\0'): red(f'{label}: invalid BSA filename table')
        files, out = 0, []
        for _, count, offset in struct.iter_unpack('<QI4xQ', idx[:dirs_end - index]):
            folder = offset - names_size - index
            if folder < dirs_end - index or folder >= names_at - index: red(f'{label}: BSA directory outside the folder table')
            records = folder + 1 + idx[folder]
            if records + 16 * count > names_at - index or files + count > nfiles: red(f'{label}: BSA file records outside the index')
            for i, name in enumerate(names[files:files + count]):
                if not name.lower().endswith(b'.fxp'): continue
                stored, at = field(idx, '<II', records + 16 * i + 8, label)
                packed = bool(stored & (1 << 30)) != bool(flags & 4)
                stored &= (1 << 30) - 1
                where = f'{label}/{name.decode("utf-8", "replace")}'
                if at < names_at + names_size or not 0 < stored <= size - at: red(f'{where}: BSA member outside the archive')
                f.seek(at); body = f.read(stored)
                if flags & 0x100: body = body[1 + body[0]:]   # the member's full name comes first
                if packed:
                    import lz4.frame
                    raw, = field(body, '<I', 0, where)
                    z = lz4.frame.LZ4FrameDecompressor()
                    try: body = z.decompress(body[4:], max_length=raw + 1)
                    except RuntimeError as e: red(f'{where}: invalid BSA LZ4 member ({e})')
                    if len(body) != raw or not z.eof or z.unused_data: red(f'{where}: invalid BSA LZ4 member')
                out += fxp_shaders(ss, body, where)
            files += count
        if files != nfiles: red(f'{label}: BSA folder counts do not match the filename table')
        return out


def scan(ss, path, rel, head, args, found, trees):
    found += bsa_shaders(ss, path, '/' + rel)
    return rel, ss.uniq_keys(found), set(), trees
