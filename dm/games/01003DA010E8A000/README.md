# Miitopia

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #409](https://github.com/davdxpx/peanuts-kits/pull/409) (130c8e49, by hasanqazi; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: Pixel 8.
>
> - Only the update 1.0.3 (`v196608`) is accepted.

The base game is 1.0.0. Add update v196608 for 1.0.3. Both builds use Nintendo
sead and agl with NVN on SDK 10.8.2.

Full scans of each build found the same 11,599 shaders and 11,764 variation
pairs. The kit uses one set of tables for both builds. The game supplies the
Mii shaders in cmn/system and the firmware supplies the face models.

The kit starts in handheld mode and uses standard controls. Docked mode remains
available. On a dual-screen device, the game uses the top screen. Choose a GPU
driver in Peanuts for the device you use.

## Before starting

1. Import your firmware in Peanuts Native for the Mii models and fonts.
2. In **Settings → Users → Miis**, save at least one Mii. Use **New Mii** and
   tap the checkmark to finish. If the game was open, stop it and launch again.
3. In Miitopia, choose **Select** and pick your saved Mii. The six built-in
   defaults did not appear in this picker on an empty database.

**Create from scratch crashed on Peanuts Native 0.2.3** with an empty Mii
database. Use the Peanuts editor before launching. The kit does not implement
the system Mii editor.

## Tested on Pixel 8

On 2026-12-27, version 1.0.3 built from the local .pnk in 4 min 21 s on Android
17 with PanVK r11. The phone translated all 11,599 shaders and validated 12,838
SPIR-V modules. With a saved Mii, the player could assign the town roles, move
in Greenhorne, talk to Largo and open the party menu. The game ran at about
30 FPS. Restarting restored the character and the Easin Hills map checkpoint.

The run logged a texture copy warning and eight unbound texture warnings.
Mii faces and expressions were visible. Later gameplay, battles, other GPU
drivers, physical controls, AYN Thor hardware and base-only play remain untested.
