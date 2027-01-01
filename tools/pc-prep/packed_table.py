#!/usr/bin/env python3
"""The packed form of a profile's shader_map.tsv, shader_pairs.tsv and pso_pairs.tsv inside the APK's tools.zip, and back: the same bytes, always.

The maps are most of the APK's download, and most of a map can be told from the rest of it: a row's number counts the
rows of its package, its stage goes with the package, its source mostly repeats the row before, and its key is 8 bytes
written as 16 letters. The APK build packs the maps (this file, `zip`), and whoever unpacks tools.zip makes the table
again: the phone (PackedTable.java and PackedPairs.java, both sides of the app) and the PC tool (pc_tools.py, which
imports this file).

The pairs tables name two keys of the map in each row, so a packed one says which keys of the map they are. It is read
with the map of its own folder, which comes before it in the zip. A folder without a map keeps its pairs as they are.
Build kits carry every table plain: an older app reads them, and this one reads both.

A packed table keeps its name in the zip (shader_map.tsv). Its first byte is no UTF-8 text, so a tool that does not know
the form stops at it instead of taking the profile for one without a map. Whoever opens a table takes the plain text too.

  python packed_table.py zip <tools.zip> <out.zip>   every map and pairs table under dm/games/ packed; each is unpacked again and
                                                     compared before it is written, and the written zip is read back
  python packed_table.py check <zip>                 every packed table of the zip unpacks to its recorded SHA-256
  python packed_table.py unpack <file> <out> [<map>] one table; a pairs table needs its map

The form, numbers big-endian:
  magic 93 '3DT' 01, the table's size (8 bytes) and SHA-256 (32), the kinds: their count (1 byte), then for each its
  package and its stage, each a length (1 byte) and the bytes. Then blocks until 'E':
  'R' rows (4 bytes), the size of the prefix lengths (4), the size of the endings (4), then
      each row's kind (1 byte), each row's prefix length (LEB128), the endings (each ends in \\n), the keys (8 bytes each).
      Row: package TAB number TAB stage TAB key TAB source \\n. number: how many 'R' rows of that kind came before in the
      table. source: the first <prefix length> bytes of the source of the 'R' row before, then the ending.
  'L' size (4), then those bytes as they are: comments, the heading, and every row that is not exactly of that shape.

A pairs table's form: magic 93 '3DP' 01, its size (8) and SHA-256 (32), how many keys its map has (4). Then blocks until 'E':
  'R' rows (4), the size of the first numbers (4), the size of the second numbers (4), then both, each number LEB128.
      Row: key TAB key \\n. A key is its place in the map's keys (the fourth column's, each once, in order). The first number
      is the first key's place less the row before's, the second the second key's place, less the row before's when the
      first key is the same; both as 0, -1, 1, -2, 2 ... = 0, 1, 2, 3, 4 ... Before the first row both places are 0.
  'L' as above."""
import hashlib, os, re, struct, sys, zipfile
from pathlib import Path

MAGIC = b'\x933DT\x01'
HEAD = struct.Struct('>5sQ32s')
ROWS, TEXT = 16384, 1 << 20   # the most rows of a block, and about the most bytes of its endings or of an 'L' block: what a reader holds at once
MAX_TEXT = 1 << 24   # a reader refuses more (PackedTable.java MAX has the same)
KEY = re.compile(rb'[0-9a-f]{16}')
PMAGIC = b'\x933DP\x01'
PHEAD = struct.Struct('>5sQ32sI')
PAIRS = ('shader_pairs.tsv', 'pso_pairs.tsv')
MAPS = re.compile(r'dm/games/.+/shader_map\.tsv')   # a Switch 2 profile has one more a folder deeper (build_tables/<build ID>/)


class Damaged(ValueError):
    pass


def is_packed(b): return b[:4] == MAGIC[:4]


def is_packed_pairs(b): return b[:4] == PMAGIC[:4]


