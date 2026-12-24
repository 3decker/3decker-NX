"""3DECKER-NX: LZO1X streams for the shader split (forge.py): lzo1x_decode.c through ctypes when its library is there ($DM_LZO_LIB, else liblzo1x.so on Android, which the
APK carries), else the Python decoder of hvp.py, which gives the same bytes some hundred times slower. A $DM_LZO_LIB that does not load is an error, not a fallback."""
import os
import sys

LZO_LIB_ENV = 'DM_LZO_LIB'
WHY = {-1: 'the stream ends early', -2: 'it decodes to more than its stated size', -3: 'a match reaches before the output', -4: 'bytes are left after its end marker'}
_libs = {}   # path → the library's decoder, or None (Android without the library)


def native():
    """The C decoder as run(stream, size) → bytes, or None"""
    path = os.environ.get(LZO_LIB_ENV) or ('liblzo1x.so' if sys.platform == 'android' else '')
    if not path: return None
    if path not in _libs: _libs[path] = _load(path, bool(os.environ.get(LZO_LIB_ENV)))
    return _libs[path]


def _load(path, asked):
    import ctypes
    try: f = ctypes.CDLL(path).lzo1x_unpack
    except (OSError, AttributeError) as e:
        if asked: raise ValueError(f'{LZO_LIB_ENV}: {path} does not load ({e})') from None
        print(f'[RED] {path} is not in this app ({e}): LZO1X data is decoded in Python, which can take hours for a large game', flush=True)
        return None
    f.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
    f.restype = ctypes.c_long

    def run(src, size):
        out = bytearray(size)
        dst = (ctypes.c_char * size).from_buffer(out) if size else None
        n = f(src, len(src), dst, size)   # ctypes lets go of the GIL for the call
        del dst   # the buffer export ends before out is copied
        if n != size: raise ValueError(WHY.get(n, f'it decodes to {n:#x} bytes'))
        return bytes(out)
    return run


def decode(src, size, label='LZO1X'):
    """The size bytes an LZO1X stream decodes to; ValueError unless it ends on its end marker, uses all of src and gives exactly size bytes"""
    run = native()
    if run is None:
        import hvp
        return hvp.lzo1x(src, size, label)   # hvp.Error is a ValueError
    try: return run(bytes(src), size)
    except ValueError as e: raise ValueError(f'{label}: {e} ({len(src):#x} → {size:#x} bytes)') from None
