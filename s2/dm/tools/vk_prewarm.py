#!/usr/bin/env python3
"""Prewarm lists of the Vulkan replay (dm/gfx/vk_android/vka_pwlist.h): the pipeline keys a run made, which the next start makes ahead on background threads.

A profile's seed list, dm/games/<id>/vk_prewarm.bin, is compiled into the Android host (dm/games/game.py seed) and gives a first start the keys of our own runs, so the
pipelines of the game's first scenes are made while it plays its logos and menus instead of all at once at its first 3D frame. It is made from the <cache>.keys files
that phone runs of the current host write beside their pipeline cache (DM_VK_PCACHE=<file> writes <file>.keys), one run per driver (the system driver and Turnip may
take different vertex input paths, so their keys differ), the earliest-needed keys first.

Usage:
  vk_prewarm.py show <list>...                      counts by kind, the header's key layout
  vk_prewarm.py merge -o <out> <list>...            the records of every list, each once, in the order of the first list, then the keys the next ones add
  vk_prewarm.py seed <id> <list>...                 merge into the profile's dm/games/<id>/vk_prewarm.bin (replaced), then show it
  vk_prewarm.py progs <id> <cache>.progs...         the declared programs of phone runs (DM_VK_PREDICT=1 writes <cache>.progs), each once in first-seen order, into the
                                                    profile's dm/games/<id>/vk_progs.bin (replaced; compiled into the host for the boot predictor, vka_predict.h). A file
                                                    of another title or damaged is refused (exit 1); any game build is taken (stage keys the library lacks predict nothing)
  vk_prewarm.py known <id>                          check the profile's known list dm/games/<id>/vk_known.tsv (below) and show it
A profile's known list is text: pipelines met in play on another device, shader library keys and Vulkan state only. game.py makes it into vk_known.bin beside the
profile's other host data, and the host makes those pipelines before the game goes on with DM_VK_PREWARM_KNOWN=1.
A list of another key layout than the first is refused (exit 1): every list must come from the same host build. After a change to vka_gkey (vka_gkey.h) the profiles'
seeds no longer load (the host logs a [RED] line; dm/host/tests t_android_pwlist fails): make them again from runs of the new host.
"""
import re
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAGIC1, MAGIC2 = b'NXVKPW1\0', b'NXVKPW2\0'
HDR1, HDR2 = struct.Struct('<8sII'), struct.Struct('<8sIIII')   # pwhdr, pwhdr2
REC = struct.Struct('<BBBBI5Q')                                  # pwrec: kind, bad, inst[2], klen, key[5]
KINDS = {0: 'vertex', 1: 'compute', 2: 'mesh', 3: 'compute image variant'}
PROGS = struct.Struct('<8s17s33s6xIIQ')                         # vkpr_progs_hdr: magic, title, build, n, rec, sum
PROGS_MAGIC, PROGS_REC, PROGS_MAX = b'NXVKPRG2', 40, 32768      # VKPR_PROGS_MAGIC, five uint64 stage keys, VKPR_DECLS


class Error(Exception):
    pass


def parse(data, name='list'):
    """(gkey_size, layout, [(record bytes with bad zeroed, kind)]) of a list's bytes"""
    if data[:8] == MAGIC2 and len(data) >= HDR2.size:
        _, gsz, n, layout, _ = HDR2.unpack_from(data); o = HDR2.size
    elif data[:8] == MAGIC1 and len(data) >= HDR1.size:
        _, gsz, n = HDR1.unpack_from(data); layout = None; o = HDR1.size
    else:
        raise Error(f'{name}: not a prewarm list (NXVKPW1 / NXVKPW2)')
    recs = []
    for index in range(n):
        if o + REC.size > len(data):
            raise Error(f'{name}: record {index} header runs past the file')
        kind, bad, i0, i1, klen, *keys = REC.unpack_from(data, o)
        size = REC.size + ((klen + 7) & ~7)
        if klen > gsz or o + size > len(data):
            raise Error(f'{name}: record {index} runs past the file')
        if not bad:
            recs.append((data[o:o + size], kind))
        o += size
    if o != len(data):
        raise Error(f'{name}: trailing bytes after {n} records')
    return gsz, layout, recs


