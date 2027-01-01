# 3DECKER-NX: Koei Tecmo's LINKDATA archives with the index at their start (A.O.T. 2: Final Battle, Linkdata/LINKDATA_A.BIN): u32 0x77DF9, u32 entries, u32 alignment, u32 0, then
# 16-byte entries {u32 offset / alignment, u32 0, u32 stored length, u32 inflated length, 0 for a stored entry}. A compressed entry is u32 its inflated length, then chunks of a u32
# length and one zlib stream, to a zero length. Read whole, as before this reader, the stored entries' shaders are found and the compressed ones' are not: 29 of A.O.T. 2's.
# Each entry is read as those of Three Houses' archive are (kt_shaders). A source is /<file>#<entry>#GLSLC@<offset in the entry>.
# It never finds fewer than that reading of the whole file: a GLSLC output outside the entries, or longer than its entry, is read where it is (/<file>#GLSLC@<offset>), and the whole
# file is read too when an entry's scan fails, when the limit below is reached, or when the bytes hold the magic of another reader (OTHER).
# A reader of shader_split.py: shader_readers.py has the contract and the order
import contextlib
import struct
import zlib

MAGIC = struct.pack('<I', 0x77DF9)
MAGICS = ((0, MAGIC),)
JOB = None
GLSLC = bytes.fromhex('91688619')
EDGE = 15   # the longest magic looked for (16 bytes, SUMO_NX) less one: what one can have on the other side of an entry's end
ENTRY_MAX = 256 << 20   # bytes an entry may inflate to, and a GLSLC output may have outside one; the largest of A.O.T. 2's archives inflates to 101.5 MB. Above it: read as stored
TOTAL_TIMES, TOTAL_MAX = 16, 16 << 30   # what an archive's entries may add up to, stored and inflated: times its size, and bytes. A.O.T. 2's: at most 5.2 times and 7.3 GB


def takes(ss, path, rel, head, args):
    _, count, align, zero = struct.unpack('<4I', head) if len(head) == 16 else (0, 0, 0, 1)
    return head[:4] == MAGIC and 0 < count < 1 << 24 and 16 <= align <= 0x10000 and not align & (align - 1) and not zero


def inflated(d, size):
    """A compressed entry's bytes, or None when it is not in that form or too large (ENTRY_MAX)"""
    if size > ENTRY_MAX or len(d) < 8 or struct.unpack_from('<I', d)[0] != size: return None
    out, o, got = [], 4, 0
    while got < size:
        if o + 4 > len(d): return None
        n = struct.unpack_from('<I', d, o)[0]; o += 4
        if not n or o + n > len(d): return None
        z = zlib.decompressobj()
        try: part = z.decompress(d[o:o + n], size - got + 1)
        except zlib.error: return None
        got += len(part); o += n
        if not z.eof or not part: return None
        out.append(part)
    return b''.join(out) if got == size else None


def hits(d):
    """Where the GLSLC magic is in d"""
    at = d.find(GLSLC)
    while at >= 0: yield at; at = d.find(GLSLC, at + 4)


class Archive:
    def __init__(self, ss, f, total, rel, found):
        self.ss, self.f, self.total, self.label, self.found = ss, f, total, '/' + rel, found
        self.other = (b'BNSH\0\0\0\0', b'SLCT\x03\x10\0\0', ss.MGFX, ss.NEEDLE, ss.SUMO_NX, ss.NVNSH)   # magics scan_blob looks for anywhere in a file
        self.whole = None   # why the whole file is read too
        self.ctl = False    # a control section was seen

    def at(self, o, n): self.f.seek(o); return self.f.read(n)

    def raw(self, d):
        """The stored bytes looked at for what only the reading of the whole file finds"""
        if self.whole is None and any(m in d for m in self.other): self.whole = 'another reader\'s magic in it'
        self.ctl = self.ctl or self.ss.CTL_MAGIC in d

    def output(self, o):
        """The GLSLC output at o of the file, which no entry holds whole"""
        size = self.ss.glslc_layout(h, 0)[0] if len(h := self.at(o, 0x100)) >= 0x48 else 0
        if not 0 < size <= min(self.total - o, ENTRY_MAX): return
        for where, *rest in self.ss.glslc_shaders(self.at(o, size), self.label, need=False):
            off, _, more = where.partition('#GLSLC@')[2].partition('#'); self.found.append((f'{self.label}#GLSLC@{o + int(off, 16):#x}{_}{more}', *rest))

    def entry(self, i, o, stored, size):
        """→ False when a compressed entry was read as it is stored"""
        ss, label = self.ss, f'{self.label}#{i}'; d = self.at(o, stored); self.raw(d); known = True
        for h in hits(d):
            if h + 0x68 > stored or ss.glslc_layout(d, h)[0] > stored - h: self.output(o + h)
        body = d
        if size:
            body = inflated(d, size)
            if body is None: known, body = False, d
        try:
            if (body is not d or ss.kt_gz(body) is not None) and GLSLC in d: self.found.extend(ss.glslc_shaders(d, label + '#stored', need=False))
            ss.kt_shaders(body, label, self.found)
        except (Exception, SystemExit) as e: self.whole = f'entry {i}: {str(e).removeprefix("[RED] ")}'
        return known

    def edge(self, a, b):
        """The bytes from a to b, between two entries or after the last, with the ends of what is beside them"""
        o = max(a - EDGE, 0); d = self.at(o, b + EDGE - o); self.raw(d)
        for h in hits(d):
            if o + h < b and o + h + 4 > a: self.output(o + h)


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:
        total = f.seek(0, 2); count, align = struct.unpack_from('<2I', head, 4); end = 16 + 16 * count
        if end > total: return None   # another file with the same first word: read whole, as any other
        f.seek(16); entries = []; seen = set(); index = f.read(16 * count)
        for i, (at, high, stored, size) in enumerate(struct.iter_unpack('<4I', index)):
            at *= align
            if high or at + stored > total: return None
            if stored and (at, stored, size) not in seen: seen.add((at, stored, size)); entries.append((i, at, stored, size))
        a = Archive(ss, f, total, rel, found); left = []; spent, most = 0, min(TOTAL_TIMES * total + ENTRY_MAX, TOTAL_MAX + 2 * total)
        for i, at, stored, size in entries:
            spent += stored + (size if size <= ENTRY_MAX else 0)
            if spent > most: a.whole = f'its entries add up to more than {most} bytes'; break
            # under 8 bytes: a 4-byte placeholder (LINKDATA_B.BIN), no room for a shader or a compressed entry's two lengths; edge() then looks at it
            if stored >= 8 and not a.entry(i, at, stored, size): left.append(i)
        for at, stored in sorted((at, stored) for _, at, stored, _ in entries if stored >= 8):
            if at >= end: a.edge(end, at)
            end = max(end, at + stored)
        a.edge(end, total)
    if left: print(f'/{rel}: {len(left)} compressed entries of {count} are too large or in no form this reader knows (first: {left[0]}); read as they are stored', flush=True)
    if a.whole is None and a.ctl and not len(found): a.whole = 'control sections and no shader'
    if a.whole:
        print(f'/{rel}: read whole too ({a.whole[:200]})', flush=True)
        large = ss.LARGE_LOCK is not None and total >= ss.LARGE_FILE; old = ss.Shaders()   # one such file at a time, as scan_file_in reads them
        with ss.LARGE_LOCK if large else contextlib.nullcontext(): ss.scan_whole(path, rel, head, old, trees)
        for k, v in old.uniq.items(): found.uniq.setdefault(k, v)
        found.seen += old.seen
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
