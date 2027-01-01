package dev.nxnative.android;

import android.view.Surface;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;

/**
 * libnxlaunch.so (src/main/cpp/nxlaunch.c), which forwards to the C interface of libnxhost.so (dm/host/android/input_android.h, dm/gfx/vk_android/vk_android.h).
 * {@link #load} selects one pair per process. Named profiles use their title ID as the library suffix.
 * Imported profiles use the generic pair and bind their pack before GPU readiness and game startup.
 * 3DECKER-NX: named profiles use the generic pair too (one host in the APK instead of one per game), with what their own host would have compiled in: the APK's
 * assets/hostprofile/&lt;title ID&gt;/ (build.gradle nxHostProfiles), copied to the app's files and loaded by the host as soon as the pair is (configureNamed;
 * dm/host/game_rt.h). Only the games of BuildConfig.NX_NAMED_HOSTS keep a pair of their own.
 * Each call does nothing (false, -1) in a host without that entry point.
 */
final class Native {
    private static String loaded, host;
    private static boolean generated;

    private Native() {}

    /** Loads the host of a game this APK runs (Profile). Throws IllegalStateException with a sentence for the user when it has none, or another game's is loaded */
    static synchronized void load(String titleId) {
        if (titleId.equals(loaded)) return;
        if (loaded != null) throw new IllegalStateException("this process runs the host of " + loaded + ", not " + titleId);
        Profile profile = Profile.of(titleId);
        if (profile == null) throw new IllegalStateException(Profile.missing(titleId, null));
        boolean own = !profile.generated && Arrays.asList(BuildConfig.NX_NAMED_HOSTS.split(",")).contains(titleId);
        host = own ? titleId : "generic";
        try {
            System.loadLibrary("nxhost_" + host);
            System.loadLibrary("nxlaunch_" + host);
        } catch (UnsatisfiedLinkError e) {
            throw new IllegalStateException("The host of " + titleId + " cannot be loaded: " + e.getMessage());
        }
        if (!own && !profile.generated) {
            String error;
            try { error = configureNamed(titleId, hostData(titleId).getPath()); }
            catch (IOException e) { error = e.getMessage(); }
            if (error != null) throw new IllegalStateException("The host of " + titleId + " cannot take its profile: " + error);
        }
        generated = profile.generated;
        loaded = titleId;
    }

    static String host() { return host; }

    /** Whether this process runs a generated profile (an imported dump's, on the generic pair): its pack binds it (configure, configureGeneric) */
    static boolean generated() { return generated; }

    /** 3DECKER-NX: a named game's host data (assets/hostprofile/&lt;title ID&gt;/) as files the host reads: each file the APK has, written only when it differs
     *  (every process of the game copies it out; a temporary file and a rename, so a reader never sees half of one) */
    private static File hostData(String titleId) throws IOException {
        android.content.Context c = NxApp.app;
        if (c == null) throw new IOException("no application context");
        File dir = new File(new File(c.getNoBackupFilesDir(), "hostprofile"), titleId);
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot create " + dir);
        String[] names = c.getAssets().list("hostprofile/" + titleId);
        if (names == null || !Arrays.asList(names).contains("profile.tsv")) throw new IOException("this APK has no host data for " + titleId);
        for (String name : new String[] {"profile.tsv", "shader_edits.bin", "shader_edits_optional.bin", "vk_prewarm.bin", "vk_progs.bin"}) {
            File out = new File(dir, name);
            if (!Arrays.asList(names).contains(name)) {
                if (out.exists() && !out.delete()) throw new IOException("cannot remove the old " + out);
                continue;
            }
            byte[] data;
            try (InputStream in = c.getAssets().open("hostprofile/" + titleId + "/" + name)) { data = Streams.readAll(in); }   // (InputStream.readAllBytes is Android 13's: NoSuchMethodError on Android 12)
            if (out.length() == data.length && Arrays.equals(java.nio.file.Files.readAllBytes(out.toPath()), data)) continue;
            File tmp = new File(dir, name + "." + android.os.Process.myPid() + ".tmp");
            try (FileOutputStream o = new FileOutputStream(tmp)) { o.write(data); o.getFD().sync(); }
            if (!tmp.renameTo(out)) { tmp.delete(); throw new IOException("cannot write " + out); }
        }
        return dir;
    }