def merge(lists):
    """[(name, bytes)] → one list's bytes (NXVKPW2): every record once, in first-seen order"""
    if not lists:
        raise Error('no list given')
    gsz0 = layout0 = None; seen = set(); out = []
    for name, data in lists:
        gsz, layout, recs = parse(data, name)
        if layout is None:
            raise Error(f'{name}: an NXVKPW1 list has no key layout fingerprint: take a list written by a current host')
        if gsz0 is None:
            gsz0, layout0 = gsz, layout
        elif (gsz, layout) != (gsz0, layout0):
            raise Error(f'{name}: key layout {layout:08x} (size {gsz}) is not the first list\'s {layout0:08x} (size {gsz0}): lists of different host builds')
        for rec, _ in recs:
            if rec not in seen:
                seen.add(rec); out.append(rec)
    return HDR2.pack(MAGIC2, gsz0, len(out), layout0, 0) + b''.join(out)


def fnv(b, h=1469598103934665603):
    """vka_pw_fnv (vka_pwlist.h)"""
    m = (1 << 64) - 1; n8 = len(b) // 8 * 8
    for (w,) in struct.iter_unpack('<Q', b[:n8]):
        h = ((h ^ w) * 0x9E3779B97F4A7C15) & m; h ^= h >> 29
    for x in b[n8:]:
        h = ((h ^ x) * 1099511628211) & m
    return h ^ (h >> 32)


def progs(title, files):
    """[(name, bytes)] of <cache>.progs files → the bundled list's bytes: every declared program once, first-seen order, no build (any)"""
    seen = set(); out = []
    for name, data in files:
        if len(data) < PROGS.size:
            raise Error(f'{name}: shorter than a declared-programs header')
        magic, t, _, n, rec, total = PROGS.unpack_from(data)
        if magic != PROGS_MAGIC or t.rstrip(b'\0').decode('ascii', 'replace') != title or rec != PROGS_REC:
            raise Error(f'{name}: not a declared-programs file (NXVKPRG2) of {title}')
        if n > PROGS_MAX or len(data) - PROGS.size != n * rec or fnv(data[PROGS.size:]) != total:
            raise Error(f'{name}: damaged (record count, length or checksum)')
        for o in range(PROGS.size, len(data), rec):
            r = data[o:o + rec]
            if r[:8] != bytes(8) and r not in seen:
                seen.add(r); out.append(r)
    if len(out) > PROGS_MAX:
        raise Error(f'{len(out)} declared programs: more than the host keeps ({PROGS_MAX})')
    body = b''.join(out)
    return PROGS.pack(PROGS_MAGIC, title.encode('ascii'), b'', len(out), PROGS_REC, fnv(body)) + body


# ---- The known list (vk_known.tsv). Format, field names and checks from Alpine 2.0.744's dm/tools/vk_prewarm.py (GPL-3.0-or-later; AlpineBuilds, after Banana Native)
GKEY_SIZE, GKEY_DYNAMIC, GKEY_LAYOUT = 992, 212, 0x3710792d   # sizeof(vka_gkey), offsetof(vka_gkey, va), vka_pw_layout(): test_vk_prewarm.py compares them with the C header
_ATT = ('en', 'src', 'dst', 'op', 'srca', 'dsta', 'opa', 'mask')
STATE_FIELDS = {f'cfmt{i}': (4 * i, 'I') for i in range(8)}
STATE_FIELDS.update({'dfmt': (32, 'I'), 'sfmt': (36, 'I'), 'vin_u': (52, 'I'), 'vin_s': (56, 'I')})
STATE_FIELDS.update({f: (40 + i, 'B') for i, f in enumerate(('ncolor', 'samples', 'topo', 'poly_mode', 'depth_clamp', 'a2c', 'logic_en', 'logic_op', 'gl_depth', 'fs_variant',
                                                             'alpha_func', 'gs_fx'))})
STATE_FIELDS.update({f'tex_u{i}': (64 + 8 * i, 'Q') for i in range(5)} | {f'tex_s{i}': (104 + 8 * i, 'Q') for i in range(5)})
STATE_FIELDS.update({f'att{a}.{f}': (144 + 8 * a + i, 'B') for a in range(8) for i, f in enumerate(_ATT)})


def known_state(fields):
    state = bytearray(GKEY_DYNAMIC)   # vertex input dynamic state only (vin_static 0)
    for field in fields:
        name, value = field.split('=')
        offset, fmt = STATE_FIELDS[name]
        struct.pack_into('<' + fmt, state, offset, int(value))
    return bytes(state)


