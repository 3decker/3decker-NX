# Life is Strange: Double Exposure (Asian release) (`0100DF301FA3C000`)

> **3decker-NX:** same program as the edition we support; not tried. It is the [profile of `0100B2301F4A8000`](../0100B2301F4A8000/README.md) (Life is Strange: Double Exposure) under this edition's own title ID, not yet tested in 3decker-NX (sin probar). Nobody has run this edition with it, on any device.
>
> - This version is accepted: 1.0.3 (`v196608`).
> - Who made the profile, and its licence, are in that page and in [NOTICE](../../../NOTICE).
> - Known of the edition we support, and to be expected here: one crash while starting.

## When this edition is different

- Another `main`, `sdk` or `subsdk`: Prepare stops, and Details names the module and both build IDs.
- Other files: no shader table is shipped. Prepare reads every file of the game, so finding the shaders takes longer, and builds the ones it finds; it stops when it finds none.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `v196608` | `main` | `bbea8745a78937506089cc5157e8b95b` |
| `v196608` | `subsdk0` | `ca1378cdd05a63438ef12ee7fbd5ca9c` |
| `v196608` | `sdk` | `f118ae1c2e7728471aaf1a0d58484968` |