def pack(data):
    kinds, count, out = {}, [], []
    kind_at, prefix, ends, keys = bytearray(), bytearray(), [], []
    held = 0; before = b''; before_n = 0
    text, text_size = [], 0

    def rows_done():
        nonlocal held
        if not kind_at: return
        e = b''.join(ends)
        out.append(b'R' + struct.pack('>III', len(kind_at), len(prefix), len(e)) + kind_at + prefix + e + bytes.fromhex(b''.join(keys).decode()))
        kind_at.clear(); prefix.clear(); ends.clear(); keys.clear(); held = 0

    def text_done():
        nonlocal text_size
        b = b''.join(text)
        for at in range(0, len(b), TEXT): out.append(b'L' + struct.pack('>I', len(b[at:at + TEXT])) + b[at:at + TEXT])
        text.clear(); text_size = 0

    end = len(data); at = 0
    while at < end:
        stop = data.find(b'\n', at) + 1
        line = data[at:stop or end]; at = stop or end
        c = line.split(b'\t')
        k = -1
        if stop and len(c) == 5 and len(c[4]) <= 65536 and KEY.fullmatch(c[3]):
            k = kinds.get((c[0], c[2]), -1)
            if k < 0 and c[1] == b'0' and len(kinds) < 255 and len(c[0]) < 256 and len(c[2]) < 256:
                k = kinds[c[0], c[2]] = len(kinds); count.append(0)
            if k >= 0 and c[1] != b'%d' % count[k]: k = -1
        if k < 0:
            rows_done(); text.append(line); text_size += len(line)
            if text_size >= TEXT: text_done()
            continue
        if text: text_done()
        count[k] += 1
        source = c[4]; n = len(source) - 1   # without its \n
        same = min(n, before_n)
        x = int.from_bytes(source[:same], 'big') ^ int.from_bytes(before[:same], 'big')
        same -= (x.bit_length() + 7) >> 3
        before, before_n = source, n
        kind_at.append(k); ends.append(source[same:]); keys.append(c[3]); held += n + 1 - same
        while same > 127: prefix.append(same & 127 | 128); same >>= 7
        prefix.append(same)
        if len(kind_at) == ROWS or held >= TEXT: rows_done()
    rows_done(); text_done()
    head = HEAD.pack(MAGIC, len(data), hashlib.sha256(data).digest()) + bytes([len(kinds)])
    for p, s in kinds: head += bytes([len(p)]) + p + bytes([len(s)]) + s
    return head + b''.join(out) + b'E'


def unpack(b, name='table'):
    """The table's bytes; Damaged, which names it, when they are not the ones that were packed"""
    try: return _unpack(b)
    except (Damaged, IndexError, struct.error) as e: raise Damaged(f'{name}: the packed table is damaged ({e})') from None


def _unpack(b):
    if b[:5] != MAGIC: raise Damaged('a form this version does not know')
    _, size, sha = HEAD.unpack_from(b); at = HEAD.size

    def take(n):
        nonlocal at
        if n < 0 or at + n > len(b): raise Damaged('it ends early')
        at += n
        return b[at - n:at]
    kinds = []
    for _ in range(take(1)[0]):
        p = take(take(1)[0]); s = take(take(1)[0]); kinds.append((p, s))
    count = [0] * len(kinds); out = []; before = b''
    while (what := take(1)) != b'E':
        if what == b'L': out.append(take(*struct.unpack('>I', take(4)))); continue
        if what != b'R': raise Damaged('an unknown block')
        rows, np, ne = struct.unpack('>III', take(12))
        kind_at, prefix, ends = take(rows), take(np), take(ne).split(b'\n')
        keys = take(rows * 8).hex().encode()
        if len(ends) != rows + 1 or ends[-1]: raise Damaged('a block without all its rows')
        i = 0
        for r in range(rows):
            n = shift = 0
            while True:
                v = prefix[i]; i += 1; n |= (v & 127) << shift; shift += 7
                if v < 128: break
            if n > len(before): raise Damaged('a row longer than the one it repeats')
            before = before[:n] + ends[r]
            k = kind_at[r]; p, s = kinds[k]
            out.append(b'%b\t%d\t%b\t%b\t%b\n' % (p, count[k], s, keys[r * 16:r * 16 + 16], before)); count[k] += 1
        if i != np: raise Damaged('a block with prefix lengths to spare')
    if at != len(b): raise Damaged('bytes after its end')
    data = b''.join(out)
    if len(data) != size or hashlib.sha256(data).digest() != sha: raise Damaged('its SHA-256 is another')
    return data


def plain(b, name='table'):
    """A table's text, whether the zip has it packed or as it is"""
    return unpack(b, name) if is_packed(b) else b


# ---- the pairs tables ----
def map_keys(m):
    """The keys of a map's text, each once, in order"""
    return sorted({c[3] for l in m.split(b'\n') if len(c := l.split(b'\t', 4)) > 3 and KEY.fullmatch(c[3])})