def known(text, shader_map, name='vk_known.tsv'):
    """vk_known.tsv's text as a prewarm list's bytes (NXVKPW2), each record once, in the table's order. shader_map: the profile's shader_map.tsv text; a key it lacks, or
    has as another stage, is an error. The build row is a note of where the list was met: keys name the shader's own code, so another build's list fits where the keys do"""
    stage_of = {}
    for line in shader_map.splitlines():
        row = line.split('\t', 4)
        if len(row) >= 4 and row[2] in ('vertex', 'pixel', 'geometry', 'compute'):
            stage_of[row[3]] = row[2]
    states, records, build = {}, {}, False
    for i, line in enumerate(text.splitlines(), 1):
        if not line or line.startswith('#'):
            continue
        kind, *args = line.split('\t')
        try:
            if kind == 'build' and not build:
                if len(args) < 2 or not all(re.fullmatch(r'[a-zA-Z0-9_]+=[0-9a-f]{32}', x) for x in args[1:]):
                    raise ValueError('a build row is a version and module=build ID pairs')
                build = True
                continue
            if kind == 'state' and args[0] not in states:
                states[args[0]] = known_state(args[1:])
                continue
            if kind == 'compute' and len(args) == 1:
                stages, body = ['compute'], b''
            elif kind == 'draw' and len(args) in (3, 4):
                body = states[args.pop(0)]
                stages = ['vertex', 'pixel', 'geometry'][:len(args)]
            else:
                raise ValueError('unknown or malformed row')
            if [stage_of.get(k) for k in args] != stages:
                raise ValueError('a shader the profile lacks, or of another stage')
            keys = [int(k, 16) for k in args] + [0] * (5 - len(args))
            records[REC.pack(int(kind == 'compute'), 0, 0, 0, len(body), *keys) + body + bytes(-len(body) % 8)] = None
        except (ValueError, KeyError, IndexError, struct.error) as e:
            raise Error(f'{name}:{i}: {e}') from e
    if not build or not records:
        raise Error(f'{name}: needs a build row and pipelines')
    return HDR2.pack(MAGIC2, GKEY_SIZE, len(records), GKEY_LAYOUT, 0) + b''.join(records)


def known_of(folder):
    """The known list's bytes of a profile folder, b'' without one"""
    p = Path(folder) / 'vk_known.tsv'
    return known(p.read_text(encoding='utf-8'), (Path(folder) / 'shader_map.tsv').read_text(encoding='utf-8'), str(p)) if p.is_file() else b''


def show(name, data):
    gsz, layout, recs = parse(data, name)
    by = {}
    for _, k in recs:
        by[KINDS.get(k, f'kind {k}')] = by.get(KINDS.get(k, f'kind {k}'), 0) + 1
    lay = f'{layout:08x}' if layout is not None else 'none (NXVKPW1)'
    return f'{name}: {len(recs)} keys ({", ".join(f"{v} {k}" for k, v in sorted(by.items())) or "none"}), key size {gsz}, layout {lay}, {len(data)} bytes'


def main(argv):
    a = argv[1:]
    try:
        if len(a) >= 2 and a[0] == 'show':
            for p in a[1:]:
                print(show(p, Path(p).read_bytes()))
        elif len(a) >= 4 and a[0] == 'merge' and a[1] == '-o':
            out = Path(a[2]); data = merge([(p, Path(p).read_bytes()) for p in a[3:]])
            tmp = out.with_name(out.name + '.tmp'); tmp.write_bytes(data); tmp.replace(out); print(show(str(out), data))
        elif len(a) >= 3 and a[0] == 'seed':
            sys.path.insert(0, str(REPO / 'dm/games')); import game
            out = game.load(a[1]).dir / game.SEED; data = merge([(p, Path(p).read_bytes()) for p in a[2:]])
            tmp = out.with_name(out.name + '.tmp'); tmp.write_bytes(data); tmp.replace(out); print(show(str(out), data))
        elif len(a) >= 3 and a[0] == 'progs':
            sys.path.insert(0, str(REPO / 'dm/games')); import game
            g = game.load(a[1]); out = g.dir / game.PROGS; data = progs(g.id, [(p, Path(p).read_bytes()) for p in a[2:]])
            tmp = out.with_name(out.name + '.tmp'); tmp.write_bytes(data); tmp.replace(out)
            print(f'{out}: {(len(data) - PROGS.size) // PROGS_REC} declared programs from {len(a) - 2} file(s), {len(data)} bytes')
        elif len(a) == 2 and a[0] == 'known':
            sys.path.insert(0, str(REPO / 'dm/games')); import game
            p = game.load(a[1]).dir / 'vk_known.tsv'; data = known_of(p.parent)
            if not data: raise Error(f'{p}: no such list')
            print(show(str(p), data))
        else:
            print(__doc__, file=sys.stderr); return 1
    except (Error, OSError) as e:
        print(f'vk_prewarm.py: {e}', file=sys.stderr); return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
