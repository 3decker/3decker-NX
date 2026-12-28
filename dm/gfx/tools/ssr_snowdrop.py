# Snowdrop's SDF data slices: shader objects in individual compressed records (snowdrop_shaders).
# A reader of shader_split.py: shader_readers.py has the contract and the order
import snowlz4

MAGICS = ((0, b'BERG'),)
JOB = None


def data(ss, f, mapped):
    """The slice's bytes; a version 23 one as its map, not a copy in memory, where the file has one (romfs.mmap.whole's rule)"""
    if not mapped or getattr(getattr(f, 'raw', f), 'copies_on_fileno', False): return f.read()
    from romfs import mmap
    return mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)   # closed with its last reference: a reader's error may still hold a view of it


def scan(ss, path, rel, head, args, found, trees):
    v23 = head[:8] == snowlz4.SLICE   # 3DECKER-NX: its cache files are in raw LZ4 blocks (Starlink)
    with ss.open(path, 'rb') as f:
        d = data(ss, f, v23)
        found += ss.snowdrop_shaders(d, '/' + rel)
        if v23:
            for s in snowlz4.shaders(ss, d, '/' + rel): found.append(s)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
