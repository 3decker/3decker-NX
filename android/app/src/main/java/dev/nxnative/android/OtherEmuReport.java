package dev.nxnative.android;

import android.app.AlertDialog;
import android.content.ContentResolver;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Matrix;
import android.net.Uri;
import android.os.Build;
import android.provider.OpenableColumns;
import android.text.InputType;
import android.view.View;
import android.widget.ArrayAdapter;
import android.widget.AutoCompleteTextView;
import android.widget.Button;
import android.widget.EditText;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

/**
 * 3DECKER-NX: Settings › Help › Report from another emulator (and Does my game work?'s button): a game the player ran in another app (Cherry Native, Peanuts
 * Native, Eden, Citron...) with that app's own logs and pictures picked on the phone, sent with no account to the reports Worker's /other (3decker-NX-reports
 * worker/otheremu.js), which opens an issue labeled otro-emulador and the result's label. Before, the owner gathered these from Facebook by hand.
 * <ul>
 * <li>The form: the emulator (a list, or Other with its name), its version, the console, the game (the app's known names offered) and its version, the
 *     result, the GPU driver used there, a description. This phone's model, GPU, Android and the app's version go as every report's.</li>
 * <li>Attach files: Android's file picker (several at once). A .txt or .log is read at its start and end, a Word file (.docx) for its words, all on the
 *     phone; each cleaned as a game log is (Feedback.textExcerpt: no folders, file names, e-mail, addresses or keys), at most OtherEmu.LOG_TOTAL together.
 *     Up to three pictures, each made a JPEG of at most 1280 px (so no EXIF, no place or camera data, is sent).</li>
 * <li>Review shows every line, the cleaned logs and the pictures, then Send. A file's own name is never sent.</li>
 * </ul>
 */
final class OtherEmuReport {
    private OtherEmuReport() {}

    static final String URL = Feedback.SEND_URL.isEmpty() ? "" : Feedback.SEND_URL.replaceAll("/report$", "/other");
    static final int PICK = 7310;   // MainActivity.onActivityResult hands it here first (several files come as ClipData, with no getData)

    private static String t(Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }

    /** One picked file, read: a log's text (not cleaned yet) or a picture as the JPEG that will be sent */
    static final class Item {
        final String shown, kind, type;   // shown: its name, on this phone's screen only
        String text;
        byte[] jpeg;
        Bitmap thumb;
        Item(String shown, String kind, String type) { this.shown = shown; this.kind = kind; this.type = type; }
    }

    /** The open form: one at a time, kept here while the file picker is over it and when a fold makes the screen anew (moved: shown again on the new one) */
    private static final class Form {
        MainActivity a;
        AlertDialog dialog;
        String emulator, console = OtherEmu.CONSOLES[0];
        OtherEmu.Result result;
        EditText otherName, version, gameVersion, driver, what;
        AutoCompleteTextView game;
        Button emuButton, resultButton;
        LinearLayout files;
        final List<Item> items = new ArrayList<>();
        Object id = new Object();   // the same for the form shown again after a fold: files still being read go to it
    }

    private static Form form;

    static void open(MainActivity a, String game) { show(a, game, null); }

    /** Home shows (again): a form whose screen a fold closed comes back on this one with what was written and attached; any other one left is let go */
    static void resume(MainActivity a) {
        Form f = form;
        if (f == null || f.a == a) return;
        form = null;
        if (f.a.isChangingConfigurations()) show(a, null, f);
    }

