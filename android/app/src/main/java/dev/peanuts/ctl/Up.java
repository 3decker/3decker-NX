package dev.peanuts.ctl;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;

import dev.nxnative.android.Cores;   // 3DECKER-NX
import dev.nxnative.android.ExitWatch;
import dev.nxnative.android.GameActivity;
import dev.nxnative.android.GameSettings;
import dev.nxnative.android.GameUpscaler;
import dev.nxnative.android.GpuDriver;
import dev.nxnative.android.Job;
import dev.nxnative.android.MainActivity;
import dev.nxnative.android.Native;
import dev.nxnative.android.Ondevice;
import dev.nxnative.android.Pack;
import dev.nxnative.android.PackService;
import dev.nxnative.android.Prefs;
import dev.nxnative.android.Profile;
import dev.nxnative.android.ResScale;
import dev.nxnative.android.ScreenMode;

import java.io.File;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.ArrayList;
import java.util.List;

/**
 * Upstream's launcher classes (dev.nxnative.android: MainActivity's pages, Game, GameSettings, Ondevice's Prepare card, Job, Prefs and the settings beside it),
 * called directly, so the control commands call the launcher's own methods. A rename is a compile error here.
 */
final class Up {
    private Up() {}

    static String str(Object o) { return o == null ? "" : o.toString(); }

    /** 3DECKER-NX: before the process ends (Native.saved) */
    static void saved() { Native.saved(); }

    // ---- The launcher's screen ----

    static boolean isMain(Activity a) { return a instanceof MainActivity; }
    static Intent mainIntent(Context c) { return new Intent(c, MainActivity.class); }

    /** Home (false) or Settings (true): MainActivity.page. The Advanced page (upstream's, open over Settings or a game's page) is closed first: page() alone only
     *  clears its flag when the page under it is the one asked for, and the screen went on showing Advanced */
    static void page(Activity main, boolean settings) {
        MainActivity m = (MainActivity) main;
        if (m.advancedOpen) m.closeAdvanced();
        m.page(settings);
    }

    /** home, settings, game or advanced: the page MainActivity shows (advanced: upstream's Advanced page, over Settings or over a game's page) */
    static String pageOf(Activity main) {
        MainActivity m = (MainActivity) main;
        if (m.advancedOpen) return "advanced";
        if (m.settingsGame != null) return "game";
        return m.settingsPage ? "settings" : "home";
    }

    /** The game whose page shows, else null */
    static dev.nxnative.android.Game pageGame(Activity main) { return ((MainActivity) main).settingsGame; }

    static String tab() { return str(GameSettings.tab); }

    /** Opens a game's page (GameSettings.open: a tap on its tile), then its tab when one is named; the tabs a game without a profile has are Saves and Storage */
    static void openGame(Activity main, dev.nxnative.android.Game game, String tab) {
        GameSettings.open((MainActivity) main, game);
        if (tab == null || tab.equals(tab())) return;
        GameSettings.tab = tab;
        ((MainActivity) main).gameSettingsTop();
    }

    /** MainActivity.launch: Home's Play, with its checks and dialogs */
    static void launch(Activity main, dev.nxnative.android.Game game) { ((MainActivity) main).launch(game); }

    /** MainActivity.needAccess(file): true when All files access is missing for it (the launcher then shows its prompt) */
    static boolean needAccess(Activity main, File f) { return ((MainActivity) main).needAccess(f); }

    // ---- The game list ----

    /** One entry of upstream's list */
    static final class Game {
        final dev.nxnative.android.Game raw; final String titleId, name, gameDir, packDir; final long used;
        Game(dev.nxnative.android.Game raw) {
            this.raw = raw;
            titleId = str(raw.titleId); name = str(raw.name); gameDir = str(raw.gameDir); packDir = str(raw.packDir);
            used = raw.used;
        }
    }

    static List<Game> games(Context c) {
        List<Game> out = new ArrayList<>();
        for (dev.nxnative.android.Game g : dev.nxnative.android.Game.load(c)) out.add(new Game(g));
        return out;
    }

