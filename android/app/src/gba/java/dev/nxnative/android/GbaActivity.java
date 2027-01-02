package dev.nxnative.android;

import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.RectF;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.util.Log;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.Toast;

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
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

import dev.nxnative.gba.GbaBridge;
import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: the Game Boy, Game Boy Color and Game Boy Advance game screen (Gba, android/gbalib): LibretroDroid's GLRetroView running the mGBA libretro
 * core, RadialGamePad's two halves over it, and physical controllers. In its own process, :retro (the library's manifest): LibretroDroid keeps one session
 * per process and a core is not unloaded cleanly, so the process ends with the game (finish → onDestroy). The battery save is written while the game is played (RetroAutosave), at every pause and
 * at the end; the save states, the automatic one and fast forward are RetroPlay's. Only built into an APK that has android/gbalib's AARs (build.gradle adds src/gba/java then).
 * 3DECKER-NX: a Nintendo DS game (the intent's "console" is Nds.CONSOLE; android/ndslib) runs here too, on the melonDS DS core: both screens in one picture,
 * the bottom one touched as the DS's touch screen (LibretroDroid hands a touch on the picture to the core as its pointer), the DS's buttons, its folder nds/.
 * 3DECKER-NX: NES and Super Nintendo games (Nes.CONSOLE, Snes.CONSOLE; android/neslib) run here as a Game Boy's do, on the Nestopia and Supafaust cores, in nes/ and snes/.
 * 3DECKER-NX: Sega (Sega.CONSOLE; android/segalib) and PlayStation games (Ps1.CONSOLE; android/ps1lib) too, on the BlastEm and SwanStation cores, in sega/ and ps1/.
 * Both cores open the game by its path themselves: a cartridge is written to the app's cache under a name with its extension, a disc is RetroDiscs' work.
 * 3DECKER-NX: PSP games (Psp.CONSOLE; android/psplib), an experiment, run on the PPSSPP core in psp/. That core draws on a thread of its own and starts the game while the
 * first pictures are shown: what is different for it is under "PSP" below. Dreamcast games (Dc.CONSOLE; android/dclib), an experiment too, run on the Flycast core in dc/,
 * whose console runs on a thread of its own as well: "Dreamcast" below.
 */
public final class GbaActivity extends ComponentActivity {
    private static final String TAG = "nxgba";
    private static final String CORE = "libmgba_libretro_android.so";   // in the APK's lib/arm64-v8a, opened by name (libraries are not extracted)
    private static final String NDS_CORE = "libmelondsds_libretro_android.so";   // 3DECKER-NX: the Nintendo DS's (android/ndslib)
    private static final String NES_CORE = "libnestopia_libretro_android.so", SNES_CORE = "libsupafaust_libretro_android.so";   // 3DECKER-NX: android/neslib's
    private static final String SEGA_CORE = "libblastem_libretro_android.so", PS1_CORE = "libswanstation_libretro_android.so";   // 3DECKER-NX: android/segalib's, android/ps1lib's
    private static final String PSP_CORE = "libppsspp_libretro_android.so";   // 3DECKER-NX: android/psplib's
    private static final String DC_CORE = "libflycast_libretro_android.so";   // 3DECKER-NX: android/dclib's

    private GLRetroView view;
    private RadialGamePad left, right;
    private String path, name, saveName;
    private RetroPlay play;      // 3DECKER-NX: save states, the automatic one, fast forward
    private RetroPanel panel;    // 3DECKER-NX: buttons on a handheld's second screen
    private StatsOverlay stats;   // 3DECKER-NX: the overlay of the Switch games, over this one
    private RetroSave battery;   // the battery save on disk
    private volatile boolean loaded;   // the first frame was drawn: the core has the game, its save can be read and written
    private boolean menuOpen, padsHidden, byController;
    private float crossX, crossY;
    private boolean nds, swap, side;   // 3DECKER-NX: a Nintendo DS game; its screens swapped (bottom above) and side by side, kept for the next game
    private boolean nes, snes;   // 3DECKER-NX: a NES game; a Super Nintendo one
    private boolean sega, ps1;   // 3DECKER-NX: a Sega game; a PlayStation one
    private boolean psp;   // 3DECKER-NX: a PSP one
    private boolean dc;   // 3DECKER-NX: a Dreamcast one
    private boolean ps2;   // 3DECKER-NX: a PlayStation 2 one (Ps2, off: in no build but one made for it)
    private boolean saturn;   // 3DECKER-NX: a Sega Saturn one (Saturn, off too)
    private boolean x360;   // 3DECKER-NX: an Xbox 360 one (X360, off too)
    private boolean twoSticks;   // the PlayStation's buttons and two sticks (PlayStation, PlayStation 2, Xbox 360)
    private boolean ownThread;   // the core runs the console on a thread of its own (PSP, Dreamcast, PlayStation 2, Xbox 360)
    private SmallGame small;   // 3DECKER-NX: a small console's (Small, android/smalllib); null for any other
    private String segaSub = "";   // which Sega console (DiscFiles' words)
    private String entry;          // the game's own file name: the file's, or that of a .zip's entry
    private boolean analog;        // a PlayStation game with the controller's analog mode held on (the pause menu)

    @Override protected void onCreate(Bundle saved) {
        dev.peanuts.ui.Themes.apply(this);   // ThemeStart runs in the app's own process only: without the theme's colours the sheets' tabs and sliders are magenta
        super.onCreate(saved);
        RetroScreen.turn(this);
        Intent in = getIntent();
        if (saved != null) wantBios = saved.getString(WANT_BIOS);
        path = in.getStringExtra("path");
        name = in.getStringExtra("tdx_name");
        String file = in.getStringExtra("file");
        if (path == null) { finish(); return; }
        nds = Nds.CONSOLE.equals(in.getStringExtra("console")) && Nds.present();
        nes = Nes.CONSOLE.equals(in.getStringExtra("console")) && Nes.present();
        snes = Snes.CONSOLE.equals(in.getStringExtra("console")) && Snes.present();
        sega = Sega.CONSOLE.equals(in.getStringExtra("console")) && Sega.present();
        ps1 = Ps1.CONSOLE.equals(in.getStringExtra("console")) && Ps1.present();
        psp = Psp.CONSOLE.equals(in.getStringExtra("console")) && Psp.present();
        dc = Dc.CONSOLE.equals(in.getStringExtra("console")) && Dc.present();
        ps2 = Ps2.CONSOLE.equals(in.getStringExtra("console")) && Ps2.present();
        saturn = Saturn.CONSOLE.equals(in.getStringExtra("console")) && Saturn.present();
        x360 = X360.CONSOLE.equals(in.getStringExtra("console")) && X360.present();
        ownThread = psp || dc || ps2 || x360;
        twoSticks = ps1 || ps2 || x360;
        Small.Console one = Small.of(in.getStringExtra("console"));
        if (one != null && !ps2 && !saturn && !x360) small = new SmallGame(this, one);
        if (name == null) name = file != null ? file : OtherGames.consoleWord(padKey());
        String fileName = file != null ? file : new File(Uri.parse(path).getPath() == null ? path : Uri.parse(path).getPath()).getName();
        entry = fileName;
        saveName = Gba.saveName(psp ? PspDisc.fileName(fileName, path) : dc ? DcDisc.fileName(fileName, path) : fileName);   // the disc itself opens by its real name (startDisc)
        String card = ps1 ? DiscFiles.saveName(fileName) : saveName;   // the discs of one game share their saves, not their states
        if (sega) {
            String kind = fileName.toLowerCase(java.util.Locale.ROOT).endsWith(".zip") ? Sega.kind(this, path, fileName) : DiscFiles.segaKind(fileName);
            card = DiscFiles.segaSaveName(fileName, kind);
            if (!card.equals(DiscFiles.saveName(fileName))) saveName = card;
        }
        if (small != null) card = saveName = SmallFiles.saveName(fileName);
        File dir = dir();
        play = new RetroPlay(this, host, padKey(), name, dir, saveName);
        panel = new RetroPanel(this, play, host, this::menu);
        try { battery = RetroSave.open(new File(new File(dir, "saves"), card + ".srm")); }
        catch (IOException | RuntimeException e) {   // never start a game over a save that is there but cannot be read
            Log.w(TAG, "battery save not read: " + e);
            fail(Lang.any(this, "The game was not started because its save could not be read: playing on would write a new one over it. Restart the phone and try again."));
            return;
        }

        if (nds) {
            // the game is read by LibretroDroid from a path (a DS game is up to 512 MB: never through this process's Java heap). Not from a descriptor
            // (setGameVirtualFiles): LibretroDroid 0.14.0's Utils::readFileAsBytes(int) fdopen()s it and then close()s the descriptor its FILE still owns,
            // which Android's fdsan aborts on (phone test 2026-12-22: "fdsan: attempted to close file descriptor ... owned by FILE*" in :retro)
            String game;
            try { game = ndsGame(file, false); }
            catch (IOException | RuntimeException e) {
                Log.w(TAG, "DS game not opened: " + e);
                game = null;
            }
            if (COPY.equals(game)) { ndsCopyThenStart(file); return; }
            startNds(game);
        } else if (ps1 || ownThread || sega && DiscFiles.disc(fileName) || saturn) {
            if (ps2 && !Ps2.hasBios(this)) { askBios(Ps2.BIOS); return; }
            if (saturn && !Saturn.hasBios(this)) { askBios(Saturn.BIOS); return; }
            if (x360 && !X360.told(this)) { tellX360(() -> startDisc(fileName)); return; }
            startDisc(fileName);
        } else {
            waiting();
            new Thread(() -> {   // a cartridge is up to 32 MB (a Super Nintendo's 8), from a document or a .zip
                byte[] rom;
                try { rom = readGame(); }
                catch (IOException | RuntimeException e) {
                    Log.w(TAG, "game not read: " + e);
                    rom = null;
                }
                byte[] game = rom;
                String mark = rom == null ? "" : RetroState.game(rom, rom.length);
                runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) { play.game(mark); startGb(game); } });
            }, "gb-read").start();
        }
    }

    private void startGb(byte[] rom) {
        if (rom == null || rom.length == 0) {
            fail(unreadable());
            return;
        }
        if (small != null) { startSmall(rom); return; }
        if (nes || snes) { startNes(rom); return; }
        if (sega) { startSega(rom); return; }
        GLRetroViewData data = new GLRetroViewData(this);
        data.setCoreFilePath(CORE);
        data.setGameFileBytes(rom);
        data.setVariables(new Variable[] {new Variable("mgba_skip_bios", "ON", null),
                new Variable("mgba_gb_colors", RetroLook.COLORS[RetroPicture.look(this, padKey()).colors], null)});
        start(data, rom.length > 0xC0 && isGba(rom));
    }

    /**
     * 3DECKER-NX: a NES or Super Nintendo game. Both files are looked at first: a wrong one would start as garbage or a black picture (Supafaust runs any
     * bytes), and a cartridge whose chip the core lacks says which (SnesCart). The options are the cores' own keys: Nestopia's TV filter off (its default
     * is a composite TV; the app's Picture has the lines), Supafaust's threads left to Android's scheduler (its default ties them to the first cores, a
     * phone's slow ones)
     */
    private void startNes(byte[] rom) {
        if (nes && !GbaFiles.nesImage(rom) || snes && !SnesCart.size(rom.length)) { fail(unreadable()); return; }
        String chip = snes ? SnesCart.missingChip(rom) : null;
        if (chip != null) {
            fail(Lang.format(this, "This game's cartridge has a special chip ({}) that the app cannot run yet, so the game was not started. Your file is fine.", chip));
            return;
        }
        GLRetroViewData data = new GLRetroViewData(this);
        data.setCoreFilePath(nes ? NES_CORE : SNES_CORE);
        data.setGameFileBytes(rom);
        data.setVariables(nes ? new Variable[] {new Variable("nestopia_blargg_ntsc_filter", "disabled", null)}
                : new Variable[] {new Variable("supafaust_thread_affinity_emu", "0x0", null), new Variable("supafaust_thread_affinity_ppu", "0x0", null),
                        new Variable("supafaust_pixel_format", "xrgb8888", null)});
        start(data, false);
    }

    // ---- 3DECKER-NX: the small consoles (SmallGame) ----

    private void startSmall(byte[] rom) {
        GLRetroViewData data = small.data(saveName, rom);
        if (data == null) fail(unreadable()); else start(data, false);
    }

    private final SmallGame.Four touched = new SmallGame.Four(), stick = new SmallGame.Four();   // the second cross of the screen's buttons, and a controller's right stick

    private void smallKey(int key, boolean down) { if (view != null) view.sendKeyEvent(down ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, key, 0); }

    private void smallListen() {
        SmallPads.Listener l = new SmallPads.Listener() {
            @Override public void onButton(int key, boolean pressed) {
                if (key == GbaBridge.MENU) { if (!pressed) menu(); return; }
                smallKey(key, pressed);
            }
            @Override public void onMove(int which, float x, float y) {
                if (which == 0) view.sendMotionEvent(GLRetroView.MOTION_SOURCE_DPAD, x, y, 0);
                else touched.move(small.second(), x, y, GbaActivity.this::smallKey);
            }
        };
        SmallPads.listen(this, left, l);
        SmallPads.listen(this, right, l);
    }

    /** The picture turned, or the other controller, from the pause menu: the core is told, and the buttons are made again (they go with it) */
    private void smallChange(com.swordfish.libretrodroid.Variable option) {
        FrameLayout root = (FrameLayout) left.getParent();
        view.updateVariables(option);
        root.removeView(left);
        root.removeView(right);
        root.addView(left = small.left());
        root.addView(right = small.right());
        RetroPads.apply(this, padKey(), left, right);
        smallListen();
        boolean controller = byController;
        showPads(!padsHidden);
        byController = controller;
    }

    /** A controller's right stick is the console's second set of direction buttons; some controllers' L2 and R2 are axes only */
    private void smallSticks(MotionEvent e) {
        boolean zt = dev.peanuts.controllers.PadView.zTriggers(e);
        stick.move(small.second(), e.getAxisValue(zt ? MotionEvent.AXIS_RX : MotionEvent.AXIS_Z), e.getAxisValue(zt ? MotionEvent.AXIS_RY : MotionEvent.AXIS_RZ), this::smallKey);
        trigger(0, zt ? dev.peanuts.controllers.ZAxes.pressed(e.getAxisValue(MotionEvent.AXIS_Z)) : Math.max(e.getAxisValue(MotionEvent.AXIS_LTRIGGER), e.getAxisValue(MotionEvent.AXIS_BRAKE)), small.key(KeyEvent.KEYCODE_BUTTON_L2));
        trigger(1, zt ? dev.peanuts.controllers.ZAxes.pressed(e.getAxisValue(MotionEvent.AXIS_RZ)) : Math.max(e.getAxisValue(MotionEvent.AXIS_RTRIGGER), e.getAxisValue(MotionEvent.AXIS_GAS)), small.key(KeyEvent.KEYCODE_BUTTON_R2));
    }

    // ---- 3DECKER-NX: Sega and PlayStation ----

    /**
     * A Sega cartridge. The core takes a path only, and knows the console by the extension: the bytes, looked at first, go to the app's cache under a plain name with
     * the game's own extension (one file, written again by each game)
     */
    private void startSega(byte[] rom) {
        segaSub = DiscFiles.segaKind(entry) == null ? "" : DiscFiles.segaKind(entry);
        if (!DiscFiles.cartridge(entry, rom)) { fail(unreadable()); return; }
        if (DiscFiles.X32.equals(segaSub)) {
            List<String> need = new ArrayList<>();
            for (String b : Sega.X32_BIOS) if (!new File(new File(dir(), "system"), b).isFile()) need.add(b);
            if (!need.isEmpty()) { askBios(need.get(0)); return; }
        }
        File game = new File(getCacheDir(), "sega-game" + entry.substring(entry.lastIndexOf('.')).toLowerCase(Locale.ROOT));
        if (!RetroSave.writeAtomic(game, rom)) { fail(Lang.any(this, "The game could not be copied to the app's own folder. Check that the phone has free space.")); return; }
        GLRetroViewData data = new GLRetroViewData(this);
        data.setCoreFilePath(SEGA_CORE);
        data.setGameFilePath(game.getAbsolutePath());
        data.setVariables(segaVariables());
        start(data, false);
    }

    /** BlastEm's options (its core option keys): the Sega CD's own backup memory is this app's battery save, as a cartridge's is, not a file of the core's */
    private static Variable[] segaVariables() { return new Variable[] {new Variable("blastem_scd_system_bram", "frontend", null)}; }

    /** A Sega CD, PlayStation, PSP or Dreamcast disc: its files looked for off the main thread (RetroDiscs), then the game */
    private void startDisc(String fileName) {
        segaSub = sega ? DiscFiles.SEGA_CD : "";
        waiting();
        new Thread(() -> {
            RetroDiscs.Disc disc;
            try {
                String no = psp ? pspReady() : null;
                if (dc || ps2 || x360) //noinspection ResultOfMethodCallIgnored
                    bootError().delete();
                if (no != null) { runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) fail(no); }); return; }
                disc = RetroDiscs.open(this, path, fileName);
            }
            catch (IOException | RuntimeException e) {
                Log.w(TAG, "disc not read: " + e);
                disc = null;
            }
            RetroDiscs.Disc d = disc;
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) { if (d != null) d.close(); return; }
                discReady(d);
            });
        }, "disc-read").start();
    }

    private void discReady(RetroDiscs.Disc d) {
        if (d == null) { fail(unreadable()); return; }
        if (d.missing != null) {
            fail(Lang.format(this, d.alone ? "This disc also needs the file {}, and the folder it was opened from does not show it to the app. Put the games in a folder of the phone's own storage and add that folder."
                    : dc ? "This disc also needs the file {}, and it is not in the same folder. A .gdi or .cue names its tracks: keep them together, with their own names."
                    : "This disc also needs the file {}, and it is not in the same folder. A .cue names its tracks: keep them together, with their own names.", d.missing));
            return;
        }
        if (sega) {   // the core asks for the BIOS of the disc's region; when the disc does not tell, any of the three is taken as there
            String bios = DiscFiles.segaCdBios(d.head);
            File system = new File(dir(), "system");
            boolean have = false;
            for (String b : bios != null ? new String[] {bios} : new String[] {"bios_CD_U.bin", "bios_CD_E.bin", "bios_CD_J.bin"}) have |= new File(system, b).isFile();
            if (!have) { d.close(); askBios(bios != null ? bios : "bios_CD_U.bin"); return; }
        }
        play.game(RetroState.game(d.mark, d.size));
        GLRetroViewData data = new GLRetroViewData(this);
        data.setCoreFilePath(sega ? SEGA_CORE : psp ? PSP_CORE : dc ? DC_CORE : ps2 ? Ps2.LIBRARY : x360 ? X360.LIBRARY : saturn ? Saturn.LIBRARY : PS1_CORE);
        // descriptors only here: these cores open their files themselves (need_fullpath), so LibretroDroid's readFileAsBytes(int), the one fdsan aborts on, is not used
        if (d.path != null) data.setGameFilePath(d.path); else data.setGameVirtualFiles(d.files);
        if (ps1) analog = dev.peanuts.SafePrefs.open(this, PS1_PAD).getBoolean(saveName, false);
        data.setVariables(sega ? segaVariables() : psp ? pspVariables() : dc ? dcVariables() : ps2 ? ps2Variables() : x360 ? x360Variables() : saturn ? saturnVariables() : ps1Variables());
        start(data, false);
    }

    private static final String PS1_PAD = "ps1_pad";   // this process's own preferences: the games with analog mode held on
    private static final int DUALSHOCK = 1 << 8 | 5;   // SwanStation's RETRO_DEVICE_PS_DUALSHOCK: it starts as a plain controller, and a game that knows sticks turns them on

    /**
     * SwanStation's options (its core option keys): the memory card is this app's battery save; at 1x its own software renderer, which needs nothing of the phone's
     * graphics driver, and OpenGL ES for a higher Resolution
     */
    private Variable[] ps1Variables() {
        int scale = RetroPicture.look(this, padKey()).scale;
        return new Variable[] {
                new Variable("swanstation_MemoryCards_Card1Type", "Libretro", null),
                new Variable("swanstation_GPU_Renderer", scale == 0 ? "Software" : "OpenGL", null),
                new Variable("swanstation_GPU_ResolutionScale", scale == 0 ? "1" : scale == 1 ? "2" : "4", null),
                new Variable("swanstation_Controller1_ForceAnalog", analog ? "true" : "false", null),
                new Variable("swanstation_Display_ShowOSDMessages", "false", null),
        };
    }

    private void ps1Analog(boolean on) {
        analog = on;
        dev.peanuts.SafePrefs.open(this, PS1_PAD).edit().putBoolean(saveName, on).apply();
        if (view != null) view.updateVariables(new Variable("swanstation_Controller1_ForceAnalog", on ? "true" : "false", null));
    }

    // ---- 3DECKER-NX: PSP ----

    private static final String PSP_GAMES = "psp_games";   // this process's own preferences: a game's frame skip
    private static final String[] PSP_SIZES = {"480x272", "960x544", "1920x1088"};   // RetroLook.SCALES
    private int skip;   // pictures left out after each one shown

    /** Off the main thread: the core's own files are there, and the game is one it plays. The words to stop with, or null */
    private String pspReady() throws IOException {
        //noinspection ResultOfMethodCallIgnored
        bootError().delete();
        try { Psp.prepare(this); }
        catch (IOException e) {
            Log.w(TAG, "the PSP core's files: " + e);
            return Lang.any(this, "The files the PSP emulator needs could not be written. Check that the phone has free space.");
        }
        PspDisc d = Psp.about(this, path);
        return d != null && d.ps1() ? Lang.any(this, "This is a PlayStation game packed for the PSP. Put it in a PlayStation games folder and open it from there.") : null;
    }

    /** Why the game did not start, as the core writes it (android/psplib's and android/dclib's patches): it can find out after its first pictures */
    private File bootError() { return new File(new File(dir(), "saves"), "boot-error.txt"); }

    private int pspLooks;
    private final Runnable pspLook = new Runnable() {
        @Override public void run() {
            if (view == null || isFinishing() || isDestroyed()) return;
            if (bootError().isFile()) {
                String why = whyNot();
                play.stopped();
                pauseGame(true);
                fail(dc ? Lang.any(GbaActivity.this, DcDisc.why(why, true)) : unreadable());
            } else if (pspLooks++ < 60) view.postDelayed(this, 500);
            else if (dc || ps2 || x360) view.postDelayed(this, 3000);   // its core says so too when a game stops later on
        }
    };

    /** What the core wrote there, for the log and DcDisc.why; empty when nothing */
    private String whyNot() {
        String why = "";
        if (bootError().isFile()) try (FileInputStream in = new FileInputStream(bootError())) { why = new String(RetroDiscs.read(in, 400), java.nio.charset.StandardCharsets.UTF_8); }
        catch (IOException ignored) { }
        if (!why.isEmpty()) Log.w(TAG, "game not started: " + why);
        return why;
    }

    // ---- 3DECKER-NX: PlayStation 2 ----

    /**
     * ARMSX2's options (its core option keys): OpenGL ES through LibretroDroid (this screen has no Vulkan); the resolution of the Picture settings; the game at once, not
     * the console's own start; no cheats and no camera
     */
    private Variable[] ps2Variables() {
        int scale = RetroPicture.look(this, padKey()).scale;
        return new Variable[] {
                new Variable("armsx2_renderer", "OpenGL", null),
                new Variable("armsx2_upscale", scale == 0 ? "1x" : scale == 1 ? "2x" : "4x", null),
                new Variable("armsx2_bios", "auto", null),
                new Variable("armsx2_fast_boot", "enabled", null),
                new Variable("armsx2_cheats", "disabled", null),
                new Variable("armsx2_usb1", "none", null),
                new Variable("armsx2_usb2", "none", null),
        };
    }

    // ---- 3DECKER-NX: Sega Saturn ----

    private Variable[] saturnVariables() {
        return new Variable[] {   // YabaSanshiro's option names; the resolution is the Picture settings
                new Variable("yabasanshiro_resolution_mode", new String[] {"original", "2x", "4x"}[Math.max(0, Math.min(2, RetroPicture.look(this, padKey()).scale))], null),
                new Variable("yabasanshiro_sh2coretype", "dynarec", null),
                new Variable("yabasanshiro_system_language", Lang.spanish(this) ? "spanish" : "english", null),
        };
    }

    // ---- 3DECKER-NX: Xbox 360 ----

    /**
     * The Vulkan driver first (the environment names android/n64lib's bridge reads), then Xenia's options (its core option keys): Vulkan; the resolution of the Picture
     * settings, 1x or 2x; shaders made while the game goes on
     */
    private Variable[] x360Variables() {
        GpuDriver.Info driver = X360.driver(this);
        String hooks = driver != null ? GpuDriver.hookDir(this) : null;
        setEnv("TDX_VK_DRIVER_DIR", driver != null ? driver.dir.getPath() : "");
        setEnv("TDX_VK_DRIVER_LIB", driver != null ? driver.library : "");
        setEnv("TDX_VK_HOOKDIR", hooks != null ? hooks : "");
        Log.i(TAG, "Vulkan driver: " + (driver != null ? driver.label() : "system"));
        return new Variable[] {
                new Variable("xenia_graphics_api", "vulkan", null),
                new Variable("xenia_draw_resolution_scale", RetroPicture.look(this, padKey()).scale == 0 ? "1" : "2", null),
                new Variable("xenia_async_shader_compilation", "enabled", null),
        };
    }

    private static void setEnv(String k, String v) {
        try { android.system.Os.setenv(k, v, true); } catch (android.system.ErrnoException e) { Log.w(TAG, "setenv " + k + ": " + e); }
    }

    // ---- 3DECKER-NX: Dreamcast ----

    private static final String DC_GAMES = "dc_games";   // this process's own preferences: a game's frame skip
    private static final String[] DC_SIZES = {"640x480", "1280x960", "2560x1920"};   // RetroLook.SCALES

    /**
     * Flycast's options (its core option keys): its own replacement of the BIOS; a memory card for each game in saves/; drawing on the app's thread with the console
     * on another, which the app's patch paces by the sound; nothing of the network; the player's texture packs when there is one (TexPacks)
     */
    private Variable[] dcVariables() {
        skip = Math.max(0, Math.min(3, dev.peanuts.SafePrefs.open(this, DC_GAMES).getInt("skip " + saveName, 0)));
        return new Variable[] {
                new Variable("reicast_hle_bios", "enabled", null),
                new Variable("reicast_per_content_vmus", "VMU A1", null),
                new Variable("reicast_internal_resolution", DC_SIZES[RetroPicture.look(this, padKey()).scale], null),
                new Variable("reicast_threaded_rendering", "enabled", null),
                new Variable("reicast_frame_skipping", skipWord(), null),
                new Variable("reicast_detect_vsync_swap_interval", "disabled", null),
                new Variable("reicast_language", DcDisc.language(java.util.Locale.getDefault().getLanguage()), null),
                new Variable("reicast_digital_triggers", "disabled", null),
                new Variable("reicast_emulate_bba", "disabled", null),
                new Variable("reicast_upnp", "disabled", null),
                new Variable("reicast_dcnet", "disabled", null),
                new Variable("reicast_custom_textures", TexPacks.word(TexPacks.dc(dir())), null),
        };
    }

    /**
     * PPSSPP's options (its core option keys): OpenGL ES through LibretroDroid; the resolution of the Picture settings; nothing of the network (no Wi-Fi switch, no
     * server, no UPnP) and no cheats; the player's texture packs when there is one (TexPacks)
     */
    private Variable[] pspVariables() {
        skip = Math.max(0, Math.min(3, dev.peanuts.SafePrefs.open(this, PSP_GAMES).getInt("skip " + saveName, 0)));
        return new Variable[] {
                new Variable("ppsspp_cpu_core", "JIT", null),
                new Variable("ppsspp_backend", "opengl", null),
                new Variable("ppsspp_internal_resolution", PSP_SIZES[RetroPicture.look(this, padKey()).scale], null),
                new Variable("ppsspp_frameskip", skipWord(), null),
                new Variable("ppsspp_detect_vsync_swap_interval", "disabled", null),
                new Variable("ppsspp_enable_wlan", "disabled", null),
                new Variable("ppsspp_enable_builtin_pro_ad_hoc_server", "disabled", null),
                new Variable("ppsspp_enable_upnp", "disabled", null),
                new Variable("ppsspp_cheats", "disabled", null),
                new Variable("ppsspp_texture_replacement", TexPacks.word(TexPacks.psp(dir())), null),
        };
    }

    private String skipWord() { return skip == 0 ? "disabled" : String.valueOf(skip); }

    private void pspSkip() {
        padSheet = true;
        String[] words = new String[4];
        for (int i = 0; i < words.length; i++) words[i] = i == 0 ? Lang.any(this, "Off") : String.valueOf(i);
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(this);
        box.group(dev.peanuts.ui.Sheet.tabs(this, words, skip, i -> {
            skip = i;
            dev.peanuts.SafePrefs.open(this, dc ? DC_GAMES : PSP_GAMES).edit().putInt("skip " + saveName, i).apply();
            if (view != null) view.updateVariables(new Variable(dc ? "reicast_frame_skipping" : "ppsspp_frameskip", skipWord(), null));
        }));
        box.note(Lang.any(this, "How many pictures are left out after each one shown. It helps a slow phone; the game looks less smooth. Only for this game."));
        new dev.peanuts.ui.Sheet(this).setTitle(Lang.any(this, "Frame skip")).setView(box).setPositiveButton(Lang.any(this, "Done"), null)
                .setOnDismissListener(d -> { padSheet = false; resumeAfterMenu(); }).show();
    }

    private static final int PICK_BIOS = 61;
    private static final String WANT_BIOS = "want_bios";
    private String wantBios;   // the name in system/ of the file being picked

    /** Android may close this screen while the file picker is over it: the one it makes again gets the picked file, and must know what it is for */
    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putString(WANT_BIOS, wantBios);
    }

    /** Before the first Xbox 360 game: what to expect of it. Said once; go: the player wants to try */
    private void tellX360(Runnable go) {
        boolean[] yes = {false};
        new dev.peanuts.ui.Sheet(this).setTitle(name)
                .setMessage(Lang.any(this, "Xbox 360 is an experiment. Many games do not start, and others run slowly, look wrong or close by themselves. There are no save states: save inside the game."))
                .setPositiveButton(Lang.any(this, "Try anyway"), (d, w) -> yes[0] = true)
                .setNegativeButton(Lang.any(this, "Cancel"), null)
                .setOnDismissListener(d -> {
                    if (isFinishing() || isDestroyed()) return;   // not answered
                    if (yes[0]) { X360.tell(this); go.run(); } else finish();
                }).show();
    }

    /** A console's own start-up file is missing: which one, and a button to pick the player's copy */
    private void askBios(String bios) {
        wantBios = bios;
        boolean[] picking = {false};
        new dev.peanuts.ui.Sheet(this).setTitle(name)
                .setMessage(saturn ? Lang.any(this, "Sega Saturn games need a file from your own console: its BIOS. If you have it, pick it and the app keeps a copy.") : ps2 ? Lang.any(this, "PlayStation 2 games need a file from your own console: its BIOS. If you have it, pick it and the app keeps a copy.") : Lang.format(this, bios.startsWith("32X") ? "Sega 32X games are experimental here and need three files from your own console (its BIOS). Missing now: {}. If you have it, pick it and the app keeps a copy."
                        : "Sega CD games need a file from your own console: its BIOS, {}. If you have it, pick it and the app keeps a copy. Each region's discs need that region's file.", bios))
                .setPositiveButton(Lang.any(this, "Choose file"), (d, w) -> { picking[0] = true; pickBios(); })
                .setNegativeButton(Lang.any(this, "Cancel"), null)
                .setOnDismissListener(d -> { if (!picking[0]) finish(); }).show();
    }

    @SuppressWarnings("deprecation")
    private void pickBios() {
        try { startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), PICK_BIOS); }
        catch (RuntimeException e) { fail(Lang.any(this, "This phone has no app to pick a file with.")); }
    }

    @SuppressWarnings("deprecation")
    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != PICK_BIOS || wantBios == null) return;
        boolean before = !ps1;   // a Sega game waits for it; a PlayStation one does not (its menu's line), also when this screen was made again and has no view yet
        if (result != RESULT_OK || data == null || data.getData() == null) { if (before) finish(); return; }
        byte[] b;
        try (InputStream in = getContentResolver().openInputStream(data.getData())) { b = in == null ? null : readAll(in); }
        catch (IOException | RuntimeException e) { b = null; }
        boolean right = b != null && (ps1 ? DiscFiles.ps1BiosSize(b.length) : ps2 ? Ps2Files.bios(b) : saturn ? SaturnFiles.bios(b) : wantBios.startsWith("32X") ? b.length > 0 && b.length <= 1 << 16 : DiscFiles.segaCdBiosImage(b));
        File kept = new File(new File(dir(), "system"), wantBios);
        if (right) //noinspection ResultOfMethodCallIgnored
            kept.getParentFile().mkdirs();
        if (!right || !RetroSave.writeAtomic(kept, b)) {
            String why = Lang.format(this, "That file is not a BIOS the app can use as {}. Nothing was changed.", wantBios);
            if (before) fail(why); else toast(why);
            return;
        }
        if (before) recreate(); else toast(Lang.any(this, "Kept. It is used the next time you open a game."));
    }

    /** The discs of an .m3u: the one picked goes in the console's drive */
    private void changeDisc() {
        int n = view.getAvailableDisks(false), now = view.getCurrentDisk(false);
        String[] items = new String[n];
        for (int i = 0; i < n; i++) items[i] = (i == now ? "✓ " : "") + Lang.format(this, "Disc {}", i + 1);
        padSheet = true;
        new dev.peanuts.ui.Sheet(this).setTitle(Lang.any(this, "Change disc")).setItems(items, (d, w) -> { if (w >= 0 && w < n && w != now) view.changeDisk(w, false); })
                .setOnDismissListener(d -> { padSheet = false; resumeAfterMenu(); }).show();
    }

    /** The app's folder of this game's console */
    private File dir() { return small != null ? small.console.dir(this) : nds ? Nds.dir(this) : nes ? Nes.dir(this) : snes ? Snes.dir(this) : sega ? Sega.dir(this) : ps2 ? Ps2.ROW.dir(this) : x360 ? X360.ROW.dir(this) : saturn ? Saturn.ROW.dir(this) : ps1 ? Ps1.dir(this) : psp ? Psp.dir(this) : dc ? Dc.dir(this) : Gba.dir(this); }

    /** What a file the core does not take is told as */
    private String unreadable() {
        if (small != null) return small.unreadable();
        return Lang.any(this, nds ? "This file could not be read as a Nintendo DS game." : nes ? "This file could not be read as a NES game."
                : snes ? "This file could not be read as a Super Nintendo game." : sega ? "This file could not be read as a Sega game."
                : saturn ? "This file could not be read as a Sega Saturn game." : x360 ? "This Xbox 360 game could not be started." : ps2 ? "This file could not be read as a PlayStation 2 game." : ps1 ? "This file could not be read as a PlayStation game." : psp ? "This file could not be read as a PSP game." : dc ? DcDisc.why(whyNot(), false) : "This file could not be read as a Game Boy game.");
    }

    /** A black screen while the game is read off the main thread; words on it only when that takes a moment */
    private void waiting() { setContentView(RetroScreen.waiting(this)); immersive(); }

    /** A DS game in a .zip, or a document that cannot be opened by path: written to the cache (up to 1 GB) off the main thread, then started */
    private void ndsCopyThenStart(String file) {
        waiting();
        new Thread(() -> {
            String game;
            try { game = ndsGame(file, true); }
            catch (IOException | RuntimeException e) {
                Log.w(TAG, "DS game not copied: " + e);
                game = null;
            }
            String path = game;
            runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) startNds(path); });
        }, "nds-copy").start();
    }

    /** The DS game at this path (ndsGame), null when there is none */
    private void startNds(String game) {
        if (game == null) {
            fail(Lang.any(this, "This file could not be read as a Nintendo DS game."));
            return;
        }
        play.game(ndsMark(game));
        SharedPreferences sp = dev.peanuts.SafePrefs.open(this, NDS_SCREENS);
        swap = sp.getBoolean("swap", false);
        side = sp.getBoolean("side", false);
        two = sp.getBoolean("two", false);
        GLRetroViewData data = new GLRetroViewData(this);
        data.setCoreFilePath(NDS_CORE);
        data.setGameFilePath(game);
        data.setVariables(ndsVariables());
        start(data, false);
    }

    /** Which DS game this is (RetroState.game): its first 64 KB, the header and the start of its code, with its size */
    private static String ndsMark(String game) {
        try (FileInputStream in = new FileInputStream(game)) { return RetroState.game(RetroDiscs.read(in, 1 << 16), in.getChannel().size()); }
        catch (IOException | RuntimeException e) { return ""; }   // LibretroDroid says what is wrong with it
    }

    /** The game screen: LibretroDroid's view with the game in data, and the console's buttons over it (advance: a Game Boy Advance's, with L and R) */
    private void start(GLRetroViewData data, boolean advance) {
        File dir = dir();
        data.setSystemDirectory(new File(dir, "system").getAbsolutePath());
        data.setSavesDirectory(new File(dir, "saves").getAbsolutePath());
        data.setSaveRAMState(battery.bytes());
        data.setPreferLowLatencyAudio(true);
        data.setRumbleEventsEnabled(false);
        data.setViewportAlignment(portrait() ? ViewportAlignment.TOP : ViewportAlignment.CENTER);
        data.setShader(RetroView.shader(RetroPicture.look(this, padKey())));   // 3DECKER-NX: Picture
        picture = new RetroView(this, padKey());

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(0xFF000000);
        view = new GLRetroView(this, data);
        view.setContentDescription(name);
        // PSP: the view is not told of the screen's end. LibretroDroid would close the core there on the main thread, without OpenGL, while PPSSPP's own thread still
        // waits for its pictures to be drawn; the process ends instead (onDestroy). The view watches pause and resume by itself. Dreamcast: the same, for the same reason
        if (ownThread) view.onCreate(this); else getLifecycle().addObserver(view);
        root.addView(view, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        left = small != null ? small.left() : saturn ? SaturnPads.left(this) : nds ? NdsPads.left(this, Lang.any(this, "Select"), Lang.any(this, "Menu"))
                : snes ? SnesPads.left(this, Lang.any(this, "Select"), Lang.any(this, "Menu")) : sega ? SegaPads.left(this, sixButtons(), Lang.any(this, "Menu"))
                : psp ? PspPads.left(this, Lang.any(this, "Select"), Lang.any(this, "Menu")) : dc ? DcPads.left(this, Lang.any(this, "Menu")) : x360 ? X360Pads.left(this, "Back", Lang.any(this, "Menu")) : twoSticks ? Ps1Pads.left(this, Lang.any(this, "Select"), Lang.any(this, "Menu")) : GbaBridge.left(this, advance, Lang.any(this, "Select"), Lang.any(this, "Menu"));
        right = small != null ? small.right() : saturn ? SaturnPads.right(this) : nds ? NdsPads.right(this, Lang.any(this, "Start")) : snes ? SnesPads.right(this, Lang.any(this, "Start"))
                : sega ? SegaPads.right(this, sixButtons(), Lang.any(this, DiscFiles.MASTER_SYSTEM.equals(segaSub) ? "Pause" : "Start")) : psp ? PspPads.right(this, Lang.any(this, "Start")) : dc ? DcPads.right(this, Lang.any(this, "Start")) : x360 ? X360Pads.right(this, Lang.any(this, "Start")) : twoSticks ? Ps1Pads.right(this, Lang.any(this, "Start")) : GbaBridge.right(this, advance, Lang.any(this, "Start"));
        root.addView(left);
        root.addView(right);
        RetroPads.apply(this, padKey(), left, right);   // 3DECKER-NX: the player's size, opacity and place (the pause menu)
        view.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> place());   // 3DECKER-NX: Picture, and the DS's screens clear of the buttons
        if (nds) view.setOnTouchListener(this::ndsTouch);
        if (nds) root.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> { if (second != null && (r - l != or - ol || b - t != ob - ot)) v.post(this::place); });
        setContentView(root);
        immersive();
        stats = new StatsOverlay(this, root, new StatsOverlay.Source() {   // 3DECKER-NX
            @Override public long frames() { return com.swordfish.libretrodroid.LibretroDroid.gameFrames(); }   // -1 from a core that cannot tell (android/gbalib/README.md)
            @Override public boolean playing() { return loaded && host.playing(); }
            @Override public String driver() {   // the others draw with the phone's own OpenGL
                if (!x360) return null;
                GpuDriver.Info d = X360.driver(GbaActivity.this);
                return d != null ? d.label() : "";
            }
        });
        if (getLifecycle().getCurrentState() == Lifecycle.State.RESUMED) stats.resume();

        GbaBridge.watch(this, view, new GbaBridge.ViewListener() {
            @Override public void onFirstFrame() {
                loaded = true;
                if (ps1) view.setControllerType(0, DUALSHOCK);
                play.started(view, battery.bytes());
                play.autosave(battery);
                if (nds) ndsTwo(); else panel.started();
                if (ownThread) pspLook.run();
            }
            @Override public void onError(int code) {
                Log.w(TAG, "LibretroDroid error " + code);
                play.stopped();
                fail(code == GLRetroView.ERROR_LOAD_GAME ? unreadable() : small != null ? small.stopped(code) : Lang.format(GbaActivity.this, nds ? "The Nintendo DS emulator stopped (error {})."
                        : nes ? "The NES emulator stopped (error {})." : snes ? "The Super Nintendo emulator stopped (error {})."
                        : sega ? "The Sega emulator stopped (error {})." : saturn ? "The Sega Saturn emulator stopped (error {})." : x360 ? "The Xbox 360 emulator stopped (error {})." : ps2 ? "The PlayStation 2 emulator stopped (error {})." : ps1 ? "The PlayStation emulator stopped (error {})." : psp ? "The PSP emulator stopped (error {})." : dc ? "The Dreamcast emulator stopped (error {})." : "The Game Boy emulator stopped (error {}).", code));
            }
        });
        if (small != null) {
            smallListen();
            Log.i(TAG, "started " + small.console.word + " game");
            return;
        }
        if (saturn) {
            SmallPads.Listener l = new SmallPads.Listener() {
                @Override public void onButton(int key, boolean pressed) {
                    if (key == GbaBridge.MENU) { if (!pressed) menu(); return; }
                    view.sendKeyEvent(pressed ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, key, 0);
                }
                @Override public void onMove(int which, float x, float y) { view.sendMotionEvent(GLRetroView.MOTION_SOURCE_DPAD, x, y, 0); }
            };
            SmallPads.listen(this, left, l);
            SmallPads.listen(this, right, l);
            Log.i(TAG, "started Saturn game");
            return;
        }
        if (twoSticks) {   // 3DECKER-NX: two sticks besides the cross
            Ps1Pads.Listener l = new Ps1Pads.Listener() {
                @Override public void onButton(int key, boolean pressed) {
                    if (key == GbaBridge.MENU) { if (!pressed) menu(); return; }
                    view.sendKeyEvent(pressed ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, key, 0);
                }
                @Override public void onMove(int which, float x, float y) { view.sendMotionEvent(PS1_MOVES[which], x, y, 0); }
            };
            Ps1Pads.listen(this, left, l);
            Ps1Pads.listen(this, right, l);
            Log.i(TAG, x360 ? "started Xbox 360 game" : ps2 ? "started PS2 game" : "started PS1 game");
            return;
        }
        if (psp) {   // 3DECKER-NX: one stick besides the cross
            PspPads.Listener l = new PspPads.Listener() {
                @Override public void onButton(int key, boolean pressed) {
                    if (key == GbaBridge.MENU) { if (!pressed) menu(); return; }
                    view.sendKeyEvent(pressed ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, key, 0);
                }
                @Override public void onMove(int which, float x, float y) { view.sendMotionEvent(PS1_MOVES[which], x, y, 0); }
            };
            PspPads.listen(this, left, l);
            PspPads.listen(this, right, l);
            Log.i(TAG, "started PSP game");
            return;
        }
        if (dc) {   // 3DECKER-NX: the same
            DcPads.Listener l = new DcPads.Listener() {
                @Override public void onButton(int key, boolean pressed) {
                    if (key == GbaBridge.MENU) { if (!pressed) menu(); return; }
                    view.sendKeyEvent(pressed ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, key, 0);
                }
                @Override public void onMove(int which, float x, float y) { view.sendMotionEvent(PS1_MOVES[which], x, y, 0); }
            };
            DcPads.listen(this, left, l);
            DcPads.listen(this, right, l);
            Log.i(TAG, "started Dreamcast game");
            return;
        }
        GbaBridge.PadListener pads = new GbaBridge.PadListener() {
            @Override public void onButton(int key, boolean pressed) {
                if (key == GbaBridge.MENU) { if (!pressed) menu(); return; }
                view.sendKeyEvent(pressed ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, key, 0);
            }
            @Override public void onCross(float x, float y) { view.sendMotionEvent(GLRetroView.MOTION_SOURCE_DPAD, x, y, 0); }
        };
        GbaBridge.listen(this, left, pads);
        GbaBridge.listen(this, right, pads);
        Log.i(TAG, "started " + (nds ? "NDS" : nes ? "NES" : snes ? "SNES" : sega ? "Sega " + segaSub : advance ? "GBA" : "GB/GBC") + " game");
    }

    private static final int[] PS1_MOVES = {GLRetroView.MOTION_SOURCE_DPAD, GLRetroView.MOTION_SOURCE_ANALOG_LEFT, GLRetroView.MOTION_SOURCE_ANALOG_RIGHT};

    /** A Genesis's controller (its CD and 32X too); a Master System's and a Game Gear's has two buttons */
    private boolean sixButtons() { return !DiscFiles.MASTER_SYSTEM.equals(segaSub) && !DiscFiles.GAME_GEAR.equals(segaSub); }

    // ---- 3DECKER-NX: Nintendo DS ----

    private static final String NDS_SCREENS = "nds_screens";   // this process's own preferences: the screens' layout the player chose last

    /** melonDS DS's layout of the two screens in its picture: one above the other (portrait and landscape alike, between the buttons), or side by side */
    private String ndsLayout() {
        return side && second == null ? (swap ? "right-left" : "left-right") : (swap ? "bottom-top" : "top-bottom");
    }

    /**
     * melonDS DS's options (its core option keys and values, v1.4.0): a DS, started straight into the game; the player's own BIOS and firmware from nds/system
     * when they are all there, else melonDS's FreeBIOS; the software renderer (the only one this build has) on its own thread; the JIT; the touch screen by
     * the pointer (a finger), no cursor drawn; no Wi-Fi; one screen layout, the menu's
     */
    private Variable[] ndsVariables() {
        return new Variable[] {
                new Variable("melonds_console_mode", "ds", null),
                new Variable("melonds_boot_mode", "direct", null),
                new Variable("melonds_sysfile_mode", "native", null),
                new Variable("melonds_render_mode", "software", null),
                new Variable("melonds_threaded_renderer", "enabled", null),
                new Variable("melonds_jit_enable", "enabled", null),
                new Variable("melonds_touch_mode", "touch", null),
                new Variable("melonds_show_cursor", "disabled", null),
                new Variable("melonds_network_mode", "disabled", null),
                new Variable("melonds_number_of_screen_layouts", "1", null),
                new Variable("melonds_screen_layout1", ndsLayout(), null),
        };
    }

    // The lower picture on the device's second screen (NdsSecond): the player's choice in the pause menu, off by default
    private boolean two;
    private NdsSecond second;
    private volatile NdsTwo twoAt;

    private void ndsTwo(boolean on) {
        two = on;
        dev.peanuts.SafePrefs.open(this, NDS_SCREENS).edit().putBoolean("two", on).apply();
        ndsTwo();
        if (on && second == null) toast(Lang.any(this, "The second screen could not be used."));
    }

    /** The second screen's window opened or closed, as it should be now, and the pictures placed for it */
    private void ndsTwo() {
        boolean want = two && loaded && getLifecycle().getCurrentState().isAtLeast(Lifecycle.State.STARTED);
        if (want == (second != null)) return;
        if (want) {
            second = NdsSecond.open(this, new NdsSecond.Host() {
                @Override public android.view.SurfaceView view() { return view; }
                @Override public NdsTwo place() { return twoAt; }
                @Override public void gone() { second = null; ndsPlaces(); }
            });
            if (second == null) return;
        } else {
            second.close();
            second = null;
        }
        ndsPlaces();
    }

    private void ndsPlaces() {
        if (view == null) return;
        if (second == null) {
            twoAt = null;
            view.setLayoutParams(new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            if (below != null) below.setVisibility(View.GONE);
        }
        view.updateVariables(new Variable("melonds_screen_layout1", ndsLayout(), null));
        place();
        view.requestRender();
    }

    private View below;   // black, over the lower picture where the view still shows it on the main screen (held upright)

    /** Each picture on its own screen: the view twice as high as the upper one (NdsTwo), which fills it */
    private void ndsPlaceTwo() {
        FrameLayout root = (FrameLayout) view.getParent();
        NdsTwo at = NdsTwo.in(root.getWidth(), root.getHeight());
        if (at == null) return;
        FrameLayout.LayoutParams p = (FrameLayout.LayoutParams) view.getLayoutParams();
        if (p.height != 2 * at.high || p.topMargin != at.top) {
            FrameLayout.LayoutParams n = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 2 * at.high, android.view.Gravity.TOP);
            n.topMargin = at.top;
            view.setLayoutParams(n);
        }
        if (below == null) {
            below = new View(this);
            below.setBackgroundColor(0xFF000000);
            root.addView(below, 1);   // under the buttons
        }
        FrameLayout.LayoutParams b = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        b.topMargin = at.top + at.high;
        below.setLayoutParams(b);
        below.setVisibility(View.VISIBLE);
        picture.place(view, new RectF(0, 0, 1, 1), ViewportAlignment.CENTER);
        twoAt = at;
    }

    @Override protected void onStart() { super.onStart(); if (nds) ndsTwo(); }
    @Override protected void onStop() {
        if (second != null) { second.close(); second = null; ndsPlaces(); }   // not over what the player opens there; onStart brings it back
        super.onStop();
    }

    /** The screens' layout from the pause menu: given to the core (it takes it at its next frame) and kept */
    private void ndsScreens(boolean newSwap, boolean newSide) {
        swap = newSwap;
        side = newSide;
        dev.peanuts.SafePrefs.open(this, NDS_SCREENS).edit().putBoolean("swap", swap).putBoolean("side", side).apply();
        if (view != null) view.updateVariables(new Variable("melonds_screen_layout1", ndsLayout(), null));
        place();   // the picture's shape changes with side by side
    }

    private RetroView picture;   // the player's Picture settings on the view

    /** The game's picture where it goes: the DS's screens clear of the buttons (ndsPlace), the Game Boy's at the top or in the middle, or either over the screen */
    private void place() {
        if (view == null || picture == null) return;
        if (nds) ndsPlace(); else picture.place(view, portrait(), RetroView.shown(left));
    }

    /** A choice in Picture: seen at once behind it, with one frame of the paused game */
    private void pictureChanged() {
        picture.filter(view);
        place();
        view.requestRender();
    }

    /**
     * The DS's two screens placed clear of the on-screen buttons (in the bottom corners, padPlace): either between the two halves at the full height, or
     * above them at the full width, whichever shows the screens larger (phone test, Galaxy Z Fold6 inner screen 2160 x 1856: stacked screens centred on
     * the whole view had L, R and + over the bottom screen's edges; side by side sat low, under - , L and R). LibretroDroid's viewport is a part of the
     * view in 0..1 units, from the top left; the picture keeps its shape inside it, and a touch is read where the picture is drawn
     */
    private void ndsPlace() {
        if (view == null) return;
        if (second != null) { ndsPlaceTwo(); return; }
        float w = view.getWidth(), h = view.getHeight();
        if (w <= 0 || h <= 0 || picture.cover(view, RetroView.shown(left))) return;
        FrameLayout.LayoutParams p = RetroPads.place(this, RetroPads.look(this, padKey()), true);
        float aspect = side ? 512f / 192f : 256f / 384f;   // melonDS DS's picture: both screens, no gap between them
        float[] at = RetroPadLook.screens(w, h, p.width, p.bottomMargin, p.getMarginStart(), aspect);
        RectF vp = new RectF(at[0], at[1], at[2], at[3]);
        ViewportAlignment align = at[4] == 1 ? ViewportAlignment.CENTER : ViewportAlignment.TOP;
        picture.place(view, vp, align);
    }

    private static final long NDS_MIN_TOUCH_MS = 50;   // three of the DS's frames
    private long ndsDownAt;
    private int ndsTouches;

    /**
     * A touch on the DS's screen lasts at least NDS_MIN_TOUCH_MS: GLRetroView lifts the pointer at once on ACTION_UP, and a tap shorter than a frame
     * (phone test: a 50 ms tap) was never seen by the core. A quick tap's ACTION_UP is handed to the view that much later (unless another touch began).
     * ACTION_CANCEL lifts it too (GLRetroView ignores it and the stylus stayed down)
     */
    private boolean ndsTouch(View v, MotionEvent e) {
        int a = e.getActionMasked();
        if (a == MotionEvent.ACTION_DOWN) { ndsDownAt = e.getEventTime(); ndsTouches++; return false; }
        if (a != MotionEvent.ACTION_UP && a != MotionEvent.ACTION_CANCEL) return false;
        long held = e.getEventTime() - ndsDownAt;
        if (held >= NDS_MIN_TOUCH_MS && a == MotionEvent.ACTION_UP) return false;
        MotionEvent up = MotionEvent.obtain(e);
        up.setAction(MotionEvent.ACTION_UP);
        int touch = ndsTouches;
        v.postDelayed(() -> {
            if (touch == ndsTouches && view != null) view.onTouchEvent(up);
            up.recycle();
        }, Math.max(0, NDS_MIN_TOUCH_MS - held));
        return true;
    }

    /** Where a .zip's DS game is unpacked: the app's cache, one game at a time (the core has read it whole once the game starts) */
    private File ndsUnpacked() { return new File(getCacheDir(), "nds-game"); }

    /** A document's descriptor, open while the game starts: its /proc/self/fd path is the game's path for LibretroDroid (ndsGame) */
    private ParcelFileDescriptor ndsDoc;

    /**
     * The DS game's path for LibretroDroid, which reads it whole into native memory when the game starts: a plain file's own path; a document's
     * /proc/self/fd/N path while its descriptor stays open (when this process can open it again by that path: the app's All files access); else, as for a
     * .zip's first .nds entry, a copy in the app's cache. Null when there is no DS game; COPY when only a copy would do and mayCopy is false (the main thread)
     */
    private String ndsGame(String file, boolean mayCopy) throws IOException {
        File cache = ndsUnpacked();
        File[] old = cache.listFiles();
        if (old != null) for (File f : old) //noinspection ResultOfMethodCallIgnored
            f.delete();
        boolean content = path.startsWith("content://");
        if (path.toLowerCase(Locale.ROOT).endsWith(".zip")) {
            if (!mayCopy) return COPY;
            try (InputStream raw = content ? getContentResolver().openInputStream(Uri.parse(path)) : new FileInputStream(path)) {
                if (raw == null) return null;
                try (ZipInputStream z = new ZipInputStream(raw)) {
                    for (ZipEntry e; (e = z.getNextEntry()) != null; ) {
                        if (e.isDirectory() || !GbaFiles.ndsGame(e.getName())) continue;
                        return copyToCache(z, new File(e.getName()).getName()).getAbsolutePath();
                    }
                }
            }
            return null;
        }
        if (!content) {
            File f = new File(path);
            return f.isFile() && f.length() > 0x200 ? f.getAbsolutePath() : null;   // a DS game's header alone is 0x200 bytes
        }
        String n = file != null && GbaFiles.ndsGame(file) ? file : "game.nds";
        ParcelFileDescriptor fd = getContentResolver().openFileDescriptor(Uri.parse(path), "r");
        if (fd == null) return null;
        long size = fd.getStatSize();
        if (size >= 0 && size <= 0x200) { fd.close(); return null; }
        if (size > 0x200) {
            String proc = "/proc/self/fd/" + fd.getFd();
            boolean opens;
            try (InputStream probe = new FileInputStream(proc)) { opens = probe.read() >= 0; }
            catch (IOException | RuntimeException e) { opens = false; }
            if (opens) { ndsDoc = fd; return proc; }
            Log.i(TAG, "DS game: its document cannot be opened by path, copying it to the cache");
        }
        fd.close();   // no size (a stream, not a file) or not openable by path: read it into the cache
        if (!mayCopy) return COPY;
        try (InputStream raw = getContentResolver().openInputStream(Uri.parse(path))) {
            if (raw == null) return null;
            return copyToCache(raw, n).getAbsolutePath();
        }
    }

    private static final String COPY = "copy";   // ndsGame: the game has to be copied first (no path is this: they are absolute)
    private volatile boolean gone;               // the screen was destroyed: a copy still being written stops

    private File copyToCache(InputStream in, String fileName) throws IOException {
        File cache = ndsUnpacked();
        //noinspection ResultOfMethodCallIgnored
        cache.mkdirs();
        File out = new File(cache, fileName.replaceAll("[\\\\/:*?\"<>|\\x00-\\x1F]", "_"));
        long total = 0;
        try (FileOutputStream o = new FileOutputStream(out)) {
            byte[] b = new byte[1 << 16];
            for (int n; (n = in.read(b)) > 0; ) {
                o.write(b, 0, n);
                total += n;
                if (gone) throw new IOException("the game screen was closed");
                if (total > (1L << 30)) throw new IOException("larger than any DS game");
            }
        }
        if (total <= 0x200) throw new IOException("too small for a DS game");
        return out;
    }

    private boolean portrait() { return RetroScreen.portrait(this); }

    /** Whose button settings these are (RetroPads): the consoles' differ; also the game's console for OtherGames */
    private String padKey() { return small != null ? small.console.key : nds ? OtherGames.NDS : nes ? OtherGames.NES : snes ? OtherGames.SNES : sega ? OtherGames.SEGA : ps2 ? Ps2.CONSOLE : x360 ? X360.CONSOLE : saturn ? Saturn.CONSOLE : ps1 ? OtherGames.PS1 : psp ? OtherGames.PSP : dc ? OtherGames.DC : OtherGames.GBA; }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        RetroScreen.turn(this);   // a fold: the other screen may want the other answer
        if (view == null) return;
        RetroPads.apply(this, padKey(), left, right);
        view.post(this::place);   // the view has its new size by then (a layout that does not change it says nothing)
    }

    private void immersive() { RetroScreen.immersive(this); }

    @Override public void onWindowFocusChanged(boolean focus) { super.onWindowFocusChanged(focus); if (focus) immersive(); else letGo(); }

    private final RetroKeys held = new RetroKeys();

    /** The controller's buttons, cross and sticks at rest: what is let go from now on is told to another window (RetroKeys) */
    private void letGo() {
        if (view == null) return;
        held.letGo(k -> view.sendKeyEvent(KeyEvent.ACTION_UP, k, 0));
        if (crossX != 0 || crossY != 0) { crossX = crossY = 0; view.sendMotionEvent(GLRetroView.MOTION_SOURCE_DPAD, 0, 0, 0); }
        if (small != null) { stick.move(small.second(), 0, 0, this::smallKey); trigger(0, 0, small.key(KeyEvent.KEYCODE_BUTTON_L2)); trigger(1, 0, small.key(KeyEvent.KEYCODE_BUTTON_R2)); }
        if (!held.axesLetGo() || !ps1 && !ownThread) return;
        view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_LEFT, 0, 0, 0);
        if (psp) return;
        view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_RIGHT, 0, 0, 0);   // Dreamcast: L and R (dcTriggers)
        trigger(0, 0, KeyEvent.KEYCODE_BUTTON_L2);
        trigger(1, 0, KeyEvent.KEYCODE_BUTTON_R2);
    }

    /** The game's bytes: the file itself, or a .zip's first entry of this console (a cartridge is 32 MB at most) */
    private byte[] readGame() throws IOException {
        boolean zip = path.toLowerCase(java.util.Locale.ROOT).endsWith(".zip");
        try (InputStream raw = path.startsWith("content://") ? getContentResolver().openInputStream(Uri.parse(path)) : new FileInputStream(path)) {
            if (raw == null) return null;
            if (!zip) return readAll(raw);
            try (ZipInputStream z = new ZipInputStream(raw)) {
                for (ZipEntry e; (e = z.getNextEntry()) != null; ) if (!e.isDirectory() && mine(e.getName())) { entry = new File(e.getName()).getName(); return readAll(z); }
            }
            return null;
        }
    }

    /** Whether a .zip's entry is a game of this console */
    private boolean mine(String entry) { return small != null ? SmallFiles.kind(small.console.key, entry) != null : nes ? GbaFiles.nesGame(entry) : snes ? GbaFiles.snesGame(entry) : sega ? DiscFiles.segaCartridge(entry) : Gba.kind(entry) != null; }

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

    /**
     * The battery save to its file (a game without one has none); called on the main thread: the core is locked while it is read. Never once the screen is
     * destroyed: GLRetroView ends LibretroDroid's session at ON_DESTROY, which reaches it before onDestroy runs, and serializeSRAM on that ended session
     * read a freed core (phone test 2026-12-22: SIGSEGV at 0x68 in LibretroDroid::serializeSRAM on Close game). onPause, always before, has saved it
     */
    private void saveBattery() {
        if (!loaded || view == null || !getLifecycle().getCurrentState().isAtLeast(Lifecycle.State.CREATED)) return;
        play.autosaveOff();   // this is the last write until the game is back on the screen
        try {
            byte[] now = view.serializeSRAM(false);
            if ((sega && DiscFiles.blank(now) || small != null && SmallFiles.blank(small.console.key, now)) && battery.bytes() == null) return;   // 3DECKER-NX: a cartridge without a battery: the core hands over empty memory
            boolean written = battery.write(now);
            play.battery(now, written);
        } catch (RuntimeException e) { Log.w(TAG, "battery save: " + e); }
    }

    @Override protected void onResume() {
        super.onResume();
        if (stats != null) stats.resume();   // 3DECKER-NX
    }

    @Override protected void onPause() {
        if (stats != null) stats.pause();   // 3DECKER-NX
        saveBattery();
        if (play != null && battery != null) play.left(battery.bytes());   // after it: the automatic state notes the save it goes with
        super.onPause();
    }

    @Override protected void onDestroy() {
        gone = true;
        if (ndsDoc != null) { try { ndsDoc.close(); } catch (IOException ignored) { } ndsDoc = null; }
        if (sega && isFinishing()) {   // 3DECKER-NX: the cartridge's copy: the core has read it whole
            File[] l = getCacheDir().listFiles((d, f) -> f.startsWith("sega-game"));
            if (l != null) for (File f : l) //noinspection ResultOfMethodCallIgnored
                f.delete();
        }
        if (nds && isFinishing()) {   // a .zip's DS game unpacked for this game: the core read it whole at the start
            File[] l = ndsUnpacked().listFiles();
            if (l != null) for (File f : l) //noinspection ResultOfMethodCallIgnored
                f.delete();
        }
        super.onDestroy();
        if (play != null) play.close();
        // LibretroDroid's session and the core belong to this process: it ends with the game, so the next game starts in a fresh one
        // PSP and Dreamcast also when Android closes the screen to make it again: its core is never closed (start), so the next screen needs a fresh one
        dev.peanuts.SafePrefs.settle();
        if (isFinishing() || ownThread && view != null) android.os.Process.killProcess(android.os.Process.myPid());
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
        if (loaded && !nds) panel.menu(items, acts);   // 3DECKER-NX: buttons on the second screen, which the DS uses for its own
        if (nds) {   // 3DECKER-NX: the DS's two screens
            items.add(Lang.any(this, "Swap screens")); acts.add(() -> ndsScreens(!swap, side));
            if (second != null || EmuScreens.second(this) != null) {
                items.add(two ? Lang.any(this, "Both screens on this screen") : Lang.any(this, "Lower screen on the second screen")); acts.add(() -> ndsTwo(!two));
            }
            if (second == null) { items.add(side ? Lang.any(this, "Screens one above the other") : Lang.any(this, "Screens side by side")); acts.add(() -> ndsScreens(swap, !side)); }
        }
        if ((ps1 || ps2 || sega || dc) && loaded && view.getAvailableDisks(false) > 1) { items.add(Lang.any(this, "Change disc")); acts.add(this::changeDisc); }   // 3DECKER-NX: an .m3u's
        if (ps1) {
            items.add(Lang.any(this, analog ? "Analog mode: on" : "Analog mode: the game decides")); acts.add(() -> ps1Analog(!analog));
            items.add(Lang.any(this, "Use my console's BIOS")); acts.add(() -> { wantBios = "bios.bin"; pickBios(); });
        }
        if ((psp || dc) && loaded) { items.add(Lang.any(this, "Frame skip")); acts.add(this::pspSkip); }
        if (small != null && loaded && small.turns()) { items.add(Lang.any(this, "Turn the picture")); acts.add(() -> smallChange(small.turn())); }
        if (small != null && loaded && small.otherPad() != null) { items.add(small.otherPad()); acts.add(() -> smallChange(small.changePad())); }
        items.add(padsHidden ? Lang.any(this, "Show on-screen buttons") : Lang.any(this, "Hide on-screen buttons")); acts.add(() -> showPads(padsHidden));
        if (stats != null) stats.menu(items, acts);   // 3DECKER-NX: show or hide the overlay
        items.add(Lang.any(this, "Button size and place")); acts.add(() -> { padSheet = true; if (padsHidden) showPads(true); RetroPads.sheet(this, padKey(), () -> { RetroPads.apply(this, padKey(), left, right); place(); },
                () -> { padSheet = false; resumeAfterMenu(); }); });
        items.add(Lang.any(this, "Picture")); acts.add(() -> { padSheet = true; RetroPicture.sheet(this, padKey(), this::pictureChanged, () -> { padSheet = false; resumeAfterMenu(); }); });
        items.add(Lang.any(this, "Restart game")); acts.add(() -> { if (loaded) { if (ownThread) view.queueEvent(() -> view.reset(false)); else view.reset(false); } });   // PSP, Dreamcast: on the drawing thread, where its core's OpenGL is
        items.add(Lang.any(this, "Report this game")); acts.add(() -> startActivity(new Intent().setClassName(this, "dev.nxnative.android.EmuReportActivity")
                .putExtra("console", padKey()).putExtra("name", name)));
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

    private void toast(String s) { dev.peanuts.ui.Toasts.makeText(this, s, Toast.LENGTH_SHORT).show(); }

    private void fail(String why) { RetroScreen.fail(this, name, why); }

    private void showPads(boolean on) {
        padsHidden = !on;
        byController = false;
        if (left != null) left.setVisibility(on ? View.VISIBLE : View.GONE);
        if (right != null) right.setVisibility(on ? View.VISIBLE : View.GONE);
        place();   // a stretched picture held upright takes the buttons' part too
    }

    // ---- Physical controllers ----

    private static boolean gamepadKey(int k) {
        switch (k) {
            case KeyEvent.KEYCODE_DPAD_UP: case KeyEvent.KEYCODE_DPAD_DOWN: case KeyEvent.KEYCODE_DPAD_LEFT: case KeyEvent.KEYCODE_DPAD_RIGHT:
            case KeyEvent.KEYCODE_BUTTON_A: case KeyEvent.KEYCODE_BUTTON_B: case KeyEvent.KEYCODE_BUTTON_X: case KeyEvent.KEYCODE_BUTTON_Y:
            case KeyEvent.KEYCODE_BUTTON_L1: case KeyEvent.KEYCODE_BUTTON_R1: case KeyEvent.KEYCODE_BUTTON_L2: case KeyEvent.KEYCODE_BUTTON_R2:
            case KeyEvent.KEYCODE_BUTTON_START: case KeyEvent.KEYCODE_BUTTON_SELECT: case KeyEvent.KEYCODE_BUTTON_THUMBL: case KeyEvent.KEYCODE_BUTTON_THUMBR:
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

    /**
     * 3DECKER-NX: a controller's key for the core of a Sega console. A Genesis controller's A, B and C are the left, lower and right face buttons, its X, Y and Z are L1,
     * the upper face button and R1 (BlastEm's core reads A from the RetroPad's B, B from A, C from R, X from Y, Y from X and Z from L); on a Master System or Game
     * Gear 1 is the lower or left face button and 2 the right or upper one (pure)
     */
    static int segaKey(int k, boolean genesis) {
        switch (k) {
            case KeyEvent.KEYCODE_BUTTON_X: return genesis ? KeyEvent.KEYCODE_BUTTON_B : KeyEvent.KEYCODE_BUTTON_A;
            case KeyEvent.KEYCODE_BUTTON_A: return KeyEvent.KEYCODE_BUTTON_A;
            case KeyEvent.KEYCODE_BUTTON_B: return KeyEvent.KEYCODE_BUTTON_R1;
            case KeyEvent.KEYCODE_BUTTON_Y: return genesis ? KeyEvent.KEYCODE_BUTTON_X : KeyEvent.KEYCODE_BUTTON_R1;
            case KeyEvent.KEYCODE_BUTTON_L1: case KeyEvent.KEYCODE_BUTTON_L2: return KeyEvent.KEYCODE_BUTTON_Y;
            case KeyEvent.KEYCODE_BUTTON_R1: case KeyEvent.KEYCODE_BUTTON_R2: return KeyEvent.KEYCODE_BUTTON_L1;
            default: return k;
        }
    }

    /** 3DECKER-NX: the same for a PlayStation: by place, with L2 and R2 their own (pure) */
    static int ps1Key(int k) { return k == KeyEvent.KEYCODE_BUTTON_L2 || k == KeyEvent.KEYCODE_BUTTON_R2 ? k : retroKey(k); }

    /** 3DECKER-NX: the same for a Dreamcast game: its L and R are triggers (the RetroPad's L2 and R2), pressed by either shoulder button (pure) */
    static int dcKey(int k) {
        switch (k) {
            case KeyEvent.KEYCODE_BUTTON_L1: case KeyEvent.KEYCODE_BUTTON_L2: return KeyEvent.KEYCODE_BUTTON_L2;
            case KeyEvent.KEYCODE_BUTTON_R1: case KeyEvent.KEYCODE_BUTTON_R2: return KeyEvent.KEYCODE_BUTTON_R2;
            default: return retroKey(k);
        }
    }

    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        int k = e.getKeyCode();
        if (view != null && !menuOpen && gamepadKey(k)) {
            boolean axis = dc && (k == KeyEvent.KEYCODE_BUTTON_L2 || k == KeyEvent.KEYCODE_BUTTON_R2) && !dcTravel.buttons(e.getDeviceId());   // 3DECKER-NX: its axis says it better
            if (e.getRepeatCount() == 0 && !axis) {
                if (!padsHidden && e.getAction() == KeyEvent.ACTION_DOWN && (e.getSource() & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD) {   // a controller: the screen is the game's
                    showPads(false);
                    byController = true;
                }
                int to = small != null ? small.key(k) : sega ? segaKey(k, sixButtons()) : saturn ? SaturnPads.key(k) : twoSticks ? ps1Key(k) : dc ? dcKey(k) : retroKey(k);
                held.sent(e.getAction() == KeyEvent.ACTION_DOWN, to);
                view.sendKeyEvent(e.getAction(), to, 0);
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
            if (small != null) smallSticks(e);
            if (saturn) {   // some controllers' L2 and R2 are axes only
                boolean zt = dev.peanuts.controllers.PadView.zTriggers(e);
                trigger(0, zt ? dev.peanuts.controllers.ZAxes.pressed(e.getAxisValue(MotionEvent.AXIS_Z)) : Math.max(e.getAxisValue(MotionEvent.AXIS_LTRIGGER), e.getAxisValue(MotionEvent.AXIS_BRAKE)), KeyEvent.KEYCODE_BUTTON_L2);
                trigger(1, zt ? dev.peanuts.controllers.ZAxes.pressed(e.getAxisValue(MotionEvent.AXIS_RZ)) : Math.max(e.getAxisValue(MotionEvent.AXIS_RTRIGGER), e.getAxisValue(MotionEvent.AXIS_GAS)), KeyEvent.KEYCODE_BUTTON_R2);
            }
            // the hat, else the left stick past half its travel, as the cross
            float x = e.getAxisValue(MotionEvent.AXIS_HAT_X), y = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
            if (twoSticks) {   // 3DECKER-NX: the sticks are the console's own (in a game that does not know them the core makes the left one the cross); some controllers' L2 and R2 are axes only
                view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_LEFT, stick(e.getAxisValue(MotionEvent.AXIS_X)), stick(e.getAxisValue(MotionEvent.AXIS_Y)), 0);
                boolean zt = dev.peanuts.controllers.PadView.zTriggers(e);   // a pad Android has no layout for: its triggers on Z / RZ, its right stick on RX / RY (ZAxes)
                view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_RIGHT, stick(e.getAxisValue(zt ? MotionEvent.AXIS_RX : MotionEvent.AXIS_Z)), stick(e.getAxisValue(zt ? MotionEvent.AXIS_RY : MotionEvent.AXIS_RZ)), 0);
                trigger(0, zt ? dev.peanuts.controllers.ZAxes.pressed(e.getAxisValue(MotionEvent.AXIS_Z)) : Math.max(e.getAxisValue(MotionEvent.AXIS_LTRIGGER), e.getAxisValue(MotionEvent.AXIS_BRAKE)), KeyEvent.KEYCODE_BUTTON_L2);
                trigger(1, zt ? dev.peanuts.controllers.ZAxes.pressed(e.getAxisValue(MotionEvent.AXIS_RZ)) : Math.max(e.getAxisValue(MotionEvent.AXIS_RTRIGGER), e.getAxisValue(MotionEvent.AXIS_GAS)), KeyEvent.KEYCODE_BUTTON_R2);
            } else if (dc) {   // 3DECKER-NX: the console's own stick, and how far L and R are pressed (dcTriggers)
                view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_LEFT, stick(e.getAxisValue(MotionEvent.AXIS_X)), stick(e.getAxisValue(MotionEvent.AXIS_Y)), 0);
                boolean zt = dev.peanuts.controllers.PadView.zTriggers(e);
                dcTriggers(e.getDeviceId(), zt ? dev.peanuts.controllers.ZAxes.pressed(e.getAxisValue(MotionEvent.AXIS_Z)) : Math.max(e.getAxisValue(MotionEvent.AXIS_LTRIGGER), e.getAxisValue(MotionEvent.AXIS_BRAKE)),
                        zt ? dev.peanuts.controllers.ZAxes.pressed(e.getAxisValue(MotionEvent.AXIS_RZ)) : Math.max(e.getAxisValue(MotionEvent.AXIS_RTRIGGER), e.getAxisValue(MotionEvent.AXIS_GAS)));
            } else if (psp) {   // 3DECKER-NX: the console's own stick
                view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_LEFT, stick(e.getAxisValue(MotionEvent.AXIS_X)), stick(e.getAxisValue(MotionEvent.AXIS_Y)), 0);
            } else if (x == 0 && y == 0) {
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

    private final DcTriggers dcTravel = new DcTriggers();

    /**
     * 3DECKER-NX: a Dreamcast game's L and R from a controller's axes, 0 to 1. LibretroDroid has no way to tell the core how far a trigger is pressed; the console's
     * controller has no right stick, so they go as that one's X and Y, which the core's patch reads (android/dclib)
     */
    private void dcTriggers(int device, float l, float r) {
        if (dcTravel.first(device, l, r)) for (int k : new int[] {KeyEvent.KEYCODE_BUTTON_L2, KeyEvent.KEYCODE_BUTTON_R2}) {
            held.sent(false, k);
            view.sendKeyEvent(KeyEvent.ACTION_UP, k, 0);
        }
        view.sendMotionEvent(GLRetroView.MOTION_SOURCE_ANALOG_RIGHT, DcTriggers.travel(l), DcTriggers.travel(r), 0);
    }

    private final boolean[] triggers = new boolean[2];

    /** A trigger's axis as its button, sent when it changes */
    private void trigger(int which, float at, int key) {
        boolean down = triggers[which] ? at > 0.3f : at > 0.5f;
        if (down == triggers[which]) return;
        triggers[which] = down;
        view.sendKeyEvent(down ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, key, 0);
    }

    /** A stick at rest is at 0 (pure) */
    private static float stick(float v) { return Math.abs(v) < 0.12f ? 0 : v; }

    @Override public boolean dispatchTouchEvent(MotionEvent e) {
        if (padsHidden && byController && e.getActionMasked() == MotionEvent.ACTION_DOWN && !menuOpen) { showPads(true); return true; }   // the controller put away: a touch brings the buttons back
        return super.dispatchTouchEvent(e);
    }
}