def pack_pairs(data, keys):
    """data packed with its map's keys (map_keys)"""
    at = {k: i for i, k in enumerate(keys)}
    out, text, size = [PHEAD.pack(PMAGIC, len(data), hashlib.sha256(data).digest(), len(keys))], [], 0
    first, second, rows, x0, y0 = bytearray(), bytearray(), 0, 0, 0

    def rows_done():
        nonlocal rows
        if rows: out.append(b'R' + struct.pack('>III', rows, len(first), len(second)) + first + second)
        first.clear(); second.clear(); rows = 0

    def text_done():
        nonlocal size
        b = b''.join(text)
        for i in range(0, len(b), TEXT): out.append(b'L' + struct.pack('>I', len(b[i:i + TEXT])) + b[i:i + TEXT])
        text.clear(); size = 0

    lines = data.split(b'\n'); last = lines.pop()   # last: what follows the final \n
    for l in lines:
        x, y = (at.get(l[:16], -1), at.get(l[17:], -1)) if len(l) == 33 and l[16] == 9 else (-1, -1)
        if x < 0 or y < 0:
            rows_done(); text.append(l + b'\n'); size += len(l) + 1
            if size >= TEXT: text_done()
            continue
        if text: text_done()
        d = x - x0; e = y if d else y - y0
        x0, y0 = x, y
        for n, o in (d, first), (e, second):
            n = 2 * n if n >= 0 else -2 * n - 1
            while n > 127: o.append(n & 127 | 128); n >>= 7
            o.append(n)
        rows += 1
        if rows == ROWS: rows_done()
    rows_done()
    if last: text.append(last)
    text_done()
    return b''.join(out) + b'E'


def unpack_pairs(b, keys, name='table'):
    """The table's bytes; Damaged, which names it, when they are not the ones that were packed, or when keys are of another map"""
    try: return _unpack_pairs(b, keys)
    except (Damaged, IndexError, struct.error) as e: raise Damaged(f'{name}: the packed table is damaged ({e})') from None


def _unpack_pairs(b, keys):
    if b[:5] != PMAGIC: raise Damaged('a form this version does not know')
    _, size, sha, n = PHEAD.unpack_from(b); at = PHEAD.size
    if n != len(keys): raise Damaged(f'its map has {len(keys)} keys, not {n}')

    def take(n):
        nonlocal at
        if at + n > len(b): raise Damaged('it ends early')
        at += n
        return b[at - n:at]

    def numbers(b, rows):
        out = []; n = shift = 0
        for v in b:
            n |= (v & 127) << shift
            if v > 127: shift += 7; continue
            out.append(-(n + 1 >> 1) if n & 1 else n >> 1); n = shift = 0
        if shift or len(out) != rows: raise Damaged('a block without all its rows')
        return out
    out = []; x = y = 0
    while (what := take(1)) != b'E':
        if what == b'L': out.append(take(*struct.unpack('>I', take(4)))); continue
        if what != b'R': raise Damaged('an unknown block')
        rows, na, nb = struct.unpack('>III', take(12))
        for d, e in zip(numbers(take(na), rows), numbers(take(nb), rows)):
            x += d; y = e if d else y + e
            if x < 0 or y < 0: raise Damaged('a key the map does not have')
            out.append(b'%b\t%b\n' % (keys[x], keys[y]))
    if at != len(b): raise Damaged('bytes after its end')
    data = b''.join(out)
    if len(data) != size or hashlib.sha256(data).digest() != sha: raise Damaged('its SHA-256 is another')
    return data


def unpack_tree(root):
    """Every packed table under root/dm/games made plain in place (a tools.zip just unpacked there). How many"""
    n = 0

    def put(f, b):
        nonlocal n
        t = f.with_name(f.name + '.plain'); t.write_bytes(b); os.replace(t, f); n += 1
    games = Path(root, 'dm/games')
    for f in sorted(games.rglob('shader_map.tsv')):
        b = f.read_bytes()
        if is_packed(b): put(f, unpack(b, f.relative_to(root).as_posix()))
    for f in sorted(f for p in PAIRS for f in games.rglob(p)):   # after the maps, which they are read with
        b = f.read_bytes()
        if not is_packed_pairs(b): continue
        m = f.with_name('shader_map.tsv')
        put(f, unpack_pairs(b, map_keys(m.read_bytes()) if m.is_file() else [], f.relative_to(root).as_posix()))
    return n


# ---- the APK build's side ----
def _tables(names):
    """Each map of the zip with the pairs tables of its folder"""
    have = set(names)
    return [(n, [p for p in (n[:-len('shader_map.tsv')] + t for t in PAIRS) if p in have]) for n in names if MAPS.fullmatch(n)]


