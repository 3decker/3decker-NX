#!/usr/bin/env python3
"""The packed form of a profile's shader_map.tsv inside the APK's tools.zip, and back: the same bytes, always.

The maps are most of the APK's download, and most of a map can be told from the rest of it: a row's number counts the
rows of its package, its stage goes with the package, its source mostly repeats the row before, and its key is 8 bytes
written as 16 letters. The APK build packs the maps (this file, `zip`), and whoever unpacks tools.zip makes the table
again: the phone (PackedTable.java, both sides of the app) and the PC tool (pc_tools.py, which imports this file).

A packed table keeps its name in the zip (shader_map.tsv). Its first byte is no UTF-8 text, so a tool that does not know
the form stops at it instead of taking the profile for one without a map. Whoever opens a table takes the plain text too.

  python packed_table.py zip <tools.zip> <out.zip>   every shader_map.tsv under dm/games/ packed; each is unpacked again and
                                                     compared before it is written, and the written zip is read back
  python packed_table.py check <zip>                 every packed table of the zip unpacks to its recorded SHA-256
  python packed_table.py unpack <file> <out>         one table

The form, numbers big-endian:
  magic 93 '3DT' 01, the table's size (8 bytes) and SHA-256 (32), the kinds: their count (1 byte), then for each its
  package and its stage, each a length (1 byte) and the bytes. Then blocks until 'E':
  'R' rows (4 bytes), the size of the prefix lengths (4), the size of the endings (4), then
      each row's kind (1 byte), each row's prefix length (LEB128), the endings (each ends in \\n), the keys (8 bytes each).
      Row: package TAB number TAB stage TAB key TAB source \\n. number: how many 'R' rows of that kind came before in the
      table. source: the first <prefix length> bytes of the source of the 'R' row before, then the ending.
  'L' size (4), then those bytes as they are: comments, the heading, and every row that is not exactly of that shape."""
import hashlib, os, re, struct, sys, zipfile
from pathlib import Path

MAGIC = b'\x933DT\x01'
HEAD = struct.Struct('>5sQ32s')
ROWS, TEXT = 16384, 1 << 20   # the most rows of a block, and about the most bytes of its endings or of an 'L' block: what a reader holds at once
MAX_TEXT = 1 << 24   # a reader refuses more (PackedTable.java MAX has the same)
KEY = re.compile(rb'[0-9a-f]{16}')
MAPS = re.compile(r'dm/games/.+/shader_map\.tsv')   # a Switch 2 profile has one more a folder deeper (build_tables/<build ID>/)


class Damaged(ValueError):
    pass


def is_packed(b): return b[:4] == MAGIC[:4]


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


def unpack_tree(root):
    """Every packed table under root/dm/games made plain in place (a tools.zip just unpacked there). How many"""
    n = 0
    for f in sorted(Path(root, 'dm/games').rglob('shader_map.tsv')):
        b = f.read_bytes()
        if not is_packed(b): continue
        t = f.with_name(f.name + '.plain'); t.write_bytes(unpack(b, f.relative_to(root).as_posix())); os.replace(t, f); n += 1
    return n


# ---- the APK build's side ----
def _one(job):
    path, name = job
    with zipfile.ZipFile(path) as z: b = z.read(name)
    if is_packed(b): raise Damaged(f'{name}: packed already')
    p = pack(b)
    if unpack(p, name) != b: raise Damaged(f'{name}: it does not unpack to the same bytes')
    return name, len(b), p


def _check(job):
    path, name = job
    with zipfile.ZipFile(path) as z: b = z.read(name)
    if is_packed(b): unpack(b, name)
    return name, is_packed(b)


def _pool(f, jobs):
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool: yield from pool.map(f, jobs)


def pack_zip(src, dst):
    """src with its maps packed, every other entry with the same bytes, in the same order and with the same times"""
    with zipfile.ZipFile(src) as z, zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as o:
        entries = z.infolist()
        maps = [i.filename for i in entries if MAPS.fullmatch(i.filename)]
        packed = _pool(_one, [(str(src), n) for n in maps])
        was = now = 0
        for i in entries:
            e = zipfile.ZipInfo(i.filename, i.date_time); e.external_attr = i.external_attr; e.create_system = i.create_system
            e.compress_type = zipfile.ZIP_STORED if i.is_dir() else zipfile.ZIP_DEFLATED
            if not MAPS.fullmatch(i.filename): o.writestr(e, z.read(i)); continue
            name, _, b = next(packed)
            assert name == i.filename
            o.writestr(e, b); was += i.compress_size; now += o.getinfo(name).compress_size
    with zipfile.ZipFile(src) as z, zipfile.ZipFile(dst) as o:   # the written zip, read back
        a, b = z.infolist(), o.infolist()
        if [i.filename for i in a] != [i.filename for i in b]: raise Damaged('the written zip has other entries')
        for i, j in zip(a, b):
            if not MAPS.fullmatch(i.filename) and (i.CRC, i.file_size) != (j.CRC, j.file_size): raise Damaged(f'{i.filename}: changed in the written zip')
    check_zip(dst)
    print(f'{len(maps)} shader maps packed: {was / 1e6:.1f} MB to {now / 1e6:.1f} MB; the zip {os.path.getsize(src) / 1e6:.1f} MB to {os.path.getsize(dst) / 1e6:.1f} MB')


def check_zip(path):
    with zipfile.ZipFile(path) as z: maps = [n for n in z.namelist() if MAPS.fullmatch(n)]
    n = sum(p for _, p in _pool(_check, [(str(path), m) for m in maps]))
    print(f'{n} of {len(maps)} shader maps are packed, and each unpacks to its recorded SHA-256')


def main(a):
    if len(a) == 3 and a[0] == 'zip': pack_zip(a[1], a[2])
    elif len(a) == 2 and a[0] == 'check': check_zip(a[1])
    elif len(a) == 3 and a[0] == 'unpack': Path(a[2]).write_bytes(plain(Path(a[1]).read_bytes(), a[1]))
    else: sys.exit(__doc__)


if __name__ == '__main__':
    try: main(sys.argv[1:])
    except (Damaged, OSError, zipfile.BadZipFile) as e: sys.exit(f'[RED] packed_table: {e}')
