"""3DECKER-NX: LZHAM streams for the shader split (datnx.py): dm/third_party/lzham (public domain) through ctypes, from $DM_LZHAM_LIB or, on Android, the APK's liblzham.so. There is no
decoder in Python: without the library an archive that needs it is named as not read. After seedds/nxnative and kencalx/NX18 (MIT), whose lzham.py compiles the library on the Mac as it runs."""
import os
import sys

LIB_ENV = 'DM_LZHAM_LIB'
COMPUTE_ADLER32, READ_ZLIB_STREAM, SUCCESS = 2, 4, 3
STATUS = {0: 'NOT_FINISHED', 1: 'HAS_MORE_OUTPUT', 2: 'NEEDS_MORE_INPUT', 4: 'FAILED_INITIALIZING', 5: 'FAILED_DEST_BUF_TOO_SMALL', 6: 'FAILED_EXPECTED_MORE_RAW_BYTES', 7: 'FAILED_BAD_CODE',
          8: 'FAILED_ADLER32', 9: 'FAILED_BAD_RAW_BLOCK', 10: 'FAILED_BAD_COMP_BLOCK_SYNC_CHECK', 11: 'FAILED_BAD_ZLIB_HEADER', 12: 'FAILED_NEED_SEED_BYTES', 13: 'FAILED_BAD_SEED_BYTES',
          14: 'FAILED_BAD_SYNC_BLOCK', 15: 'INVALID_PARAMETER'}   # lzham_decompress_status_t, include/lzham.h
_libs = {}   # path → the library's decoder


def native():
    """The decoder's C entry; ValueError when this build has no library"""
    import ctypes
    path = os.environ.get(LIB_ENV) or ('liblzham.so' if sys.platform == 'android' else '')
    if not path: raise ValueError(f'LZHAM data: this computer has no decoder of it ({LIB_ENV} names one)')
    if path not in _libs:
        try: f = ctypes.CDLL(path).dm_lzham_decompress
        except (OSError, AttributeError) as e: raise ValueError(f'LZHAM data: its decoder does not load ({e})') from None
        f.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.c_uint32, ctypes.c_uint32]
        f.restype = ctypes.c_int
        _libs[path] = f
    return _libs[path]


def decompress(data, size, dict_size_log2=15, flags=COMPUTE_ADLER32 | READ_ZLIB_STREAM):
    """The size bytes one LZHAM stream decodes to, its Adler-32 checked; ValueError for anything else"""
    import ctypes
    if size < 0 or not 15 <= dict_size_log2 <= 29: raise ValueError(f'LZHAM: a size of {size} or a dictionary of 2^{dict_size_log2} bytes')
    f, raw, out, n = native(), bytes(data), bytearray(size), ctypes.c_size_t(size)
    dst = (ctypes.c_char * size).from_buffer(out) if size else None
    status = f(raw, len(raw), dst, ctypes.byref(n), dict_size_log2, flags)   # ctypes lets go of the GIL for the call
    del dst   # the buffer export ends before out is copied
    if status != SUCCESS: raise ValueError(f'LZHAM: {STATUS.get(status, status)}')
    if n.value != size: raise ValueError(f'LZHAM: it decodes to {n.value:#x} bytes, not {size:#x}')
    return bytes(out)
