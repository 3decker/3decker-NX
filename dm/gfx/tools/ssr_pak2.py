# Super Evil Megacorp's PAK2 v1.1 archives (Teenage Mutant Ninja Turtles: Splintered Fate): RSC0 resources holding whole GLSLC outputs.
# A reader of shader_split.py: shader_readers.py has the contract and the order
# 3DECKER-NX: after seedds/nxnative b69bc8a6, dm/gfx/tools/shader_split.py (seedds, MIT)
import mmap
import struct
import zlib

PAK2 = b'PAK2\x01\0\x01\0'   # the magic and version 1.1; other engines' PAK2 containers have another version
PAK2_ENTRY = struct.Struct('<Q4IQ')
PAK2_SHADER_MAX = 16 << 20
GLSLC_MAGIC = b'\x91\x68\x86\x19'
MAGICS = ((0, PAK2),)
JOB = None


def takes(ss, path, rel, head, args):
    return head[:8] == PAK2 and head[12:16] == bytes(4)   # the entry count's high word


def inflate_exact(ss, d, start, size, decoded, label):
    stream = zlib.decompressobj()
    try: body = stream.decompress(d[start:start + size], decoded + 1)
    except zlib.error as e: ss.red(f'{label}: invalid zlib stream ({e})')
    if len(body) != decoded or not stream.eof or stream.unused_data:
        ss.red(f'{label}: zlib stream does not match its stored and decoded lengths')
    return body


def pak2_resource_head(ss, d, offset, size, compressed, label):
    end = offset + size
    if not compressed: return d[offset:min(end, offset + 0x24)]
    stream, head = zlib.decompressobj(), b''
    try:
        for pos in range(offset, end, 256):
            head += stream.decompress(d[pos:min(pos + 256, end)], 0x24 - len(head))
            if len(head) == 0x24 or stream.eof: break
    except zlib.error as e: ss.red(f'{label}: invalid zlib entry ({e})')
    return head


def pak2_shaders(ss, d, label):
    """Super Evil Megacorp PAK2 v1.1: a tail index has 32-byte rows with a hash, offset, stored/aligned/decoded sizes and a compression tag (high byte).
    Shader entries are RSC0 resources: stored and decoded payload sizes at +4/+8, zlib flag at +0xc, payload at +0x20. Each decoded shader is one whole GLSLC output.
    Splintered Fate's overhead.pak2 compresses both the entry and its RSC0 payload. Read only the resource header for unrelated assets."""
    if len(d) < 0x28: ss.red(f'{label}: truncated PAK2 header')
    major, minor, count, index = struct.unpack_from('<HHQQ', d, 4)
    if (major, minor) != (1, 1): ss.red(f'{label}: unsupported PAK2 version {major}.{minor}')
    if not 0x28 <= index <= len(d) or len(d) - index != count * PAK2_ENTRY.size:
        ss.red(f'{label}: PAK2 index does not fit the archive')
    found, previous_end = [], 0x28
    for row in range(count):
        _, off, stored, padded, decoded, mode = PAK2_ENTRY.unpack_from(d, index + row * PAK2_ENTRY.size)
        where = f'{label}#RSC0@{off:#x}'
        if off < previous_end or padded != ((stored + 15) & ~15) or off + padded > index:
            ss.red(f'{where}: invalid PAK2 entry range')
        previous_end = off + padded
        if mode not in (0, 1 << 56) or (not mode and stored != decoded):
            ss.red(f'{where}: invalid PAK2 entry encoding {mode:#x}')
        head = pak2_resource_head(ss, d, off, stored, bool(mode), where)
        if head[:4] != b'RSC0': continue
        stored_body, decoded_body, flags = ss.field(head, '<III', 4, where)
        compressed_body = bool(flags & 1)
        if not compressed_body and head[0x20:] != GLSLC_MAGIC: continue
        if decoded != 0x20 + stored_body or (not compressed_body and stored_body != decoded_body):
            ss.red(f'{where}: RSC0 payload does not fit its entry')
        if max(stored, decoded, decoded_body) > PAK2_SHADER_MAX:
            ss.red(f'{where}: shader resource exceeds {PAK2_SHADER_MAX:#x} bytes')
        resource = inflate_exact(ss, d, off, stored, decoded, where) if mode else d[off:off + stored]
        body = inflate_exact(ss, resource, 0x20, stored_body, decoded_body, where) if compressed_body else resource[0x20:]
        if body[:4] != GLSLC_MAGIC: continue
        if len(body) < 0x48 or ss.glslc_layout(body, 0)[0] != len(body):
            ss.red(f'{where}: GLSLC output does not fill the RSC0 payload')
        found.extend(ss.glslc_shaders(body, where))
    return found


def scan(ss, path, rel, head, args, found, trees):
    with open(path, 'rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d: found += pak2_shaders(ss, d, '/' + rel)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