    /** The list's entry of a title: the one played last when it holds the title twice; null when it is not in the list */
    static Game game(Context c, String titleId) {
        Game hit = null;
        for (Game g : games(c)) if (g.titleId.equalsIgnoreCase(titleId) && (hit == null || g.used > hit.used)) hit = g;
        return hit;
    }

    static boolean hasProfile(String titleId) { return Profile.of(titleId) != null; }

    /** Pack.isDump: a game Prepare can work from */
    static boolean isDump(File game) { return Pack.isDump(game); }

    // ---- Upstream's Prepare card (Ondevice.Panel) and its job ----

    /** The Prepare card of this activity, null when Home has not built one */
    static Ondevice.Panel panel(Activity main) {
        Ondevice.Panel p = Ondevice.panel;
        return p != null && p.a == main ? p : null;
    }

    static Job panelJob(Ondevice.Panel panel) { return panel.job; }

    /** The card's first button as it reads now: Pause, Resume, Retry or Start; "" while it is hidden */
    static String panelButton(Ondevice.Panel panel) {
        android.widget.Button go = panel.go;
        return go.getVisibility() == android.view.View.VISIBLE ? str(go.getText()) : "";
    }

    static boolean panelOffersAnyway(Ondevice.Panel panel) { return panel.anyway.getVisibility() == android.view.View.VISIBLE; }

    static void panelGoOrPause(Ondevice.Panel panel) { panel.goOrPause(); }

    /** The card's Prepare again without its question (the path the launcher's own start flag takes): checked off the main thread, then started or refused in a dialog */
    static void panelPrepareAgain(Ondevice.Panel panel, File dump) { panel.picked(dump, true, null, true); }

    /** What the card's Try anyway does after its warning was accepted: the job goes on with its checks relaxed, from where it stopped */
    static void panelTryAnyway(Ondevice.Panel panel, Job job) {
        job.tryAnyway(true);
        try { job.save(); } catch (IOException e) { throw new UncheckedIOException(e); }
        panel.show();
        panel.startService(job);
    }

    /** The job the launcher shows (Job.remembered), read from its file; null when there is none or it does not read */
    static Job job(Context c) {
        try {
            File f = Job.remembered(c);
            return f == null || !f.isFile() ? null : Job.read(f);
        } catch (IOException | RuntimeException e) {
            return null;
        }
    }

    /** Asks the Prepare service to pause its job, as the card's Pause does (PackService.ACTION_PAUSE; "adb" is who asked, for its log) */
    static void pausePack(Context c) {
        c.startService(new Intent(c, PackService.class).setAction(PackService.ACTION_PAUSE).putExtra(PackService.EXTRA_FROM, "adb"));
    }

    /** game, do=stop's notes before the game's screen ends: the log line and ExitWatch's record, then GameActivity.backToFrontend */
    static void stopped(Activity game) {
        Native.note("stopped by the adb control");
        ExitWatch.stopped();
    }

    static void backToFrontend(Activity game) { ((GameActivity) game).backToFrontend(); }

    // ---- Settings ----

    static SharedPreferences prefs(Context c, String name) { return c.getSharedPreferences(name, Context.MODE_MULTI_PROCESS); }   // Prefs.open's mode: the game and the Prepare service read them too

    static String buildId() { return str(Prefs.buildId()); }

    /** Prefs.limited: the game's frame rate is the profile's paced model (its caps are Prefs.paceCaps) */
    static boolean limited(String titleId) { return Prefs.limited(titleId); }

    static int[] caps(boolean paced) { return (paced ? Prefs.PACE_CAPS : Prefs.FPS_CAPS).clone(); }
    static int[] caps(boolean paced, String titleId) { return paced ? Prefs.paceCaps(titleId) : caps(false); }
    /** PEANUTS: the caps the game's Frame rate cap row enables (Prefs.offeredCaps), as stored values: what Game settings, the in-game panel and the stats page enable */
    static int[] offeredCaps(Context c, String titleId) { return Prefs.offeredCaps(c, titleId).clone(); }
    /** PEANUTS: why a frame limit the game has is not offered (the display's limit, Prefs.screenNote), null when that is not the reason */
    static String screenWhy(Context c, String titleId, String value, int[] offered) {
        int v;
        try { v = Integer.parseInt(value.trim()); } catch (NumberFormatException e) { return null; }
        if (v <= 60) return null;
        boolean has = false, on = false;
        for (int x : caps(true, titleId)) has |= x == v;
        for (int x : offered) on |= x == v;
        return has && !on ? Prefs.screenNote(c, titleId) : null;
    }

