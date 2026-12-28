# 3DECKER-NX: Larian's LSPK packages (lspk.py), Divinity: Original Sin 2. jobs reads each package's index and makes ranges of its BSHD members alone; scan decodes them. From Polar's and
# nxnative's lspk_jobs / bshd_shaders (hidayat077/Polar 34b4d85 and seedds/nxnative f1cc3fd, both MIT), with their labels, as in the profile's shader_map.tsv.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct

MAGICS = ()
JOB = 'Larian LSPK'
GLSLC = b'\x91\x68\x86\x19'
STAGES = {1: 'vs', 3: 'ps', 4: 'cs'}


def jobs(ss, files, parts=64):
    """The BSHD members of each LSPK package of files, in ranges → ([(path, rel, (JOB, entries)), …], the paths taken: the packages and their numbered parts). A damaged package gets one job
    that says why"""
    import lspk
    out, taken, found = [], set(), []
    for p, r in files:
        if p in taken or not p.lower().endswith('.pak'): continue
        try: package = lspk.package(p)
        except (ValueError, OSError, struct.error) as e: out.append((p, r, (JOB, None, str(e)))); taken.add(p); continue
        if package is None: continue   # another .pak goes on to the readers it had
        paths, entries = package; taken.update(paths)
        found.append((p, r, [e for e in entries if e[0].lower().endswith('.bshd')]))
    step = max(sum(e[3] for _, _, es in found for e in es) // parts, 1)
    for p, r, entries in found:
        cur, size = [], 0
        for e in entries:
            cur.append(e); size += e[3]
            if size >= step: out.append((p, r, (JOB, tuple(cur)))); cur, size = [], 0
        if cur: out.append((p, r, (JOB, tuple(cur))))
    return out, taken


def bshd_shaders(ss, data, label):
    """One BSHD record: its NX stages are GLSLC outputs; the same packages hold other platforms' programs too, left out"""
    import lspk
    out = []
    for stage, program in lspk.bshd_sections(data, label):
        if program[:4] != GLSLC: continue
        got = ss.glslc_shaders(program, label, need=True)
        if len(got) != 1 or got[0][1] != STAGES.get(stage): ss.red(f'{label}: BSHD stage {stage} disagrees with its GLSLC program')
        _, st, ctl, code = got[0]
        out.append((f'{label}#BSHD#var', st, ctl, code))
    return out


def scan(ss, path, rel, head, args, found, trees):
    import lspk
    if args[2][1] is None: ss.red(args[2][2])
    for e in args[2][1]: found.extend(bshd_shaders(ss, lspk.read(e), f'/{rel}/{e[0]}'))
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
