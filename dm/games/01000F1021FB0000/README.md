# DRAGON QUEST MONSTERS: The Withered World (`01000F1021FB0000`)

> **3decker-NX:** imported with the Polar profiles. **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

Square Enix, Unreal Engine 5 (Unreal project `Blossom`, one pak `Blossom/Content/Paks/pakchunk0-Switch.pak`, IoStore `.utoc` / `.ucas` beside it), Nintendo SDK 21, NVN. Base update 1.0.1 (package `v65536`, NACP version `1.0.1`). The host loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

**Provisional profile**, added read-only from the game's own `.nup` (nothing extracted; `dm/tools/nup.py`, `dm/games/profile_guess.py`, in-place reads). **Bring-up is still open** — no Mac, iPhone or Android run; shader tables not built.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 10 reports of 4 or 5 stars from 4 device models** (Adreno 740, Adreno 830, Adreno 840), app 1.6.0 to 2.1.0. The longest run is of 49 minutes. The last 8: #231, #325, #334, #626, #1387, #4603, #6097, #6348.
- **Problems: 3 reports**: 1 that it closed or got stuck, 2 that it could not be prepared. 1 device model sent only problems.

## Identity

- Title ID / program ID `01000F1021FB0000` (NACP and NPDM `ACI0`), one `base` package, no updates or add-ons.
- NACP title `DRAGON QUEST MONSTERS: The Withered World`, publisher `SQUARE ENIX`, version `1.0.1`.
- `build v65536 1.0.1` keyed by NSO build ID (offset `0x40`, first 0x10 bytes): `main=0ab1f8e1adfa54161a7e80b8c69feabb`, `subsdk0=fc537f0b21c880e89d6f247d22a150ca`, `sdk=148394139d9d26ca8afd5c9ba5d30601`. (`rtld=415a5d63f413f391ce8b16d9d8a3f6fb`, not a listed module.)
- `nvnBootstrapLoader` (NVN); ExeFS `main`, `main.npdm`, `rtld`, `sdk`, `subsdk0`. Re-check build IDs on a new game version.

## Memory

- NPDM declares **20 MB of system resource** (`sys_resource 0x1400000`, `IsVirtualAddressMemoryEnabled` true).
- `main` has **36.8 MB bss** (`far` patch area). Initial keys **provisional**, from `dm/games/profile_guess.py` (Unreal): `mem_reserve 0x1028000000`, `mem_alias 0x1000000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`. Refine on a real boot; no profile key from a run yet.

## Files and shaders

- RomFS root `Blossom`, `Engine`, `Blossom/Content/Paks/pakchunk0-Switch.pak` + `.utoc` / `.ucas`, `__rom`, `__chunks`, manifests; `romfs_marker Blossom/Content/Paks/pakchunk0-Switch.pak`.
- Unreal shader code archives `*.ushaderbytecode` inside the pak. `dm/gfx/tools/shader_split.py`, reading the `.nup` in place, **stops**: the IoStore `.utoc` container is encrypted (`uepak.py`), and Unreal shader archives need decoded `*.ushaderbytecode` (`DM_UE_SHADERS` decoded on the Mac host, or `DM_UE_DECODE` with `DM_OODLE_OOZ` + a working key; `dm/third_party/ooz`). **No `shader_map.tsv` / `shader_facts.tsv` / `shader_pairs.tsv` / `pso_pairs.tsv` yet.**
- `shader_groups ShaderArchive-Global-=global ShaderArchive-=game` **provisional** (from `profile_guess.py`); confirm when `shader_split.py` runs. `pso_manifest.tsv` / `bf_want.tsv` empty; Android shader library and PSO prewarm not built.
- Not in `readiness.tsv` / Android `nxGames` (no Android shader library, no measured run).

## Found on this game

No recorded findings yet.
