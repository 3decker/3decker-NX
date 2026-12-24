# 3DECKER-NX: Ubisoft's Scimitar .forge archives (forge.py: versions 25, 27, 28 and 31), Assassin's Creed: The Rebel Collection and Immortals Fenyx Rising. jobs makes ranges of each archive's entries of about equal
# stored size; scan decodes a range's blocks. Version 27: whole BNSH files in LZO1X blocks (scan_blob reads them); 25 and 31: control section / code area pairs in Oodle blocks;
# 28: GPUCODEONLY blobs in Oodle blocks (ssr_gpucode.py), labelled as Polar's reader does (hidayat077/Polar, MIT), whose split the profile's tables are.
# The jobs follow Peanuts Native's pull request #2036 (ddagent, GPL-3.0-or-later), the labels and the single-stage rule nxnative's forge_shaders (seedds, MIT), NOTICE.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import collections

MAGICS = ()
JOB = 'Scimitar forge'
SINGLE_STAGE = ('#SCIMITAR:',)   # the game binds its vertex and pixel programs apart; a BNSH variation of several stages keeps its '#var' label and its own pairs


def jobs(ss, files, parts=64):
    """The entries of each known .forge of files, in ranges → ([(path, rel, (JOB, version, entries)), …], the paths taken). A damaged archive gets one job that says why"""
    import forge
    from romfs import mmap
    out, taken, ents = [], set(), []
    for p, r in files:
        if not p.lower().endswith('.forge'): continue
        with ss.open(p, 'rb') as f:
            ver = forge.version(f.read(13))
            if ver not in forge.VERSIONS and ver != forge.ANVIL_VERSION: continue   # another version goes on to the readers it had
            taken.add(p)
            try:
                with mmap.whole(f) as d: ents.append((p, r, ver, (forge.anvil_entries if ver == forge.ANVIL_VERSION else forge.entries)(d, '/' + r)))
            except ValueError as e: out.append((p, r, (JOB, None, str(e))))
    step = sum(s for *_, es in ents for _, s, _ in es) / parts
    for p, r, ver, es in ents:
        cur, size = [], 0
        for x in es:
            cur.append(x); size += x[1]
            if size >= step: out.append((p, r, (JOB, ver, tuple(cur)))); cur, size = [], 0
        if cur: out.append((p, r, (JOB, ver, tuple(cur))))
    return out, taken


def _bnsh(ss, blob, label, out):
    found = []
    ss.scan_blob(blob, label, found)
    n = collections.Counter(where for where, *_ in found)
    for where, st, ctl, code in found:   # one stage in a BNSH variation: a program of one stage, paired when the game draws
        if '#BNSH@' in where and n[where] == 1: where = '#stage'.join(where.rsplit('#var', 1))
        out.append((where, st, ctl, code))


def _anvil(ss, d, rel, ents, found):
    """A range of a version 28 archive: the GPUCODEONLY blobs in its entries → why each entry left out was"""
    import forge, ssr_gpucode
    left_out, left = [], 0
    for off, size, fid in ents:
        label, got, bad = f'/{rel}#{fid:x}', [], 0
        try:
            if size > forge.MAX_ENTRY: raise ValueError(f'{label}: an entry of {size:#x} bytes')
            for b in forge.anvil_blocks(bytes(d[off:off + size]), ss.oodle, label):
                if ssr_gpucode.MAGIC not in b: continue
                g, n = ssr_gpucode.programs(ss, b, label)
                got += g; bad += n
        except (ValueError, SystemExit) as e:   # one damaged entry costs that entry, not its range
            why = str(e).removeprefix('[RED] ')
            left_out.append(why if why.startswith(label) else f'{label}: {why}'); print(f'[RED] {left_out[-1]}; left out', flush=True)
            continue
        found += got; left += bad
    ssr_gpucode.said(rel, left)
    return left_out


def scan(ss, path, rel, head, args, found, trees):
    import forge
    from romfs import mmap
    _, ver, ents = args[2]
    if ver is None: ss.red(ents)
    left_out = []
    with ss.open(path, 'rb') as f, mmap.whole(f) as d:
        if ver == forge.ANVIL_VERSION: left_out, ents = _anvil(ss, d, rel, ents, found), ()
        for off, size, name in ents:
            label = f'/{rel}#SCIMITAR:{off:x}:{name}'
            got = []
            try:
                for i, b in enumerate(forge.read(d, off, size, ver, ss.oodle, label)):
                    if ver == forge.LZO_VERSION:
                        if b'BNSH\0\0\0\0' in b: _bnsh(ss, b, f'{label}/block{i}', got)
                        continue
                    good, bad = forge.nvn_shaders(b)
                    for c, ctl, code in good:
                        st = ss.glslc_stage(ctl, code)
                        why = ss.check(label, st, ctl, code) if st else 'no stage in the code area header'
                        if why: bad.append((c, why))
                        else: got.append((f'{label}/block{i}@{c:#x}', st, ctl, code))
                    for c, why in bad: print(f'[RED] {label}/block{i}@{c:#x}: {why}; left out', flush=True)
            except (ValueError, SystemExit) as e:   # one damaged entry costs that entry, not its range
                left_out.append(str(e).removeprefix('[RED] ')); print(f'[RED] {left_out[-1]}; left out', flush=True)
                continue
            found += got
    return rel, ss.uniq_keys(found), ss.var_pairs(found), ('unreadable', left_out[0], len(left_out)) if left_out else trees
