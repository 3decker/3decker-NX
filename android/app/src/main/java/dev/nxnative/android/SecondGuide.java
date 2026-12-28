package dev.nxnative.android;

import android.app.Activity;
import android.app.Fragment;
import android.content.ActivityNotFoundException;
import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.pdf.PdfRenderer;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.PUi;

/**
 * 3DECKER-NX: a guide on the second screen while the game runs: a PDF, a text file or a picture the player picks with Android's own file picker (no permission; nothing is
 * downloaded or sent, and the file stays where it is). One file a game, remembered with its page. The idea is gameslate's and mimir's (GPL-3.0), no code of them.
 * Everything that reads the file runs on a thread of its own, one thing at a time (PdfRenderer takes no more).
 */
final class SecondGuide extends LinearLayout {
    private static final String TAG = "SecondGuide";
    private static final int MOST_TEXT = 4 << 20, MOST_PIXELS = 12_000_000;
    private static final float[] SIZES = {1, 1.5f, 2, 3};

    /** This process's own file (the emulators run apart) */
    static SharedPreferences prefs(Context c) {
        String p = android.app.Application.getProcessName();
        int at = p == null ? -1 : p.indexOf(':');
        return c.getSharedPreferences("tdx_guides" + (at < 0 ? "" : "_" + p.substring(at + 1)), Context.MODE_PRIVATE);
    }

    // ---- Picking

    private static Runnable picked;   // the page on the screen, told when a file was picked

    /** The picker's answer, also when Android made the game's screen again meanwhile */
    @SuppressWarnings("deprecation")   // the emulators' screens have the platform's fragments in common, and nothing else for an answer
    public static final class Pick extends Fragment {
        public Pick() {}

        @Override public void onCreate(Bundle saved) {
            super.onCreate(saved);
            if (saved != null) return;
            Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
                    .putExtra(Intent.EXTRA_MIME_TYPES, new String[] {"application/pdf", "text/*", "image/*"});
            try { startActivityForResult(i, 1); }
            catch (ActivityNotFoundException e) { Log.w(TAG, "no file picker: " + e); }
        }

        @Override public void onActivityResult(int request, int result, Intent data) {
            Activity a = getActivity();
            Uri u = result != Activity.RESULT_OK || data == null ? null : data.getData();
            if (a == null) return;
            if (u != null) {
                ContentResolver r = a.getContentResolver();
                String key = getArguments().getString("key");
                SharedPreferences p = prefs(a);
                String was = p.getString(key + "/file", null);
                try { r.takePersistableUriPermission(u, Intent.FLAG_GRANT_READ_URI_PERMISSION); }
                catch (SecurityException e) { Log.w(TAG, "the file is only readable until the game closes: " + e); }
                p.edit().putString(key + "/file", u.toString()).putInt(key + "/page", 0).apply();
                if (was != null && !was.equals(u.toString()) && !p.getAll().containsValue(was)) try { r.releasePersistableUriPermission(Uri.parse(was), Intent.FLAG_GRANT_READ_URI_PERMISSION); }
                catch (SecurityException ignored) {}   // it was not kept
                if (picked != null) picked.run();
            }
            getFragmentManager().beginTransaction().remove(this).commitAllowingStateLoss();
        }
    }

    @SuppressWarnings("deprecation")
    private void pick() {
        if (a.isFinishing() || a.isDestroyed()) return;
        Pick f = new Pick();
        Bundle b = new Bundle();
        b.putString("key", key);
        f.setArguments(b);
        a.getFragmentManager().beginTransaction().add(f, TAG).commitAllowingStateLoss();
    }

    // ---- The page

    private final Activity a;
    private final String key;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final TextView number;
    private final Button before, after, choose;
    private final ScrollView body;
    private final Runnable mine = this::open;
    private ExecutorService reader;
    private int page, count, size, turn;   // turn: which reading is wanted, an older one's answer is dropped

    // the reader thread's
    private ParcelFileDescriptor file;
    private PdfRenderer pdf;
    private List<String> text;
    private Bitmap image;

