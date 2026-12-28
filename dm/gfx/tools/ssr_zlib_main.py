# Compiled GLSLC outputs linked into main as zlib streams (COTTON Fantasy: 92 streams, 142 shaders). A reader of main's data for shader_split.py: shader_readers.py has the
# contract (MAIN). Trying every zlib header of a main is slow and could add shaders to a game whose table was made without them, so only the games listed here are read
# 3DECKER-NX: from seedds/nxnative, BalkrishanSingh's branch (glslc_zlib_streams in dm/gfx/tools/shader_split.py, MIT)
import re
import zlib

TAG = '#ZGLSLC@'
GAMES = ('0100F67016E1E000',)
GLSLC = b'\x91\x68\x86\x19'
HEADERS = re.compile(b'|'.join(re.escape(bytes((cmf, flg))) for cmf in range(8, 0x79, 16) for flg in range(256) if not flg & 32 and (cmf * 256 + flg) % 31 == 0))
MOST = 64 << 20   # a longer stream is not a compiler output


def streams(ss, d, label):
    out, mv, end = [], memoryview(d), 0
    for m in HEADERS.finditer(d):
        at = m.start()
        if at < end: continue
        try:
            if zlib.decompressobj().decompress(mv[at:at + 256], 4) != GLSLC: continue
            z = zlib.decompressobj(); x = z.decompress(mv[at:], MOST)
        except zlib.error: continue
        if not z.eof: continue
        end = len(d) - len(z.unused_data)
        out += [(f'{label}{TAG}{at:#x}{w[len(label):]}', *r) for w, *r in ss.glslc_shaders(x, label, need=False)]
    return out


def scan_main(ss, img, label):
    return streams(ss, img, label) if b'glslcCompile' in img and ss.GAME.id in GAMES else []
