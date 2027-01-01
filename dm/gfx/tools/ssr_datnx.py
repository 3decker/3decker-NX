# 3DECKER-NX: TT Games / Double Eleven .DATNX archives (datnx.py), LEGO Harry Potter Collection: the gameplay shaders of both games. After datnx_jobs / datnx_shaders of seedds/nxnative and
# kencalx/NX18 (MIT), with their labels. Each resource is decoded and looked through for TT's serialized programs; most are pictures, models and sounds, so a control section's magic in
# other data is not an error (ttdat_programs strict=False). Not run on the game's files here.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct

MAGICS = ()
JOB = 'TT Games DATNX'


def jobs(ss, files, parts=64):
    """The resources of each archive, in ranges of about equal length → ([(path, rel, (JOB, entries)), …], the paths taken). A damaged archive, or any that needs a decoder this build has not,
    gets one job that says why"""
    import datnx, lzham
    out, taken, found = [], set(), []
    for p, r in files:
        if not p.lower().endswith('.datnx'): continue
        try:
            es = datnx.entries(p)
            if es is None: continue   # another layout goes on to the readers it had
            if any(e[4] == datnx.LZHAM for e in es): lzham.native()
        except (ValueError, OSError, struct.error) as e: out.append((p, r, (JOB, None, f'/{r}: {e}'))); taken.add(p); continue
        taken.add(p); found.append((p, r, es))
    step = max(sum(max(e[3], 1) for _, _, es in found for e in es) // parts, 1)
    for p, r, es in found:
        cur, size = [], 0
        for e in es:
            cur.append(e); size += max(e[3], 1)
            if size >= step: out.append((p, r, (JOB, tuple(cur)))); cur, size = [], 0
        if cur: out.append((p, r, (JOB, tuple(cur))))
    return out, taken


def scan(ss, path, rel, head, args, found, trees):
    import datnx
    if args[2][1] is None: ss.red(args[2][2])
    left_out = []
    with ss.open(path, 'rb') as f:
        for e in args[2][1]:
            label = f'/{rel}#{e[0]}'
            try: got = ss.ttdat_programs(datnx.read(f, e), label, strict=False)
            except (ValueError, OSError, SystemExit) as x:   # one damaged resource costs that resource, not its range
                left_out.append(f'{label}: {x}'); print(f'[RED] {left_out[-1]}; left out', flush=True)
                continue
            found += got
    return rel, ss.uniq_keys(found), ss.var_pairs(found), ('unreadable', left_out[0], len(left_out)) if left_out else trees
