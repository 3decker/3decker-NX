# Diablo III: Eternal Collection (Japanese release) (`010032F00C04A000`)

> **3decker-NX:** same program as the edition we support; not tried. It is the [profile of `01001B300B9BE000`](../01001B300B9BE000/README.md) (Diablo III: Eternal Collection) under this edition's own title ID, not yet tested in 3decker-NX (sin probar). Nobody has run this edition with it, on any device.
>
> - This version is accepted: `v1310720`.
> - Who made the profile, and its licence, are in that page and in [NOTICE](../../../NOTICE).
> - Known of the edition we support, and to be expected here: one crash.

## When this edition is different

- Another `main`, `sdk` or `subsdk`: Prepare stops, and Details names the module and both build IDs.
- Other files: no shader table is shipped. Prepare reads every file of the game, so finding the shaders takes longer, and builds the ones it finds; it stops when it finds none.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `v1310720` | `main` | `2607a74f5df7754cc0357b5df7e49693` |
| `v1310720` | `sdk` | `3ae34e689d7a35f13cbf42bfd672af8b` |
