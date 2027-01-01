package dev.nxnative.android;

import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;

/**
 * 3DECKER-NX: Report this game from inside a GameCube, Wii, Wii U or 3DS game (its emulator's pause menu: EmuMenus for GameCube, Wii and 3DS, Cemu's patch for
 * Wii U), over the paused game. It draws nothing of its own (Theme.Banana.Share): only the report's sheets, the same as the All consoles page's Report this game
 * (FeedbackFlow.otherConsole: the console, its emulator and version, this phone; the game's name only, never a file name or path; for Wii U, the lines of Cemu's
 * log that may go, if the player leaves them in). In the app's main process, as
 * the game page's. Extras: console (OtherGames.GC, WIIU or N3DS) and name (the game's title as the emulator shows it).
 * It ends when its window has the focus again with no sheet over it (Cancel, Send's thank-you closed, back from GitHub), so the game is touched again.
 */
public final class EmuReportActivity extends Activity {
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Runnable maybeDone = () -> { if (!isFinishing() && hasWindowFocus() && !FeedbackFlow.sending()) finish(); };

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        String k = getIntent().getStringExtra("console");
        if (!OtherGames.GC.equals(k) && !OtherGames.WIIU.equals(k) && !OtherGames.N3DS.equals(k) && !OtherGames.GBA.equals(k) && !OtherGames.NDS.equals(k) && !OtherGames.N64K.equals(k)
                && !OtherGames.NES.equals(k) && !OtherGames.SNES.equals(k) && !OtherGames.SEGA.equals(k) && !OtherGames.PS1.equals(k) && !OtherGames.PSP.equals(k) && !OtherGames.DC.equals(k) && Small.of(k) == null) { finish(); return; }
        if (saved != null) return;   // re-made (a rotation): its sheets are gone, the focus check ends it
        String name = getIntent().getStringExtra("name");
        if (name == null || name.trim().isEmpty()) name = "Unknown game";   // a report line (English, as all of them)
        else name = name.trim();
        if (name.length() > 120) name = name.substring(0, 120);
        FeedbackFlow.otherConsole(this, OtherGames.consoleWord(k), name, OtherGames.core(k), null);
    }

    @Override public void onWindowFocusChanged(boolean has) {
        super.onWindowFocusChanged(has);
        ui.removeCallbacks(maybeDone);
        if (has) ui.postDelayed(maybeDone, 400);   // one sheet closing as the next opens takes less
    }

    @Override protected void onDestroy() {
        ui.removeCallbacks(maybeDone);
        super.onDestroy();
    }
}
