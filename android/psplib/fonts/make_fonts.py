#!/usr/bin/env python3
"""Draw the PSP system fonts and the dialog atlas from free fonts.

PPSSPP ships stand-ins for the console's fonts whose source fonts are not recorded, and an
atlas drawn from two commercial ones. We ship neither: this writes our own files, in the
formats read by PPSSPP's Core/Font/PGF.cpp and Common/Render/TextureAtlas.cpp, from the Noto
fonts (SIL Open Font License 1.1). Nothing here comes from a console.

    python make_fonts.py <download folder> <output folder>

Needs Python 3.14 (compression.zstd), Pillow and fontTools.
"""
import hashlib
import struct
import sys
import urllib.request
from pathlib import Path

from compression import zstd
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

CJK = "https://raw.githubusercontent.com/notofonts/noto-cjk/782eab531e724779772302b835661b7b12a6b3a8/"
NOTO = ("https://raw.githubusercontent.com/notofonts/notofonts.github.io/"
        "08a5a5754f1c3f50860e46818dcc46c8f0878099/fonts/")
FONTS = {
    "NotoSansJP-Medium.otf": (CJK, "68b6f53ce931fe8235706fdb2b003db0642a8a6271e1308c857262f65aa8c2d3"),
    "NotoSansKR-Regular.otf": (CJK, "d9fbb8c54185f3dadaa26123021933ef8e779358fbfdaffb08330086de9fb0ed"),
    "NotoSans-Regular.ttf": (NOTO + "NotoSans/hinted/ttf/", "478c558ea716033cd60c03438f628dfa75694dcf6b5f6d505a2f05fd2b4f3823"),
    "NotoSans-Italic.ttf": (NOTO + "NotoSans/hinted/ttf/", "467e3f89eeca4108bb8710a2b9e0cf2281ac56d5b0609211a83776d0505eecb5"),
    "NotoSans-Bold.ttf": (NOTO + "NotoSans/hinted/ttf/", "1df075a380fc7cb898acf64c1f7b3b4dd780de3caa860178bf929de35817a913"),
    "NotoSans-BoldItalic.ttf": (NOTO + "NotoSans/hinted/ttf/", "1b602a9d6353be42c91df097a4857b69fa2696f26703d7a33b54a15d87c2622c"),
    "NotoSerif-Regular.ttf": (NOTO + "NotoSerif/hinted/ttf/", "19e72cd8d595fae5bd74a5206f5d938512e1183d4fed7abb1ec1be1d7efa5f88"),
    "NotoSerif-Italic.ttf": (NOTO + "NotoSerif/hinted/ttf/", "749e80e313ef711f9373c6cce17c72297ef05490b3dcda7967d1d5d90bf1183f"),
    "NotoSerif-Bold.ttf": (NOTO + "NotoSerif/hinted/ttf/", "96656aa5cec8f1d6fd0e804c1fad397e1a1cfa082e6642124e0bda68cd8363ce"),
    "NotoSerif-BoldItalic.ttf": (NOTO + "NotoSerif/hinted/ttf/", "c710c5b9cf354ae46e7a10472a08019b28220fafeb5887a482a76856f8f6fc0b"),
}
STYLES = ["Regular", "Italic", "Bold", "BoldItalic"]


class Face:
    """One font at one size: its glyphs as 4-bit pictures and its measures in 26.6."""

    def __init__(self, path, em):
        self.em = em
        self.image = ImageFont.truetype(str(path), em, layout_engine=ImageFont.Layout.BASIC)
        tt = TTFont(path)
        self.cmap, self.hmtx = tt.getBestCmap(), tt["hmtx"]
        self.scale = em / tt["head"].unitsPerEm

    def __contains__(self, code):
        return code in self.cmap

    def advance(self, code):
        return self.hmtx[self.cmap[code]][0] * self.scale

    def glyph(self, code):
        """(width, height, left, top above the baseline, one byte 0-255 per pixel)"""
        mask, (x, y) = self.image.getmask2(chr(code), "L", anchor="ls")
        w, h = mask.size
        if not w or not h:
            return 0, 0, 0, 0, b""
        picture = Image.frombytes("L", (w, h), bytes(mask))
        box = picture.getbbox()
        if not box:
            return 0, 0, 0, 0, b""
        picture = picture.crop(box)
        return picture.width, picture.height, x + box[0], -(y + box[1]), picture.tobytes()