    /** The named profile's data folder (hostData) into the generic host, before anything else of it runs: null, or what is wrong */
    static native String configureNamed(String titleId, String dir);

    /** Validates a shared host's pack against its selected title before GPU readiness or opening a save. */
    static String configure(Pack pack) throws IOException {
        if (!generated) return null;
        if (!loaded.equals(pack.titleId)) throw new IOException("the pack title differs from the selected game");
        if (!pack.application.isEmpty() || pack.program != 0) {
            // A secondary program may share only its own application's save. Switch 2 editions can change the platform byte.
            String app = pack.application;
            if (!app.matches("(01|04)[0-9A-F]{12}00") || !app.regionMatches(2, loaded, 2, 12) ||
                    pack.program == 0 || pack.program != Profile.program(loaded))
                throw new IOException("the pack names an unrelated save application");
        }
        Profile profile = Profile.forBuild(loaded, pack.generatedKey());
        if (profile == null || profile.buildKey == null) throw new IOException("the pack does not match an imported build");
        String error = configureGeneric(new File(pack.dir, "game.tsv").getPath(), loaded, String.join(" ", pack.modules),
                "v" + pack.version + "\t" + String.join("\t", pack.builds));
        if (error != null) throw new IOException(error);
        return profile.buildKey;
    }

    static native String configureGeneric(String profilePath, String titleId, String modules, String build);

    /** Starts nxhost_main(args) on a thread with an 8 MB stack after setting env (KEY=VALUE) and sending stdout / stderr to logPath. 0 = started. */
    static native int start(String[] args, String[] env, String logPath, String cwd);

    /** The tool service has already connected fds 0/1 and set the host environment. */
    static native int startDecoder(String[] args);

    /** A launcher line in the host's log. */
    static native void note(String line);

    /** The game screen's surface for the host (nxhost_set_window), null when it goes. */
    static native void setSurface(Surface surface);

    /** Whether this host takes input events (nxhost_input_*). */
    static native boolean hasInput();

    /** A gamepad connected (player 0..7, -1 when every player is taken) or gone. */
    static native int deviceAdded(int device, String name, boolean labelled);

    static native void deviceRemoved(int device);

    /** A gamepad / D-pad key; true when it is a pad button (the event is consumed). */
    static native boolean key(int device, int keyCode, boolean down);

    /** One joystick MotionEvent: the axes the device has (MotionEvent.AXIS_*) and their values. True when any is used. */
    static native boolean axes(int device, int[] axes, float[] values);

    /** One pointer: MotionEvent.getActionMasked(), the pointer ID, the position divided by the view's width and height. */
    static native void touch(int action, int pointer, float x, float y);

    /** The view's size in pixels and the game picture's rectangle in it, normalized. */
    static native void touchLayout(float viewW, float viewH, float picX, float picY, float picW, float picH);

    static native void touchControlsEnable(boolean on);

    /** The on-screen controls' layout, six floats per control: kind (0 button, 1 stick, 2 D-pad), buttons (DM_BTN_* bits), stick (0 left, 1 right), x, y (normalized
     *  to the view), r (in units of the view's height). The number the host kept; -1 when this host has no such entry point (no controls are drawn). */
    static native int touchControlsSet(float[] controls);

    /** What each control holds now (DM_BTN_* bits) and the sticks (lx, ly, rx, ry; -1..1, y up). */
    static native void touchControlsState(long[] pressed, float[] stick);

    /** One sample of a gamepad's own accelerometer (m/s², Android's specific force) and gyroscope (rad/s), PadMotion: the player's six-axis sensor. False: the host takes none (DM_MOTION=0 / DM_PAD_MOTION=0, or no such entry point). */
    static native boolean padMotion(int device, float ax, float ay, float az, float gx, float gy, float gz);

    static native boolean motionStart();

    static native void motionStop();

    /** The in-game panel's Motion sensitivity, live (a factor: 1 = the real turn). */
    static native void motionSens(float factor);
    /** 3DECKER-NX: Tilt with buttons, live: Prefs.TILT_* */
    static native void motionTilt(int mode);

    /** Display.getRotation(). */
    static native void motionRotation(int rotation);

