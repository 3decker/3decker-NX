# A Retro Studios form or pack (rfrm_shaders).
# A reader of shader_split.py: shader_readers.py has the contract and the order

MAGICS = ((0, b'RFRM'),)
JOB = None


class Slices:
    """A pack as slices read from its file when they are asked for: no map, and so no copy of all of a direct NSP's file or of a compressed .nup's (as romfs.mmap.whole's
    _Reads), with find. Here and not in romfs.py, whose bytes are part of the key of a pack's NROs (pack_android.py NRO_TOOLS)"""
    def __init__(self, f): self.f = f; f.seek(0, 2); self.length = f.tell()
    def __len__(self): return self.length
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def __getitem__(self, key):
        a, b, _ = key.indices(self.length)
        if b <= a: return b''
        self.f.seek(a); data = self.f.read(b - a)
        if len(data) != b - a: raise OSError(f'read {len(data)} of {b - a} bytes at {a:#x}')
        return data

    def find(self, value, start=0, end=None):
        """Read a piece at a time up to the first match, never back: a compressed .nup's file is decoded only as far as the pieces go, and starts over on a seek back. Pieces of
        8 KB first, each twice the last up to 1 MB (Peanuts Native 07d858f5): the padding between a KTGL archive's entries is 16 bytes or 64 KB"""
        a, b, _ = slice(start, end).indices(self.length); kept, piece = b'', 1 << 13   # kept: the end of the piece before, where a match may begin
        while a < b:
            n = min(b, a + piece); d = kept + self[a:n]; i = d.find(value)
            if i >= 0: return a - len(kept) + i
            kept = d[-(len(value) - 1):] if len(value) > 1 else b''; a, piece = n, min(2 * piece, 1 << 20)
        return -1


def whole(f):
    """3DECKER-NX: all of the open file f, for a reader that takes slices and find: its Slices when its descriptor would first be a copy of all of it (a direct NSP's or XCI's
    file, an LZ4 one of a .nup: copies_on_fileno), else its map. romfs.mmap.whole's reader of slices has no find, and romfs.py is in the key of every pack's NROs"""
    from romfs import mmap
    return Slices(f) if getattr(getattr(f, 'raw', f), 'copies_on_fileno', False) else mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)


def _restarts(f):   # a file that starts over on a seek back: a compressed .nup's
    import nup
    return isinstance(getattr(f, 'raw', f), nup._Zstd)


_OPEN = None   # (path, file, its slices, MTRL table) of the pack whose ranges are being read, when its file starts over on a seek back (nup.py _Zstd)


def _close():
    global _OPEN
    if _OPEN: _OPEN[1].close(); _OPEN = None


def _range(ss, path, label, job, found):
    """One range of a large pack (shader_split.py rfrm_jobs). A file that starts over on a seek back stays open, with its table, for the pack's next range"""
    global _OPEN
    if not (_OPEN and _OPEN[0] == path):
        _close()
        f = ss.open(path, 'rb')
        try: d = Slices(f); _OPEN = path, f, d, ss.rfrm_table(d, label)
        except BaseException: f.close(); raise
    _, f, d, table = _OPEN
    try: found += ss.rfrm_shaders(d, label, job[1:3], table)
    finally:
        if job[4] or not _restarts(f): _close()


def scan(ss, path, rel, head, args, found, trees):
    if len(args) > 2: _range(ss, path, '/' + rel, args[2], found)
    else:
        with ss.open(path, 'rb') as f:
            # a pack by slices of the file, not read whole (Metroid Prime 4's reach 3.9 GB and only their MTRL resources are looked at), and with no map: a map of a
            # direct NSP's file or of a compressed .nup's is first a copy of all of it
            if f.read(0x18)[0x14:] == b'PACK': found += ss.rfrm_shaders(Slices(f), '/' + rel)
            else:
                from romfs import mmap
                with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d: found += ss.rfrm_shaders(d, '/' + rel)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
