# Hollow Knight: Silksong – Nintendo Switch 2 Edition (`040013C00E930000`)

> **3decker-NX:** imported from BananaNative `dff7c0c5af22` (MIT; copyright seedds, Swap2-Native contributors, EddizEge), not yet tested here. The profile, its notes below and the results they report are BananaNative's (its upstream nxnative and the contributors named there); nothing in them was run on 3decker-NX's Switch 2 side yet.

Nintendo Switch 2 build 1.0.30000 uses Unity 6000.0.50f1, FMOD, SDK 20.5.14, and NVN2. The Switch 2 build ships the movie library in its SDK module. Unity assets are under `Data/`. The profile records the main and SDK build IDs and the memory layout declared by this build.

## Validation

Upstream reached Moss Grotto on the Mac.

Android test app, 2026-12-10, AYN Thor (Adreno 740, Android 13): Prepare completed from a standalone Switch 2 dump folder, with shaders built on demand. The opening cinematic completed on Qualcomm's system driver and Turnip v27.0.0-R3, with 2,386 pictures delivered on each. FMOD fed the audio output, and a short Moss Grotto playthrough exercised movement on both drivers at about 60 fps.

Open: a diagonal shading seam appears in the title background on the Qualcomm driver. Full ahead-of-time shader preparation remains unchecked.

## Found on this game

- [H.264 initialization carries the parameter sets](../../../docs/reference/movies.md#h264-initialization-carries-the-parameter-sets).
