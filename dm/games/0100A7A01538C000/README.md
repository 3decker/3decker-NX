# Alba (Japanese release) (`0100A7A01538C000`)

> **3decker-NX:** same program as the edition we support; not tried. It is the [profile of `01007FB013B10000`](../01007FB013B10000/README.md) (Alba) under this edition's own title ID, not yet tested in 3decker-NX (sin probar). Nobody has run this edition with it, on any device.
>
> - This version is accepted: 1.0.1 (`v65536`).
> - Who made the profile, and its licence, are in that page and in [NOTICE](../../../NOTICE).

## When this edition is different

- Another `main`, `sdk` or `subsdk`: Prepare stops, and Details names the module and both build IDs.
- Other files: no shader table is shipped. Prepare reads every file of the game, so finding the shaders takes longer, and builds the ones it finds; it stops when it finds none.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `v65536` | `main` | `e0a4ab13942d904c8a847409864d9e65` |
| `v65536` | `subsdk0` | `84e50460493a12f26100e5150fbff271` |
| `v65536` | `sdk` | `d9add76fc264863d85fbbd1d70076c76` |