    /** The game's own environment lines (its Game settings) */
    static String gameEnv(Context c, String titleId) { return str(Prefs.gameEnv(c, titleId)); }

    /** Why the game has no such row in its settings (null: it has one). The rows are ScreenMode's, ResScale's, the Upscaler's and the Frame rate cap's */
    static String rowMissing(Context c, String key, String titleId) {
        switch (key) {
            case "console_mode": {
                String fx = ScreenMode.fixed(titleId);
                return fx == null ? null : fx.isEmpty() ? "this game's Resolution sets the console mode" : fx;
            }
            case "res_scale":
                return ResScale.fixed(c, titleId) ? "the scale does nothing in this game yet (its Try the scale in this game brings the row)" : null;
            case "upscaler":
                if (Prefs.dlssGame(titleId)) return "this game's Upscaler row is the DLSS stand-in's";
                return Prefs.simpleRes(c, titleId) ? "this game's Resolution presets set the upscaler (Tester settings shows the row)" : null;
            case "fps_cap":
                return null;   // Game owned remains selectable; the allowed-cap list rejects unavailable rates
            case "hold60":   // GameSettings shows Hold 60 fps only for a game that runs whole steps a frame (Prefs.steps)
                return Prefs.steps(titleId) ? null : "only games that run whole steps a frame have Hold 60 fps";
            default: return null;
        }
    }

    /** Stores a checked change through the setter its row uses */
    static void apply(Context c, Settings.Change ch, String titleId) {
        switch (ch.key) {
            case "console_mode":
                if (ch.perGame) ScreenMode.set(c, titleId, (Integer) ch.value); else ScreenMode.global(c, (Integer) ch.value);
                break;
            case "res_scale":
                if (ch.perGame) ResScale.set(c, titleId, (Integer) ch.value); else ResScale.global(c, (Integer) ch.value);
                break;
            case "upscaler":
                if (ch.perGame) GameUpscaler.mode(c, titleId, (Integer) ch.value); else GameUpscaler.modeDefault(c, (Integer) ch.value);
                break;
            case "fps_cap":
                if (ch.perGame) Prefs.fpsCap(c, titleId, (Integer) ch.value); else Prefs.fpsCap(c, (int) (Integer) ch.value);
                break;
            case "overlay": Prefs.overlay(c, (Boolean) ch.value); break;
            case "keep_screen_on": Prefs.keepScreenPreparing(c, (Boolean) ch.value); break;
            case "gpu_driver": {
                if (ch.perGame) {
                    String v = "system".equals(ch.value) ? GpuDriver.SYSTEM : (String) ch.value;   // the stored word for the phone's own driver (Recommend.SYSTEM)
                    GpuDriver.choice(c, titleId, v);
                } else {
                    GpuDriver.Info pick = null;
                    for (GpuDriver.Info i : GpuDriver.installed(c))
                        if (i.dir.getName().equals(ch.value)) pick = i;
                    GpuDriver.select(c, pick);   // null: the phone's own
                }
                break;
            }
            case "fast_cores":
                if (ch.value == null) Cores.forget(c, titleId);   // 3DECKER-NX: Cores
                else {
                    int cores = "saver".equals(ch.value) ? Cores.SAVER : (Boolean) ch.value ? Cores.PERFORMANCE : Cores.AUTO;
                    if (ch.perGame) Cores.set(c, titleId, cores); else Cores.setDefault(c, cores);
                }
                break;
            case "hold60":
                if (ch.value == null) forget(c, "hold60", titleId);
                else Prefs.hold60(c, titleId, (Boolean) ch.value);
                break;
            case "bottom_screen_games":   // Settings > Library > Games without a companion (LibrarySettings): Android, Stats or Cover
                if ("android".equals(ch.value)) dev.peanuts.PeanutsPrefs.bottomScreenInGames(c, false);
                else {
                    dev.peanuts.PeanutsPrefs.bottomScreenInGames(c, true);
                    dev.peanuts.PeanutsPrefs.bottomScreenGamesPage(c, "cover".equals(ch.value) ? dev.peanuts.PeanutsPrefs.GAMES_COVER : dev.peanuts.PeanutsPrefs.GAMES_STATS);
                }
                break;
            case "menu_layout": dev.peanuts.PeanutsPrefs.menuLayoutPick(c, (Integer) ch.value); break;   // LayoutChoice's pick: the question is not asked after it
            case "display": GameSettings.setDisplay(c, titleId, (Integer) ch.value); break;
            default: throw new IllegalStateException("no setter for " + ch.key);
        }
    }

