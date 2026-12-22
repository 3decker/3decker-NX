package dev.nxnative.android;

import android.content.Intent;
import android.content.res.Configuration;
import android.net.Uri;
import android.opengl.GLSurfaceView;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.FrameLayout;
import android.widget.Toast;

import androidx.activity.ComponentActivity;

import com.swordfish.libretrodroid.GLRetroView;
import com.swordfish.libretrodroid.GLRetroViewData;
import com.swordfish.libretrodroid.Variable;
import com.swordfish.libretrodroid.ViewportAlignment;
import com.swordfish.radialgamepad.library.RadialGamePad;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

import dev.nxnative.gba.GbaBridge;
import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: the Game Boy, Game Boy Color and Game Boy Advance game screen (Gba, android/gbalib): LibretroDroid's GLRetroView running the mGBA libretro
 * core, RadialGamePad's two halves over it, and physical controllers. In its own process, :retro (the library's manifest): LibretroDroid keeps one session
 * per process and a core is not unloaded cleanly, so the process ends with the game (finish → onDestroy). The battery save is written at every pause and
 * at the end; one save state per game (the pause menu). Only built into an APK that has android/gbalib's AARs (build.gradle adds src/gba/java then).
 */
public final class GbaActivity extends ComponentActivity {
    private static final String TAG = "nxgba";
    private static final String CORE = "libmgba_libretro_android.so";   // in the APK's lib/arm64-v8a, opened by name (libraries are not extracted)

    private GLRetroView view;
    private RadialGamePad left, right;
    private String path, name, saveName;
    private File saveFile, stateFile;
    private volatile boolean loaded;   // the first frame was drawn: the core has the game, its save can be read and written
    private boolean menuOpen, fast, padsHidden, byController;
    private float crossX, crossY;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        Intent in = getIntent();
        path = in.getStringExtra("path");
        name = in.getStringExtra("tdx_name");
        String file = in.getStringExtra("file");
        if (path == null) { finish(); return; }
        if (name == null) name = file != null ? file : "Game Boy";
        saveName = Gba.saveName(file != null ? file : new File(Uri.parse(path).getPath() == null ? path : Uri.parse(path).getPath()).getName());
        File dir = Gba.dir(this);
        saveFile = new File(new File(dir, "saves"), saveName + ".srm");
        stateFile = new File(new File(dir, "states"), saveName + ".state");

        byte[] rom;
        try { rom = readGame(); }
        catch (IOException | RuntimeException e) {
            Log.w(TAG, "game not read: " + e);
            rom = null;
        }
        if (rom == null || rom.length == 0) {
            fail(Lang.any(this, "This file could not be read as a Game Boy game."));
            return;
        }
        boolean advance = rom.length > 0xC0 && isGba(rom);