    /** 0 onPause, 1 onStop, 2 onStart, 3 onResume, 4 pause (the game suspended while its screen shows), 5 continue, 6 process stopping, 7 wait for the pipeline cache's save, 3 s at most (input_android.h). */
    static native void lifecycle(int event);
    /** The screen's events, in order and off the main thread */
    static final HostEvents EVENTS = new HostEvents(Native::lifecycle);
    /** The audio focus as this screen has it; one that a newer screen replaced lost it to that one, not to another app */
    static void audioFocus(Object screen, boolean lost) { if (EVENTS.owns(screen)) EVENTS.post(() -> audioInterrupt(lost)); }
    static synchronized void stopping() { if (loaded != null) lifecycle(6); }

    /** Whether the host is paused (4 until 5; nxhost_paused): 1 or 0, -1 when this host has no such entry point. */
    static native int paused();

    /** Message 4 (Exit) before a stop, blocking (nxhost_request_exit; ExitRequest calls it on its own thread): 0 no exit lock, 1 the game left the section, 2 timed out, -1 no entry point. */
    static native int requestExit(int timeoutMs);

    /** Android's memory warning (onTrimMemory levels; 0 only asks): 1 when the host answers warnings (DM_VK_MEM_TRIM), else 0 (nxhost_mem_trim). Not on the UI thread. */
    static native int memTrim(int level);

    static native void audioInterrupt(boolean on);

    static native void audioRouteChanged();

    /** The app's volume, 0 muted to 1 full, live on every output (AppVolume; nxhost_audio_volume) */
    static native void audioVolume(float gain);

    /** The overlay's frame rate (nxhost_fps): out[0] game frames a second, out[1] images presented a second, out[2] the game's frame time in ms, out[3] frame generation
     *  (0 off, 1 generating, 2 on and not generating, -1 unavailable), out[4] images per game frame, out[5] GPU ms a game frame (-1: none), optional out[6] milliseconds since publication. False when stale (no present for 2.5 s) or not in this host. */
    static native boolean fps(float[] out);
    static native long gamePresent();

    /** The overlay's block for the present to draw into the game's images (nxhost_overlay_set): slot 0 top left (the build tag), 1 top right (the frame rate and the other items);
     *  px a direct buffer with an ARGB_8888 bitmap's pixels (stride bytes a row), null to empty the slot. False: the present does not draw it, the launcher's views show it */
    static native boolean overlaySet(int slot, java.nio.ByteBuffer px, int w, int h, int stride);

    /** 1 = the present has drawn the overlay (the launcher's views hide), 0 = not yet, -1 = the present does not draw it (DM_VK_OVERLAY=0, a failure, or not in this host) */
    static native int overlayState();

    /** Frame generation's settings for the next frames (nxhost_framegen_set): on, images per game frame 2..4, target rate (0 = fixed), flow scale % (0 = auto). */
    static native void frameGenSet(boolean on, int multiplier, int targetRate, int flowPct);
    /** Frame generation's shader set (nxhost_framegen_quality): true quality, false performance; the chain is made again at the next frame. */
    static native void frameGenQuality(boolean quality);

    /** "<state> <reason>": state 0 off, 1 generating, 2 on and not generating, -1 unavailable, -2 not in this host. */
    static native String frameGenStatus();

    /** Where the letterboxed picture sits in the window's free space (nxhost_picture_place), never scaled: 0 = left / top, 0.5 = centred, 1 = right / bottom. */
    static native void picturePlace(float x, float y);

    /** The frame rate cap while the game runs: 0 = the game's own, else 15, 20, 30 or 60, the launcher's choices (Prefs.FPS_CAPS; nxhost_fps_cap_set) */
    static native void fpsCapSet(int fps);

    /** "<cap> <rates> <game fps>[ <limit held> 0 <60 Hz>]": the cap in effect, a bit per cap this game can hold (the host's bits: 15, 20, 30, 40, 45, 60), the game's frame rate now, and the rate
     *  the frame limit holds (0 = none; a game that steps in whole vsyncs holds 60, 30 or 20: 45 and 40 run at 30); "-1 0 0" without a cap in the host. rates 0: the game picks its own frame rate. 60 Hz: 1 when
     *  the game asks for the panel's 60 Hz mode (SteadyDisplay) */
    static native String fpsCapStatus();

    /** The readiness check's Vulkan facts ("key=value" lines, nxhost_vk_readiness) on the driver env names (DM_VK_DRIVER / DM_VK_HOOKDIR; the other keys are not set);
     *  null when this host has no such entry point. Before start: the driver is opened once per process, and the host's replay gets the same one */
    static native String readiness(String[] env);

