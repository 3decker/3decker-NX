# Remothered: Broken Porcelain (`0100FBD00F5F6000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #604](https://github.com/davdxpx/peanuts-kits/pull/604) (6f47b622, by pwnguino; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: OnePlus (Adreno 829), Turnip: 17 minutes past the first scene.
>
> - Only the update v589824 is accepted.

Update v589824 over the base game, Unreal Engine 4, SDK 9. The shaders are in the game's one pak (15,359 rows).

## What was checked

OnePlus CPH2771, Adreno 829, Turnip Gen8 V41 (Mesa 27.0.0-devel), Android 17, Peanuts Native 0.2.3, kit 1.0.1: 17 minutes past the first scene. First floor of the Ashmann Inn: exploring, hiding, diversion items, being chased and killed by the chaser. Saving and loading after a restart works. No problems seen.

The game was built on the phone from the base and update NSPs.

## `core_preempt lock`

Without `core_preempt lock` the game crashed once as the first video with sound started: SIGSEGV at `main+0x24c7050`, thread `Movie-DecoderThread`. The movie player looks up a sample time in a table (`main+0x24c6f60`) and got an index far outside it. No lock is visible in that function, and the extractor and decoder threads are both pinned to core 0, so on the console they never run at the same moment. With the key, five starts of a new game in a row had no crash.

## Not checked

Other devices and drivers, and the rest of the game.
