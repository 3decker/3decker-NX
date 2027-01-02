package dev.nxnative.android;

import android.app.Application;

/** Runs first in every process of the app (the launcher, :game, :pack, :readiness, :selftest): a .nup picked in place opens there as any .nup (PickedNup) */
public final class NxApp extends Application {
    /** 3DECKER-NX: in Dolphin's, Cemu's or Azahar's process, the console's GPU driver pick (ConsoleDrivers) put in place before their start-up providers read their settings */
    @Override protected void attachBaseContext(android.content.Context base) {
        super.attachBaseContext(base);
        S2.files();   // 3DECKER-NX: before any settings file is opened
        UpdateRestoreUi.atStart(this);   // 3DECKER-NX: first of all: a restore of saves that was stopped is finished before anything opens one
        ConsoleDrivers.atStart(this);
        GcGameFixes.atStart(this);   // 3DECKER-NX: Dolphin's process only
        WiiU.copyFirst(this);   // 3DECKER-NX: Cemu's processes only, before Cemu opens the saves; nothing with the engine of today
        WiiU.keepLog(this);   // 3DECKER-NX: Cemu's processes only, before Cemu empties its log
    }

    @Override public void onCreate() {
        super.onCreate();
        // 3DECKER-NX: a debug build (BuildConfig.DEBUG: never a release or a test APK) logs each disk read or write on the launcher's UI thread (tag
        // StrictMode), so a slow Home is caught where it starts. Log only: nothing stops, nothing shows
        if (BuildConfig.DEBUG && getPackageName().equals(Application.getProcessName()))
            android.os.StrictMode.setThreadPolicy(new android.os.StrictMode.ThreadPolicy.Builder().detectDiskReads().detectDiskWrites().penaltyLog().build());
        dev.peanuts.SafePrefs.install(this);   // 3DECKER-NX: a setting changed just before a screen closes is written before its process may end
        Compat.app = this;   // 3DECKER-NX: the context Compat.allFiles() checks the Android 10 storage permission against
        PathUtil.app = this;   // a picked folder on an SD card or USB drive: its mount from StorageManager (PathUtil.listedMount)
        ResScale.keepLegacyOne(this);   // 3DECKER-NX: once, before any GPU probe: a 1x resolution scale from before Light mode stays 1x
        PickedNup.install(this);
        S2.init(this);   // 3DECKER-NX: the Switch 2 side's own setup (Asterwake's NxApp), when this APK has it
        dev.peanuts.ui.AppScreens.install(this);   // PEANUTS: the app's pages in other processes keep the second display's page (dev.peanuts.ui.AppScreens)
        dev.peanuts.build.Kits.attach(this);   // PEANUTS: build kits: every process reads a fix release's game index (Kits.index), the packer's version check too
        dev.peanuts.Catalog.attach(this);   // 3DECKER-NX: where the last good list of companions is kept, for when there is no internet
        dev.peanuts.ui.SystemBars.install(this);
        AllGamesPlay.install(this);   // 3DECKER-NX: the emulators' screens count a game's play time for the All consoles page
        BatteryWatch.install(this);   // 3DECKER-NX: the battery's draw and temperature while another console's game shows, for a report (their processes only; after AllGamesPlay, which knows the game)
        EmuMenus.install(this);   // 3DECKER-NX: Report this game in the GameCube/Wii and 3DS emulators' pause menus (their processes only)
        EmuScreens.install(this);   // 3DECKER-NX: the device's second screen in the 3DS and Wii U emulators (their processes only)
        OpenGame.install(this);   // 3DECKER-NX: an open game of the other consoles is known before an update ends its process (their processes only)
        dev.peanuts.ui.Lang.install(this);   // 3DECKER-NX: the app's pages in Spanish when picked (Settings › App › App language)   // landscape: the launcher's pages without Android's status and navigation bars, as a game
        if (getPackageName().equals(Application.getProcessName())) dev.peanuts.ui.Seasonal.install(this);   // 3DECKER-NX: the phone's icon follows the season, changed while the app is in the background
        if (getPackageName().equals(Application.getProcessName()) && S2.present()) dev.peanuts.PeanutsPrefs.mirrorTapPlays(this);   // 3DECKER-NX: Tap a game to play it, the Switch 2 side's copy too
        if (getPackageName().equals(Application.getProcessName())) new Thread(() -> { FinishedJobs.collect(this); S2.finished(this); }, "nx-finished-jobs").start();   // 3DECKER-NX: games prepared while the app was closed
        if (getPackageName().equals(Application.getProcessName())) UpdateRestoreUi.tidy(this);   // 3DECKER-NX: what a stopped restore of saves left
        if (getPackageName().equals(Application.getProcessName())) BundledDrivers.installInBackground(this);   // 3DECKER-NX: the GPU drivers the APK carries (Legacy: Turnip), installed once in the launcher's process
        if (getPackageName().equals(Application.getProcessName())) ConsoleDrivers.importInBackground(this);   // 3DECKER-NX: the GameCube/Wii, Wii U and 3DS emulators' own drivers taken into the one driver store, once
    }
}