    /** One game's own choice of a launcher setting removed (Prefs.gameKey): the game follows the default again */
    private static void forget(Context c, String key, String titleId) {
        prefs(c, "launcher").edit().remove(Prefs.gameKey(key, titleId)).commit();
    }

    /** The installed GPU drivers' folder names (GpuDriver.installed), the names set gpu_driver takes */
    static List<String> drivers(Context c) {
        List<String> out = new ArrayList<>();
        for (GpuDriver.Info i : GpuDriver.installed(c)) out.add(i.dir.getName());
        return out;
    }

    /** Whether Display offers Fill for the game (GameSettings.fillable), and whether its Fill rows are untested on a device (Profile.aspectUntested) */
    static boolean fillable(Context c, String titleId) { return GameSettings.fillable(c, titleId); }   // for the pack's own main build (GameSettings.fillable, #362)

    static boolean fillUntested(String titleId) {
        Profile p = Profile.of(titleId);
        return p != null && p.aspectUntested;
    }

    /**
     * What the game (or, without a title ID, every game) starts with after a change of a new set key, the default worked out as the launcher does: the GPU
     * driver a game starts with is its own pick, else this phone's recommended one, else the main screen's (GpuDriver.selected); Display is
     * GameSettings.displayLabel's. null for the other keys.
     */
    static Object resolved(Context c, String key, String titleId) {
        switch (key) {
            case "gpu_driver": {
                GpuDriver.Info i = titleId == null ? GpuDriver.selected(c) : GpuDriver.selected(c, titleId);
                return i == null ? "system" : i.dir.getName();
            }
            case "fast_cores":
                int cores = titleId == null ? Cores.mode(c) : Cores.mode(c, titleId);   // 3DECKER-NX: Cores
                return cores == Cores.PERFORMANCE ? "on" : cores == Cores.SAVER ? "saver" : "off";
            case "hold60": return Prefs.hold60(c, titleId) ? "on" : "off";
            case "bottom_screen_games":
                return !dev.peanuts.PeanutsPrefs.bottomScreenInGames(c) ? "android" : dev.peanuts.PeanutsPrefs.bottomScreenGamesPage(c);
            case "menu_layout": return Settings.MENU_LAYOUTS.get(dev.peanuts.PeanutsPrefs.menuLayout(c));   // the newer of the launcher's pick and the menu's own Layout
            case "display": return Settings.DISPLAYS.get(GameSettings.display(c, titleId));   // 3DECKER-NX: the choice, not its label's English start (Zoom to fill read as fit)
            default: return null;
        }
    }

    static String displayLabel(Context c, String titleId) { return str(GameSettings.displayLabel(c, titleId)); }

    /** The GPU driver every game starts with unless it has its own: the picked driver's label, "system" for the phone's own */
    static String gpuDriver(Context c) {
        GpuDriver.Info info = GpuDriver.selected(c);
        return info == null ? "system" : str(info.label());
    }

    /** Prefs.fpsCap(c, id, null): the game's own frame rate cap removed */
    static void forgetCap(Context c, String titleId) { Prefs.fpsCap(c, titleId, null); }

    /** The cap a game starts with without its own: Prefs.paceCap for a limited game, Prefs.fpsCap for the others */
    static int defaultCap(Context c, String titleId) { return limited(titleId) ? Prefs.paceCap(c, titleId) : Prefs.fpsCap(c, titleId); }
}
