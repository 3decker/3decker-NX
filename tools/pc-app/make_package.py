#!/usr/bin/env python3
# Puts 3decker-NX for Windows together in one folder that runs by double click on a PC with nothing installed (and a .zip of it with --zip). It downloads nothing: every
# program that goes in is given here, and is listed with its licence in the package's licenses folder and in README.md.
#   make_package.py --out <new folder> --apk <3decker-nx.apk> [--apk <mali apk>] --zlib <zlib source folder> --spirv-val <spirv-val.exe> --adb <platform-tools folder>
#                   [--dotnet "C:\Program Files\dotnet"] [--cmake <cmake.exe>] [--zip]
#   --apk     the APKs of the version this program is for: their translators are built here (the .NET 10 SDK), so a player's PC needs only the .NET runtime in the package
#   --zlib    zlib's own sources (zlib.net), for the importer
# Run it with the Python 3.14 (python.org, 64-bit) that goes into the package; it needs capstone and lz4 installed, and MinGW-w64 (gcc, windres, ar, make) and sh (Git for Windows) on PATH.
import argparse, importlib.metadata, os, shutil, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FILES = ['tools/pc-prep', 'tools/pc-app', 'peanuts/scripts/peanuts_build.py', 'peanuts/scripts/push-pack.py', 'LICENSE', 'NOTICE']
PACKAGES = ('capstone', 'lz4')   # what the packer's rewriter and shader split import (android/environment.yml); PyPI's zbic is GPL-2.0 only and stays out: zbic() below
LEAVE = shutil.ignore_patterns('__pycache__', '*.pyc', 'tests', 'devcheck', 'make_package.py', 'launcher.c', 'utf8.manifest', 'DESIGN.md')
PY_LEAVE = shutil.ignore_patterns('__pycache__', 'site-packages', 'test', 'tests', 'idlelib', 'turtledemo', 'ensurepip', 'pydoc_data', 'tkinter.test', '*.pdb', '_test*.pyd', 'demos', 'tzdata')


def run(*cmd, **k):
    print('+', subprocess.list2cmdline([str(c) for c in cmd]), flush=True)
    return subprocess.run([str(c) for c in cmd], check=True, **k)


def ico(png, out):   # an .ico that holds one PNG (Windows 10 and 11 read it)
    b = Path(png).read_bytes(); w, h = struct.unpack('>II', b[16:24])
    if w > 256 or h > 256:
        from io import BytesIO
        from PIL import Image
        s = BytesIO(); Image.open(png).convert('RGBA').resize((256, 256), Image.LANCZOS).save(s, 'PNG'); b, w, h = s.getvalue(), 256, 256
    Path(out).write_bytes(struct.pack('<HHHBBBBHHII', 0, 1, 1, w % 256, h % 256, 0, 0, 1, 32, len(b), 22) + b)


def importer(a, tmp):
    """nximport_cli.exe by its own CMake file, with a manifest that makes its paths UTF-8 (a player's folder may have any letter)"""
    z = tmp / 'zlib'; z.mkdir()
    for f in ('adler32', 'crc32', 'inflate', 'inffast', 'inftrees', 'zutil'): run('gcc', '-O2', '-c', a.zlib / f'{f}.c', '-o', z / f'{f}.o')
    run('ar', 'rcs', z / 'libz.a', *sorted(z.glob('*.o')))
    shutil.copy2(HERE / 'utf8.manifest', tmp); (tmp / 'utf8.rc').write_text('1 24 "utf8.manifest"\n')
    run('windres', 'utf8.rc', 'utf8.o', cwd=tmp)
    run(a.cmake, '-G', 'MinGW Makefiles', '-S', REPO / 'dm/peanuts/import', '-B', tmp / 'imp', '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_C_COMPILER=gcc', f'-DZLIB_LIBRARY={(z / "libz.a").as_posix()}',
        f'-DZLIB_INCLUDE_DIR={a.zlib.as_posix()}', f'-DCMAKE_EXE_LINKER_FLAGS={(tmp / "utf8.o").as_posix()}')
    run(a.cmake, '--build', tmp / 'imp', '--target', 'nximport_cli', '-j', '4')
    return tmp / 'imp/nximport_cli.exe'


