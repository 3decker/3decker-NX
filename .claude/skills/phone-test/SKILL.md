---
name: phone-test
description: Rules and steps for testing 3decker-NX on the owner's phone over adb — check it is free, use only the test package, install, drive the app through its control interface, take screenshots, run the smoke test. Use before any adb command that installs, starts or stops something on the phone.
---

# Phone test

**Rules (from AGENTS.md and the owner):**
- Check first that nobody is using the phone: `adb shell dumpsys window | grep mCurrentFocus` and the app's `status.json`. If the owner is using it, stop and ask.
- Only the test package `dev.threedecker.nx.test`. Never install over, clear or start the owner's own install `dev.threedecker.nx` unless told to.
- Say the package name and APK size before the first install of a session and get a yes, unless the owner already approved installs for the session.
- A reinstall kills a running build: check `status.json` (`build.running`, `job.state`, `game.running`) first.
- Never send a report, post or message from the phone. Never type passwords.
- The Fold's cover screen is 968x2376; screenshots are 1:1 (`adb exec-out screencap -p -d <display id>`). Landscape shots are 2376x968.
- Binary data (screenshots, files) comes over `adb exec-out`, never `adb shell` (which mangles line endings): `adb exec-out cat <file> > out`.
- In Git Bash every adb command with a device path needs `MSYS_NO_PATHCONV=1`, or `/sdcard/...` is rewritten to a Windows path.

**Steps:**
1. Build: the test APK (debug signing, package `.test`), then `python -I tools/release/check_apk_libs.py <apk> standard`.
2. Install: `adb install -r <apk>`; on first start the app may offer an update: tap «Más tarde».
3. Drive it with the control interface (`peanuts-docs/development/CONTROL.md`): `adb shell am start -n dev.threedecker.nx.test/dev.peanuts.ctl.Command -e cmd <cmd> -e id <token> …`, answers in `/sdcard/Android/data/dev.threedecker.nx.test/files/ctl/status.json` (`last_result.id`). With Git Bash set `MSYS_NO_PATHCONV=1` so `/sdcard/...` is not rewritten.
4. Smoke test of every ready game: `python -I tools/smoke/smoke.py --out <dir> [--compare <earlier dir>] [--display <id>] [--games <ids>] [--routes tools/smoke/routes]` (it refuses to start while a build, Prepare job or game runs; `--routes` pushes the recorded input routes, `<title id>.route`, before each game; `--package` defaults to the test app) → `report.md` (ran / crashed / did not start / black screen, fps, picture change).
5. Logs: `files/logs/<title>-<date>.log`; read with `scripts/log_digest.py`.
6. Report exactly what was seen on the screen and what was not checked.
