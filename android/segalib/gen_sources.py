#!/usr/bin/env python3
"""3DECKER-NX: the C files BlastEm's Makefile makes while it builds, made here without make or sed (build_sega.ps1 runs this before ndk-build).

gen_sources.py <blastem checkout> <output folder>
The processor cores (m68k, z80, sh2, upd78k2) come from their .cpu descriptions by BlastEm's own cpu_dsl.py, with the Makefile's dispatch for each but the Z80 (CORES); rom.db and
systems.cfg become C strings. A core's header is written by cpu_dsl.py into the checkout itself, beside its .cpu, where the sources include it from.
"""
import pathlib
import subprocess
import sys

# The Makefile's default for the Z80 is "goto": one function of 113,000 lines, which the NDK's clang 19 selects ARM instructions for during 22 minutes at -O2
# (at -O1 it had not finished after 100 seconds; for x86 it is quick). "call", small functions as the 68000's and what the Makefile itself takes for WebAssembly, compiles in 7 seconds; on a PC the games gave the
# same pictures and sound at the same speed
CORES = {"m68k": "call", "z80": "call", "sh2": "call", "upd78k2": "call"}


def text_as_c(src: pathlib.Path, dst: pathlib.Path) -> None:
    """The Makefile's sed for %.db.c and %.cfg.c: one string literal a line, the variable named after the file"""
    lines = src.read_text(encoding="utf-8").splitlines()
    body = "\n".join('"%s\\n"' % line.replace('"', '\\"') for line in lines)
    dst.write_text("const char %s_data[] = %s;\n" % (src.name.replace(".", "_"), body), encoding="utf-8", newline="\n")


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for name, dispatch in CORES.items():
        dst = out / (name + ".c")
        if dst.is_file() and dst.stat().st_mtime > max((src / (name + ".cpu")).stat().st_mtime, pathlib.Path(__file__).stat().st_mtime) and (src / (name + ".h")).is_file():
            continue
        done = subprocess.run([sys.executable, "-X", "utf8", "cpu_dsl.py", "-d", dispatch, name + ".cpu"], cwd=src, stdout=subprocess.PIPE, check=False)
        if done.returncode or not done.stdout:
            print("cpu_dsl.py failed for " + name, file=sys.stderr)
            return 1
        dst.write_bytes(done.stdout.replace(b"\r\n", b"\n"))
        print("%s: %d bytes" % (dst.name, dst.stat().st_size))
    text_as_c(src / "rom.db", out / "rom.db.c")
    text_as_c(src / "systems.cfg", out / "systems.cfg.c")
    return 0


if __name__ == "__main__":
    sys.exit(main())
