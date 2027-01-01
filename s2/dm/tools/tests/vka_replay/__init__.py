"""Compile the renderer with its own headers and run each scenario in a fresh process."""
import atexit
from functools import lru_cache
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
DM = HERE.parents[2]
VKA = DM / "gfx/vk_android"


@lru_cache(None)
def _build_dir():
    work = tempfile.TemporaryDirectory()
    atexit.register(work.cleanup)
    out = Path(work.name)
    subprocess.run([sys.executable, "-B", DM / "games/game.py", "generic-header",
                    DM.parent / "android/host/generic", out / "game_profile.h"], check=True)
    # The host's platform header requires Bionic or Mach. Only portable memory
    # and timing declarations are needed by the replay on a host test machine.
    (out / "platform.json").write_text(json.dumps({
        "version": 0, "roots": [{"type": "file", "name": str(DM / "host/plat" / header),
                                 "external-contents": str(HERE / "platform.h")}
                                for header in ("plat.h", "plat_load.h")]}))
    return out


_failed = {}


def _compile(name, sources):
    # lru_cache keeps no exception: without this every scenario of a program that does not compile compiles it again
    if (name, sources) in _failed:
        raise RuntimeError(f"{name} did not compile (see the first failure)") from _failed[name, sources]
    try:
        return _program(name, sources)
    except subprocess.CalledProcessError as e:
        _failed[name, sources] = e
        raise


@lru_cache(None)
def _program(name, sources):
    out = _build_dir()
    exe = out / name
    subprocess.run([
        "clang", "-std=gnu11", "-O1", "-Werror", "-fsanitize=address,undefined",
        "-fno-sanitize-recover=all", "-fno-sanitize=nonnull-attribute", "-ffunction-sections", "-fdata-sections", "-pthread",
        "-Wl,-dead_strip" if sys.platform == "darwin" else "-Wl,--gc-sections",
        "-D__ANDROID__=1", "-DDM_GENERIC_HOST=1", "-D_GNU_SOURCE", "-ivfsoverlay", out / "platform.json",
        "-I", DM.parent / "android/host/generic", "-I", HERE, "-I", out,
        "-I", VKA, "-I", DM / "gfx/nvn", "-I", DM / "gfx/nvn/include",
        "-I", DM / "third_party/vulkan-headers/include", "-I", DM / "host",
        HERE / (name + ".c"), VKA / "vka_ctl.c", *sources, "-lm", "-o", exe,
    ], check=True)
    return exe


def run_replay(name, *args, sources=()):
    # A developer's live renderer switches must not select another test path.
    env = {k: v for k, v in os.environ.items() if not k.startswith("DM_")}
    env["ASAN_OPTIONS"] = "detect_leaks=0"  # 3DECKER-NX: the fixtures end without freeing the renderer's caches
    subprocess.run([_compile(name, tuple(sources)), *args], check=True, env=env)


def run_texture(*args):
    run_replay("texture", *args, sources=(
        HERE / "sample_draw.c", VKA / "vka_imgmem.c",
        DM / "gfx/nvn/nvn_tex.c", DM / "gfx/tex/nvn_deswizzle.c",
    ))
