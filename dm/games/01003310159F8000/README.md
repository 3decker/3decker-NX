# SnowRunner (Japanese release) (`01003310159F8000`)

> **3decker-NX:** same program as the edition we support; not tried. It is the [profile of `0100FBD013AB6000`](../0100FBD013AB6000/README.md) (SnowRunner) under this edition's own title ID, not yet tested in 3decker-NX (sin probar). Nobody has run this edition with it, on any device.
>
> - This version is accepted: `v2162688`.
> - Who made the profile, and its licence, are in that page and in [NOTICE](../../../NOTICE).
> - Known of the edition we support, and to be expected here: it does not open on many phones (16 crash reports, one that it works).

## When this edition is different

- Another `main`, `sdk` or `subsdk`: Prepare stops, and Details names the module and both build IDs.
- Other files: no shader table is shipped. Prepare reads every file of the game, so finding the shaders takes longer, and builds the ones it finds; it stops when it finds none.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `v2162688` | `main` | `8c7a99cbd1aea208b2f2930941da56e5` |
| `v2162688` | `sdk` | `d9add76fc264863d85fbbd1d70076c76` |
