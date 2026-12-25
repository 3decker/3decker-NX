# Pikmin 1

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #94](https://github.com/davdxpx/peanuts-kits/pull/94) (deb09520, by Filip722; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor (Snapdragon 8 Gen 2), Turnip 27.0.0-R2: a new save up to the first sprout, 30 and 60 fps.
>
> - Only the update 1.1.0 (`v65536`) is accepted.
> - It has only been played with a Turnip driver; its author advises the fixed 30 fps for a steadier pace.
> - 3DECKER-NX: `baseline` 4 instead of the author's 3, for the surface caps Super Mario Galaxy needs: a player's Pikmin 1 closed at the start on that check (report #1136). Not run on a phone yet.

## Status

A new save reached The Impact Site. Olimar walked past the ship and the pellet flowers, activated the Red Onion and watched the first sprout grow.

The walking scene ran at both fixed caps. The guest logged 900 presents in 30 s at 30 fps (33.34 ms median and 41.45 ms maximum) and 1,801 in 30 s at 60 fps (16.67 ms median and 18.75 ms maximum). The opening movie stayed at 30 fps.

## Tested on

AYN Thor (Snapdragon 8 Gen 2, Adreno 740, 12 GB, Android 13), Turnip 27.0.0-R2.

A short delay in Android's audio timer can silence 100 cycles of queued sound. The workaround keeps Hagi's deadline correction and starts full recovery after eight periods (19.98 ms) or on a zero-period request. Both sites check the exact build and original bytes. The mixer still checks for missing samples.

## Builds

1.1.0 (v65536), main `3a8e744d8f65cdeadaa1ca6782c4a12d` over the base game. Hagi generates SPIR-V at run time, so there is no NVN shader archive or NVN pipeline key list. The 39-bit layout and the 2.75 GiB heap region accommodate the game's 2.64 GiB heap request.

The Android choices are Game owned, 30 and 60 fps. The frame-rate rows use [Hazerou's timing reference](https://github.com/ChanseyIsTheBest/NX-60FPS-RES-GFX-Cheats/tree/main/titles/0100AA80194B0000) for this build.

## Open

Game owned varied on the walking route. The display averaged 34.78 fps with a 33.35 ms median and a 50.03 ms maximum. Use the fixed 30 fps option for steadier pacing. Other builds, later areas and the Qualcomm system driver have not been tested.
