#!/usr/bin/env python3
# 3DECKER-NX: the phone's shaders step in less memory (report 1084). Runs shader_reuse.py, which stands beside it, in this process with the same arguments and environment.
#
# Fate/Samurai Remnant's 77,671 shaders were all made, then Android ended the step again and again (low_memory, up to 1,479 MB resident, 7 to 8 GB of 11 available) while it
# gathered them and saved the 3 GB library, so Retry could not get past it. Two things are done there that this file changes from outside:
#
#   every shader's reflection stays in memory as dicts, each with its own copy of the same names ("kind", "set", "fp_c3", ...): 26 KB a shader on 349 of Pragmata's,
#     15 KB with one copy of each text (vk_android_build.py read_result; Switch 2's copy of that tool leaves them in the files: 4.4 GB for Metroid Prime 4 there)
#   the library is written as fast as Python can, and its pages wait in memory for the storage until the fsync at the end: here every STEP bytes go to storage first
#
# Neither changes a byte of the library, nor what is prepared. They are here and not in the tools because vk_android_build.py's own bytes are the version of every
# game's library (its tools_digest) and shader_reuse.py's are its RULES: an edit there would throw away the shaders of a build under way, or what the next one keeps.
import builtins
import io
import json
import os
import runpy
import sys
from pathlib import Path

TOOL = Path(__file__).with_name('shader_reuse.py')
LIBRARY = 'dmsh_vk.lib.tmp'   # vk_android_build.py write_library: <out>/<LIB_FILE>.tmp
HEAD = b'{"vk":'              # a shader's result file starts its JSON head so (write_result)
STEP = 32 << 20


class SteadyWriter(io.BufferedWriter):
    """A file being written whose bytes never wait in memory more than STEP at a time. A sync that fails here stops nothing: the caller's own fsync, at the end, decides"""
    def __init__(self, path, step=STEP):
        super().__init__(io.FileIO(path, 'w'), 1 << 20)
        self.step, self.waiting, self.synced = step, 0, 0

    def write(self, b):
        n = super().write(b)
        self.waiting += n
        if self.waiting >= self.step:
            self.waiting = 0
            self.flush()   # (a full storage raises here, as any write does)
            try:
                getattr(os, 'fdatasync', os.fsync)(self.fileno())
                if hasattr(os, 'posix_fadvise'): os.posix_fadvise(self.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
                self.synced += 1
            except OSError: pass
        return n


def steady_open(real):
    def opened(file, mode='r', *a, **k):
        if mode == 'wb' and isinstance(file, (str, os.PathLike)) and os.path.basename(os.fspath(file)) == LIBRARY: return SteadyWriter(file)
        return real(file, mode, *a, **k)
    return opened


def one_copy(texts, o):
    """o as JSON gave it, each text in it the one kept in texts: equal to o, in the same order"""
    t = type(o)
    if t is str: return texts.setdefault(o, o)
    if t is dict: return {texts.setdefault(k, k): one_copy(texts, v) for k, v in o.items()}
    if t is list: return [one_copy(texts, v) for v in o]
    return o


def sharing_loads(real):
    texts = {}
    def loads(s, *a, **k):
        o = real(s, *a, **k)
        return one_copy(texts, o) if not a and not k and isinstance(s, bytes) and s.startswith(HEAD) else o
    return loads


def run(tool):
    opened, loads = builtins.open, json.loads
    builtins.open, json.loads = steady_open(opened), sharing_loads(loads)
    try: runpy.run_path(str(tool), run_name='__main__')
    finally: builtins.open, json.loads = opened, loads   # (the packer's interpreter goes on to other tools)


if __name__ == '__main__':
    sys.path.insert(0, str(TOOL.parent))
    sys.argv[0] = str(TOOL)
    run(TOOL)