        GLRetroViewData data = new GLRetroViewData(this);
        data.setCoreFilePath(CORE);
        data.setGameFileBytes(rom);
        data.setSystemDirectory(new File(dir, "system").getAbsolutePath());
        data.setSavesDirectory(new File(dir, "saves").getAbsolutePath());
        data.setVariables(new Variable[] {new Variable("mgba_skip_bios", "ON", null)});
        data.setSaveRAMState(readFile(saveFile));
        data.setPreferLowLatencyAudio(true);
        data.setRumbleEventsEnabled(false);
        data.setViewportAlignment(portrait() ? ViewportAlignment.TOP : ViewportAlignment.CENTER);

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(0xFF000000);
        view = new GLRetroView(this, data);
        view.setContentDescription(name);
        getLifecycle().addObserver(view);
        root.addView(view, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        left = GbaBridge.left(this, advance, Lang.any(this, "Select"), Lang.any(this, "Menu"));
        right = GbaBridge.right(this, advance, Lang.any(this, "Start"));
        root.addView(left, padPlace(true));
        root.addView(right, padPlace(false));
        setContentView(root);
        immersive();

        GbaBridge.watch(this, view, new GbaBridge.ViewListener() {
            @Override public void onFirstFrame() { loaded = true; }
            @Override public void onError(int code) {
                Log.w(TAG, "LibretroDroid error " + code);
                fail(code == GLRetroView.ERROR_LOAD_GAME ? Lang.any(GbaActivity.this, "This file could not be read as a Game Boy game.")
                        : Lang.format(GbaActivity.this, "The Game Boy emulator stopped (error {}).", code));
            }
        });
        GbaBridge.PadListener pads = new GbaBridge.PadListener() {
            @Override public void onButton(int key, boolean pressed) {
                if (key == GbaBridge.MENU) { if (!pressed) menu(); return; }
                view.sendKeyEvent(pressed ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, key, 0);
            }
            @Override public void onCross(float x, float y) { view.sendMotionEvent(GLRetroView.MOTION_SOURCE_DPAD, x, y, 0); }
        };
        GbaBridge.listen(this, left, pads);
        GbaBridge.listen(this, right, pads);
        Log.i(TAG, "started " + (advance ? "GBA" : "GB/GBC") + " game, " + rom.length + " bytes");
    }

    private boolean portrait() {
        Configuration c = getResources().getConfiguration();
        return c.screenHeightDp > c.screenWidthDp;
    }

