# Rune Factory: Guardians of Azuma (Japanese release) (`0100CFB01CDCE000`)

> **3decker-NX:** same program as the edition we support; not tried. It is the [profile of `01003AF0200B0000`](../01003AF0200B0000/README.md) (Rune Factory: Guardians of Azuma) under this edition's own title ID, not yet tested in 3decker-NX (sin probar). Nobody has run this edition with it, on any device.
>
> - This version is accepted: 1.1.4 (`v589824`).
> - Who made the profile, and its licence, are in that page and in [NOTICE](../../../NOTICE).
> - Known of the edition we support, and to be expected here: two crashes.

## When this edition is different

- Another `main`, `sdk` or `subsdk`: Prepare stops, and Details names the module and both build IDs.
- Other files: no shader table is shipped. Prepare reads every file of the game, so finding the shaders takes longer, and builds the ones it finds; it stops when it finds none.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `v589824` | `main` | `a91a871f86de1a9355dd19f61c7ba74a` |
| `v589824` | `subsdk0` | `98be7d979f987d444eed189dee9c3b4e` |
| `v589824` | `sdk` | `ad9ee4518b1d8ca811fbdf35fc4f26d5` |
