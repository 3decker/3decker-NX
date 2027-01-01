# Graveyard Keeper (another edition) (`010033900F308000`)

> **3decker-NX:** same program as the edition we support; not tried. It is the [profile of `0100B6800B5C8000`](../0100B6800B5C8000/README.md) (Graveyard Keeper) under this edition's own title ID, not yet tested in 3decker-NX (sin probar). Nobody has run this edition with it, on any device.
>
> - This version is accepted: `v196608`.
> - Who made the profile, and its licence, are in that page and in [NOTICE](../../../NOTICE).

## When this edition is different

- Another `main`, `sdk` or `subsdk`: Prepare stops, and Details names the module and both build IDs.
- Other files: no shader table is shipped. Prepare reads every file of the game, so finding the shaders takes longer, and builds the ones it finds; it stops when it finds none.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `v196608` | `main` | `9356531edd2ec448a0463a73c8c676d3` |
| `v196608` | `subsdk0` | `95501e203c3f39918fcc7c25fee7cc84` |
| `v196608` | `sdk` | `fcf93a41b08c5193a1410d262602dc62` |
