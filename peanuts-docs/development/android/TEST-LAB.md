# Firebase Test Lab: the graphics self-test on other phones (free)

The graphics self-test (`SelftestActivity`, no game files) runs on real phones in Google's Test Lab. Each phone answers PASS or FAIL and sends a video and its log. This shows whether a GPU and driver family start our Vulkan path at all, before a player with that phone reports it. Game files are never uploaded: the test needs none, and uploading them is not allowed.

## Cost

The free Spark plan, no card:

- 5 test runs a day on **physical** phones.
- 10 test runs a day on **virtual** phones, which are of little use here because they have no real GPU.

One run = one phone. So 5 different phones a day, every day, for $0. Do not move the project to the Blaze plan: it asks for a card and bills past the free part. Check the current numbers on [Usage levels, quotas, and pricing for Test Lab](https://firebase.google.com/docs/test-lab/usage-quotas-pricing) before relying on them.

## Once, by the owner

1. Go to https://console.firebase.google.com with your Google account and create a project (name it e.g. `3decker-nx-tests`). Turn Google Analytics **off**: it is not needed.
2. Stay on the Spark plan.

That is all: no SDK, no code from Firebase in the app.

## Each test (web console, no tools)

1. Firebase console › your project › **Test Lab** (under *Run* or *DevOps & Engagement*) › **Run a test** › **Run a Game Loop test**.
2. Upload the APK: the public `3decker-nx-<version>.apk` (or the Mali / Legacy one to test those flavors).
3. Choose up to 5 **physical** devices. Pick one per GPU family we care about, e.g.:
   - a Mali phone (Samsung A-series, Pixel 6/7/8: Mali-G7x/G710);
   - an old Adreno 6xx;
   - a new Adreno 7xx/8xx;
   - an Android 11 phone (Legacy flavor).
4. Leave the scenarios at 1 and the timeout at 5 minutes. Start.
5. In about 10 minutes each phone shows:
   - a video;
   - its logcat;
   - the results file, one JSON line: `{"test":"graphics-selftest","result":"PASS",...}`.

## From the PC (optional, the gcloud CLI)

```
gcloud firebase test android run --type game-loop --app 3decker-nx-1.5.6.apk \
  --device model=oriole,version=33 --device model=a51,version=31 --timeout 5m
gcloud firebase test android models list   # the device names
```

## What the app does with it

`SelftestActivity` listens for the action `com.google.intent.action.TEST_LOOP`. Started so, it:

1. runs the self-test with nobody touching the phone (600 frames, about 10 s);
2. writes the result to the file Test Lab gives (only a `content://` file, never a path inside the app);
3. ends.

Started from Settings it behaves as before: PASS or FAIL on the screen.