    SecondGuide(Context c, Activity a, String key, Runnable back) {
        super(c);
        this.a = a;
        this.key = key;
        setOrientation(VERTICAL);
        LinearLayout bar = PUi.row(c);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        key(bar, Lang.any(c, "Back"), null, 2, v -> back.run());
        before = key(bar, "\u2039", Lang.any(c, "Previous page"), 1, v -> go(page - 1));
        number = PUi.text(c, "", 15, R.color.bn_text_2, 600);
        number.setGravity(Gravity.CENTER);
        bar.addView(number, new LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.5f));
        after = key(bar, "\u203A", Lang.any(c, "Next page"), 1, v -> go(page + 1));
        key(bar, "A+", Lang.any(c, "Size"), 1, v -> { size = (size + 1) % SIZES.length; prefs(a).edit().putInt(key + "/size", size).apply(); go(page); });
        choose = key(bar, "", null, 3, v -> pick());
        addView(bar, new LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        body = new ScrollView(c);
        addView(body, new LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
    }

    private static Button key(LinearLayout bar, String words, String says, float weight, OnClickListener l) {
        Button b = PUi.button(bar.getContext(), words, PUi.Kind.TONAL, l);
        if (says != null) b.setContentDescription(says);
        LayoutParams p = new LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, weight);
        int m = PUi.dp(bar.getContext(), 3);
        p.setMargins(m, m, m, m);
        bar.addView(b, p);
        return b;
    }

