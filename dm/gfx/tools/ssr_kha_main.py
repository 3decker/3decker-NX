# The Switch shaders of a Haxe game made with Kha and Kinc (CrossCode: 6), linked into main as text. A reader of main's data for shader_split.py: shader_readers.py has the contract (MAIN)
# kha.Shaders keeps each as a Haxe Serializer string of bytes, s<characters>:<base64 without padding, with % and : for + and />, which holds
# {u32 size, control section; u32 size, code area; Kinc's uniform and attribute names}: kinc_g4_shader_init reads it so.
# 3DECKER-NX: after seedds/nxnative 967d2306, dm/gfx/tools/shader_split.py kha_shaders (seedds, MIT)
import base64
import re

TAG = '#KHA@'
SINGLE_STAGE = (TAG,)
MARK = b'ADQSdp'   # base64 of the size's last byte (0: under 16 MiB), then the control section's magic but its last two bits; it starts at character 4
BLOB = re.compile(rb's(\d{3,7}):(?=[A-Za-z0-9%:]{4}' + MARK + rb')')
CHARS = re.compile(rb'[A-Za-z0-9%:]*')
STD = bytes.maketrans(b'%:', b'+/')


def haxe_bytes(text):
    """The bytes of a Haxe Serializer base64 text; ValueError for one of an impossible length or with another character"""
    if len(text) % 4 == 1 or not CHARS.fullmatch(text): raise ValueError('no Haxe base64 text')
    return base64.b64decode(text.translate(STD) + b'=' * (-len(text) % 4), validate=True)


def scan_main(ss, img, label):
    out = []
    if MARK not in img: return out
    for m in BLOB.finditer(img):
        where, n = f'{label}{TAG}{m.start():#x}', int(m[1])
        try: d = haxe_bytes(ss.span(img, m.end(), n, where))
        except ValueError as e: ss.red(f'{where}: {n:#x} characters: {e}')
        size, = ss.field(d, '<I', 0, where)
        ctl = ss.span(d, 4, size, where)
        if ctl[:4] != ss.CTL_MAGIC: continue
        code = ss.span(d, 8 + size, ss.field(d, '<I', 4 + size, where)[0], where)
        own, = ss.field(ctl, '<I', 0x20, where)   # the control section's own length
        ctl = ss.span(ctl, 0, own, where)
        st = ss.glslc_stage(ctl, code)
        if why := ss.check(where, st, ctl, code) if st else 'no known stage': ss.red(f'{where}: {why}')
        out.append((where, st, ctl, code))
    return out
