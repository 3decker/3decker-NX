# NeverAwake

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #640](https://github.com/davdxpx/peanuts-kits/pull/640) (502918c1, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). **Nobody says they ran the game with it, on any device:** its author has not run it on a device yet.
>
> - Only the update 1.2.2 (`v196608`) is accepted.

Draft kit for Nintendo Switch display version 1.2.2 (update `v196608`).
The game uses Unity 2021.3.5f1 (IL2CPP), Nintendo SDK 14.3.1, and the NintendoSDK_movie module.

On the Mac, the targeted scan read 400 of 3,512 RomFS files and reproduced the full shader tables byte for byte. The Android packer rewrote `main`, `sdk`, and `subsdk0`. It translated all 8,325 shaders, and all 9,258 modules in the packed library passed SPIR-V validation for Vulkan 1.3.

Boot, gameplay, depth mode, and frame pacing are pending device verification.
