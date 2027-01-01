# Depixtion (another edition) (`0100FF1011870000`)

> **3decker-NX:** same program as the edition we support; not tried. It is the [profile of `0100C9100FAE2000`](../0100C9100FAE2000/README.md) (Depixtion) under this edition's own title ID, not yet tested in 3decker-NX (sin probar). Nobody has run this edition with it, on any device.
>
> - This version is accepted: 1.5 (`v65536`).
> - Who made the profile, and its licence, are in that page and in [NOTICE](../../../NOTICE).

## When this edition is different

- Another `main`, `sdk` or `subsdk`: Prepare stops, and Details names the module and both build IDs.
- Other files: no shader table is shipped. Prepare reads every file of the game, so finding the shaders takes longer, and builds the ones it finds; it stops when it finds none.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `v65536` | `main` | `f2b2ad588d9aae4988e4b588218ec7e6` |
| `v65536` | `subsdk0` | `84e50460493a12f26100e5150fbff271` |
| `v65536` | `sdk` | `d9add76fc264863d85fbbd1d70076c76` |