class Bits:
    """Least significant bit first, as the console reads them."""

    def __init__(self):
        self.value, self.count = 0, 0

    def put(self, value, bits):
        self.value |= (value & ((1 << bits) - 1)) << self.count
        self.count += bits

    def bytes(self, align=1):
        size = (self.count + 7) // 8
        return self.value.to_bytes(-(-size // align) * align, "little")


def table(values, bits):
    out = Bits()
    # In blocks: one huge integer would be slow for the big fonts.
    data, block = b"", 32
    for i in range(0, len(values), block):
        out = Bits()
        for v in values[i:i + block]:
            out.put(v, bits)
        data += out.bytes()
    return data + b"\0" * (-len(data) % 4)


def rle(out, pixels):
    """Nibble runs: 0-7 repeats the next value 1-8 times, 8-15 is followed by 8-1 values."""
    i, literal = 0, []

    def flush():
        while literal:
            part = literal[:8]
            del literal[:8]
            out.put(16 - len(part), 4)
            for v in part:
                out.put(v, 4)

    while i < len(pixels):
        run = 1
        while run < 8 and i + run < len(pixels) and pixels[i + run] == pixels[i]:
            run += 1
        if run >= 3:
            flush()
            out.put(run - 1, 4)
            out.put(pixels[i], 4)
        else:
            literal.extend(pixels[i:i + run])
        i += run
    flush()


def fixed(value):
    return int(round(value * 64))


def make_pgf(target, name, style, faces, codes, points):
    """faces: the first one that has a character draws it."""
    glyphs, index, blob, pointers = [], {}, bytearray(), []
    em = faces[0].em
    for code in sorted(codes):
        face = next((f for f in faces if code in f), None)
        if face is None:
            continue
        w, h, left, top, gray = face.glyph(code)
        advance = fixed(face.advance(code))
        nibbles = [(p * 15 + 127) // 255 for p in gray]
        body = Bits()
        for value, bits in ((w, 7), (h, 7), (left, 7), (top, 7)):
            body.put(value, bits)
        body.put(1, 6)              # rows, every measure written out in full
        body.put(0, 7)              # no shadow
        body.put(511, 9)
        across, up = -fixed(w / 2), fixed((em - h) / 2)
        for value in (w * 64, h * 64, left * 64, across, top * 64, up, advance, fixed(em)):
            body.put(value, 32)
        rle(body, nibbles)
        size = (14 + body.count + 7) // 8
        whole = Bits()
        whole.put(size, 14)
        whole.put(body.value, body.count)
        index[code] = len(pointers)
        pointers.append(len(blob) // 4)
        blob += whole.bytes(4)
        glyphs.append((w, h, left, top, across, up, advance))
    first, last = min(index), max(index)
    map_bits = max(len(pointers).bit_length(), 1)
    missing = (1 << map_bits) - 1
    char_map = [index.get(c, missing) for c in range(first, last + 1)]
    pointer_bits = max(pointers[-1].bit_length(), 1)
    most = lambda n: max(g[n] for g in glyphs)
    text = lambda s: s.encode("ascii").ljust(64, b"\0")
    header = struct.pack("<HH4s6i", 0, 392, b"PGF0", 2, 6, len(char_map), len(pointers), map_bits, pointer_bits)
    header += bytes([0, 0, 4, 0]) + struct.pack("<4i", fixed(points), fixed(points), 8192, 8192)
    header += b"\0" + text(name) + text(style) + b"\0" + struct.pack("<HH", first, last) + bytes(26)
    header += struct.pack("<6i", most(3) * 64, min(g[3] - g[1] for g in glyphs) * 64, most(2) * 64,
                          most(3) * 64, min(g[4] for g in glyphs), most(5))
    header += struct.pack("<4i2H", most(6), fixed(em), most(0) * 64, most(1) * 64, most(0), most(1))
    header += bytes(2) + bytes(4) + bytes(102)
    header += struct.pack("<iifii", 0, 0, 0.0, 32, 32) + bytes(8)
    assert len(header) == 392
    data = header + table(char_map, map_bits) + table(pointers, pointer_bits) + bytes(blob) + bytes(64)
    target.write_bytes(data)
    print(f"{target.name}: {len(pointers)} characters, {len(data)} bytes")


def encodable(codec, codes):
    found = set()
    for c in codes:
        try:
            # Python spells rare Hangul in euc_kr as eight bytes; those are not in the set.
            if len(chr(c).encode(codec)) <= 2:
                found.add(c)
        except UnicodeEncodeError:
            pass
    return found


LATIN = set(range(0x20, 0x7F)) | set(range(0xA0, 0x180)) | {0x192, 0x2C6, 0x2DC, 0x20AC, 0x2122} \
    | set(range(0x2010, 0x2027)) | {0x2030, 0x2039, 0x203A}
GREEK_CYRILLIC = set(range(0x370, 0x3FF)) | set(range(0x400, 0x460))
BMP = [c for c in range(0xA0, 0x10000) if not 0xD800 <= c < 0xF900]


def kanji_level_1():
    """The 2965 most used kanji: rows 16 to 47 of JIS X 0208."""
    found = set()
    for row in range(16, 48):
        for cell in range(1, 95):
            try:
                found.add(ord(bytes([0xA0 + row, 0xA0 + cell]).decode("euc_jp")))
            except UnicodeDecodeError:
                pass
    return found


def button(shape, size):
    big = Image.new("L", (size * 8, size * 8))
    draw, a, b, line = ImageDraw.Draw(big), 14, size * 8 - 15, 28
    if shape == "I_CROSS":
        draw.line((a + 8, a + 8, b - 8, b - 8), 255, line)
        draw.line((a + 8, b - 8, b - 8, a + 8), 255, line)
    elif shape == "I_CIRCLE":
        draw.ellipse((a, a, b, b), outline=255, width=line)
    elif shape == "I_SQUARE":
        draw.rectangle((a, a, b, b), outline=255, width=line)
    else:
        mid, low = size * 4, b - 8
        points = [(mid, a + 4), (b - 4, low), (a + 4, low), (mid, a + 4), (b - 4, low)]
        draw.line(points, 255, line, joint="curve")
    return big.resize((size, size), Image.LANCZOS)


def make_atlas(out, sans, japanese, korean):
    side = 2048
    sheet = Image.new("L", (side, side))
    x = y = row = 0

    def place(picture):
        """With one clear pixel around it, so that neighbours do not bleed in."""
        nonlocal x, y, row
        w, h = picture.width + 2, picture.height + 2
        if x + w > side:
            x, y, row = 0, y + row, 0
        if y + h > side:
            return None
        sheet.paste(picture, (x + 1, y + 1))
        spot = (x / side, y / side, (x + w) / side, (y + h) / side, w, h)
        x, row = x + w, max(row, h)
        return spot

    images = b""
    for name, size in (("I_CROSS", 35), ("I_CIRCLE", 37), ("I_SQUARE", 33), ("I_TRIANGLE", 37)):
        u1, v1, u2, v2, w, h = place(button(name, size))
        images += struct.pack("<4f2i32s", u1, v1, u2, v2, w, h, name.encode())

    kana = encodable("cp932", [c for c in BMP if not 0x4E00 <= c < 0xA000])
    hangul = encodable("euc_kr", range(0xAC00, 0xD7A4))
    chars, left_out = {}, 0
    level_1 = kanji_level_1()
    rest = encodable("cp932", range(0x4E00, 0xA000)) - level_1
    for group in (LATIN | GREEK_CYRILLIC | {0xFFFD}, kana, level_1, hangul, rest):
        # By height, so the rows waste little.
        drawn = []
        for code in sorted(group - chars.keys()):
            face = next((f for f in (sans, japanese, korean) if code in f), None)
            if face:
                drawn.append((code, face.advance(code), face.glyph(code)))
        for code, advance, (w, h, left, top, gray) in sorted(drawn, key=lambda d: (d[2][1], d[0])):
            spot = place(Image.frombytes("L", (w, h), gray) if gray else Image.new("L", (1, 1)))
            if spot is None:
                left_out += 1
                continue
            u1, v1, u2, v2, pw, ph = spot
            chars[code] = struct.pack("<7f2H", u1, v1, u2, v2, left - 1, -top - 1, advance, pw, ph)

    # Short holes stay inside a range, as empty entries.
    ranges, entries, start, last = [], [], None, None
    for code in sorted(chars):
        if last is None or code - last > 16:
            if last is not None:
                ranges.append((start, last + 1, first))
            start, first = code, len(entries)
        else:
            entries.extend([bytes(32)] * (code - last - 1))
        entries.append(chars[code])
        last = code
    ranges.append((start, last + 1, first))

    def packed(data):
        small = zstd.compress(data, 19)
        return struct.pack("<I", len(small)) + small

    meta = struct.pack("<4s3i", b"ATLA", 1, 1, 4) + packed(images)
    # The line measures PPSSPP's dialogs were laid out with.
    meta += struct.pack("<4f2i32s", 2.65625, 37.4375, 27.875, 0.75, len(ranges), len(entries), b"UBUNTU24")
    meta += packed(b"".join(struct.pack("<3i", *r) for r in ranges)) + packed(b"".join(entries))
    (out / "ppge_atlas.meta").write_bytes(meta)
    # 4 bits a channel, white; only the lowest nibble (alpha) is read.
    pixels = b"".join(struct.pack("<H", 0xFFF0 | ((p * 15 + 127) // 255)) for p in range(256))
    raw = b"".join(pixels[p * 2:p * 2 + 2] for p in sheet.tobytes())
    zim = struct.pack("<4s3i", b"ZIMG", side, side, 1 | 64 | 4096) + zstd.compress(raw, 19)
    (out / "ppge_atlas.zim").write_bytes(zim)
    print(f"ppge_atlas: {len(chars)} characters, {left_out} without room, {len(zim) + len(meta)} bytes")


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    cache, out = Path(sys.argv[1]), Path(sys.argv[2])
    pgf = out / "flash0" / "font"
    cache.mkdir(parents=True, exist_ok=True)
    pgf.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in FONTS.items():
        path = cache / name
        if not path.exists():
            with urllib.request.urlopen(url + name) as reply:
                path.write_bytes(reply.read())
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{name} is not the pinned file")

    # The sizes the console's own font list gives: 10.125 and 7 points at 128 dots an inch.
    for base, points in ((0, 10.125), (8, 7.0)):
        em = points * 128 / 72
        for i, style in enumerate(STYLES):
            for j, family in enumerate(("Sans", "Serif")):
                face = Face(cache / f"Noto{family}-{style}.ttf", em)
                make_pgf(pgf / f"ltn{base + i * 2 + j}.pgf", f"Noto {family}", style, [face], LATIN, points)
    em = 10.125 * 128 / 72
    japanese, sans = Face(cache / "NotoSansJP-Medium.otf", em), Face(cache / "NotoSans-Regular.ttf", em)
    codes = LATIN | GREEK_CYRILLIC | encodable("cp932", BMP)
    make_pgf(pgf / "jpn0.pgf", "Noto Sans JP", "Medium", [japanese, sans], codes, 10.125)
    korean = Face(cache / "NotoSansKR-Regular.otf", em)
    codes = LATIN | encodable("cp949", BMP)
    make_pgf(pgf / "kr0.pgf", "Noto Sans KR", "Regular", [korean, japanese], codes, 10.125)

    make_atlas(out, Face(cache / "NotoSans-Regular.ttf", 26), Face(cache / "NotoSansJP-Medium.otf", 26),
               Face(cache / "NotoSansKR-Regular.otf", 26))


if __name__ == "__main__":
    main()
