# Why a window of our own over `tools/pc-prep`

Two ways were compared: adapting [davdxpx/peanuts-native-builder](https://github.com/davdxpx/peanuts-native-builder) (read at `b88844d`, version 1.4.8) and putting
a window over the tools this repository already has. **The second was chosen.** No code was taken from the other project.

| | Adapt peanuts-native-builder | A window over our tools |
|---|---|---|
| Licence | GPL-3.0-only, with an MIT notice for its first parts (NOTICE): it can be adapted, with credit | ours (GPL-3) |
| Technology | Rust, C++ and Qt 6 (QML): another build system and toolchain to keep | Python and Tk, which the packer needs anyway |
| How it prepares | downloads a signed "packer kit" and a kit per game from its own GitHub releases | the tools inside the player's own APK (`prep.ps1`), so the phone takes the pack as its own |
| Switch 2 side | none: it builds Peanuts Native packs | the same script does both sides |
| Phone | its app's control interface and folders; also saves, updates, several devices | the two places our app reads |
| Network | GitHub, for kits and updates | none |
| To change before a first version | the preparation, the kits' server and signing key, the app's name and folders, the texts | a window and a packager |

Its preparation is the part we could not keep, and its window is built around it. What is worth doing as it does later: copies that resume, several games in a
row, and save backups.

`scripts/pack_gui.py` was looked at too. It is a developer's window for the packer of a clone (its options, its environment check), with no `.nup` step, no phone
and English only. The new one reads the packer's progress lines the same way.

## How it is put together

- Nothing that prepares, imports or copies is written again. `make_nup.py` calls `peanuts_build.py`'s functions; step 3 and the pack's copy are `prep.ps1`;
  the game's copy is `push-pack.py --game-only`. Those scripts got small options for it (`-Adb`, `-Dotnet`, `-Translators`, `-RewriteJ`; `--game-only`).
- **No installs**: Python and the .NET runtime go in the package. The .NET SDK is only needed to build the shader translator, so the packager builds it from the
  APKs of the version and `prep.ps1 -Translators` takes it by the digest of its sources. An APK whose sources differ is refused with "different versions".
- **Cancel**: each step's programs run in one Windows job, ended as a whole. Results are written under `.3decker-partial-*`, `.partial-*` (PC), `*.tmp` and
  `*.partial` (phone) and renamed at the end.
- **Space and memory** are checked first. The `.nup`'s size comes from the importer; the preparation's need is an estimate (half the game, 4 to 16 GB, and 3 GB
  the first time). Fewer modules and shaders are done at once on a PC with little free memory.
- **Any path**: `nximport_cli.exe` gets a manifest that makes its paths UTF-8, instead of changes in its code.
