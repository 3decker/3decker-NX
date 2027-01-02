# Prodeus (`0100C3A017834000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #645](https://github.com/davdxpx/peanuts-kits/pull/645) (5c036cfb, by marcinsz89; GPL-3.0-only). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **No run by its author is known:** its author has not run it on a device yet.
>
> - Only the update 1.0.0.9 (`v196608`) is accepted.

Build kit for **Prodeus** (Switch update `v196608`, NACP display version `1.0.0.9`, publisher Humble Bundle, Inc.).

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.1.3. The longest run is of 8 minutes. #7647.
- No report of a problem.

## Build details

- **Engine / SDK:** Unity `2020.3.27f1` (IL2CPP) with FMOD, Addressables, and `NintendoSDK_movie` (`subsdk0`), Nintendo SDK `13_3_5`
- **Modules:** `main` (`33dafa23579cd575d21d02628ff5862b`), `subsdk0` (`d0f13015e5badf2243d60a2bc9b978dd`), `sdk` (`3644a6760469451cabc99f00c540acc2`)
- **Memory layout:** 39-bit address space, `sys_resource = 0x1000000` (16 MiB), `mem_reserve = 0x140000000`, `mem_alias = 0x118000000`, `mem_stack = 0x10000000`, `app_pool = 0xCD500000`, `mem_used = 0x6400000` (100 MiB, computed via `profile_guess.mem_used()` from rewritten modules: `main` 72.59 MiB, `subsdk0` 7.08 MiB, `sdk` 14.31 MiB)
- **Shaders:** 2,457 shaders (56 compute, 1 geometry, 1,202 pixel, 1,198 vertex; 2,446 from `Data/` across 9 asset files, 11 from `main`; 1,198 variation pairs, 56 compute rows); full and targeted (`DM_SPLIT_TARGETED=1`) splits match byte-for-byte across all 5 TSVs.

## Status

- **Host verification:** `main`, `subsdk0`, and `sdk` rewrite cleanly (5/5 `AddressRegionManager` / `AllocateAddressRegion` cuts matched in `sdk.cuts.tsv`), and all 2,457 shaders (2,554 SPIR-V modules) translate and pass `spirv-val --target-env vulkan1.3`.
- **On-device verification:** Pending first boot and gameplay testing in Devnuts.
