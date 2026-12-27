#!/usr/bin/env python3
# 3DECKER-NX: the phone's shaders step in less memory (report 1084). Runs shader_reuse.py, which stands beside it, in this process with the same arguments and environment.
#
# Fate/Samurai Remnant's 77,671 shaders were all made, then Android ended the step again and again (low_memory, up to 1,479 MB resident, 7 to 8 GB of 11 available) while it
# gathered them and saved the 3 GB library, so Retry could not get past it. What this file changes from outside:
#
#   the library is written as fast as Python can, and its pages wait in memory for the storage until the fsync at the end: here every STEP bytes go to storage first
#   the same for its copies (shader_reuse.py keep_library, and the full check's into the pack), and before one is made the tables of vk_android_build.py's finished run are
#     collected: its functions and its globals name each other, so they stay in memory after it returns (after peanuts-native #3907, which measured 1.8 GiB on 520,394 shaders)
#
# (Every shader's reflection stayed in memory too, which this file made smaller; since 1.9.0 vk_android_build.py keeps none: read_all.)
# None of it changes a byte of the library, nor what is prepared. It is here and not in shader_reuse.py because that file's own bytes are its RULES: an edit there would throw
# away what the next build of every game keeps.
import builtins
import gc
import io
import os
import runpy
import shutil
import sys
from pathlib import Path

TOOL = Path(__file__).with_name('shader_reuse.py')
LIBRARY = 'dmsh_vk.lib.tmp'   # vk_android_build.py write_library: <out>/<LIB_FILE>.tmp
STEP = 32 << 20


class SteadyWriter(io.BufferedWriter):
    """A file being written whose bytes never wait in memory more than STEP at a time. A sync that fails here stops nothing: the caller's own fsync, at the end, decides"""
    def __init__(self, path, step=STEP):
        super().__init__(io.FileIO(path, 'w'), 1 << 20)
        self.step, self.waiting, self.synced = step, 0, 0

    def write(self, b):
        n = super().write(b)
        self.waiting += n
        if self.waiting >= self.step: self.sync()
        return n

    def sync(self):
        self.waiting = 0
        self.flush()   # (a full storage raises here, as any write does)
        try:
            getattr(os, 'fdatasync', os.fsync)(self.fileno())
            if hasattr(os, 'posix_fadvise'): os.posix_fadvise(self.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
            self.synced += 1
        except OSError: pass


def steady_open(real):
    def opened(file, mode='r', *a, **k):
        if mode == 'wb' and isinstance(file, (str, os.PathLike)) and os.path.basename(os.fspath(file)) == LIBRARY: return SteadyWriter(file)
        return real(file, mode, *a, **k)
    return opened


def steady_copyfile(real):
    """shutil.copyfile, a library's copy written by SteadyWriter (every other file as before)"""
    def copyfile(src, dst, *a, **k):
        if a or k or os.path.basename(os.fspath(src)) != LIBRARY[:-4]: return real(src, dst, *a, **k)
        gc.collect()
        with open(src, 'rb') as i, SteadyWriter(dst) as o:
            while b := i.read(8 << 20): o.write(b)
            o.sync()   # whole on storage before the caller gives it its name
        return dst
    return copyfile


def run(tool):
    opened, copy = builtins.open, shutil.copyfile
    builtins.open, shutil.copyfile = steady_open(opened), steady_copyfile(copy)
    try: runpy.run_path(str(tool), run_name='__main__')
    finally: builtins.open, shutil.copyfile = opened, copy   # (the packer's interpreter goes on to other tools)


if __name__ == '__main__':
    sys.path.insert(0, str(TOOL.parent))
    sys.argv[0] = str(TOOL)
    run(TOOL)
