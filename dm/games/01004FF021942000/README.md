# EA SPORTS FC 26 (`01004FF021942000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01004FF021942000) (b69bc8a6, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: an offline Kick Off match to 21:46 on the match clock.
>
> - Only the update 1.8b.4f9e (`v1835008`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Update 1.8b.4f9e (`v1835008`), Frostbite 2024.1.2, Nintendo SDK 19.3.3, and NVN. The host loads `main`, `sdk`, and `Engine.Render.Core2.PlatformNvn.nro`, which the NSP script collects from the RomFS. The host mounted the supplied add-on at index 2.

## Memory

The NPDM declares 6 MiB of system resource. The boot asks for a 1.24 GiB heap. The existing SDK-wide address-region rule shrinks the node area for compact layouts. The match on the Mac's full-size alias layout, with that rule enabled for measurement, reached +4.01 GiB. The profile reserves 4.5 GiB of alias space for headroom and retains the measured 1.25 GiB heap region. A headless Mac boot with that layout and pipeline archive writes disabled passed 300 frames without red lines. The 6.25 GiB guest block exceeds the ordinary iOS reservation limit. Compact-layout match play and the iOS reservation remain unverified. [The SDK's address-region node area](../../../peanuts-docs/reference/memory.md#the-sdks-address-region-node-area)

## Graphics

The shared Frostbite reader extracts `CompiledBytecode` resources from the `Data` and `Patch` superbundles and decodes them with the game's Oodle decoder. Eight shader keys missing from a diagnostic boot matched the packaged shaders after excluding the GLSLC compile metadata at `0x7d0+0x18`. The renderer shares control sections across those metadata variants. Applying the same range when splitting and at runtime reduced the map from 11,240 to 9,710 keys. All 9,710 Mac shader libraries built, and the pipeline prebuild reported zero failures. The game sets the NVN near plane to zero, which the profile also selects for prebuild. [Frostbite superbundles](../../../peanuts-docs/reference/shaders.md#compiledbytecode-resources-in-frostbite-superbundles) · [Shared control sections](../../../peanuts-docs/reference/shaders.md#control-sections-shared-among-shaders-that-differ-only-in-their-compile-information)

## The second blend colour, and hands that are missing (3decker-NX)

Players see hands, arms or legs missing in cutscenes and replays, on every GPU driver. The cause is not found.

- **Measured:** the log of #6673 names four pixel shaders that blend with their colour output 1 and have no module for it, so the second colour reads as zero: `4fde7adbbeacbdb0`, `067eb6aa35ae6835`, `644e04d5c27b13be` and `a0b001cd5fc044dd`. In [EA SPORTS FC 27](../0100C49025D3E000/README.md) the skin of the manager's 3D head was black for that reason. Which parts of the picture the four draw here is not known.
- **Option:** `DM_VK_DUAL_MAKE` (**Blending fix**, live, off by default) makes the module while the game runs, as in FC 25 and FC 27. Nothing to prepare again. Never on Qualcomm's driver before 512.800.
- **Ruled out by reading:** the error ibuhs/FC27iOS corrected for FC 27's hands (a handle's row taken for the handle) is not in this app's translator.
- **Also in #6673:** about 20 pixel shaders are not in that pack's library, two of them in `pso_manifest.tsv` (`cc6c6bfabec8ffe6`, `f72ff940bf68542a`). Their draws are left out. Why that pack lacks them is not known.

To check on a phone: the same cutscene with the option on and off.

## Frame rate

<!-- 3DECKER-NX --> **In this app it starts at 30, as on the console; 60 is a choice of the player.** nxnative's profile defaults to 60 FPS through the shared Frostbite timing path. The host discovers `SimulationTimeSettings` and the frame regulator from Frostbite's reflected names and code structure. The engine's interval readback remains native, and the host presents at the engine target it can apply. `DM_FPS_TARGET=0` restores native 30 FPS pacing. [Frostbite's simulation rate](../../../peanuts-docs/reference/frame-rate.md#frostbites-simulation-rate-found-by-name) <!-- 3DECKER-NX --> **Here:** until 2.1.8 this app's locator did not look for the frame regulator, so the game kept its own 30 fps with 60 chosen, at the right speed. It now has nxnative's code for it; not run on a phone. To check: an offline match must show about 60 fps, and with six-minute halves the match clock must go 1:15 in ten seconds, as at 30.

In 15-second samples of Atlanta United vs. Orlando City at Mercedes-Benz Stadium on an Apple M6 Mac mini (macOS 27.2.1, 1920 × 1080 game render, 2560 × 1440 drawable), the stock port submitted 30.0 FPS and displayed 27.7 FPS. With the new profile default, it submitted 59.3 FPS and displayed 58.5 FPS. Median submission interval went from 33.27 ms to 16.68 ms. The 60 FPS match clock advanced from 1:31 to 2:19 in 6.44 real seconds, consistent with the six-minute half, and the player confirmed the speed felt right. Both runs used the same development shader chain. The stock override also restored 30.0 submitted FPS in the title menu.

## Mac testing

On 2026-12-08, the Mac development build (Xcode 27.2) reached the title and an offline Kick Off match with the Metal HUD. Play reached 21:46 on the match clock between Atlanta United and Orlando City with zero red lines or crashes. The audio device recorded underruns, including 338 ms of padding during one 2,000-callback batch. A full match, the add-on's content, and iOS hardware remain unverified. Final Mac app and iOS IPA packaging were skipped.

## 3decker-NX: missing characters or objects, cause not known

- **Reports #7506 (2.1.3) and #8359 (2.1.7):** the same complaint on the same phone model and driver (Adreno 735). #8359 has no failed pipeline and brings no shader lines, so it does not say what is missing. The Blending option is off and untested, and nothing ties it to this. A screenshot and a log of that moment are needed.
