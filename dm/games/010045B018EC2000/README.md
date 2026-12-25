# WarioWare: Move It!

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #16](https://github.com/davdxpx/peanuts-kits/pull/16) (7e775bd5, by Filip722; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor (Snapdragon 8 Gen 2), Turnip 27.0.0-R2: four microgames of the Story, two of them failed because both hands get the same motion; one start closed before the first picture.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - The phone gives both hands the same motion, so some microgames cannot be won, and it may close as it starts.

## Status

The desktop packer rewrote the Android code modules for 1.0.0. The full and targeted splits found 27,773 shaders and produced identical map, facts, shader pair and pipeline pair tables.

## Tested on

Linux desktop. The full split took 50.794s and the targeted split took 14.115s. The first Story run used the earlier profile.

On AYN Thor (12 GB, Android 13, Turnip 27.0.0-R2), the earlier profile stopped at startup with error 0x58cca. [HOME button handling](https://github.com/igawa6/peanuts-native/pull/3583) reached the controller instructions. With a local port of [paired controllers](https://github.com/igawa6/peanuts-native/pull/2249) too, Story reached four microgames.

From a fresh save, choose Story, one player and the right hand. Hold ZL and ZR for Grip, then start Stone-Cold Welcome. Shake worked in Escape. Outrace and the bells failed with both hands receiving the same motion. The log also reported eight unbound textures for shader `d90cdbfe284b0f4d`.

On the same Thor, Android Prepare translated all 27,773 shaders with the installed kit. The test app included both controller changes and [the fix for missing baseline tables](https://github.com/igawa6/peanuts-native/commit/efbdc2696). From an empty save I reached Stone-Cold Welcome. One launch crashed in `Bezel:Load` at `main+0xfbe038` before the first frame.

## Builds

| Game version | System build | main build ID |
|---|---|---|
| 1.0.0 | v0 | `79649021424c00fc3168d8f1fea6d829` |

## Open

Investigate the intermittent startup crash. Check separate motion for each hand, grip changes, the right controller's IR camera and the texture warnings. The heap and alias sizes are estimates. Check memory use, audio and game speed during sustained play.
