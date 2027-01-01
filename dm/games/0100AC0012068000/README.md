# Streets of Rage 4 (another edition) (`0100AC0012068000`)

> **3decker-NX:** same program as the edition we support; not tried. It is the [profile of `0100EC9010258000`](../0100EC9010258000/README.md) (Streets of Rage 4) under this edition's own title ID, not yet tested in 3decker-NX (sin probar). Nobody has run this edition with it, on any device.
>
> - This version is accepted: `v327680`.
> - Who made the profile, and its licence, are in that page and in [NOTICE](../../../NOTICE).
> - Known of the edition we support, and to be expected here: crashes at the first loading screen or the first mission, and flashing lines on part of the screen.

## When this edition is different

- Another `main`, `sdk` or `subsdk`: Prepare stops, and Details names the module and both build IDs.
- Other files: no shader table is shipped. Prepare reads every file of the game, so finding the shaders takes longer, and builds the ones it finds; it stops when it finds none.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `v327680` | `main` | `8817441976e32e94909a95f64405a99a` |
| `v327680` | `subsdk0` | `5a7ada8dd7447c10aa244944f64d0aff` |
| `v327680` | `sdk` | `ad3fdfbd62a5f4b082d385ffe420d440` |
