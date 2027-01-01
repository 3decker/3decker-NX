# NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS (Japanese release) (`0100FA10190A0000`)

> **3decker-NX:** a copy of the [US release's profile](../0100D2D0190A4000/README.md) for another edition players asked for. **Players report it working in this app; we have not run it on a phone of ours**, and more of them report problems ([What players report](#what-players-report-3decker-nx)).

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 3 reports of 4 or 5 stars from 3 device models** (Adreno 720, Adreno 735, Adreno 740), app 2.0.3 to 2.1.4. The longest run is of 5 minutes. #3900, #7217, #8029.
- **Problems: 9 reports**: 1 that it closed or got stuck, 3 of wrong graphics, 3 that it is slow, 2 that it could not be prepared. 5 device models sent only problems.

## Why the copy

- Update 1.70 (`v655360`): [switch-cheats-db](https://github.com/HamletDuFromage/switch-cheats-db)'s `versions.json` gives this title `main` `48ECE454B61412B9`, the start of the build ID the US and European profiles hold.
- Update 1.7.1 (`v720896`): [FPSLocker Warehouse](https://github.com/masagrator/FPSLocker-Warehouse) keeps a `1DB3976BC6F11C20` patch under this title ID, the same `main` as the other editions' 1.7.1.
- `subsdk0` and `sdk` are the other editions' rows. If a player's files differ there, Prepare refuses them and names the build IDs.
- The base game without an update has a different `main` and is not accepted.

The shader tables are copies of the US profile's; where the game's files differ, Prepare takes the dump's own.

## Builds

| Module | Build ID (1.70) |
|---|---|
| `main` | `48ece454b61412b9fb46fab2be3f5ef7` |
| `subsdk0` | `c781dd63daf0ddcdb9975da50a198f93` |
| `sdk` | `2aef2cffb104ee7c9e212fd2f4c731e9` |

## Open

Everything: nothing was run. The [European note](../01005A20190A6000/README.md#open) lists what is open on the game.
