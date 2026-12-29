# 3decker-NX for Windows

A window to prepare your own games on the PC and send them to the phone, without commands:

1. **Choose your game**: the file you own (`.nsp`, `.xci`, `.nsz`, `.xcz` or `.nup`), and its update and DLC.
2. **Create the .nup file**: one file with all of them. It needs the `prod.keys` of your own console.
3. **Prepare it** on the PC, with the tools of the 3decker-NX APK your phone has (or taken from the phone by USB).
4. **Send it to the phone** by USB.

Unpack the whole `.zip` into a folder and double-click `3decker-NX PC.exe`. Nothing has to be installed. Windows 10 (1903) or 11, 64-bit.

## Good to know

- Your game files are only read. What the program makes goes to a `3decker-pc` folder on the game's drive (**Change…** picks another).
- A game prepared another day is remembered (its `.nup`, its pack and its APK, in `%LOCALAPPDATA%\3decker-NX-PC\settings.json`): choose its `.nup` in step 1 and send it.
- A cancelled step leaves nothing that looks finished. A file already in the folder, or on the phone, is not replaced by a new `.nup`.
- **Your keys stay on your PC**: only the importer reads the file you choose. The program does not copy it, send it, write it in a log or remember where it is.
- **Internet: none.** The program only talks to `adb` on the PC itself (127.0.0.1) and, through it, to the phone on the cable.
- On the phone it writes only in the app's own games folder (`3decker-NX/Games/Switch`) and in the app's packs folder (`Android/data/<app>/files/packs`,
  or `files/s2/packs` for a Switch 2 game). It needs USB debugging, not root.
  There it changes the permissions of its own copy only (and of the packs folder when it made it), so that the app can read it, and checks that before the old pack goes.
- When a copy stops it says why: the connection, the space, a permission, or something old that cannot be removed. What it cannot delete of an old pack is put aside
  as `<title ID>.<1-9>.replaced`, never stops a copy, and goes with the app's Settings › Library › Storage.
- The program and the app must be of the same version: it carries the shader translators of that version's APKs.
- Games whose shaders are Oodle-compressed, or made by the game itself while it runs, get their code prepared here and their shaders on the phone; the program offers it.
- Never share a `.nup` or a prepared game: they are made from your own copy.

## Files

| File | What it is |
|---|---|
| `window.pyw` | the window |
| `steps.py` | the steps, each one of the project's scripts run as a program, with its errors, progress and cancel |
| `make_nup.py` | step 2, over `peanuts/scripts/peanuts_build.py` |
| `lang/*.tsv` | the texts. **A new language is a new file**: copy `en.tsv`, translate the right column, keep every `{name}` |
| `launcher.c`, `utf8.manifest`, `make_package.py` | the `.exe` and the folder a player gets |
| `tests/` | stand-ins: a made-up game, a made-up phone. `peanuts/tests/test_pc_app.py` runs the steps with them |

From a clone, `window.pyw` runs with Python 3.14 once `NX_PC_RUNTIME` names the `runtime` folder of a package (or with what `tools/pc-prep` needs installed,
and `NX_IMPORTER` naming `nximport_cli.exe`).

## Making the package

`make_package.py` (its header has the arguments) puts the folder together from programs given to it. It downloads nothing itself, but `dotnet build` fetches the
translator's NuGet packages the first time. What goes in from others, each with its licence in the package's `licenses` folder:

| Program | Licence |
|---|---|
| Python 3.14 with Tcl/Tk (python.org) | PSF License 2; Tcl/Tk's BSD-style licence |
| Capstone 5, lz4 (Python packages) | BSD-3-Clause |
| .NET 10 runtime | MIT, with Microsoft's third-party notices |
| Shader translator: Ryujinx's shader code, Spv.Generator and its NuGet packages | MIT and others (`Ryujinx.txt`) |
| `spirv-val` (SPIRV-Tools) | Apache-2.0 |
| `adb` with its two USB libraries (Android platform-tools) | Apache-2.0 and the notices in `adb.txt` |
| zlib, inside `nximport_cli.exe` | zlib |
| zstd's decoder, inside `nximport_cli.exe` and `libzbicdec.dll` (`dm/third_party/zstd-zbic`) | BSD-3-Clause |
| `libwinpthread` and the C runtime (MinGW-w64), inside `nximport_cli.exe` and the launcher | MIT/BSD, ZPL-2.1 |

PyPI's `zbic` package is GPL-2.0 only, which does not go with this project's GPL-3.0: it is left out, and the project's own decoder does its work.