    @Override protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        reader = Executors.newSingleThreadExecutor(r -> new Thread(r, "second-guide"));
        picked = mine;
        open();
    }

    @Override protected void onDetachedFromWindow() {
        super.onDetachedFromWindow();
        if (picked == mine) picked = null;
        turn++;
        reader.execute(this::shut);
        reader.shutdown();
    }

    private void open() {
        SharedPreferences p = prefs(a);
        String u = p.getString(key + "/file", null);
        page = Math.max(0, p.getInt(key + "/page", 0));
        size = Math.max(0, Math.min(SIZES.length - 1, p.getInt(key + "/size", 0)));
        count = 0;
        choose.setText(Lang.any(getContext(), u == null ? "Choose a guide" : "Another guide"));
        if (u == null) {
            say("Choose a PDF, a text file or a picture from this device. Save the game first: Android may close it while you choose.");
            return;
        }
        say("Opening…");
        int t = ++turn;
        Uri from = Uri.parse(u);
        reader.execute(() -> {
            shut();
            int n = 0;
            try { n = read(from); }
            catch (IOException | RuntimeException | OutOfMemoryError e) { Log.w(TAG, "the guide: " + e); shut(); }
            int pages = n;
            ui.post(() -> {
                if (t != turn) return;
                count = pages;
                if (count == 0) say("This file could not be opened. Choose it again, or another one."); else go(page);
            });
        });
    }

    private void say(String words) {
        TextView v = PUi.body(getContext(), Lang.any(getContext(), words));
        int m = PUi.dp(getContext(), 16);
        v.setPadding(m, m, m, m);
        v.setGravity(Gravity.CENTER);
        show(v);
        bar();
    }

    private void show(View v) {
        body.removeAllViews();
        body.addView(v, new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        body.scrollTo(0, 0);
    }

    private void bar() {
        number.setText(count == 0 ? "" : (page + 1) + " / " + count);
        before.setEnabled(count > 0 && page > 0);
        after.setEnabled(page + 1 < count);
    }

    private void go(int to) {
        if (count == 0) return;
        page = Math.max(0, Math.min(count - 1, to));
        prefs(a).edit().putInt(key + "/page", page).apply();
        bar();
        int t = ++turn, n = page, wide = Math.max(320, body.getWidth());
        float k = SIZES[size];
        reader.execute(() -> {
            Object got = null;
            try { got = draw(n, Math.round(wide * k)); }
            catch (RuntimeException | OutOfMemoryError e) { Log.w(TAG, "page " + (n + 1) + ": " + e); }
            Object page = got;
            ui.post(() -> { if (t == turn) put(page, Math.round(wide * k), k); });
        });
    }

    private void put(Object got, int wide, float k) {
        Context c = getContext();
        if (got instanceof String) {
            TextView v = PUi.text(c, (String) got, 13 * k, R.color.bn_text, 400);
            v.setTypeface(Typeface.MONOSPACE);   // their maps and tables are drawn with letters
            v.setTextIsSelectable(false);
            int m = PUi.dp(c, 8);
            v.setPadding(m, m, m, m);
            show(v);
        } else if (got instanceof Bitmap) {
            Bitmap b = (Bitmap) got;
            ImageView v = new ImageView(c);
            v.setImageBitmap(b);
            v.setScaleType(ImageView.ScaleType.FIT_XY);
            v.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
            HorizontalScrollView side = new HorizontalScrollView(c);
            side.addView(v, new ViewGroup.LayoutParams(wide, (int) Math.min(Integer.MAX_VALUE / 2, (long) wide * b.getHeight() / b.getWidth())));
            show(side);
        } else say("This page could not be shown.");
    }

    // ---- The reader thread

    private void shut() {
        if (pdf != null) try { pdf.close(); } catch (RuntimeException e) { Log.w(TAG, "close: " + e); }
        if (file != null) try { file.close(); } catch (IOException ignored) {}   // PdfRenderer closed it
        pdf = null;
        file = null;
        text = null;
        image = null;
    }

    /** How many pages it has; 0: nothing to show. What it is, by its first bytes: a file manager's word for it is often none */
    private int read(Uri u) throws IOException {
        ContentResolver r = a.getContentResolver();
        byte[] head = bytes(r, u, 5);
        if (head.length == 5 && head[0] == '%' && head[1] == 'P' && head[2] == 'D' && head[3] == 'F') {
            file = r.openFileDescriptor(u, "r");
            if (file == null) return 0;
            pdf = new PdfRenderer(file);   // throws for one with a password, or from a place that cannot be read back and forth
            return pdf.getPageCount();
        }
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inJustDecodeBounds = true;
        try (InputStream in = r.openInputStream(u)) { BitmapFactory.decodeStream(in, null, o); }
        if (o.outWidth > 0 && o.outHeight > 0) {
            int s = 1;
            while ((long) (o.outWidth / s) * (o.outHeight / s) > MOST_PIXELS) s *= 2;
            o = new BitmapFactory.Options();
            o.inSampleSize = s;
            try (InputStream in = r.openInputStream(u)) { image = BitmapFactory.decodeStream(in, null, o); }
            return image == null ? 0 : 1;
        }
        byte[] all = bytes(r, u, MOST_TEXT + 1);
        if (all.length == 0 || all.length > MOST_TEXT) return 0;
        text = GuideText.pages(GuideText.decode(all));
        return text.size();
    }

    private static byte[] bytes(ContentResolver r, Uri u, int most) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (InputStream in = r.openInputStream(u)) {
            byte[] b = new byte[Math.min(most, 1 << 16)];
            for (int n; in != null && out.size() < most && (n = in.read(b, 0, Math.min(b.length, most - out.size()))) > 0; ) out.write(b, 0, n);
        }
        return out.toByteArray();
    }

    /** A page: its text, or its picture that wide */
    private Object draw(int n, int wide) {
        if (text != null) return n < text.size() ? text.get(n) : null;
        if (pdf == null) return image;
        try (PdfRenderer.Page p = pdf.openPage(n)) {
            float k = (float) wide / Math.max(1, p.getWidth());
            k *= Math.min(1, (float) Math.sqrt(MOST_PIXELS / Math.max(1.0, (double) k * k * p.getWidth() * p.getHeight())));
            Bitmap b = Bitmap.createBitmap(Math.max(1, Math.round(p.getWidth() * k)), Math.max(1, Math.round(p.getHeight() * k)), Bitmap.Config.ARGB_8888);
            b.eraseColor(Color.WHITE);   // a PDF's paper is not drawn
            p.render(b, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
            return b;
        }
    }
}
