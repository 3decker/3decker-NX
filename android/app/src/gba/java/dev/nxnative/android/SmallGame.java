package dev.nxnative.android;

import android.app.Activity;
import android.content.SharedPreferences;
import android.view.KeyEvent;

import com.swordfish.libretrodroid.GLRetroViewData;
import com.swordfish.libretrodroid.Variable;
import com.swordfish.radialgamepad.library.RadialGamePad;

import dev.nxnative.gba.GbaBridge;
import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: what GbaActivity needs of a small console's game (Small, android/smalllib): the file for its core, the core's options, the console's buttons on the
 * screen and on a controller, and which way its picture is turned. The game's screen, menu, saves and states are the Game Boy's.
 */
final class SmallGame {
    private static final String TURNED = "small_games";   // the game process's own preferences: the games whose picture the player turned, and those played with six buttons

    final Small.Console console;
    private final Activity a;
    private String saveName;
    private final boolean ws;
    private int own;        // the game's own way (SmallFiles.held)
    private int turn;       // 0 sideways, 1 upright; Atari Lynx: 1 upright to the left, 2 to the right
    private boolean six;    // PC Engine: the six-button controller
    private boolean unsaid; // the file does not say it and the player has not chosen: the core knows some

    SmallGame(Activity a, Small.Console console) { this.a = a; this.console = console; ws = SmallFiles.WS.equals(console.key); }

    private SharedPreferences kept() { return a.getSharedPreferences(TURNED, Activity.MODE_PRIVATE); }

    private String key() { return console.key + " " + saveName; }

    /** The game for LibretroDroid; null when these bytes are not one of this console's */
    GLRetroViewData data(String saveName, byte[] rom) {
        if (!SmallFiles.image(console.key, rom)) return null;
        this.saveName = saveName;
        own = SmallFiles.held(console.key, rom);
        turn = kept().getInt(key(), own);
        unsaid = SmallFiles.unsaid(console.key, rom) && !kept().contains(key());
        six = SmallFiles.PCE.equals(console.key) && kept().getBoolean(key(), false);
        GLRetroViewData data = new GLRetroViewData(a);
        data.setCoreFilePath(console.core);
        data.setGameFileBytes(SmallFiles.ready(console.key, rom));
        data.setVariables(variables());
        return data;
    }

    /** Whether the console is held upright for some games: only then is there a picture to turn */
    boolean turns() { return ws || SmallFiles.LYNX.equals(console.key); }

    /** The core's options (its own keys). Neo Geo Pocket: the games in English where they have it. WonderSwan: the picture the way the game wants it, the buttons with it; five of the console's 75 pictures a second for each four shown at 60 */
    private Variable[] variables() {
        if (SmallFiles.NGP.equals(console.key)) return new Variable[] {new Variable("ngp_language", "english", null)};
        if (SmallFiles.LYNX.equals(console.key)) return new Variable[] {turned(), new Variable("handy_refresh_rate", "60", null)};
        if (SmallFiles.PCE.equals(console.key)) return new Variable[] {pad(), new Variable("pce_fast_turbo_toggling", "disabled", null)};
        return new Variable[] {turned(), new Variable("wswan_rotate_keymap", "auto", null), new Variable("wswan_60hz_mode", "enabled", null)};
    }

    /** The option that turns the picture */
    private Variable turned() {
        if (!ws) return new Variable("handy_rot", unsaid ? "Auto" : turn == 1 ? "270" : turn == 2 ? "90" : "None", null);
        return new Variable("wswan_rotate_display", turn == 1 ? "portrait" : "landscape", null);
    }

    /** The pause menu's Turn the picture: the next way, kept for this game; the option to give the core */
    Variable turn() {
        unsaid = false;
        turn = (turn + 1) % (ws ? 2 : 3);
        if (turn == own) kept().edit().remove(key()).apply(); else kept().edit().putInt(key(), turn).apply();
        return turned();
    }

    /** The option that says which controller the game finds: a game made for two buttons can misread the one of six */
    private Variable pad() { return new Variable("pce_fast_default_joypad_type_p1", six ? "6 Buttons" : "2 Buttons", null); }

    /** What the pause menu offers on the PC Engine: the other controller; null on another console */
    String otherPad() { return !SmallFiles.PCE.equals(console.key) ? null : six ? say("Two buttons") : say("Six buttons"); }

    /** The other controller, kept for this game; the option to give the core */
    Variable changePad() {
        six = !six;
        if (six) kept().edit().putBoolean(key(), true).apply(); else kept().edit().remove(key()).apply();
        return pad();
    }

