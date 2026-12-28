# SUPER ROBOT WARS 30 (`010022201229A000`)

> **3decker-NX:** a copy of the [Korean edition's profile](../0100ECB0129BE000/README.md) (from nx2android, by Raymond Liang, MIT) for the edition players asked for, not yet tested in 3decker-NX (sin probar).

## Why the copy

- Update 1.2.3 (`v655360`): [switch-cheats-db](https://github.com/HamletDuFromage/switch-cheats-db)'s list of versions gives both title IDs the same `main`, `2277B2804ED2C1C6`, the start of the build ID the Korean profile holds.
- `subsdk0` and `sdk` are the Korean edition's rows. If a player's files differ there, Prepare refuses them and names the build IDs.
- The game has later updates (the same list goes up to `v1048576`, `main` `8606D491B3218EDB`). No project has a profile of them, and this one does not take them: only the first half of their build IDs is public, and nobody has looked at them.

The shader tables are copies of the Korean profile's; where the game's files differ, Prepare takes the dump's own. A player reported the Korean edition working in this app (report 1609).
