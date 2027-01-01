package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.text.NumberFormat;

import dev.peanuts.mods.ModImportHold;
import dev.peanuts.mods.TexPackZip;
import dev.peanuts.ui.Lang;
import dev.peanuts.ui.Sheet;

/**
 * 3DECKER-NX: the texture pack of a PSP, Dreamcast, GameCube or Wii game, on the game's page in All consoles: added from a .zip the player picks, switched on and off in one tap
 * without deleting it, and deleted apart. The app brings no pack and looks for none. With none added, every game starts exactly as before (TexPacks).
 */
final class TexPackUi {
    private TexPackUi() {}

    static final String ADD = "Add texture pack";
    static final String ADD_NOTE = "Textures redrawn by other players, from a .zip you already have on the phone. You can turn it off whenever you want.";
    static final String COST = "A large pack uses a lot of memory and the phone can get hotter. If the game closes or gets slow, turn it off. If the game is open, close it and open it again.";
    private static final String PICK = "tex_pack_pick", ID = "tex_pack_id@", WAS = "tex_pack_hires@";   // GameArt.PREF's file
    private static final Handler UI = new Handler(Looper.getMainLooper());

    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences(GameArt.PREF, Context.MODE_PRIVATE); }

    static boolean has(String console) {
        return OtherGames.PSP.equals(console) && Psp.present() || OtherGames.DC.equals(console) && Dc.present() || OtherGames.GC.equals(console) && Gc.present();
    }
    private static TexPackZip.Kind kind(String console) { return OtherGames.PSP.equals(console) ? TexPackZip.Kind.PSP : OtherGames.DC.equals(console) ? TexPackZip.Kind.DC : TexPackZip.Kind.GC; }

    private static File dolphin(Context c) { File e = c.getExternalFilesDir(null); return e == null ? null : new File(e, "dolphin"); }

    /** Null without the phone's storage */
    private static File root(Context c, String console) {
        if (OtherGames.PSP.equals(console)) return TexPacks.psp(Psp.dir(c));
        if (OtherGames.DC.equals(console)) return TexPacks.dc(Dc.dir(c));
        File d = dolphin(c);
        return d == null ? null : TexPacks.gc(d);
    }

    /** The ID the game's file says, else the one its pack was added with. Off the main thread */
    private static String id(Context c, OtherGames.Game g) {
        String id = null;
        if (OtherGames.PSP.equals(g.console)) { PspDisc d = Psp.about(c, g.path); id = d == null ? null : d.id; }
        else if (OtherGames.DC.equals(g.console)) {
            String p = g.path.startsWith("content://") ? PathUtil.documentToPath(Uri.parse(g.path)) : g.path;
            id = p == null ? null : DcNumber.of(new File(p));
        } else id = GameArt.facts(c, g).id;
        id = TexPackZip.id(kind(g.console), id);
        return id != null ? id : prefs(c).getString(ID + g.path, null);
    }

    // ---- On the game's page ----

    /** Null for a console that takes none. close: the page goes, for the file picker */
    static View part(Activity a, OtherGames.Game g, int request, Runnable close) {
        if (g == null || !has(g.console)) return null;
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        fill(a, g, box, request, close);
        return box;
    }

    private static void fill(Activity a, OtherGames.Game g, LinearLayout box, int request, Runnable close) {
        Context app = a.getApplicationContext();
        new Thread(() -> {
            File root = root(app, g.console);
            String id = root == null ? null : id(app, g);
            int state = root == null ? TexPacks.NONE : TexPacks.state(root, id);
            long size = state == TexPacks.NONE ? 0 : TexPacks.size(TexPacks.folder(root, id));
            UI.post(() -> { if (root != null && !a.isFinishing() && !a.isDestroyed()) show(a, g, box, root, id, state, size, () -> fill(a, g, box, request, close), () -> { close.run(); pick(a, g, request); }); });
        }, "3decker-tex").start();
    }

    /** What the part shows for a state (TexPacks.NONE, ON, OFF) */
    static void show(Activity a, OtherGames.Game g, LinearLayout box, File root, String id, int state, long size, Runnable again, Runnable pick) {
        box.removeAllViews();
        if (state == TexPacks.NONE) {
            box.addView(Ui.button(a, Lang.any(a, ADD), Ui.Kind.TONAL, v -> pick.run()), wide());
            Ui.add(box, Ui.small(a, Lang.any(a, ADD_NOTE)), 4);
            return;
        }
        LinearLayout card = Ui.add(box, Ui.card(a), 0);
        boolean[] own = {false};
        Ui.Setting s = new Ui.Setting(a, "🖼️", Lang.any(a, "Texture pack"), null);
        s.toggle(a, state == TexPacks.ON, (b, on) -> {
            if (own[0]) return;
            if (turn(a, g.console, root, id, on)) return;
            own[0] = true; b.setChecked(!on); own[0] = false;
            message(a, "The pack could not be moved. Close the game and try again.");
        });
        s.value(android.text.format.Formatter.formatShortFileSize(a, size));
        s.view.setPadding(0, 0, 0, 0);
        card.addView(s.view);
        Ui.add(card, Ui.small(a, Lang.any(a, COST)), 6);   // across the card: in the row, beside the switch, a narrow phone cut it short
        LinearLayout row = Ui.row(a);
        Button other = Ui.button(a, Lang.any(a, "Replace"), Ui.Kind.TONAL, v -> pick.run());
        Button del = Ui.button(a, Lang.any(a, "Delete"), Ui.Kind.TONAL, v -> new Sheet(a).setTitle(Lang.any(a, "Delete this texture pack?"))
                .setMessage(Lang.any(a, "The game goes back to its own textures. Your saves are not touched."))
                .setPositiveButton(Lang.any(a, "Delete"), (d, w) -> delete(a, g.console, root, id, again)).setNegativeButton(Lang.any(a, "Cancel"), null).show());
        for (Button b : new Button[] {other, del}) b.setPadding(Ui.dp(a, 4), b.getPaddingTop(), Ui.dp(a, 4), b.getPaddingBottom());
        row.addView(other, Ui.weight());
        LinearLayout.LayoutParams dl = Ui.weight();
        dl.setMarginStart(Ui.dp(a, 8));
        row.addView(del, dl);
        Ui.add(card, row, 10);
    }

    private static LinearLayout.LayoutParams wide() { return new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT); }
    private static void message(Activity a, String en) { new Sheet(a).setMessage(Lang.any(a, en)).setPositiveButton(Lang.any(a, "Close"), null).show(); }

    private static boolean turn(Context c, String console, File root, String id, boolean on) {
        if (!TexPacks.turn(root, id, on)) return false;
        hires(c, console, id, on);
        return true;
    }

    private static void delete(Activity a, String console, File root, String id, Runnable again) {
        Context app = a.getApplicationContext();
        new Thread(() -> {
            hires(app, console, id, false);
            TexPackZip.delete(new File(root, id));
            TexPackZip.delete(new File(TexPacks.off(root), id));
            UI.post(again);
        }, "3decker-tex").start();
    }

    /** Dolphin's own switch for packs, in this game's settings only; off puts back what the file had */
    private static void hires(Context c, String console, String id, boolean on) {
        File d = OtherGames.GC.equals(console) ? dolphin(c) : null;
        if (d == null) return;
        File ini = new File(d, "GameSettings/" + id + ".ini");
        SharedPreferences p = prefs(c);
        try {
            String text = ini.isFile() ? new String(Files.readAllBytes(ini.toPath()), StandardCharsets.UTF_8) : "", was = DriverStore.iniGet(text, TexPacks.SECTION, TexPacks.HIRES);
            if (on) {
                if ("True".equalsIgnoreCase(was)) return;   // the player's own, or ours already
                p.edit().putString(WAS + id, was == null ? "" : was).commit();
                text = DriverStore.iniSet(text, TexPacks.SECTION, TexPacks.HIRES, "True");
            } else {
                String before = p.getString(WAS + id, null);
                if (before == null) return;
                p.edit().remove(WAS + id).commit();
                if (!"True".equalsIgnoreCase(was)) return;   // changed in Dolphin since: the player's
                text = before.isEmpty() ? TexPacks.without(text) : DriverStore.iniSet(text, TexPacks.SECTION, TexPacks.HIRES, before);
                if (text.trim().isEmpty()) { ini.delete(); return; }
            }
            ini.getParentFile().mkdirs();
            Files.write(ini.toPath(), text.getBytes(StandardCharsets.UTF_8));
        } catch (IOException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "texture pack: " + ini.getName() + ": " + e); }
    }

    // ---- Adding ----

    private static void pick(Activity a, OtherGames.Game g, int request) {
        prefs(a).edit().putString(PICK, g.console + "\t" + g.path + "\t" + g.name).commit();   // kept on disk: Android may end the app behind the picker
        try { a.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), request); }
        catch (RuntimeException e) { message(a, "No file picker on this device."); }
    }

    /** The picker's answer; zip null: nothing picked */
    static void picked(Activity a, Uri zip) {
        String[] p = prefs(a).getString(PICK, "").split("\t", 3);
        prefs(a).edit().remove(PICK).commit();
        if (zip == null || p.length < 3) return;
        OtherGames.Game g = new OtherGames.Game(p[0], p[2], p[1]);
        Context app = a.getApplicationContext();
        File root = root(app, g.console);
        if (root == null) return;
        AlertDialog wait = new Sheet(a).setTitle(g.name).setMessage(Lang.any(a, "Adding the texture pack… A large one takes some minutes.")).setCancelable(false).show();
        ModImportHold.hold(a);
        new Thread(() -> {
            String line;
            try (InputStream in = app.getContentResolver().openInputStream(zip)) {
                if (in == null) throw new IOException("no stream");
                TexPackZip.Result r = TexPackZip.add(in, kind(g.console), id(app, g), root, TexPacks.off(root), null);
                prefs(app).edit().putString(ID + g.path, r.id).commit();
                hires(app, g.console, r.id, true);
                line = Lang.format(app, "Texture pack added and on: {} textures, {}. Open the game again to see it.", NumberFormat.getIntegerInstance().format(r.files),
                        android.text.format.Formatter.formatShortFileSize(app, r.bytes));
            } catch (TexPackZip.Problem e) { line = Lang.format(app, e.text, (Object[]) e.args); }
            catch (IOException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "texture pack: " + e); line = Lang.any(app, TexPackZip.DAMAGED); }
            String said = line;
            UI.post(() -> {
                ModImportHold.release(app);
                if (a.isFinishing() || a.isDestroyed()) return;
                try { wait.dismiss(); } catch (RuntimeException ignored) { /* its window went */ }
                new Sheet(a).setTitle(g.name).setMessage(said).setPositiveButton(Lang.any(a, "Done"), null).show();
            });
        }, "3decker-tex").start();
    }
}