    /** Sends stdout / stderr to logPath (and logcat), without starting the host: for the selftest. 0 = done. */
    static native int openLog(String logPath);

    /** Whether this host has nxhost_vk_selftest. */
    static native boolean hasSelftest();

    /** nxhost_vk_selftest(window, frames): blocks for about frames / 60 s. 0 = passed, -1 = not in this host. */
    static native int selftest(Surface surface, int frames);
    /** The environment the selftest's Vulkan device is made under (KEY=VALUE: the picked GPU driver), set and logged before {@link #selftest} */
    static native void selftestEnv(String[] env);

    /** The player a gamepad drives (0..7), -1 when it has none (yet). */
    static native int devicePlayer(int device);

    /** The gamepad becomes player 1 (PadOrder); player 1's device moves to its old player. 0, or -1 (every player taken, or not in this host). */
    static native int deviceFirst(int device, String name);

    /** The controller applet's join screen (CtrlScreen): its state as UTF-8 text (nxhost_ctrl_state: "closed", or "open" and a line per player). */
    static native byte[] ctrlState();

    /** The join screen's own buttons: 0 cancel (Back), 1 OK, 2 the on-screen controls join as player 1 (nxhost_ctrl_button). */
    static native void ctrlButton(int what);

    /** Rumble (Rumble.java): the listener's onRumble(player, intensity, sharpness) gets every change of a player's vibration; set once, before start. False without rumble in this host. */
    static native boolean setRumbleListener(Object listener);

    /** Whether a player has a vibrator: the host sends that player's vibration only while it has one. */
    static native void rumbleRoute(int player, boolean on);

