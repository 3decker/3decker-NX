# 3DECKER-NX: .zxnb files, a MonoGame XNB in one raw DEFLATE stream (Tribute Games' ParisEngine, TMNT: Shredder's Revenge: 1,547 files, 13 of them effects, in Content/Shaders).
# From nxnative's zxnb_effect (seedds/nxnative f1cc3fd, MIT), with the labels of the split's MGFX reader (mgfx_shaders). Only an effect is decoded whole; of any other file only
# the names of its type readers are. A raw DEFLATE stream has no magic: the claim is the file's name, and a file that is not such an effect goes on to the whole-file scan, as before.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import zlib

MAGICS = ()
JOB = None
MAX_NAMES = 1 << 20    # the XNB's header and type reader table
MAX_EFFECT = 64 << 20  # an effect, decoded


def takes(ss, path, rel, head, args): return len(args) < 3 and rel.lower().endswith('.zxnb')


class Inflate:
    """A raw DEFLATE file decoded as far as asked"""
    def __init__(self, f): self.f, self.z, self.out = f, zlib.decompressobj(-zlib.MAX_WBITS), bytearray()

    def upto(self, n):
        """Whether n bytes are decoded, or more"""
        while len(self.out) < n and not self.z.eof:
            raw = self.z.unconsumed_tail or self.f.read(65536)
            if not raw: break
            self.out += self.z.decompress(raw, max(n - len(self.out), 4096))
        return len(self.out) >= n


def is_effect(z):
    """Whether the XNB is a compressed one, or one of its type readers is EffectReader (SoundEffectReader is another): 'XNB', u8 platform, u8 version, u8 flags, u32 length, then the
    count and per reader {name, i32 version}, counts and name lengths in 7 bits a byte. None when it is no XNB"""
    if not z.upto(10) or z.out[:3] != b'XNB': return None
    if z.out[4] == 5 and z.out[5] & 0xc0: return True
    pos = 10
    def count():
        nonlocal pos
        n = 0
        for sh in range(0, 35, 7):
            if not z.upto(pos + 1): return -1
            b = z.out[pos]; pos += 1; n |= (b & 0x7f) << sh
            if b < 0x80: return n
        return -1
    for _ in range(max(count(), 0)):
        n = count()
        if n < 0 or pos + n + 4 > MAX_NAMES or not z.upto(pos + n): return False
        if b'.EffectReader' in z.out[pos:pos + n]: return True
        pos += n + 4
    return False


def scan(ss, path, rel, head, args, found, trees):
    label = '/' + rel
    with ss.open(path, 'rb') as f:
        z = Inflate(f)
        try: effect = is_effect(z)
        except zlib.error: return None
        if effect is False: return rel, {}, set(), {}
        if not effect: return None
        try:
            if z.upto(MAX_EFFECT + 1): ss.red(f'{label}: an effect of more than {MAX_EFFECT:#x} bytes')
        except zlib.error as e: ss.red(f'{label}: invalid raw DEFLATE stream ({e})')
        if not z.z.eof: ss.red(f'{label}: truncated raw DEFLATE stream')
    d = bytes(z.out)
    if d[4] == 5 and d[5] & 0xc0 and len(d) > 14:
        if int.from_bytes(d[10:14], 'little') > MAX_EFFECT: ss.red(f'{label}: an effect of more than {MAX_EFFECT:#x} bytes')
        d = ss.xnb_decompress(d)
    found += ss.mgfx_shaders(d, label)
    return (rel, ss.uniq_keys(found), ss.var_pairs(found), trees) if len(found) else None   # an effect with no NVN shader: read as before