def zbic(out):
    """libzbicdec.dll, the project's own decoder (dm/third_party/zstd-zbic, BSD and MIT), which dm/tools/nso.py loads by DM_ZBIC_LIB (steps.py sets it)"""
    run('sh', (REPO / 'dm/third_party/zstd-zbic/build.sh').as_posix(), out.as_posix(), 'gcc', '-static', '-s')


def translators(a, tmp, to):
    sys.path.insert(0, str(REPO / 'tools/pc-prep'))
    import json
    tools = REPO / 'tools/pc-prep'
    for i, apk in enumerate(a.apk):
        r = run(sys.executable, tools / 'pc_tools.py', 'apk', apk, tmp / f'apk{i}', stdout=subprocess.PIPE, text=True, encoding='utf-8')
        for side, f in json.loads(r.stdout.strip().splitlines()[-1])['sides'].items():
            s = run(sys.executable, tools / 'pc_tools.py', 'setup', f['tools'], f['lib'], tools / 'ryujinx-extra', stdout=subprocess.PIPE, text=True, encoding='utf-8')
            tree = json.loads(s.stdout.strip().splitlines()[-1])['tree']
            print(f'{apk.name} {f["VERSION_NAME"]} {side}: translator {tree}')
            if not (to / tree).exists():
                shutil.copytree(Path(f['tools']) / 'dm/gfx/tools/dmsh_xlate_bin', to / tree, ignore=lambda d, n: [x for x in n if x.endswith(('.pdb', '.nupkg')) or (Path(d, x).is_dir())])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, required=True); ap.add_argument('--apk', type=Path, action='append', required=True)
    ap.add_argument('--zlib', type=Path, required=True); ap.add_argument('--spirv-val', type=Path, required=True); ap.add_argument('--adb', type=Path, required=True)
    ap.add_argument('--dotnet', type=Path, default=Path(r'C:\Program Files\dotnet')); ap.add_argument('--cmake', type=Path, default=Path(shutil.which('cmake') or 'cmake'))
    ap.add_argument('--zip', action='store_true')
    a = ap.parse_args()
    out = a.out.resolve(); a.zlib = a.zlib.resolve()
    if out.exists(): sys.exit(f'[RED] {out} is there already: give a new folder')
    if sys.version_info[:2] != (3, 14): sys.exit('[RED] run this with Python 3.14')
    files, rt, lic = out / 'files', out / 'runtime', out / 'licenses'
    for d in (files, rt / 'bin', rt / 'translators', lic): d.mkdir(parents=True)
    for f in FILES:
        s, t = REPO / f, files / f; t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(s, t, ignore=LEAVE) if s.is_dir() else shutil.copy2(s, t)
    with tempfile.TemporaryDirectory(prefix='pkg-', dir=out.parent) as d:
        tmp = Path(d)
        shutil.copy2(importer(a, tmp), rt / 'bin'); zbic(rt / 'bin/libzbicdec.dll')
        translators(a, tmp, rt / 'translators')
        ico(REPO / 'branding/3decker-nx-icon.png', tmp / 'app.ico'); (tmp / 'app.rc').write_text('1 ICON "app.ico"\n')
        run('windres', 'app.rc', 'app.o', cwd=tmp)
        run('gcc', '-O2', '-Wall', '-municode', '-mwindows', '-static', HERE / 'launcher.c', tmp / 'app.o', '-o', out / '3decker-NX PC.exe')
    # Python (PSF licence), its Tk, and the packer's three packages
    base = Path(sys.base_prefix); py = rt / 'python'; py.mkdir()
    for f in ('python.exe', 'pythonw.exe', 'python3.dll', 'python314.dll', 'vcruntime140.dll', 'vcruntime140_1.dll'): shutil.copy2(base / f, py)
    for f in ('DLLs', 'Lib', 'tcl'): shutil.copytree(base / f, py / f, ignore=PY_LEAVE)
    shutil.copy2(base / 'LICENSE.txt', lic / 'Python.txt'); shutil.copy2(HERE / 'tcl-tk-license.txt', lic / 'Tcl-Tk.txt')
    site = py / 'Lib/site-packages'; site.mkdir(exist_ok=True)
    for name in PACKAGES:
        dist = importlib.metadata.distribution(name)
        for f in dist.files or []:
            if '..' in f.parts or '__pycache__' in f.parts: continue
            t = site / f; t.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(dist.locate_file(f), t)
            if 'licen' in f.name.lower(): shutil.copy2(dist.locate_file(f), lic / f'{name}-{f.name}')
    # the .NET 10 runtime (MIT)
    newest = max((a.dotnet / 'shared/Microsoft.NETCore.App').glob('10.*'), key=lambda p: tuple(int(x) for x in p.name.split('-')[0].split('.')))
    fxr = max((a.dotnet / 'host/fxr').glob('10.*'), key=lambda p: tuple(int(x) for x in p.name.split('-')[0].split('.')))
    dn = rt / 'dotnet'; dn.mkdir(); shutil.copy2(a.dotnet / 'dotnet.exe', dn)
    shutil.copytree(newest, dn / 'shared/Microsoft.NETCore.App' / newest.name); shutil.copytree(fxr, dn / 'host/fxr' / fxr.name)
    shutil.copy2(a.dotnet / 'LICENSE.txt', lic / 'dotnet.txt'); shutil.copy2(a.dotnet / 'ThirdPartyNotices.txt', lic / 'dotnet-third-party.txt')
    shutil.copy2(a.spirv_val, rt / 'bin/spirv-val.exe')
    for f in ('adb.exe', 'AdbWinApi.dll', 'AdbWinUsbApi.dll'): shutil.copy2(a.adb / f, rt / 'bin')
    shutil.copy2(a.adb / 'NOTICE.txt', lic / 'adb.txt'); shutil.copy2(a.zlib / 'LICENSE', lic / 'zlib.txt')
    shutil.copy2(REPO / 'dm/third_party/zstd-zbic/LICENSE', lic / 'zstd.txt')
    tool = Path(shutil.which('gcc')).parents[1] / 'LICENSE.TXT'   # the compiler's runtime parts are in the programs built here
    if tool.is_file(): shutil.copy2(tool, lic / 'llvm-mingw.txt')
    shutil.copy2(REPO / 'LICENSE', lic / '3decker-NX-GPL-3.0.txt'); shutil.copy2(REPO / 'tools/pc-prep/ryujinx-extra/LICENSE.txt', lic / 'Ryujinx.txt')
    apache = next((p for p in (a.spirv_val.parent / 'LICENSE', a.spirv_val.parents[1] / 'LICENSE') if p.is_file()), None)
    if apache: shutil.copy2(apache, lic / 'SPIRV-Tools.txt')
    else: (lic / 'SPIRV-Tools.txt').write_text('spirv-val.exe: SPIRV-Tools, Copyright The Khronos Group Inc. and contributors, Apache License 2.0 (its text is in adb.txt here).\n')
    n = sum(f.stat().st_size for f in out.rglob('*') if f.is_file())
    print(f'{out}: {n / 1048576:.0f} MB')
    if a.zip:
        z = out.with_name(out.name + '.zip')
        with zipfile.ZipFile(z, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as f:
            for p in sorted(out.rglob('*')):
                if p.is_file(): f.write(p, Path(out.name) / p.relative_to(out))
        print(f'{z}: {z.stat().st_size / 1048576:.0f} MB')


if __name__ == '__main__': main()