def _one(job):
    path, name, pairs = job
    with zipfile.ZipFile(path) as z: b, more = z.read(name), [(p, z.read(p)) for p in pairs]
    for n, x in [(name, b), *more]:
        if is_packed(x) or is_packed_pairs(x): raise Damaged(f'{n}: packed already')
    p = pack(b)
    if unpack(p, name) != b: raise Damaged(f'{name}: it does not unpack to the same bytes')
    out = [(name, p)]; keys = map_keys(b) if more else []
    for n, x in more:
        p = pack_pairs(x, keys)
        if unpack_pairs(p, keys, n) != x: raise Damaged(f'{n}: it does not unpack to the same bytes')
        out.append((n, p))
    return out


def _check(job):
    path, name, pairs = job
    n = 0
    with zipfile.ZipFile(path) as z:
        b = z.read(name)
        if is_packed(b): b = unpack(b, name); n += 1
        keys = None
        for p in pairs:
            x = z.read(p)
            if not is_packed_pairs(x): continue
            keys = map_keys(b) if keys is None else keys
            unpack_pairs(x, keys, p); n += 1
    return n


def _pool(f, jobs):
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool: yield from pool.map(f, jobs)


def order(names):
    """The names as the packed zip has them: a folder's pairs tables after its map, as a reader that goes through the zip once needs them; the others stay where they were"""
    tables = dict(_tables(names)); moved = {p for l in tables.values() for p in l}
    return [x for n in names if n not in moved for x in (n, *tables.get(n, ()))]


def pack_zip(src, dst):
    """src with its maps and their pairs tables packed, every other entry with the same bytes, in the same order and with the same times"""
    with zipfile.ZipFile(src) as z, zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as o:
        names = z.namelist(); tables = _tables(names)
        packed = (x for l in _pool(_one, [(str(src), m, p) for m, p in tables]) for x in l)
        ours = {n for m, p in tables for n in (m, *p)}
        size = {True: [0, 0, 0], False: [0, 0, 0]}   # the maps, the pairs: how many, their bytes in the zip before and after
        for n in order(names):
            i = z.getinfo(n)
            e = zipfile.ZipInfo(n, i.date_time); e.external_attr = i.external_attr; e.create_system = i.create_system
            e.compress_type = zipfile.ZIP_STORED if i.is_dir() else zipfile.ZIP_DEFLATED
            if n not in ours: o.writestr(e, z.read(i)); continue
            name, b = next(packed)
            assert name == n
            o.writestr(e, b); s = size[bool(MAPS.fullmatch(n))]; s[0] += 1; s[1] += i.compress_size; s[2] += o.getinfo(n).compress_size
    with zipfile.ZipFile(src) as z, zipfile.ZipFile(dst) as o:   # the written zip, read back
        if order(z.namelist()) != o.namelist(): raise Damaged('the written zip has other entries')
        for j in o.infolist():
            i = z.getinfo(j.filename)
            if j.filename not in ours and (i.CRC, i.file_size) != (j.CRC, j.file_size): raise Damaged(f'{i.filename}: changed in the written zip')
    check_zip(dst)
    (m, a, b), (p, c, d) = size[True], size[False]
    print(f'{m} shader maps packed: {a / 1e6:.1f} MB to {b / 1e6:.1f} MB; {p} pairs tables: {c / 1e6:.1f} MB to {d / 1e6:.1f} MB; '
          f'the zip {os.path.getsize(src) / 1e6:.1f} MB to {os.path.getsize(dst) / 1e6:.1f} MB')


def check_zip(path):
    with zipfile.ZipFile(path) as z: tables = _tables(z.namelist())
    n = sum(_pool(_check, [(str(path), m, p) for m, p in tables]))
    print(f'{n} of {sum(1 + len(p) for _, p in tables)} shader maps and pairs tables are packed, and each unpacks to its recorded SHA-256')


def main(a):
    if len(a) == 3 and a[0] == 'zip': pack_zip(a[1], a[2])
    elif len(a) == 2 and a[0] == 'check': check_zip(a[1])
    elif len(a) in (3, 4) and a[0] == 'unpack':
        b = Path(a[1]).read_bytes()
        if is_packed_pairs(b) and len(a) == 3: sys.exit('[RED] packed_table: a pairs table is read with its map: give the map too')
        Path(a[2]).write_bytes(unpack_pairs(b, map_keys(plain(Path(a[3]).read_bytes(), a[3])), a[1]) if is_packed_pairs(b) else plain(b, a[1]))
    else: sys.exit(__doc__)


if __name__ == '__main__':
    try: main(sys.argv[1:])
    except (Damaged, OSError, zipfile.BadZipFile) as e: sys.exit(f'[RED] packed_table: {e}')