    /** A half of the gamepad: in the bottom corners, as wide as half the narrow side at most */
    private FrameLayout.LayoutParams padPlace(boolean leftSide) {
        Configuration c = getResources().getConfiguration();
        int dp = Math.min(240, Math.min(c.screenWidthDp / 2, c.screenHeightDp / 2));
        int px = (int) (dp * getResources().getDisplayMetrics().density);
        FrameLayout.LayoutParams p = new FrameLayout.LayoutParams(px, px, Gravity.BOTTOM | (leftSide ? Gravity.START : Gravity.END));
        p.bottomMargin = (int) (16 * getResources().getDisplayMetrics().density);
        return p;
    }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        if (view == null) return;
        view.setViewportAlignment(portrait() ? ViewportAlignment.TOP : ViewportAlignment.CENTER);
        left.setLayoutParams(padPlace(true));
        right.setLayoutParams(padPlace(false));
    }

    private void immersive() {
        WindowInsetsController w = getWindow().getInsetsController();
        if (w == null) return;
        w.hide(WindowInsets.Type.systemBars());
        w.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
    }

    @Override public void onWindowFocusChanged(boolean focus) { super.onWindowFocusChanged(focus); if (focus) immersive(); }

    /** The game's bytes: the file itself, or a .zip's first Game Boy entry (a cartridge is 32 MB at most) */
    private byte[] readGame() throws IOException {
        boolean zip = path.toLowerCase(java.util.Locale.ROOT).endsWith(".zip");
        try (InputStream raw = path.startsWith("content://") ? getContentResolver().openInputStream(Uri.parse(path)) : new FileInputStream(path)) {
            if (raw == null) return null;
            if (!zip) return readAll(raw);
            try (ZipInputStream z = new ZipInputStream(raw)) {
                for (ZipEntry e; (e = z.getNextEntry()) != null; ) if (!e.isDirectory() && Gba.kind(e.getName()) != null) return readAll(z);
            }
            return null;
        }
    }

    private static byte[] readAll(InputStream in) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream(1 << 20);
        byte[] b = new byte[1 << 16];
        for (int n; (n = in.read(b)) > 0; ) {
            o.write(b, 0, n);
            if (o.size() > (64 << 20)) throw new IOException("larger than any cartridge");
        }
        return o.toByteArray();
    }

    /** A Game Boy Advance cartridge: its header's fixed value 0x96 at 0xB2 (a Game Boy's header is at 0x100) */
    private static boolean isGba(byte[] rom) { return (rom[0xB2] & 0xFF) == 0x96; }

    private static byte[] readFile(File f) {
        try { return f.isFile() ? Files.readAllBytes(f.toPath()) : null; } catch (IOException e) { return null; }
    }

    private static boolean writeFile(File f, byte[] b) {
        if (b == null || b.length == 0) return false;
        File tmp = new File(f.getPath() + ".tmp");
        try (FileOutputStream o = new FileOutputStream(tmp)) { o.write(b); o.getFD().sync(); }
        catch (IOException e) { return false; }
        return tmp.renameTo(f);
    }

    /** The battery save to its file (a game without one has none); called on the main thread: the core is locked while it is read */
    private void saveBattery() {
        if (!loaded || view == null) return;
        try { writeFile(saveFile, view.serializeSRAM(false)); } catch (RuntimeException e) { Log.w(TAG, "battery save: " + e); }
    }

    @Override protected void onPause() {
        saveBattery();
        super.onPause();
    }

    @Override protected void onDestroy() {
        saveBattery();
        super.onDestroy();
        // LibretroDroid's session and the core belong to this process: it ends with the game, so the next game starts in a fresh one
        if (isFinishing()) android.os.Process.killProcess(android.os.Process.myPid());
    }

    /** Another game asked for while this one is open: this one is saved and closed, and GbaRelaunch (the app's process) starts the other once it is gone */
    @Override protected void onNewIntent(Intent next) {
        super.onNewIntent(next);
        String p = next.getStringExtra("path");
        if (p == null || p.equals(path)) return;
        saveBattery();
        startActivity(new Intent(next).setClassName(this, "dev.nxnative.android.GbaRelaunch"));
        finishAndRemoveTask();
    }

    // ---- The pause menu ----

    private void pauseGame(boolean on) {
        if (view == null) return;
        view.setRenderMode(on ? GLSurfaceView.RENDERMODE_WHEN_DIRTY : GLSurfaceView.RENDERMODE_CONTINUOUSLY);
        view.setAudioEnabled(!on);
    }

    private void menu() {
        if (menuOpen || view == null) return;
        menuOpen = true;
        pauseGame(true);
        boolean hasState = stateFile.isFile();
        String[] items = {
                Lang.any(this, "Resume"),
                Lang.any(this, "Save state"),
                hasState ? Lang.any(this, "Load state") : Lang.any(this, "Load state (none yet)"),
                fast ? Lang.any(this, "Normal speed") : Lang.any(this, "Fast forward"),
                padsHidden ? Lang.any(this, "Show on-screen buttons") : Lang.any(this, "Hide on-screen buttons"),
                Lang.any(this, "Restart game"),
                Lang.any(this, "Report this game"),
                Lang.any(this, "Close game"),
        };
        new dev.peanuts.ui.Sheet(this).setTitle(name).setItems(items, (d, w) -> {
            switch (w) {
                case 1: saveState(); break;
                case 2: if (hasState) loadState(); break;
                case 3: fast = !fast; view.setFrameSpeed(fast ? 2 : 1); break;
                case 4: showPads(padsHidden); break;
                case 5: if (loaded) view.reset(false); break;
                case 6: startActivity(new Intent().setClassName(this, "dev.nxnative.android.EmuReportActivity").putExtra("console", OtherGames.GBA).putExtra("name", name)); break;
                case 7: finish(); break;
                default: break;
            }
        }).setOnDismissListener(d -> { menuOpen = false; if (!isFinishing()) pauseGame(false); }).show();
    }

    private void saveState() {
        if (!loaded) return;
        boolean ok;
        try { ok = writeFile(stateFile, view.serializeState(false)); } catch (RuntimeException e) { ok = false; }
        toast(ok ? Lang.any(this, "State saved") : Lang.any(this, "The state could not be saved"));
    }

    private void loadState() {
        if (!loaded) return;
        byte[] b = readFile(stateFile);
        boolean ok;
        try { ok = b != null && view.unserializeState(b, false); } catch (RuntimeException e) { ok = false; }
        toast(ok ? Lang.any(this, "State loaded") : Lang.any(this, "The state could not be loaded"));
    }

    private void toast(String s) { dev.peanuts.ui.Toasts.makeText(this, s, Toast.LENGTH_SHORT).show(); }

    private void fail(String why) {
        if (isFinishing()) return;
        new dev.peanuts.ui.Sheet(this).setTitle(name).setMessage(why).setPositiveButton(Lang.any(this, "OK"), (d, w) -> finish())
                .setOnDismissListener(d -> finish()).show();
    }

    private void showPads(boolean on) {
        padsHidden = !on;
        byController = false;
        if (left != null) left.setVisibility(on ? View.VISIBLE : View.GONE);
        if (right != null) right.setVisibility(on ? View.VISIBLE : View.GONE);
    }

    // ---- Physical controllers ----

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

    /** A controller's key as the RetroPad's (positional: the right face button is A, the lower one B, as LibretroDroid's own mapping); L2/R2 also L/R (pure) */
    static int retroKey(int k) {
        switch (k) {
            case KeyEvent.KEYCODE_BUTTON_A: return KeyEvent.KEYCODE_BUTTON_B;
            case KeyEvent.KEYCODE_BUTTON_B: return KeyEvent.KEYCODE_BUTTON_A;
            case KeyEvent.KEYCODE_BUTTON_X: return KeyEvent.KEYCODE_BUTTON_Y;
            case KeyEvent.KEYCODE_BUTTON_Y: return KeyEvent.KEYCODE_BUTTON_X;
            case KeyEvent.KEYCODE_BUTTON_L2: return KeyEvent.KEYCODE_BUTTON_L1;
            case KeyEvent.KEYCODE_BUTTON_R2: return KeyEvent.KEYCODE_BUTTON_R1;
            default: return k;
        }
    }

    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        int k = e.getKeyCode();
        if (view != null && !menuOpen && gamepadKey(k)) {
            if (e.getRepeatCount() == 0) {
                if (!padsHidden && e.getAction() == KeyEvent.ACTION_DOWN && (e.getSource() & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD) {   // a controller: the screen is the game's
                    showPads(false);
                    byController = true;
                }
                view.sendKeyEvent(e.getAction(), retroKey(k), 0);
            }
            return true;
        }
        if ((k == KeyEvent.KEYCODE_BACK || k == KeyEvent.KEYCODE_BUTTON_MODE) && !menuOpen) {
            if (e.getAction() == KeyEvent.ACTION_UP) menu();
            return true;
        }
        return super.dispatchKeyEvent(e);
    }

    @Override public boolean dispatchGenericMotionEvent(MotionEvent e) {
        if (view != null && !menuOpen && (e.getSource() & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK && e.getAction() == MotionEvent.ACTION_MOVE) {
            // the hat, else the left stick past half its travel, as the cross
            float x = e.getAxisValue(MotionEvent.AXIS_HAT_X), y = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
            if (x == 0 && y == 0) {
                float sx = e.getAxisValue(MotionEvent.AXIS_X), sy = e.getAxisValue(MotionEvent.AXIS_Y);
                x = Math.abs(sx) > 0.5f ? Math.signum(sx) : 0;
                y = Math.abs(sy) > 0.5f ? Math.signum(sy) : 0;
            }
            if (x != crossX || y != crossY) {
                crossX = x; crossY = y;
                view.sendMotionEvent(GLRetroView.MOTION_SOURCE_DPAD, x, y, 0);
            }
            return true;
        }
        return super.dispatchGenericMotionEvent(e);
    }

    @Override public boolean dispatchTouchEvent(MotionEvent e) {
        if (padsHidden && byController && e.getActionMasked() == MotionEvent.ACTION_DOWN && !menuOpen) { showPads(true); return true; }   // the controller put away: a touch brings the buttons back
        return super.dispatchTouchEvent(e);
    }
}