    private static void show(MainActivity a, String game, Form old) {
        if (URL.isEmpty()) { a.openLink(dev.peanuts.ui.AboutData.REQUEST_GAME); return; }
        Form f = new Form();
        f.a = a;
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, "Tell how a game ran in another emulator, with its logs and pictures. It helps bring the game to 3decker-NX. It goes straight to the developer, with no account."));

        f.emuButton = Ui.button(a, t(a, "Which emulator?"), Ui.Kind.TONAL, null);
        f.otherName = field(a, "Its name", false);
        f.otherName.setVisibility(View.GONE);
        f.emuButton.setOnClickListener(v -> {
            String[] items = new String[OtherEmu.EMULATORS.length + 1];
            System.arraycopy(OtherEmu.EMULATORS, 0, items, 0, OtherEmu.EMULATORS.length);
            items[items.length - 1] = t(a, OtherEmu.OTHER);
            new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Which emulator?")).setItems(items, (d, w) -> {
                boolean other = w == items.length - 1;
                f.emulator = other ? OtherEmu.OTHER : OtherEmu.EMULATORS[w];
                f.emuButton.setText(items[w]);
                f.otherName.setVisibility(other ? View.VISIBLE : View.GONE);
                if (other) f.otherName.requestFocus();
            }).setNegativeButton("Cancel", null).show();
        });
        box.group(f.emuButton);
        box.under(f.otherName);
        f.version = box.under(field(a, "Its version (for example 1.2.0)", false));

        String[] consoles = new String[OtherEmu.CONSOLES.length];
        for (int i = 0; i < consoles.length; i++) consoles[i] = t(a, OtherEmu.CONSOLES[i]);
        if (old != null) f.console = old.console;
        box.group(dev.peanuts.ui.Sheet.tabs(a, consoles, Math.max(0, java.util.Arrays.asList(OtherEmu.CONSOLES).indexOf(f.console)), i -> f.console = OtherEmu.CONSOLES[i]));

        f.game = new AutoCompleteTextView(a);
        f.game.setHint(t(a, "Game name"));
        f.game.setSingleLine(true);
        f.game.setThreshold(1);
        f.game.setAdapter(new ArrayAdapter<>(a, android.R.layout.simple_dropdown_item_1line, new ArrayList<>(knownGames())));
        if (game != null && !game.trim().isEmpty() && !game.trim().matches("(?i)0[14]00[0-9a-f]{12}")) f.game.setText(game.trim());
        box.group(f.game);
        f.gameVersion = box.under(field(a, "Game version (optional)", false));

        f.resultButton = Ui.button(a, t(a, "How did it go?"), Ui.Kind.TONAL, null);
        f.resultButton.setOnClickListener(v -> {
            OtherEmu.Result[] all = OtherEmu.Result.values();
            String[] items = new String[all.length];
            for (int i = 0; i < all.length; i++) items[i] = t(a, all[i].words);
            new dev.peanuts.ui.Sheet(a).setTitle(t(a, "How did it go?")).setItems(items, (d, w) -> {
                f.result = all[w];
                f.resultButton.setText(items[w]);
            }).setNegativeButton("Cancel", null).show();
        });
        box.group(f.resultButton);
        f.driver = box.group(field(a, "GPU driver used there (optional, for example Turnip V39)", false));
        f.what = box.group(field(a, "What happened? (optional)", true));
        box.note(t(a, "Don't write personal data (email, phone) in the description."));

        box.group(Ui.button(a, t(a, "Attach files"), Ui.Kind.TONAL, v -> pick(a)));
        box.note(t(a, "Logs (.txt, .log or a Word file) and up to 3 pictures. Logs are read on this phone and sent without folders, file names or keys; pictures are made smaller and sent without their location data."));
        f.files = box.group(new LinearLayout(a));
        f.files.setOrientation(LinearLayout.VERTICAL);
        box.note(t(a, "Your phone's model, GPU and Android version go with it. Reports are public on GitHub."));

        if (old != null) {
            f.id = old.id;
            f.emulator = old.emulator;
            if (f.emulator != null) f.emuButton.setText(OtherEmu.OTHER.equals(f.emulator) ? t(a, OtherEmu.OTHER) : f.emulator);
            f.otherName.setVisibility(OtherEmu.OTHER.equals(f.emulator) ? View.VISIBLE : View.GONE);
            f.result = old.result;
            if (f.result != null) f.resultButton.setText(t(a, f.result.words));
            EditText[] to = {f.otherName, f.version, f.game, f.gameVersion, f.driver, f.what}, from = {old.otherName, old.version, old.game, old.gameVersion, old.driver, old.what};
            for (int i = 0; i < to.length; i++) to[i].setText(from[i].getText().toString());
            f.items.addAll(old.items);
            list(f);
        }

        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, "Report from another emulator")).setView(box);
        sh.setPositiveButton(t(a, "Review"), null);
        sh.setNegativeButton(t(a, "Cancel"), null);
        sh.setOnDismissListener(d -> { if (form == f && !a.isChangingConfigurations()) form = null; });   // hidden while Review shows: not dismissed
        f.dialog = sh.show();
        form = f;
        f.dialog.getButton(DialogInterface.BUTTON_POSITIVE).setOnClickListener(v -> review(f));   // stays open when something is missing
    }

    private static EditText field(Context c, String hint, boolean multi) {
        EditText e = new EditText(c);
        e.setHint(t(c, hint));
        if (multi) {
            e.setMinLines(2);
            e.setMaxLines(6);
            e.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        } else e.setSingleLine(true);
        return e;
    }

    /** The games the app knows by name (Switch 1 profiles and the Switch 2 side's), offered as the player types */
    private static TreeSet<String> knownGames() {
        TreeSet<String> names = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
        try { for (Profile p : Profile.all()) if (p.name != null) names.add(p.name); } catch (RuntimeException e) { /* none */ }
        try { for (String[] r : GameFinder.switch2()) names.add(r[1]); } catch (RuntimeException e) { /* no Switch 2 side */ }
        return names;
    }

    // ---- Attach files

    private static void pick(MainActivity a) {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
                .putExtra(Intent.EXTRA_MIME_TYPES, new String[] {"text/*", "image/*", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        "application/octet-stream"})   // a .log often comes as octet-stream
                .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
        try { a.startActivityForResult(i, PICK); }
        catch (android.content.ActivityNotFoundException e) { dev.peanuts.ui.Toasts.makeText(a, t(a, "No app can pick files on this phone"), Toast.LENGTH_LONG).show(); }
    }

    /** MainActivity.onActivityResult: the picked files, read off the main thread, then listed under Attach files. False: not this request */
    static boolean activityResult(MainActivity a, int request, int result, Intent data) {
        if (request != PICK) return false;
        Form f = form;
        if (result != android.app.Activity.RESULT_OK || data == null || f == null) return true;
        if (f.a != a) { form = null; show(a, null, f); f = form; }   // Home was made anew behind the picker: the form on it, before its files
        Object id = f.id;
        List<Uri> uris = new ArrayList<>();
        if (data.getClipData() != null) for (int i = 0; i < data.getClipData().getItemCount(); i++) uris.add(data.getClipData().getItemAt(i).getUri());
        else if (data.getData() != null) uris.add(data.getData());
        if (uris.isEmpty()) return true;
        dev.peanuts.ui.Toasts.makeText(a, t(a, "Reading the files…"), Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            List<Item> got = new ArrayList<>();
            List<String> refused = new ArrayList<>();
            for (Uri u : uris) {
                try { got.add(read(a, u)); }
                catch (IOException | RuntimeException | OutOfMemoryError e) { refused.add(displayName(a, u)); }
            }
            new android.os.Handler(android.os.Looper.getMainLooper()).post(() -> add(id, got, refused));
        }, "other-emu-read").start();
        return true;
    }

    private static void add(Object id, List<Item> got, List<String> refused) {
        Form f = form;
        if (f == null || f.id != id) return;   // closed meanwhile
        int images = 0, logs = 0;
        for (Item i : f.items) if ("image".equals(i.kind)) images++; else logs++;
        List<String> left = new ArrayList<>(refused);
        for (Item i : got) {
            boolean image = "image".equals(i.kind);
            if (image ? images >= OtherEmu.MAX_IMAGES : logs >= OtherEmu.MAX_LOGS) { left.add(i.shown); continue; }
            if (image) images++; else logs++;
            f.items.add(i);
        }
        if (f.a.isDestroyed()) return;   // a fold just now: resume() shows the form with these files
        list(f);
        if (!left.isEmpty()) new dev.peanuts.ui.Sheet(f.a).setTitle(t(f.a, "Some files were not added"))
                .setMessage(t(f.a, "Only text logs, Word files and pictures can be added: at most 5 logs and 3 pictures.") + "\n\n" + String.join("\n", left))
                .setPositiveButton("OK", null).show();
    }

    /** The attached files under Attach files: each with its size, a tap removes it */
    private static void list(Form f) {
        f.files.removeAllViews();
        for (Item i : new ArrayList<>(f.items)) {
            String size = "image".equals(i.kind) ? (i.jpeg.length / 1024) + " KB" : (i.text.length() / 1024) + " KB";
            TextView row = Ui.small(f.a, ("image".equals(i.kind) ? "🖼 " : "📄 ") + i.shown + " · " + size + " · " + t(f.a, "tap to remove"));
            row.setPadding(0, Ui.dp(f.a, 8), 0, Ui.dp(f.a, 8));
            row.setOnClickListener(v -> { f.items.remove(i); list(f); });
            f.files.addView(row);
        }
    }

    private static String displayName(Context c, Uri u) {
        try (Cursor cur = c.getContentResolver().query(u, new String[] {OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (cur != null && cur.moveToFirst() && !cur.isNull(0)) return cur.getString(0);
        } catch (RuntimeException e) { /* no name */ }
        String s = u.getLastPathSegment();
        return s == null ? "file" : s.substring(s.lastIndexOf('/') + 1);
    }

    /** A picked file read: a picture made the JPEG that is sent, a Word file's words, or a log's text (its start and end when it is big) */
    static Item read(Context c, Uri u) throws IOException {
        ContentResolver cr = c.getContentResolver();
        String name = displayName(c, u), kind = OtherEmu.kind(name, cr.getType(u));
        Item it = new Item(name, kind, OtherEmu.logType(name, kind));
        if ("image".equals(kind)) {
            it.jpeg = jpeg(c, u);
            it.thumb = BitmapFactory.decodeByteArray(it.jpeg, 0, it.jpeg.length, sample(OtherEmu.IMAGE_SIDE, OtherEmu.IMAGE_SIDE, 160));
            return it;
        }
        try (InputStream in = cr.openInputStream(u)) {
            if (in == null) throw new IOException("cannot be read");
            String text = "docx".equals(kind) ? OtherEmu.docxText(in) : OtherEmu.readHeadTail(in, OtherEmu.READ_HEAD, OtherEmu.READ_TAIL);
            if (text == null || text.trim().isEmpty() || !OtherEmu.looksText(text)) throw new IOException("not text");
            it.text = text;
        }
        return it;
    }

    private static BitmapFactory.Options sample(int w, int h, int side) {
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inSampleSize = 1;
        while (Math.max(w, h) / (o.inSampleSize * 2) >= side) o.inSampleSize *= 2;
        return o;
    }

    /** A picture as a JPEG of at most OtherEmu.IMAGE_SIDE px on its long side, turned upright, quality 80 (lower if still too big): a new file with no EXIF */
    static byte[] jpeg(Context c, Uri u) throws IOException {
        ContentResolver cr = c.getContentResolver();
        BitmapFactory.Options b = new BitmapFactory.Options();
        b.inJustDecodeBounds = true;
        try (InputStream in = cr.openInputStream(u)) { BitmapFactory.decodeStream(in, null, b); }
        if (b.outWidth <= 0 || b.outHeight <= 0) throw new IOException("not a picture");
        Bitmap bmp;
        try (InputStream in = cr.openInputStream(u)) { bmp = BitmapFactory.decodeStream(in, null, sample(b.outWidth, b.outHeight, OtherEmu.IMAGE_SIDE)); }
        if (bmp == null) throw new IOException("not a picture");
        int rot = 0;
        try (InputStream in = cr.openInputStream(u)) {
            if (in != null) {
                int o = new android.media.ExifInterface(in).getAttributeInt(android.media.ExifInterface.TAG_ORIENTATION, android.media.ExifInterface.ORIENTATION_NORMAL);
                rot = o == android.media.ExifInterface.ORIENTATION_ROTATE_90 ? 90 : o == android.media.ExifInterface.ORIENTATION_ROTATE_180 ? 180
                        : o == android.media.ExifInterface.ORIENTATION_ROTATE_270 ? 270 : 0;
            }
        } catch (IOException | RuntimeException e) { /* no EXIF: as it is */ }
        float scale = Math.min(1f, OtherEmu.IMAGE_SIDE / (float) Math.max(bmp.getWidth(), bmp.getHeight()));
        if (scale < 1f || rot != 0) {
            Matrix m = new Matrix();
            m.postScale(scale, scale);
            m.postRotate(rot);
            Bitmap s = Bitmap.createBitmap(bmp, 0, 0, bmp.getWidth(), bmp.getHeight(), m, true);
            if (s != bmp) bmp.recycle();
            bmp = s;
        }
        byte[] out = null;
        for (int q : new int[] {80, 65, 50}) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            bmp.compress(Bitmap.CompressFormat.JPEG, q, o);
            out = o.toByteArray();
            if (out.length <= OtherEmu.IMAGE_MAX_BYTES) break;
        }
        bmp.recycle();
        if (out == null || out.length > OtherEmu.IMAGE_MAX_BYTES) throw new IOException("too big");
        return out;
    }

    // ---- Review and Send

    /** What will be sent, made from the form (null when something needed is missing: the form says what) */
    private static final class Draft {
        String title, report, what, log;
        List<String> images = new ArrayList<>();
        List<Bitmap> thumbs = new ArrayList<>();
    }

    private static void review(Form f) {
        MainActivity a = f.a;
        String emu = OtherEmu.OTHER.equals(f.emulator) ? f.otherName.getText().toString().trim() : f.emulator;
        String game = f.game.getText().toString().trim();
        String missing = emu == null || emu.isEmpty() ? "Pick the emulator first" : game.isEmpty() ? "Write the game's name first" : f.result == null ? "Pick how it went first" : null;
        if (missing != null) { dev.peanuts.ui.Toasts.makeText(a, t(a, missing), Toast.LENGTH_SHORT).show(); return; }
        String gpu = GpuGl.name() != null ? GpuGl.name() : Prefs.of(a).getString(LightMode.GPU_KEY, "");
        Map<String, String> facts = new LinkedHashMap<>();
        facts.put("game", game);
        facts.put("game_version", f.gameVersion.getText().toString().trim());
        facts.put("console", f.console);
        facts.put("emulator", emu);
        facts.put("emulator_version", f.version.getText().toString().trim());
        String drv = f.driver.getText().toString().trim();
        facts.put("driver", drv.isEmpty() ? "Not said" : drv);
        facts.put("device", Build.MANUFACTURER + " " + Build.MODEL);
        if (!gpu.isEmpty()) facts.put("gpu", gpu.replace("Qualcomm ", "").replace("(TM) ", ""));
        facts.put("soc", Compat.socModel());
        facts.put("ram_gb", Feedback.ramGb(totalRam(a)));
        facts.put("android", Build.VERSION.RELEASE + " (SDK " + Build.VERSION.SDK_INT + ")");
        facts.put("app", "3decker-NX " + BuildConfig.VERSION_NAME + " " + BuildConfig.NX_FLAVOR);
        List<String> texts = new ArrayList<>(), kinds = new ArrayList<>();
        Draft d = new Draft();
        for (Item i : f.items) {
            if ("image".equals(i.kind)) { d.images.add(android.util.Base64.encodeToString(i.jpeg, android.util.Base64.NO_WRAP)); d.thumbs.add(i.thumb); }
            else { texts.add(i.text); kinds.add(i.type); }
        }
        facts.put("attached", texts.size() + " logs, " + d.images.size() + " pictures");
        d.report = OtherEmu.report(f.result, facts);
        d.title = OtherEmu.title(game, emu, f.version.getText().toString().trim(), gpu);
        d.what = f.what.getText().toString();
        f.dialog.hide();
        if (texts.isEmpty()) { d.log = ""; preview(f, d); return; }
        dev.peanuts.ui.Toasts.makeText(a, t(a, "Cleaning the logs…"), Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            d.log = OtherEmu.logs(texts, kinds, OtherEmu.LOG_TOTAL);   // big logs take a moment
            a.runOnUiThread(() -> preview(f, d));
        }, "other-emu-clean").start();
    }

    private static void preview(Form f, Draft d) {
        MainActivity a = f.a;
        if (a.isFinishing() || a.isDestroyed()) return;
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, "Reports are public: they help others with your phone and help improve the settings."));
        TextView lines = box.group(Ui.small(a, d.title + "\n\n" + d.report));
        lines.setTypeface(android.graphics.Typeface.MONOSPACE);
        lines.setTextIsSelectable(true);
        if (!d.what.trim().isEmpty()) box.group(Ui.small(a, Feedback.scrubWords(d.what.trim(), 3000)));
        if (!d.log.isEmpty()) {
            box.group(Ui.small(a, t(a, "Logs: {} KB of text, without folders, file names or keys").replace("{}", String.valueOf(Math.max(1, d.log.length() / 1024)))));
            box.under(Ui.button(a, t(a, "See the logs"), Ui.Kind.QUIET, v -> {
                TextView l = Ui.small(a, d.log.length() > 30_000 ? d.log.substring(0, 30_000) + "\n…" : d.log);
                l.setTypeface(android.graphics.Typeface.MONOSPACE);
                l.setTextIsSelectable(true);
                new dev.peanuts.ui.Sheet(a).setTitle(t(a, "The logs as they will be sent")).setView(l).setPositiveButton("OK", null).show();
            }));
        }
        if (!d.thumbs.isEmpty()) {
            LinearLayout row = new LinearLayout(a);
            for (Bitmap b : d.thumbs) {
                if (b == null) continue;
                ImageView iv = new ImageView(a);
                iv.setImageBitmap(b);
                iv.setAdjustViewBounds(true);
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, Ui.dp(a, 96));
                lp.setMarginEnd(Ui.dp(a, 8));
                row.addView(iv, lp);
            }
            HorizontalScrollView hs = new HorizontalScrollView(a);
            hs.addView(row);
            box.group(hs);
        }
        box.note(t(a, "No file names, folders or accounts are in it."));
        boolean[] sent = {false};
        new dev.peanuts.ui.Sheet(a).setTitle(t(a, "This is what will be sent")).setView(box)
                .setPositiveButton("Send", (x, w) -> { sent[0] = true; f.dialog.dismiss(); send(a, d); })
                .setNeutralButton(t(a, "Edit"), (x, w) -> { sent[0] = true; f.dialog.show(); })
                .setNegativeButton("Cancel", null)
                .setOnDismissListener(x -> { if (!sent[0]) f.dialog.dismiss(); })
                .show();
    }

    private static void send(MainActivity a, Draft d) {
        dev.peanuts.ui.Toasts.makeText(a, t(a, "Sending…"), Toast.LENGTH_SHORT).show();
        String once = SendOnce.key("other", d.title, d.report, d.what, d.log);
        if (!SendOnce.begin(once)) return;   // 3DECKER-NX: on its way already
        new Thread(() -> {
            int[] got = {-1}; String[] reply = {""};
            String log = d.log;
            post(OtherEmu.sendBody(d.title, d.report, d.what, log, d.images), got, reply);
            if (got[0] == 413 && !log.isEmpty()) {   // too big: a smaller part of the logs, then none
                log = Feedback.textExcerpt(log, 120_000);
                post(OtherEmu.sendBody(d.title, d.report, d.what, log, d.images), got, reply);
                if (got[0] == 413) { log = ""; post(OtherEmu.sendBody(d.title, d.report, d.what, "", d.images), got, reply); }
            }
            String sentLog = log;
            SendOnce.end(once);
            a.runOnUiThread(() -> done(a, d, sentLog, got[0], reply[0]));
        }, "other-emu-send").start();
    }

    /** One POST to the Worker's /other: its HTTP code (-1: none) and reply */
    private static void post(String json, int[] got, String[] reply) {
        int code = -1; String body = "";
        try {
            java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(URL).openConnection();
            c.setConnectTimeout(15_000); c.setReadTimeout(60_000);
            c.setRequestMethod("POST"); c.setDoOutput(true);
            byte[] bytes = json.getBytes(java.nio.charset.StandardCharsets.UTF_8);
            c.setFixedLengthStreamingMode(bytes.length);
            c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            c.setRequestProperty("X-3decker-NX", "1");
            c.setRequestProperty("User-Agent", "3decker-NX/" + BuildConfig.VERSION_NAME);
            try (java.io.OutputStream o = c.getOutputStream()) { o.write(bytes); }
            code = c.getResponseCode();
            InputStream in = code < 400 ? c.getInputStream() : c.getErrorStream();
            if (in != null) try (InputStream i = in) {
                ByteArrayOutputStream out = new ByteArrayOutputStream(); byte[] buf = new byte[4096]; int r;
                while ((r = i.read(buf)) > 0 && out.size() < 65536) out.write(buf, 0, r);
                body = new String(out.toByteArray(), java.nio.charset.StandardCharsets.UTF_8);
            }
            c.disconnect();
        } catch (IOException | RuntimeException e) { body = String.valueOf(e); }
        got[0] = code; reply[0] = body;
    }

    private static void done(MainActivity a, Draft d, String log, int got, String reply) {
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("\"number\":(\\d+)").matcher(reply);
        boolean ok = got == 200 && m.find();
        java.util.regex.Matcher km = java.util.regex.Pattern.compile("\"key\":\"([0-9a-f]{32})\"").matcher(reply);
        if (ok && km.find()) FollowUp.remember(a.getApplicationContext(), m.group(1), km.group(1), d.report);   // so the developer can ask about it later, as a game report; also when the screen is gone (a fold)
        if (a.isFinishing() || a.isDestroyed()) return;
        if (ok) {
            String n = m.group(1);
            new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Thank you!"))
                    .setMessage(t(a, "Report #{} was sent to the developer.").replace("{}", n))
                    .setPositiveButton("OK", null)
                    .setNeutralButton("See it", (x, w) -> a.openLink("https://github.com/" + Feedback.REPO + "/issues/" + n)).show();
        } else {
            String why = got == 429 ? "Too many reports today. Try again tomorrow."
                    : got == 404 ? "The reports server cannot take these reports yet. Try again in a few days."
                    : "Check the internet connection and try again.";
            new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Could not send it"))
                    .setMessage(t(a, why))
                    .setPositiveButton("OK", null)
                    .setNeutralButton("Save to Downloads", (x, w) -> FeedbackFlow.saveToDownloads(a, d.title, d.report, d.what, log))   // the text; pictures stay on the phone
                    .show();
        }
    }

    private static long totalRam(Context c) {
        android.app.ActivityManager am = (android.app.ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
        android.app.ActivityManager.MemoryInfo mi = new android.app.ActivityManager.MemoryInfo();
        if (am != null) am.getMemoryInfo(mi);
        return mi.totalMem;
    }
}
