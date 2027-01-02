# Avalanche Software's indexed Octane zips (Cars 3: Driven to Win): 'PK\xff\xff', u32 count, count * {u32 hash, u32 offset}, then an ordinary zip. Its shaders are the .vp, .fp and .cp members of
# assets/shaders/shaders.zip (and of the update's own copy), named in shaderPrograms.list: u64 control length, control section, code area, one stage each.
# A reader of shader_split.py: shader_readers.py has the contract and the order; zip_jobs makes its jobs with members()
# 3DECKER-NX: after nxnative's octane_shader and zip_jobs (dm/gfx/tools/split/, seedds, MIT, see NOTICE)
import struct, zipfile

MAGIC = b'PK\xff\xff'
MAGICS = ((0, MAGIC),)
JOB = 'OCTANE zip'
TAG = '#LENCTL'   # as in the shader map of the 1.0.0 profile
SINGLE_STAGE = (TAG,)
EXTS = ('.vp', '.fp', '.cp')
LIST = 'shaderPrograms.list'


def members(ss, path, rel):
    """The names of the archive's shaders; () for an archive of other files, None (and a line) for one that cannot be read"""
    try:
        with zipfile.ZipFile(path) as z:
            names = {i.filename for i in z.infolist() if not i.is_dir()}
            listed = {n for n in z.read(LIST).decode('utf-8', 'replace').split('\0') if n.lower().endswith(EXTS)} if LIST in names else set()
    except (zipfile.BadZipFile, OSError, ValueError) as e: print(f'[RED] /{rel}: the zip cannot be read ({e}); scanned as one file', flush=True); return None
    if gone := sorted(listed - names): ss.red(f'/{rel}: Octane zip: {len(gone)} shaders of {LIST} are not in it, {gone[0]} first')
    return tuple(sorted(n for n in names if n.lower().endswith(EXTS)))


def shader(ss, d, label):
    n = struct.unpack_from('<Q', d)[0] if len(d) >= 0x2c else 0
    if n < 0x760 or 8 + n >= len(d) or d[8:12] != ss.CTL_MAGIC or struct.unpack_from('<I', d, 0x28)[0] != n: ss.red(f'{label}: Octane shader: control length {n:#x} does not fit')
    ctl, code = d[8:8 + n], d[8 + n:]
    st = ss.glslc_stage(ctl, code)
    why = ss.check(label, st, ctl, code) if st else 'unknown stage'
    if why: ss.red(f'{label}: {why}')
    return f'{label}{TAG}', st, ctl, code


def scan(ss, path, rel, head, args, found, trees):
    with zipfile.ZipFile(path) as z: found += [shader(ss, z.read(n), f'/{rel}/{n}') for n in args[2][1]]
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
