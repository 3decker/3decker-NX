package dev.nxnative.android;

import android.content.Intent;
import android.content.res.Configuration;
import android.hardware.input.InputManager;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;

import androidx.activity.ComponentActivity;
import androidx.lifecycle.Lifecycle;

import com.swordfish.libretrodroid.GLRetroView;
import com.swordfish.libretrodroid.GLRetroViewData;
import com.swordfish.libretrodroid.Variable;
import com.swordfish.libretrodroid.ViewportAlignment;
import com.swordfish.radialgamepad.library.RadialGamePad;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import dev.nxnative.n64.N64Bridge;
import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX (a first version, android/n64lib/README.md): the Nintendo 64 game screen. LibretroDroid's GLRetroView running mupen64plus-next built without
 * GLideN64: paraLLEl-RDP draws on Vulkan (LibretroDroid's Vulkan bridge hands each frame to its GL screen), paraLLEl-RSP runs the RSP. RadialGamePad's two
 * halves over it, and physical controllers. In its own process, :n64: LibretroDroid keeps one session per process, so the process ends with the game.
 * Only built into an APK that has android/n64lib's AARs (build.gradle adds src/n64/java then).
 */
public final class N64Activity extends ComponentActivity {
    private static final String TAG = "nxn64";
    private static final String CORE = "libmupen64plus_next_libretro_android.so";

    private GLRetroView view;
    private RadialGamePad left, right;
    private String path, name;
    private File dir;
    private RetroPlay play;      // save states, the automatic one, fast forward
    private RetroPanel panel;    // 3DECKER-NX: buttons on a handheld's second screen
    private RetroSave battery;   // the battery save on disk
    private volatile boolean loaded;
    private boolean menuOpen, padsHidden, byController;

    @Override protected void onCreate(Bundle saved) {
        dev.peanuts.ui.Themes.apply(this);   // ThemeStart runs in the app's own process only: without the theme's colours the sheets' tabs and sliders are magenta
        super.onCreate(saved);
        RetroScreen.turn(this);
        Intent in = getIntent();
        path = in.getStringExtra("path");
        name = in.getStringExtra("tdx_name");
        String file = in.getStringExtra("file");
        if (path == null) { finish(); return; }
        if (name == null) name = file != null ? file : "Nintendo 64";
        String saveName = N64.saveName(file != null ? file : new File(Uri.parse(path).getPath() == null ? path : Uri.parse(path).getPath()).getName());
        dir = N64.dir(this);
        play = new RetroPlay(this, host, OtherGames.N64K, name, dir, saveName);
        panel = new RetroPanel(this, play, host, this::menu);
        try { battery = RetroSave.open(new File(new File(dir, "saves"), saveName + ".srm")); }
        catch (IOException | RuntimeException e) {   // never start a game over a save that is there but cannot be read
            Log.w(TAG, "battery save not read: " + e);
            fail(Lang.any(this, "The game was not started because its save could not be read: playing on would write a new one over it. Restart the phone and try again."));
            return;
        }

        getSystemService(InputManager.class).registerInputDeviceListener(devices, null);
        waiting();
        new Thread(() -> {   // up to 64 MB, from a document
            byte[] rom;
            try { rom = readGame(); }
            catch (IOException | RuntimeException e) { Log.w(TAG, "game not read: " + e); rom = null; }
            byte[] game = rom;
            String mark = rom == null ? "" : RetroState.game(rom, rom.length);
            runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) { play.game(mark); prepare(game); } });
        }, "n64-read").start();
    }

    /** A black screen while the game is read off the main thread; words on it only when that takes a moment */
    private void waiting() { setContentView(RetroScreen.waiting(this)); immersive(); }

    /** The game's bytes are here: the Vulkan driver, then the game */
    private void prepare(byte[] rom) {
        if (rom == null || rom.length < 0x1000) {
            fail(Lang.any(this, "This file could not be read as a Nintendo 64 game."));
            return;
        }

        // The Vulkan driver paraLLEl-RDP runs on. Qualcomm's own driver fails to build its compute shaders ("Shader compilation failed for shaderType: 5"
        // on an Adreno 750, driver 0762.48.1: a black picture), so on an Adreno it runs on an installed Turnip, loaded as the Switch engines load one
        boolean adreno = new File("/sys/class/kgsl/kgsl-3d0").exists();
        GpuDriver.Info driver = driver(adreno);
        setEnv("TDX_VK_DRIVER_DIR", driver != null ? driver.dir.getPath() : "");
        setEnv("TDX_VK_DRIVER_LIB", driver != null ? driver.library : "");
        String hooks = driver != null ? GpuDriver.hookDir(this) : null;
        setEnv("TDX_VK_HOOKDIR", hooks != null ? hooks : "");
        if (driver == null && adreno) {   // paraLLEl-RDP's switches that avoid subgroup and 8/16-bit arithmetic: the cheaper paths, if Qualcomm's compiler takes them
            setEnv("PARALLEL_RDP_SUBGROUP", "0");
            setEnv("PARALLEL_RDP_SMALL_TYPES", "0");
        }
        overrides(new File(dir, "rdp_env.txt"));
        Log.i(TAG, "Vulkan driver: " + (driver != null ? driver.label() + " (" + driver.dir + ")" + (hooks != null ? ", hooks in " + hooks : "") : "system")
                + (adreno ? ", Adreno" : ", not an Adreno"));
        if (driver == null) {   // without Turnip the picture is likely to stay black: say so first, with the way out
            new dev.peanuts.ui.Sheet(this).setTitle("Nintendo 64")
                    .setMessage(adreno ? Lang.any(this, "Nintendo 64 needs a Turnip GPU driver on this phone: with the phone's own driver the picture stays black. Install one in Settings › GPU driver › Add a driver, then open the game again.")
                            : Lang.any(this, "Nintendo 64 is a test version that runs on Vulkan, and it has only been tried on Adreno GPUs with Turnip. On this phone the picture may stay black."))
                    .setPositiveButton(Lang.any(this, "Try anyway"), (d, w) -> start(rom))
                    .setNegativeButton(Lang.any(this, "Close"), (d, w) -> finish())
                    .setOnCancelListener(d -> finish()).show();
            return;
        }
        start(rom);
    }

    /** The custom driver for Nintendo 64: the player's own pick for it (GPU driver key "n64"; SYSTEM for the phone's), else the default pick when it is a
     *  custom driver, else on an Adreno the first installed Turnip; null = the system driver */
    private GpuDriver.Info driver(boolean adreno) {
        String pick = GpuDriver.choice(this, OtherGames.N64K);
        java.util.List<GpuDriver.Info> installed = GpuDriver.installed(this);
        if (GpuDriver.SYSTEM.equals(pick)) return null;
        if (pick != null) for (GpuDriver.Info i : installed) if (i.dir.getName().equals(pick)) return i;
        GpuDriver.Info def = GpuDriver.selected(this);
        if (def != null && GpuDriver.otherGpu(this, def) == null) return def;   // the default pick may be for another GPU (a Turnip on a Mali phone)
        if (!adreno) return null;
        for (GpuDriver.Info i : installed) {
            String n = (i.name + " " + i.vendor + " " + i.library).toLowerCase(java.util.Locale.ROOT);
            if (i.library.startsWith("vulkan.ad") || n.contains("turnip") || n.contains("mesa")) return i;
        }
        return null;
    }

    private static void setEnv(String k, String v) {
        try { android.system.Os.setenv(k, v, true); } catch (android.system.ErrnoException e) { Log.w(TAG, "setenv " + k + ": " + e); }
    }

    /** n64/rdp_env.txt in the app's files folder: KEY=VALUE lines for paraLLEl-RDP, Turnip and the driver choice, read at each start (for tests) */
    private static void overrides(File f) {
        if (!f.isFile()) return;
        try {
            for (String line : Files.readAllLines(f.toPath())) {
                line = line.trim();
                int eq = line.indexOf('=');
                if (line.startsWith("#") || eq <= 0) continue;
                String k = line.substring(0, eq).trim();
                if (!k.matches("(PARALLEL_RDP_|GRANITE_|TU_|FD_|MESA_|TDX_VK_)[A-Z0-9_]*")) continue;
                setEnv(k, line.substring(eq + 1).trim());
                Log.i(TAG, "rdp_env.txt: " + k);
            }
        } catch (IOException e) {
            Log.w(TAG, "rdp_env.txt: " + e);
        }
    }

    private void start(byte[] rom) {
        GLRetroViewData data = new GLRetroViewData(this);
        data.setCoreFilePath(CORE);
        data.setGameFileBytes(rom);
        data.setSystemDirectory(new File(dir, "system").getAbsolutePath());
        data.setSavesDirectory(new File(dir, "saves").getAbsolutePath());
        // paraLLEl-RDP and paraLLEl-RSP: this build has no other renderer (no GLideN64, no Angrylion)
        data.setVariables(new Variable[] {
                new Variable("mupen64plus-rdp-plugin", "parallel", null),
                new Variable("mupen64plus-rsp-plugin", "parallel", null),
                new Variable("mupen64plus-parallel-rdp-upscaling", RetroLook.SCALES[RetroPicture.look(this, OtherGames.N64K).scale], null),
                new Variable("mupen64plus-cpucore", "dynamic_recompiler", null),
        });
        data.setSaveRAMState(battery.bytes());
        data.setPreferLowLatencyAudio(true);
        data.setRumbleEventsEnabled(false);
        data.setViewportAlignment(portrait() ? ViewportAlignment.TOP : ViewportAlignment.CENTER);
        data.setShader(RetroView.shader(RetroPicture.look(this, OtherGames.N64K)));   // Picture
        picture = new RetroView(this, OtherGames.N64K);

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(0xFF000000);
        view = new GLRetroView(this, data);
        view.setContentDescription(name);
        getLifecycle().addObserver(view);
        root.addView(view, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        left = N64Bridge.left(this, Lang.any(this, "Menu"));
        right = N64Bridge.right(this, Lang.any(this, "Start"));
        root.addView(left);
        root.addView(right);
        RetroPads.apply(this, OtherGames.N64K, left, right);   // the player's size, opacity and place (the pause menu)
        view.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> place());
        setContentView(root);
        immersive();

        N64Bridge.watch(this, view, new N64Bridge.ViewListener() {
            @Override public void onFirstFrame() { loaded = true; play.started(view, battery.bytes()); play.autosave(battery); panel.started(); }
            @Override public void onError(int code) {
                Log.w(TAG, "LibretroDroid error " + code);
                play.stopped();
                fail(code == GLRetroView.ERROR_LOAD_GAME ? Lang.any(N64Activity.this, "This file could not be read as a Nintendo 64 game.")
                        : Lang.format(N64Activity.this, "The Nintendo 64 emulator stopped (error {}).", code));
            }
        });
        N64Bridge.PadListener pads = new N64Bridge.PadListener() {
            @Override public void onButton(int key, boolean pressed) {
                if (key == N64Bridge.MENU) { if (!pressed) menu(); return; }
                view.sendKeyEvent(pressed ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, key, 0);
            }
            @Override public void onStick(int which, float x, float y) {
                view.sendMotionEvent(which == N64Bridge.STICK ? GLRetroView.MOTION_SOURCE_ANALOG_LEFT : GLRetroView.MOTION_SOURCE_ANALOG_RIGHT, x, y, 0);
            }
        };
        N64Bridge.listen(this, left, pads);
        N64Bridge.listen(this, right, pads);
        Log.i(TAG, "started a Nintendo 64 game, " + rom.length + " bytes");
    }

    private boolean portrait() { return RetroScreen.portrait(this); }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        RetroScreen.turn(this);   // a fold: the other screen may want the other answer
        if (view == null) return;
        RetroPads.apply(this, OtherGames.N64K, left, right);
        view.post(this::place);   // the view has its new size by then
    }

    private RetroView picture;   // the player's Picture settings on the view

    private void place() { if (view != null && picture != null) picture.place(view, portrait(), RetroView.shown(left)); }

    /** A choice in Picture: seen at once behind it, with one frame of the paused game */
    private void pictureChanged() {
        picture.filter(view);
        place();
        view.requestRender();
    }

    private void immersive() { RetroScreen.immersive(this); }

    @Override public void onWindowFocusChanged(boolean focus) { super.onWindowFocusChanged(focus); if (focus) immersive(); else letGo(); }

    private final RetroKeys held = new RetroKeys();

    /** The controller's buttons, cross and sticks at rest: what is let go from now on is told to another window (RetroKeys) */
    private void letGo() {
        if (view == null) return;
        held.letGo(k -> view.sendKeyEvent(KeyEvent.ACTION_UP, k, 0));
        triggers[0] = triggers[1] = false;
        for (N64Pad p : pads.values()) if (p != null) p.clear();
        if (!held.axesLetGo()) return;   // the on-screen stick is let go by its own touch
        view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_LEFT, 0, 0, 0);
        view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_RIGHT, 0, 0, 0);
        view.sendMotionEvent(GLRetroView.MOTION_SOURCE_DPAD, 0, 0, 0);
    }

    /** The game file's bytes (.z64, .n64 or .v64: the core reads all three byte orders); a cartridge is 64 MB at most */
    private byte[] readGame() throws IOException {
        try (InputStream raw = path.startsWith("content://") ? getContentResolver().openInputStream(Uri.parse(path)) : new FileInputStream(path)) {
            if (raw == null) return null;
            ByteArrayOutputStream o = new ByteArrayOutputStream(8 << 20);
            byte[] b = new byte[1 << 16];
            for (int n; (n = raw.read(b)) > 0; ) {
                o.write(b, 0, n);
                if (o.size() > (64 << 20)) throw new IOException("larger than any cartridge");
            }
            return o.toByteArray();
        }
    }

    private void saveBattery() {
        if (!loaded || view == null) return;
        play.autosaveOff();   // this is the last write until the game is back on the screen
        try {
            byte[] now = view.serializeSRAM(false);
            boolean written = battery.write(now);
            play.battery(now, written);
        } catch (RuntimeException e) { Log.w(TAG, "battery save: " + e); }
    }

    /** The buttons may have been changed in the app meanwhile */
    @Override protected void onResume() {
        super.onResume();
        buttonsChanged();
    }

    @Override protected void onPause() {
        saveBattery();
        if (play != null && battery != null) play.left(battery.bytes());   // after it: the automatic state notes the save it goes with
        super.onPause();
    }

    /** No SRAM save here: GLRetroView's own ON_DESTROY observer has already destroyed the core by now (it runs before this method), and
     *  serializeSRAM then read a null core (SIGSEGV on "Close game"). onPause, which always comes first, saved it while the core was alive. */
    @Override protected void onDestroy() {
        loaded = false;
        getSystemService(InputManager.class).unregisterInputDeviceListener(devices);
        super.onDestroy();
        if (play != null) play.close();
        if (isFinishing()) android.os.Process.killProcess(android.os.Process.myPid());
    }

    /** Another game asked for while this one is open: this one is saved and closed, and GbaRelaunch (the app's process) starts the other once it is gone */
    @Override protected void onNewIntent(Intent next) {
        super.onNewIntent(next);
        String p = next.getStringExtra("path");
        if (p == null || p.equals(path)) return;
        saveBattery();
        startActivity(new Intent(next).setClassName(this, "dev.nxnative.android.GbaRelaunch").putExtra(GbaRelaunch.SCREEN, N64.SCREEN));
        finishAndRemoveTask();
    }

    private void pauseGame(boolean on) { RetroScreen.pause(view, on); }

    private void menu() {
        if (menuOpen || view == null) return;
        if (loaded) play.menuOpens();   // before the game stands still
        menuOpen = true;
        pauseGame(true);
        List<String> items = new ArrayList<>();
        List<Runnable> acts = new ArrayList<>();
        items.add(Lang.any(this, "Resume")); acts.add(null);
        if (loaded) play.menu(items, acts);   // save state, load state, fast forward and its speed
        if (loaded) panel.menu(items, acts);   // 3DECKER-NX: buttons on the second screen
        items.add(padsHidden ? Lang.any(this, "Show on-screen buttons") : Lang.any(this, "Hide on-screen buttons")); acts.add(() -> showPads(padsHidden));
        items.add(Lang.any(this, "Restart game")); acts.add(() -> { if (loaded) view.reset(false); });
        items.add(Lang.any(this, "Button size and place")); acts.add(() -> { padSheet = true; if (padsHidden) showPads(true); RetroPads.sheet(this, OtherGames.N64K, () -> { RetroPads.apply(this, OtherGames.N64K, left, right); place(); }, () -> { padSheet = false; resumeAfterMenu(); }); });
        items.add(Lang.any(this, "Controller buttons")); acts.add(() -> { padSheet = true; N64PadUi.open(this, lastPad, this::buttonsChanged, () -> { padSheet = false; resumeAfterMenu(); }); });
        items.add(Lang.any(this, "Picture")); acts.add(() -> { padSheet = true; RetroPicture.sheet(this, OtherGames.N64K, this::pictureChanged, () -> { padSheet = false; resumeAfterMenu(); }); });
        items.add(Lang.any(this, "Report this game")); acts.add(() -> startActivity(new Intent().setClassName(this, "dev.nxnative.android.EmuReportActivity").putExtra("console", OtherGames.N64K).putExtra("name", name)));
        items.add(Lang.any(this, "Close game")); acts.add(this::finish);
        new dev.peanuts.ui.Sheet(this).setTitle(name).setItems(items.toArray(new String[0]), (d, w) -> {
            Runnable r = w >= 0 && w < acts.size() ? acts.get(w) : null;
            if (r != null) r.run();
        }).setOnDismissListener(d -> { if (!padSheet) resumeAfterMenu(); }).show();
    }

    /** The game's menu and its other sheets, for RetroPlay: the game stands still under them */
    private final RetroPlay.Host host = new RetroPlay.Host() {
        @Override public void sheet() { menuOpen = true; padSheet = true; pauseGame(true); }
        @Override public void closed() { padSheet = false; resumeAfterMenu(); }
        @Override public boolean playing() { return view != null && !menuOpen && getLifecycle().getCurrentState() == Lifecycle.State.RESUMED; }
    };

    private boolean padSheet;   // Button size and place, Picture or one of RetroPlay's is open over the paused game: the menu's end does not start it again

    private void resumeAfterMenu() { menuOpen = false; if (!isFinishing()) pauseGame(false); }

    private void fail(String why) { RetroScreen.fail(this, name, why); }

    private void showPads(boolean on) {
        padsHidden = !on;
        byController = false;
        if (left != null) left.setVisibility(on ? View.VISIBLE : View.GONE);
        if (right != null) right.setVisibility(on ? View.VISIBLE : View.GONE);
        place();
    }

    // ---- Physical controllers: buttons as the RetroPad's (positional, as GbaActivity.retroKey), the left stick as the N64 stick, the right one as C ----

    private static boolean gamepadKey(int k) {
        switch (k) {
            case KeyEvent.KEYCODE_DPAD_UP: case KeyEvent.KEYCODE_DPAD_DOWN: case KeyEvent.KEYCODE_DPAD_LEFT: case KeyEvent.KEYCODE_DPAD_RIGHT:
            case KeyEvent.KEYCODE_BUTTON_A: case KeyEvent.KEYCODE_BUTTON_B: case KeyEvent.KEYCODE_BUTTON_X: case KeyEvent.KEYCODE_BUTTON_Y:
            case KeyEvent.KEYCODE_BUTTON_L1: case KeyEvent.KEYCODE_BUTTON_R1: case KeyEvent.KEYCODE_BUTTON_L2: case KeyEvent.KEYCODE_BUTTON_R2:
            case KeyEvent.KEYCODE_BUTTON_START: case KeyEvent.KEYCODE_BUTTON_SELECT:
                return true;
            default:
                return false;
        }
    }

    private static int retroKey(int k) {
        switch (k) {
            case KeyEvent.KEYCODE_BUTTON_A: return KeyEvent.KEYCODE_BUTTON_B;
            case KeyEvent.KEYCODE_BUTTON_B: return KeyEvent.KEYCODE_BUTTON_A;
            case KeyEvent.KEYCODE_BUTTON_X: return KeyEvent.KEYCODE_BUTTON_Y;
            case KeyEvent.KEYCODE_BUTTON_Y: return KeyEvent.KEYCODE_BUTTON_X;
            default: return k;
        }
    }

    // A controller with buttons of the player's own (N64PadMap) goes through its N64Pad; one with the usual buttons through the fixed keys below, as always

    private final Map<Integer, N64Pad> pads = new HashMap<>();   // by device; null: the usual buttons
    private int lastPad;   // the controller used last, whose buttons the menu offers first

    private N64Pad pad(InputDevice d) {
        if (!dev.peanuts.controllers.PadPrefs.gamepad(d)) return null;
        lastPad = d.getId();
        if (!pads.containsKey(lastPad)) {
            N64PadMap m = N64PadMap.parse(dev.peanuts.controllers.PadPrefs.n64(this, d));
            pads.put(lastPad, m.usual() ? null : new N64Pad(m, core));
        }
        return pads.get(lastPad);
    }

    private final N64Pad.Out core = new N64Pad.Out() {
        @Override public void key(boolean down, int key) {
            held.sent(down, key);
            view.sendKeyEvent(down ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, key, 0);
        }
        @Override public void c(float x, float y) {
            held.axesSent();
            view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_RIGHT, x, y, 0);
        }
    };

    /** Other buttons from now on: what is held is let go first, by the buttons it was pressed with */
    private void buttonsChanged() {
        letGo();
        pads.clear();
    }

    /** A controller that leaves with a button or a stick held never says it was let go */
    private final InputManager.InputDeviceListener devices = new InputManager.InputDeviceListener() {
        @Override public void onInputDeviceAdded(int id) {}
        @Override public void onInputDeviceChanged(int id) {}
        @Override public void onInputDeviceRemoved(int id) {
            if (!pads.containsKey(id)) return;
            letGo();
            pads.remove(id);
            dev.peanuts.controllers.ZAxes.forget(id);
        }
    };

    /** The on-screen buttons go away at a controller's first press */
    private void byController(KeyEvent e) {
        if (padsHidden || e.getAction() != KeyEvent.ACTION_DOWN || (e.getSource() & InputDevice.SOURCE_GAMEPAD) != InputDevice.SOURCE_GAMEPAD) return;
        showPads(false);
        byController = true;
    }

    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        int k = e.getKeyCode();
        N64Pad own = view != null && !menuOpen ? pad(e.getDevice()) : null;
        if (own != null && own.takes(k)) {
            if (e.getRepeatCount() == 0) {
                byController(e);
                own.key(k, e.getAction() == KeyEvent.ACTION_DOWN);
            }
            return true;
        }
        if (view != null && !menuOpen && gamepadKey(k)) {
            if (e.getRepeatCount() == 0) {
                byController(e);
                held.sent(e.getAction() == KeyEvent.ACTION_DOWN, retroKey(k));
                view.sendKeyEvent(e.getAction(), retroKey(k), 0);
            }
            return true;
        }
        if ((k == KeyEvent.KEYCODE_BACK || k == KeyEvent.KEYCODE_BUTTON_MODE) && !menuOpen && view != null) {
            if (e.getAction() == KeyEvent.ACTION_UP) menu();
            return true;
        }
        return super.dispatchKeyEvent(e);
    }

    @Override public boolean dispatchGenericMotionEvent(MotionEvent e) {
        if (view != null && !menuOpen && (e.getSource() & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK && e.getAction() == MotionEvent.ACTION_MOVE) {
            held.axesSent();
            view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_LEFT, e.getAxisValue(MotionEvent.AXIS_X), e.getAxisValue(MotionEvent.AXIS_Y), 0);
            boolean zt = dev.peanuts.controllers.PadView.zTriggers(e);   // a pad Android has no layout for: its triggers on Z / RZ, its right stick on RX / RY (ZAxes)
            N64Pad own = pad(e.getDevice());
            if (own != null) {
                own.stick(e.getAxisValue(zt ? MotionEvent.AXIS_RX : MotionEvent.AXIS_Z), e.getAxisValue(zt ? MotionEvent.AXIS_RY : MotionEvent.AXIS_RZ));
                own.axes(N64PadUi.trigger(e, true), N64PadUi.trigger(e, false), e.getAxisValue(MotionEvent.AXIS_HAT_X), e.getAxisValue(MotionEvent.AXIS_HAT_Y));
                return true;
            }
            view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_RIGHT, e.getAxisValue(zt ? MotionEvent.AXIS_RX : MotionEvent.AXIS_Z), e.getAxisValue(zt ? MotionEvent.AXIS_RY : MotionEvent.AXIS_RZ), 0);
            view.sendMotionEvent(GLRetroView.MOTION_SOURCE_DPAD, e.getAxisValue(MotionEvent.AXIS_HAT_X), e.getAxisValue(MotionEvent.AXIS_HAT_Y), 0);
            // 3DECKER-NX: an Xbox controller's triggers are axes only, and Z is the left one
            trigger(0, zt ? dev.peanuts.controllers.ZAxes.pressed(e.getAxisValue(MotionEvent.AXIS_Z)) : Math.max(e.getAxisValue(MotionEvent.AXIS_LTRIGGER), e.getAxisValue(MotionEvent.AXIS_BRAKE)), KeyEvent.KEYCODE_BUTTON_L2);
            trigger(1, zt ? dev.peanuts.controllers.ZAxes.pressed(e.getAxisValue(MotionEvent.AXIS_RZ)) : Math.max(e.getAxisValue(MotionEvent.AXIS_RTRIGGER), e.getAxisValue(MotionEvent.AXIS_GAS)), KeyEvent.KEYCODE_BUTTON_R2);
            return true;
        }
        return super.dispatchGenericMotionEvent(e);
    }

    private final boolean[] triggers = new boolean[2];

    /** A trigger's axis as its button, sent when it changes (as GbaActivity's) */
    private void trigger(int which, float at, int key) {
        boolean down = triggers[which] ? at > 0.3f : at > 0.5f;
        if (down == triggers[which]) return;
        triggers[which] = down;
        held.sent(down, key);
        view.sendKeyEvent(down ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, key, 0);
    }

    @Override public boolean dispatchTouchEvent(MotionEvent e) {
        if (padsHidden && byController && e.getActionMasked() == MotionEvent.ACTION_DOWN && !menuOpen) { showPads(true); return true; }
        return super.dispatchTouchEvent(e);
    }
}
