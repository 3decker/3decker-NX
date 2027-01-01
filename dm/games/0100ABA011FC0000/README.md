# Biped (Chinese release) (`0100ABA011FC0000`)

> **3decker-NX:** same program as the edition we support; not tried. It is the [profile of `010053B0117F8000`](../010053B0117F8000/README.md) (Biped) under this edition's own title ID, not yet tested in 3decker-NX (sin probar). Nobody has run this edition with it, on any device.
>
> - This version is accepted: 1.1.0 (`v131072`).
> - Who made the profile, and its licence, are in that page and in [NOTICE](../../../NOTICE).

## When this edition is different

- Another `main`, `sdk` or `subsdk`: Prepare stops, and Details names the module and both build IDs.
- Other files: no shader table is shipped. Prepare reads every file of the game, so finding the shaders takes longer, and builds the ones it finds; it stops when it finds none.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `v131072` | `main` | `a8fc639f4c852b41ad31d32f02729ada` |
| `v131072` | `subsdk0` | `fbb0b46fb4fdbf4be47b76f2285f53ed` |
| `v131072` | `sdk` | `290c9a04234847a176aa1c375c16af99` |