    /** Places the replay thread on the phone's fastest cores and the encoder and the game's threads off the small ones (nxlaunch.c); the number placed by this call, -1 when the phone reports no clocks */
    static native int pinThreads();
    /** 3DECKER-NX: Processor cores, Saver: those threads on every core but the fastest (away: the middle ones only); -1 when this chip has no such choice (nxlaunch.c) */
    static native int saverThreads(boolean away);
    /** The frame limit while the game runs (games whose speed follows the measured rate: Prefs.paced); 0 = none */
    static native void fpsLimitSet(int fps);
    /** Full game speed at low frame rates while the game runs (games whose profile has fps_decouple: Prefs.fullSpeed; hle_fpslock.c nxhost_fps_decouple_set) */
    static native void decoupleSet(boolean on);
    /** Hold 60 fps while the game runs (games whose profile has fps_steps: Prefs.steps; hle_fpslock.c nxhost_fps_hold60_set) */
    static native void hold60Set(boolean on);
    /** A cheat on or off while the game runs, by its key (Cheats.Entry.key: the name, "Name #2" for a duplicate's second entry), for a game started with its Cheats switch on
     *  (hle_cheats.c nxhost_cheat_set, which also rewrites the folder's &lt;build&gt;.enabled): 1 now in that state, 0 no plain cheat, -1 no such key, -2 not in this host */
    static native int cheatSet(String key, boolean on);
    /** 3DECKER-NX: every cheat's state while the game runs, a line each: "key \t state \t flags \t reason" (hle_cheats.c nxhost_cheat_status; read by Cheats.status); null when no
     *  cheat file is loaded or this host has no such call */
    static String cheatStatus() { byte[] b = cheatStatusUtf8(); return b == null || b.length == 0 ? null : new String(b, java.nio.charset.StandardCharsets.UTF_8); }
    private static native byte[] cheatStatusUtf8();
    /** 3DECKER-NX: the game's &lt;build&gt;.txt read again while the game runs, the switches kept (nxhost_cheats_reload): the entries loaded, -1 a file that cannot be read (all as it was),
     *  -2 not in this host */
    static native int cheatsReload();
    /** Game resolution while the game runs, for a game with graphics_scale rows (Profile.resolutionLive): the graphics scale (0-2, -1 following the operation mode) and the operation mode
     *  (0 handheld, 1 console, -1 the profile's own); the host posts the console's change notifications and the game queries them again (hle_oe.c nxhost_graphics_mode_set). False when this host has no such call */
    static native boolean graphicsModeSet(int scale, int opmode);
    /** Game resolution while the game runs with a graphics size too (DM_GRAPHICS_SIZE, a game whose size gate draws below its scales; 0x0 the game's own): the scale, mode and size
     *  set together, one round of notifications (hle_oe.c nxhost_graphics_set). False when this host has no such call */
    static native boolean graphicsStateSet(int scale, int opmode, int width, int height);
    /** Profile.resolutionLive's {scale, mode, width, height} while the game runs */
    static boolean graphicsSet(int[] m) { return graphicsStateSet(m[0], m[1], m[2], m[3]); }
    /** Resolution and Upscaling quality while the game runs, for a game with a render_cfg row (Profile.renderCfg): the output height (0 Original), the render scale in percent and the
     *  graphics quality (1 quality, 0 performance), -1 keeping one; the host writes them at the game's next notification 31, clamped to the render target pool the game started with
     *  (hle_render.c nxhost_render_set). False when this host has no such call */
    static native boolean renderSet(int outh, int pct, int quality);
    /** Donkey Kong Bananza's dynamic resolution range while it runs, % of the window (probe.c nxhost_drs_set); 100, 100 = off (the native size) */
    static native void drsSet(int minPct, int maxPct);
    /** Whether the running game has dispatched a neural upscaler network that the Upscaler can replace (vka_draw.c nxhost_ndsr_status): 1 yes, 0 not yet, -1 this host cannot say */
    static native int ndsrStatus();
    static native int prepareProgress();
    /** The shader libraries made ahead (vka_pso.c nxhost_pso_libs_progress): percent of the programs queued so far, -1 off or nothing waiting */
    static native int psoLibsProgress();
    static native int sourceProgress();
    static native long[] computeCacheReport();
    /** Headless import pass: compute pipelines only, graphics need actual draw state. */
    static native int prepareCompute(java.util.function.IntSupplier workerLimit);
    static native void stopImport();
    /** The FSR 4.1 Lite mode's state for the overlay (vka_ndsr_fsr4.inc nxhost_fsr4_status): whether the NPU or the GPU runs it, or why not; empty when the mode is not in use */
    static native String fsr4Status(boolean mode, boolean time, boolean size);
    static native int npuProbe(String dspDir);
    /** The skipped-work warning (vka_exec.c nxhost_skip_status): "<percent> <causes>" once the replay skipped a large share of the game's draws for causes of the GPU driver or for shaders missing from the pack, "" before or when it is off; SkipNotice reads it */
    static native String skipStatus();
    /** The compiling-shaders screen (vka_pso.c nxhost_pso_prepare_status): "<checked> <total> <seconds left or -1>" while the host's boot hold runs (DM_VK_PREPARE), "" otherwise or from a host without it; PrepareScreen reads it */
    static native String prepareStatus();
    /** Ends the boot hold: the game goes on and the rest of the pipelines are made beside it (vka_pso.c nxhost_pso_prepare_skip; nothing from a host without it) */
    static native void prepareSkip();
    // ---- Mario Kart World's race map (KartCompanionView; dm/host/android/mkw_map.c). Asking for the map is what turns the reading on; it stops 2 s after the last ask ----
    /** The game's map and the racers' icons on it as numbers (mkw_map.h mkm_read); returns how many, 0: nothing now */
    static native int kartMap(float[] out);
    /** "place=5 lap=2/3 coins=12 items=… behind=… time=… faces=…", each part only while it is known; null: nothing now */
    static native String kartHud();
    /** The course map files the game opened, the newest first, one a line; null: none */
    static native String kartMaps();
    /** A picture of the player's own game file ("<file>", or "<archive>#<file in it>#<texture>") into out, for KartPictures; 0: it is there. Reads and unpacks: not on the main thread */
    static native int kartPicture(String rel, String out);
    // ---- Ocarina of Time's map (OcarinaMapView; dm/host/android/oot_map.c). Nothing is read until it is asked for ----
    /** "other" (another version of the game), "none" (no save loaded) or "<area> <has a place> <x> <y> <z> <has a direction> <yaw>"; null: no game yet */
    static native String ootLive();
    /** An area's measures, floors and things, a line each (oot_map.h oot_text); null: no map of it. The first call reads files: not on the main thread */
    static native String ootArea(String name);
    /** As kartPicture, for a file under UI/CustomTex/Map/; -2: the game has no such file */
    static native int ootPicture(String rel, String out);
}
