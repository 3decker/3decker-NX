# PAC-MAN WORLD 2 Re-PAC (Japanese release) (`010065A01CFB6000`)

> **3decker-NX:** same program as the edition we support; not tried. It is the [profile of `0100C2801CFB8000`](../0100C2801CFB8000/README.md) (PAC-MAN WORLD 2 Re-PAC) under this edition's own title ID, not yet tested in 3decker-NX (sin probar). Nobody has run this edition with it, on any device.
>
> - This version is accepted: 1.0.4 (`v262144`).
> - Who made the profile, and its licence, are in that page and in [NOTICE](../../../NOTICE).

## When this edition is different

- Another `main` or `sdk`: Prepare stops, and Details names the module and both build IDs. `subsdk0` cannot be compared: the profile names no build of it, and the packer's log says so.
- Other files: no shader table is shipped. Prepare reads every file of the game, so finding the shaders takes longer, and builds the ones it finds; it stops when it finds none.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `v262144` | `main` | `0bb69e112916d8511010b5931ed0c24b` |
| `v262144` | `sdk` | `f118ae1c2e7728471aaf1a0d58484968` |

`sdk` is the one every profile here built with the same Nintendo SDK release and engine has, not one read from this game: a different one makes Prepare stop, not the game fail.
