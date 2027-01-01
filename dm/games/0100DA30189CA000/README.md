# NeverAwake

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #640](https://github.com/davdxpx/peanuts-kits/pull/640) (502918c1, by marcinsz89; GPL-3.0-only). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **No run by its author is known:** its author has not run it on a device yet.
>
> - Only the update 1.2.2 (`v196608`) is accepted.

Draft kit for Nintendo Switch display version 1.2.2 (update `v196608`).
The game uses Unity 2021.3.5f1 (IL2CPP), Nintendo SDK 14.3.1, and the NintendoSDK_movie module.

On the Mac, the targeted scan read 400 of 3,512 RomFS files and reproduced the full shader tables byte for byte. The Android packer rewrote `main`, `sdk`, and `subsdk0`. It translated all 8,325 shaders, and all 9,258 modules in the packed library passed SPIR-V validation for Vulkan 1.3.

Boot, gameplay, depth mode, and frame pacing are pending device verification.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.1.3. The longest run is of 6 minutes. #7626.
- No report of a problem.