    // ---- The buttons on the screen ----

    private static final int A = KeyEvent.KEYCODE_BUTTON_A, B = KeyEvent.KEYCODE_BUTTON_B, X = KeyEvent.KEYCODE_BUTTON_X, Y = KeyEvent.KEYCODE_BUTTON_Y,
            L = KeyEvent.KEYCODE_BUTTON_L1, R = KeyEvent.KEYCODE_BUTTON_R1, L2 = KeyEvent.KEYCODE_BUTTON_L2, R2 = KeyEvent.KEYCODE_BUTTON_R2, START = KeyEvent.KEYCODE_BUTTON_START;

    private String say(String en) { return Lang.any(a, en); }

    /** The cross and the menu; a WonderSwan held sideways has its other four direction buttons (Y) over it */
    RadialGamePad left() {
        if (SmallFiles.PCE.equals(console.key))
            return SmallPads.left(a, false, new int[] {4, 8}, new int[] {KeyEvent.KEYCODE_BUTTON_SELECT, GbaBridge.MENU}, new String[] {"−", "≡"}, new String[] {say("Select"), say("Menu")});
        return SmallPads.left(a, ws && turn == 0, new int[] {8}, new int[] {GbaBridge.MENU}, new String[] {"≡"}, new String[] {say("Menu")});
    }

    /** The console's own buttons: the RetroPad's keys the core reads them from */
    RadialGamePad right() {
        if (SmallFiles.NGP.equals(console.key))   // its A is the left one, the RetroPad's B
            return SmallPads.right(a, new int[] {A, B}, new String[] {"B", "A"}, 30, new int[] {8}, new int[] {START}, new String[] {"+"}, new String[] {"Option"});
        if (SmallFiles.LYNX.equals(console.key))
            return SmallPads.right(a, new int[] {A, B}, new String[] {"A", "B"}, 30, new int[] {3, 4, 8}, new int[] {L, R, START}, new String[] {"O1", "O2", "+"}, new String[] {"Option 1", "Option 2", say("Pause")});
        if (six)
            return SmallPads.right(a, new int[] {A, X, Y, B}, new String[] {"I", "IV", "III", "II"}, 0, new int[] {3, 4, 8}, new int[] {L, R, START}, new String[] {"V", "VI", "+"}, new String[] {"V", "VI", "Run"});
        if (SmallFiles.PCE.equals(console.key))
            return SmallPads.right(a, new int[] {A, B}, new String[] {"I", "II"}, 30, new int[] {8}, new int[] {START}, new String[] {"+"}, new String[] {"Run"});
        if (turn == 1)   // held upright: the cross is Y, and the four X buttons are under the right thumb (X1 is the console's upper one, now at the left)
            return SmallPads.right(a, new int[] {A, X, Y, B}, new String[] {"X3", "X2", "X1", "X4"}, 0, new int[] {3, 4, 8}, new int[] {L, R, START}, new String[] {"A", "B", "+"}, new String[] {"A", "B", say("Start")});
        return SmallPads.right(a, new int[] {A, B}, new String[] {"A", "B"}, 30, new int[] {8}, new int[] {START}, new String[] {"+"}, new String[] {say("Start")});
    }

    // ---- A controller ----

    /** A controller's key as the RetroPad's the core reads (GbaActivity.retroKey: by place). A WonderSwan held sideways has Y on L1, R1, L2 and R2 too */
    int key(int k) { return ws && turn == 0 && (k == L2 || k == R2) ? k : GbaActivity.retroKey(k); }

    /** The second cross's keys, up, right, down, left; null on a console without one: the ones the core reads Y from (sideways), or the X buttons (upright): the right stick is them */
    int[] second() { return !ws ? null : turn == 0 ? new int[] {R2, R, L2, L} : new int[] {X, A, B, Y}; }

    interface Send { void key(int key, boolean down); }

    /** A cross or stick told as four keys: only what changed is sent */
    static final class Four {
        private final boolean[] down = new boolean[4];

        void move(int[] keys, float x, float y, Send to) {
            if (keys == null) return;
            boolean[] now = {y < -0.5f, x > 0.5f, y > 0.5f, x < -0.5f};
            for (int i = 0; i < 4; i++) if (now[i] != down[i]) { down[i] = now[i]; to.key(keys[i], now[i]); }
        }
    }

    // ---- Words ----

    String unreadable() { return Lang.format(a, "This file could not be read as a {} game.", console.word); }

    String stopped(int code) { return Lang.format(a, "The {} emulator stopped (error {}).", console.word, code); }
}
