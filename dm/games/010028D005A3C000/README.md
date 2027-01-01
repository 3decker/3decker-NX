# The Elder Scrolls V: Skyrim (Japanese release) (`010028D005A3C000`)

> **3decker-NX:** same program as the edition we support; not tried. It is the [profile of `01000A10041EA000`](../01000A10041EA000/README.md) (The Elder Scrolls V: Skyrim) under this edition's own title ID, not yet tested in 3decker-NX (sin probar). Nobody has run this edition with it, on any device.
>
> - This version is accepted: 1.1.404.0 (`v393216`).
> - Who made the profile, and its licence, are in that page and in [NOTICE](../../../NOTICE).

## When this edition is different

- Another `main`, `sdk` or `subsdk`: Prepare stops, and Details names the module and both build IDs.
- Other files: no shader table is shipped. Prepare reads every file of the game, so finding the shaders takes longer, and builds the ones it finds; it stops when it finds none.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `v393216` | `main` | `0c0cac3fcf0f0beb9dcf79cb68e30739` |
| `v393216` | `sdk` | `2aef2cffb104ee7c9e212fd2f4c731e9` |
