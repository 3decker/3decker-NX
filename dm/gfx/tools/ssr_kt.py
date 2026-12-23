# Fire Emblem: Three Houses' loose shader packages (SPKG) and its chunked zlib files named .gz (kt_shaders).
# A reader of shader_split.py: shader_readers.py has the contract and the order

MAGICS = ((0, b'SPKG'),)
JOB = None


def takes(ss, path, rel, head, args):
    if head[:4] == b'SPKG': return True
    if not path.endswith('.gz'): return False
    # 3DECKER-NX (from nx2android's nxnative/, medelitopresco and Tung Pham, ff96f2f35, MIT, see NOTICE): Ultra Kaiju Monster Rancher's are in 128 KB chunks (0x20000)
    return head[:4] == b'\0\0\1\0' or head[:4] == b'\0\0\2\0'


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: d = f.read()
    if head[:4] == b'\0\0\2\0' and ss.kt_gz(d) is None: return None   # only a file that parses whole as one; anything else is read as before
    ss.kt_shaders(d, '/' + rel, found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
